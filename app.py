import asyncio, json, os, sqlite3, threading, time, ctypes
import subprocess
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import psutil, pynvml, uvicorn
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from engine import Engine, HOME, extract, probe, save, atomic, run

PORT = 8742
URL = f"http://127.0.0.1:{PORT}"
MEDIA = set(".mp4 .mov .mkv .avi .webm .m4v .wmv .mpeg .mpg .mp3 .wav".split())
ACTIVE = ("pending", "extracting", "transcribing", "saving")
DEFAULT = dict(
    language="en",
    mode="verbatim",
    nano=False,
    gpu=0,
    precision="bf16",
    batch=0,
    words=True,
    formats=["txt"],
    output="",
    alongside=False,
    cache=str(HOME / "models"),
    temp=str(HOME / "temp"),
    skip=True,
    retry=True,
)
lock = threading.RLock()
stop = threading.Event()
engine = Engine()
server = None


def init(folder):
    global db
    folder.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(
        folder / "jobs.db", check_same_thread=False, isolation_level=None
    )
    db.row_factory = sqlite3.Row
    db.executescript("""
    pragma journal_mode=WAL;
    create table if not exists prefs(k primary key,v);
    create table if not exists playback_order(job_id integer primary key,position integer not null);
    create table if not exists jobs(id integer primary key,root,rel,size,mtime,duration,status,progress default 0,elapsed default 0,error default '',base,config,attempt default 0,updated default 0,present default 1,unique(root,rel));
    create index if not exists queue_order on jobs(status,updated,id);
    create index if not exists destination_base on jobs(base collate nocase);
    update jobs set status='pending',progress=0 where status in ('extracting','transcribing','saving');
    """)


def rows(sql, *args):
    with lock:
        return list(map(dict, db.execute(sql, args)))


def pref(k, default=None):
    r = rows("select v from prefs where k=?", k)
    return json.loads(r[0]["v"]) if r else default


def put(k, v):
    rows("insert or replace into prefs values(?,?)", k, json.dumps(v))


def get(i):
    r = rows("select * from jobs where id=?", i)
    if not r:
        raise HTTPException(404, "Unknown recording")
    return r[0]


def update(i, **values):
    values["updated"] = time.time()
    rows(
        "update jobs set " + ",".join(k + "=?" for k in values) + " where id=?",
        *values.values(),
        i,
    )


def local(value):
    p = Path(value)
    if (
        not p.is_absolute()
        or len(p.drive) != 2
        or ":" in str(p)[2:]
        or ".." in p.parts
        or ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2, 3)
    ):
        raise ValueError("Choose an absolute folder on a local drive")
    for part in (*reversed(p.parents), p):
        if part.is_symlink() or part.is_junction():
            raise ValueError("Links and junctions are excluded")
    if p.resolve() != p:
        raise ValueError("Unexpected redirected path")
    return p


def source(j):
    root = local(j["root"])
    path = local(root / j["rel"])
    if not path.is_relative_to(root) or path.suffix.lower() not in MEDIA:
        raise ValueError("Invalid recording")
    s = path.stat()
    if (s.st_size, s.st_mtime_ns) != (j["size"], j["mtime"]):
        raise ValueError("Source changed. Refresh folder.")
    return path


def scan(root):
    selected = local(root)
    single = selected.is_file()
    if single and selected.suffix.lower() not in MEDIA:
        raise ValueError(
            "Unsupported recording format. Choose a video, MP3 or WAV file."
        )
    root = selected.parent if single else selected
    if not root.is_dir():
        raise ValueError("Folder unavailable")
    known = {j["rel"]: j for j in rows("select * from jobs where root=?", str(root))}
    files = [selected] if single else []
    for folder, dirs, names in [] if single else os.walk(root):
        dirs[:] = [
            n
            for n in dirs
            if not (Path(folder) / n).is_junction()
            and not (Path(folder) / n).is_symlink()
        ]
        files.extend(
            Path(folder) / n
            for n in names
            if Path(n).suffix.lower() in MEDIA and not (Path(folder) / n).is_symlink()
        )

    def inspect(p):
        rel = str(p.relative_to(root))
        try:
            s = p.stat()
        except OSError:
            return
        old = known.get(rel)
        if old and (
            (old["size"], old["mtime"]) == (s.st_size, s.st_mtime_ns)
            or old["status"] in ACTIVE
        ):
            rows("update jobs set present=1 where id=?", old["id"])
            return
        try:
            duration = probe(p)[0]
            error = ""
        except Exception as e:
            duration = 0
            error = str(e)
        rows(
            """insert into jobs(root,rel,size,mtime,duration,status,error) values(?,?,?,?,?,?,?)
        on conflict(root,rel) do update set size=excluded.size,mtime=excluded.mtime,duration=excluded.duration,status=excluded.status,error=excluded.error,progress=0,elapsed=0,present=1 where status not in ('pending','extracting','saving','transcribing')""",
            str(root),
            rel,
            s.st_size,
            s.st_mtime_ns,
            duration,
            "failed" if error else "ready",
            error,
        )

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(inspect, files))
    seen = {str(p.relative_to(root)) for p in files}
    for rel in [] if single else known.keys() - seen:
        update(known[rel]["id"], present=0)
    put(
        "recent",
        [str(selected)] + [x for x in pref("recent", []) if Path(x) != selected][:9],
    )


def destination(j, c):
    p = source(j)
    root = Path(j["root"])
    folder = (
        p.parent
        if c["alongside"]
        else (local(c["output"]) if c["output"] else root / "Transcripts")
        / Path(j["rel"]).parent
    )
    base = local(folder / p.stem)

    def taken(b):
        return bool(
            rows(
                "select id from jobs where base=? collate nocase and id!=?",
                str(b),
                j["id"],
            )
        ) or (
            str(b) != j["base"]
            and any(
                Path(str(b) + "." + ext).exists()
                for ext in ("json", "txt", "srt", "vtt")
            )
        )

    if taken(base):
        base = folder / p.name
    index = 0
    while taken(base):
        index += 1
        base = folder / (p.name + "." + str(index))
    return str(local(base))


def enqueue(ids, force=False):
    c = pref("settings", DEFAULT)
    for i in ids:
        with lock:
            j = get(i)
            if j["status"] in ACTIVE:
                continue
            try:
                if (
                    c["skip"]
                    and not force
                    and j["status"] == "completed"
                    and j["base"]
                    and all(
                        local(j["base"] + "." + e).exists()
                        for e in ["json", *c["formats"]]
                    )
                ):
                    source(j)
                    continue
                update(
                    i,
                    base=destination(j, c),
                    config=json.dumps(c),
                    status="pending",
                    progress=0,
                    elapsed=0,
                    error="",
                    attempt=0,
                )
            except Exception as e:
                update(i, status="failed", error=str(e))


def pending():
    return rows("select * from jobs where status='pending' order by updated,id limit 1")


def prepare(j):
    c = json.loads(j["config"])
    return extract(source(j), local(c["temp"]))


def worker():
    future = None
    with ThreadPoolExecutor(1) as pool:
        while not stop.is_set():
            with lock:
                queue = [] if pref("paused") else pending()
                if queue:
                    j = queue[0]
                    i = j["id"]
                    update(i, status="extracting")
            if not queue:
                future = None
                stop.wait(0.3)
                continue
            start = time.perf_counter()
            c = json.loads(j["config"])

            def report(progress):
                with lock:
                    if (
                        get(i)["status"] not in ("extracting", "transcribing")
                        or stop.is_set()
                    ):
                        raise InterruptedError()
                    update(
                        i,
                        status="transcribing",
                        progress=progress,
                        elapsed=time.perf_counter() - start,
                    )

            try:
                prepared = (
                    future[1].result()
                    if future and future[0] == (i, j["updated"])
                    else prepare(j)
                )
                future = None
                report(0)
                nxt = pending()
                if nxt:
                    k = nxt[0]
                    future = ((k["id"], k["updated"]), pool.submit(prepare, k))
                local(c["cache"])
                doc = engine.process(source(j), j["rel"], prepared, c, report)
                del prepared
                with lock:
                    report(1)
                    update(i, status="saving")
                source(j)
                for ext in [*c["formats"], "json"]:
                    local(j["base"] + "." + ext)
                save(Path(j["base"]), doc, c["formats"])
                update(
                    i,
                    status="completed",
                    elapsed=doc["processing"]["processing_time_seconds"],
                )
            except InterruptedError:
                pass
            except Exception as e:
                with lock:
                    if get(i)["status"] in ("extracting", "transcribing", "saving"):
                        retry = c["retry"] and not j["attempt"]
                        update(
                            i,
                            status="pending" if retry else "failed",
                            attempt=1,
                            error=str(e),
                            progress=0,
                        )


def metrics():
    result = dict(
        cpu=psutil.cpu_percent(),
        ram=psutil.virtual_memory().percent,
        model=engine.key and engine.key[1],
    )
    try:
        gpu = pynvml.nvmlDeviceGetHandleByIndex(pref("settings", DEFAULT)["gpu"])
        mem = pynvml.nvmlDeviceGetMemoryInfo(gpu)
        result.update(
            name=pynvml.nvmlDeviceGetName(gpu),
            gpu=pynvml.nvmlDeviceGetUtilizationRates(gpu).gpu,
            temp=pynvml.nvmlDeviceGetTemperature(gpu, 0),
            vram=round(mem.used / 2**30, 1),
        )
    except pynvml.NVMLError:
        pass
    return result


@asynccontextmanager
async def lifespan(app):
    init(HOME)
    try:
        pynvml.nvmlInit()
    except pynvml.NVMLError:
        pass
    thread = threading.Thread(target=worker)
    thread.start()
    yield
    stop.set()
    thread.join()
    db.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    h = request.headers
    if (
        h.get("host") != URL[7:]
        or h.get("sec-fetch-site", "none") not in ("none", "same-origin")
        or h.get("origin", URL) != URL
        or (request.method == "POST" and h.get("x-local") != "1")
    ):
        return JSONResponse({"detail": "Local requests only"}, 403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/events")
async def events():
    async def stream():
        prev = {}
        while not stop.is_set():
            jobs = rows(
                """select id,root,rel,size,duration,status,progress,elapsed,error,updated,present,
                (status='completed' and instr(config,'"txt"')>0) as has_txt, position
                from jobs left join playback_order on jobs.id=playback_order.job_id"""
            )
            diff = [j for j in jobs if prev.get(j["id"]) != j]
            prev = {j["id"]: j for j in jobs}
            yield (
                "data: "
                + json.dumps(
                    dict(
                        jobs=diff,
                        paused=pref("paused", False),
                        hardware=metrics(),
                        recent=pref("recent", []),
                    )
                )
                + "\n\n"
            )
            await asyncio.sleep(0.7)

    return StreamingResponse(stream(), media_type="text/event-stream")


def edition(j):
    return HOME / "edits" / f"{j['id']}-{j['mtime']}.txt"


picker_lock = threading.Lock()


def choose_folder():
    if not picker_lock.acquire(blocking=False):
        raise ValueError("A Windows folder picker is already open.")
    try:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("pick_folder.py"))],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode:
            raise ValueError(
                "Windows folder picker unavailable. Use Browse or paste a local path."
            )
        selected = result.stdout.decode("utf-8")
        if not selected:
            return None
        folder = local(selected)
        if not folder.is_dir():
            raise ValueError("Selected folder is unavailable.")
        return str(folder)
    finally:
        picker_lock.release()


def folder_videos(root):
    return [
        j
        for j in rows(
            """select id,rel,status,position from jobs left join playback_order
            on jobs.id=playback_order.job_id where root=? and present=1""",
            root,
        )
        if Path(j["rel"]).suffix.lower() not in (".wav", ".mp3")
    ]


def reorder(ids):
    if not isinstance(ids, list) or not ids or any(type(i) is not int for i in ids):
        raise ValueError("Choose videos to reorder.")
    with lock:
        videos = folder_videos(get(ids[0])["root"])
        if len(ids) != len(videos) or set(ids) != {v["id"] for v in videos}:
            raise ValueError(
                "The folder contents changed. Refresh and reopen Reorder videos."
            )
        # Keep queue timestamps and status untouched, even during transcription.
        db.execute("begin immediate")
        try:
            db.executemany(
                "insert or replace into playback_order(job_id,position) values(?,?)",
                ((i, n) for n, i in enumerate(ids)),
            )
            db.commit()
        except Exception:
            db.rollback()
            raise


@app.post("/api/{action}")
def api(action: str, data: dict):
    global server
    try:
        if action == "reorder":
            reorder(data["ids"])
            return True
        if action == "choose-folder":
            return choose_folder()
        if action == "open-txt":
            j = get(data["id"])
            if (
                j["status"] != "completed"
                or "txt" not in json.loads(j["config"])["formats"]
            ):
                raise ValueError("No TXT export for this recording.")
            transcript = local(j["base"] + ".txt")
            if not transcript.is_file():
                raise ValueError(
                    "TXT file missing. Re-run with TXT enabled to recreate it."
                )
            os.startfile(str(transcript), "open")
            return True
        if action == "settings":
            if data:
                c = {**DEFAULT, **data}
                if (
                    not set(c["formats"]) <= {"txt", "vtt", "srt"}
                    or not 0 <= c["batch"] <= 128
                    or not 0 <= c["gpu"] < 32
                ):
                    raise ValueError("Invalid settings")
                for key in ("cache", "temp", "output"):
                    if c[key] or key != "output":
                        local(c[key])
                put("settings", c)
            return pref("settings", DEFAULT)
        if action == "browse":
            if not data["path"]:
                return [
                    x
                    for x in os.listdrives()
                    if ctypes.windll.kernel32.GetDriveTypeW(x) in (2, 3)
                ]
            folder = local(data["path"])
            folders, files = [], []
            for x in folder.iterdir():
                if x.is_symlink() or x.is_junction():
                    continue
                if x.is_dir():
                    folders.append(str(x))
                elif x.suffix.lower() in MEDIA and x.is_file():
                    files.append(str(x))
            return {"folders": sorted(folders), "files": sorted(files)}
        if action == "scan":
            scan(data["path"])
            return str(local(data["path"]))
        elif action == "queue":
            enqueue(data["ids"], data.get("force", False))
        elif action == "pause":
            put("paused", data["paused"])
        elif action == "cancel":
            with lock:
                for i in data["ids"]:
                    if get(i)["status"] in ACTIVE[:3]:
                        update(i, status="cancelled", progress=0)
        elif action == "shutdown":
            stop.set()
            server.should_exit = True
        elif action in ("review", "edit", "proxy"):
            j = get(data["id"])
            p = source(j)
            if j["status"] != "completed":
                raise ValueError("Transcript unavailable")
            edit = edition(j)
            if action == "edit":
                atomic(edit, data["text"])
            if action == "review":
                return dict(
                    playlist=[
                        v
                        for v in folder_videos(j["root"])
                        if v["status"] == "completed"
                    ]
                    if p.suffix.lower() not in (".mp3", ".wav")
                    else [],
                    doc=json.loads(local(j["base"] + ".json").read_text("utf8")),
                    edited=edit.read_text("utf8") if edit.exists() else None,
                    formats=["json", *json.loads(j["config"])["formats"]],
                )
            if action == "proxy":
                target = proxy(j)
                tmp = target.with_suffix(".tmp.mp4")
                run(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-y",
                        "-v",
                        "error",
                        "-i",
                        p,
                        "-c:v",
                        "libx264",
                        "-preset",
                        "veryfast",
                        "-pix_fmt",
                        "yuv420p",
                        "-c:a",
                        "aac",
                        "-movflags",
                        "+faststart",
                        tmp,
                    ]
                )
                tmp.replace(target)
        else:
            raise ValueError("Unsupported action")
        return True
    except Exception as e:
        raise HTTPException(400, str(e)) from e


def proxy(j):
    return HOME / f"proxy-{j['id']}-{j['mtime']}.mp4"


@app.get("/file/{i}/{ext}")
def media(i: int, ext: str):
    j = get(i)
    if j["status"] != "completed":
        raise HTTPException(404)
    path = source(j)
    if ext in ("video", "source"):
        mime = {".mp3": "audio/mpeg", ".wav": "audio/wav"}.get(path.suffix.lower())
        return FileResponse(path, media_type=mime)
    if ext == "proxy":
        return FileResponse(proxy(j))
    if ext not in ["json", *json.loads(j["config"])["formats"]]:
        raise HTTPException(404)
    path = local(j["base"] + "." + ext)
    return FileResponse(path, filename=path.name)


app.mount("/", StaticFiles(directory="web/build", html=True, check_dir=False))
if __name__ == "__main__":
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=PORT,
            access_log=False,
            timeout_graceful_shutdown=3,
        )
    )
    server.run()

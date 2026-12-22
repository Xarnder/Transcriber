"""Browser operations. None of these administration methods are exposed to MCP."""

import asyncio
import json
import os
import sqlite3
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from editor_store import Editor, digest, item_state, local, publish

router = APIRouter()
service = None


def initialize(home, stop_event):
    global service, stop
    stop = stop_event
    service = Library(home)


@router.get("/editor/health")
def health():
    return "editor-v1"


@router.get("/editor/events")
async def changes():
    async def stream():
        with service.store.db() as db:
            last = None
            while not stop.is_set():
                revision = db.execute("pragma data_version").fetchone()[0]
                if revision != last:
                    yield f"data: {revision}\n\n"
                    last = revision
                await asyncio.sleep(1)

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.post("/editor/{action}")
def editor_request(action: str, body: dict):
    try:
        return service.handle(action, body)
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        sqlite3.Error,
        AttributeError,
    ) as exc:
        raise HTTPException(400, str(exc)) from exc


class Library:
    def __init__(self, home):
        self.store = Editor(home)
        self.home = home

    def jobs(self, root):
        db = sqlite3.connect(self.home / "jobs.db")
        db.row_factory = sqlite3.Row
        try:
            return {
                r["id"]: dict(r)
                for r in db.execute(
                    "select id,rel,mtime,base,status,root,config from jobs where root=? and status='completed' and base is not null",
                    (root,),
                )
            }
        finally:
            db.close()

    def source(self, job, source):
        if source == "original":
            path = local(job["base"] + ".json")
            text = json.loads(path.read_text("utf8"))["transcription"]["text"]
            revision = f"Original · {job['mtime']}"
        elif source == "manual":
            path = local(self.home / "edits" / f"{job['id']}-{job['mtime']}.txt")
            text = path.read_text("utf8")
            revision = f"Manual · {path.stat().st_mtime_ns}"
        else:
            with self.store.db() as db:
                parent = self.store.batch(db, source)
                if parent["root"] != job["root"]:
                    raise ValueError("Version belongs to another folder.")
                row = db.execute(
                    "select * from items where batch=? and job=? and state='saved'",
                    (source, job["id"]),
                ).fetchone()
                if not row:
                    raise ValueError("No saved result in this version.")
                text = row["output"]
                if not local(row["target"]).is_file():
                    raise ValueError("Restore missing result first.")
                revision = f"V{parent['version']} · {parent['label']}"
        if not isinstance(text, str) or not text.strip():
            raise ValueError("No text available.")
        return text, revision

    def folder(self, root):
        db = sqlite3.connect(self.home / "jobs.db")
        try:
            settings = db.execute("select v from prefs where k='settings'").fetchone()
        finally:
            db.close()
        cfg = json.loads(settings[0]) if settings else {}
        base = (
            Path(root)
            if cfg.get("alongside")
            else Path(cfg.get("output") or Path(root) / "Transcripts")
        )
        return str(base / "AI Edits")

    def plan(self, d, create):
        root = d["root"]
        jobs = self.jobs(root)
        if not jobs:
            raise ValueError("Select a folder with completed transcripts.")
        ids = d["ids"]
        if (
            not isinstance(ids, list)
            or not ids
            or len(set(ids)) != len(ids)
            or not set(ids) <= jobs.keys()
        ):
            raise ValueError("Selection changed. Refresh the library.")
        folder = local(d.get("folder") or self.folder(root))
        if folder.exists() and not folder.is_dir():
            raise ValueError("Select an output directory.")
        entries = []
        missing = []
        for i in ids:
            j = jobs[i]
            try:
                text, revision = self.source(j, d["source"])
                entries.append((i, j["rel"], text, revision))
            except (ValueError, OSError, KeyError, TypeError) as e:
                missing.append({"id": i, "reason": str(e)})
        stamp = digest(
            json.dumps(
                [
                    root,
                    str(folder),
                    d["source"],
                    d["format"],
                    d["instructions"],
                    d["label"],
                    d.get("trial", False),
                    [
                        (i, rel, digest(text), revision)
                        for i, rel, text, revision in entries
                    ],
                ]
            )
        )
        if not create:
            return {
                "stamp": stamp,
                "missing": missing,
                "folder": str(folder),
                "count": len(entries),
                "characters": sum(len(x[2]) for x in entries),
            }
        if d.get("stamp") != stamp:
            raise ValueError(
                "Inputs changed since preview. Review the selection again."
            )
        if missing and not d.get("exclude"):
            raise ValueError("Exclude unavailable sources or change selection.")
        return self.store.create(
            root,
            folder,
            d["label"],
            d["instructions"],
            d["source"],
            d["format"],
            entries,
            d.get("trial", False),
        )

    def grid(self, root):
        self.store.recover()
        jobs = self.jobs(root)
        with self.store.db() as db:
            batches = [
                dict(r)
                for r in db.execute(
                    "select * from batches where root=? order by version", (root,)
                )
            ]
            for b in batches:
                cells = {}
                for row in db.execute(
                    "select job,rel,target,state,updated,attempts,error,expires,revision,fingerprint from items where batch=?",
                    (b["token"],),
                ):
                    cell = dict(row)
                    cell["state"] = item_state(row)
                    if cell["state"] == "saved":
                        try:
                            if not local(row["target"]).is_file():
                                cell["state"] = "missing"
                        except (OSError, ValueError):
                            cell["state"] = "missing"
                    cells[str(row["job"])] = cell
                b["cells"] = cells
            tested = db.execute(
                "select value from signals where key='tested'"
            ).fetchone()
        return {
            "batches": batches,
            "folder": self.folder(root) if jobs else "",
            "tested": tested[0] if tested else None,
            "command": str(self.home / "mcp-env" / "Scripts" / "python.exe"),
            "script": str(Path(__file__).with_name("editor_mcp.py").resolve()),
            "installed": (self.home / "mcp-env" / "Scripts" / "python.exe").is_file(),
        }

    def handle(self, action, d):
        if action == "grid":
            return self.grid(d["root"])
        if action in ("plan", "create"):
            return self.plan(d, action == "create")
        if action == "control":
            self.store.control(d["batch"], d["operation"], d.get("job"))
            return True
        if action == "rename":
            label = d["label"].strip()
            if not 0 < len(label) <= 80:
                raise ValueError("Use 1–80 characters.")
            with self.store.db(True) as db:
                db.execute(
                    "update batches set label=? where token=?", (label, d["batch"])
                )
            return True
        if action == "source":
            job = self.jobs(d["root"]).get(d["id"])
            if not job:
                raise ValueError("Source unavailable.")
            text, revision = self.source(job, d["source"])
            return {"text": text, "revision": revision}
        with self.store.db() as db:
            batch = self.store.batch(db, d["batch"])
            if action == "folder":
                folder = local(batch["folder"])
                if not folder.is_dir():
                    raise ValueError("No files have been saved in this folder yet.")
                os.startfile(str(folder))
                return True
            item = db.execute(
                "select * from items where job=? and batch=?", (d["id"], d["batch"])
            ).fetchone()
            if not item or item["state"] != "saved":
                raise ValueError("No saved result for this row.")
            path = local(item["target"])
            if action == "restore":
                publish(path, item["output"])
                self.store.signal("restored")
                return True
            if action == "open":
                if not path.is_file():
                    raise ValueError("Missing file. Restore it first.")
                os.startfile(str(path))
                return True
            if action == "preview":
                return {
                    "text": item["output"],
                    "original": item["snapshot"],
                    "revision": item["revision"],
                    "fingerprint": item["fingerprint"],
                    "filename": path.name,
                }
        raise ValueError("Unknown editor action.")

"""Durable batch protocol shared by the Windows app and local MCP server."""

import ctypes
import hashlib
import os
import secrets
import sqlite3
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

HOME = Path(os.environ["LOCALAPPDATA"]) / "Transcriber"
PAGE = 12000
LEASE = 1800
LIMIT = 8_000_000


def digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def local(value):
    p = Path(value)
    if (
        not p.is_absolute()
        or len(p.drive) != 2
        or ":" in str(p)[2:]
        or ".." in p.parts
        or any(
            Path(s).is_reserved()
            or s.endswith((" ", "."))
            or any(c in s for c in '<>"/|?*')
            for s in p.parts[1:]
        )
        or ctypes.windll.kernel32.GetDriveTypeW(p.anchor) not in (2, 3)
    ):
        raise ValueError("Choose an absolute folder on a local drive")
    for part in (*reversed(p.parents), p):
        if part.is_symlink() or part.is_junction():
            raise ValueError("Links and junctions are excluded")
    if p.resolve() != p:
        raise ValueError("Unexpected redirected path")
    return p


def publish(target, text):
    """Windows rename is atomic and refuses to replace an existing file."""
    target = local(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target = local(target)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(text.encode("utf8"))
            f.flush()
            os.fsync(f.fileno())
            f.close()
            tmp.rename(target)
        finally:
            f.close()
            tmp.unlink(missing_ok=True)


def item_state(row):
    if row["state"] == "processing" and row["expires"] <= time.time():
        return "waiting"
    return row["state"]


class Editor:
    def __init__(self, home=HOME):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.path = self.home / "editor.sqlite3"
        with self.db() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS batches(
                token TEXT PRIMARY KEY,root TEXT NOT NULL,version INTEGER NOT NULL,
                label TEXT,instructions TEXT,source TEXT,format TEXT,folder TEXT,
                created REAL,mode TEXT,UNIQUE(root,version));
            CREATE TABLE IF NOT EXISTS items(
                batch TEXT,job INTEGER,rel TEXT,snapshot TEXT,fingerprint TEXT,revision TEXT,
                target TEXT UNIQUE,state TEXT,updated REAL,attempts INTEGER DEFAULT 0,
                claim TEXT UNIQUE,session TEXT,expires REAL,cursor INTEGER DEFAULT 0,
                draft TEXT DEFAULT '',part INTEGER DEFAULT 0,output TEXT,hash TEXT,
                error TEXT DEFAULT '',submission TEXT,
                PRIMARY KEY(batch,job));
            CREATE INDEX IF NOT EXISTS work ON items(batch,state);
            CREATE TABLE IF NOT EXISTS signals(key TEXT PRIMARY KEY,value REAL);
            """)
        self.recover()

    @contextmanager
    def db(self, write=False):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def signal(self, key):
        with self.db(True) as db:
            db.execute("insert or replace into signals values(?,?)", (key, time.time()))

    def create(
        self, root, folder, label, instructions, source, fmt, entries, trial=False
    ):
        """entries are authorized snapshots prepared by the app, never supplied by MCP."""
        if (
            not label.strip()
            or len(label) > 80
            or not instructions.strip()
            or len(instructions) > 16000
        ):
            raise ValueError(
                "Enter a version name (1–80 characters) and instructions (1–16,000 characters)."
            )
        if not entries or fmt not in ("md", "txt"):
            raise ValueError("Choose transcripts and a supported format.")
        token = "TE-" + secrets.token_hex(16)
        with self.db(True) as db:
            version = db.execute(
                "select coalesce(max(version),0)+1 from batches where root=?", (root,)
            ).fetchone()[0]
            name = "".join(
                c if c.isalnum() or c in " -_" else "_" for c in label
            ).strip()[:50]
            folder = local(Path(folder) / f"V{version:03d} - {name}")
            db.execute(
                "insert into batches values(?,?,?,?,?,?,?,?,?,?)",
                (
                    token,
                    root,
                    version,
                    label.strip(),
                    instructions,
                    source,
                    fmt,
                    str(folder),
                    time.time(),
                    "trial" if trial and len(entries) > 1 else "active",
                ),
            )
            for i, entry in enumerate(entries):
                job, rel, text, revision = entry
                if not text.strip():
                    raise ValueError("Empty source")
                path = Path(rel)
                target = local(folder / path.parent / f"{path.stem} [{job}].{fmt}")
                if not target.is_relative_to(folder) or target.exists():
                    raise ValueError(f"Output unavailable or already exists for {rel}")
                db.execute(
                    """insert into items(batch,job,rel,snapshot,fingerprint,revision,target,state,updated)
                         values(?,?,?,?,?,?,?,?,?)""",
                    (
                        token,
                        job,
                        rel,
                        text,
                        digest(text),
                        revision,
                        str(target),
                        "held" if trial and i else "waiting",
                        time.time(),
                    ),
                )
        return token

    @staticmethod
    def batch(db, token):
        row = db.execute("select * from batches where token=?", (token,)).fetchone()
        if not row:
            raise ValueError("Unknown batch. Copy the instructions again.")
        return row

    def inspect(self, token):
        with self.db() as db:
            b = self.batch(db, token)
            counts = {}
            for row in db.execute(
                "select state,expires from items where batch=?", (token,)
            ):
                state = item_state(row)
                counts[state] = counts.get(state, 0) + 1
            return {
                "batch": token,
                "mode": b["mode"],
                "instructions": b["instructions"],
                "format": b["format"],
                "total": sum(counts.values()),
                "counts": counts,
            }

    def control(self, token, action, job=None):
        if job is not None and action != "retry":
            raise ValueError("Only retry supports individual rows.")
        with self.db(True) as db:
            b = self.batch(db, token)
            now = time.time()
            if action == "cancel":
                db.execute(
                    "update items set state='cancelled',claim=NULL,draft='',updated=? where batch=? and state in ('waiting','processing','held','failed')",
                    (now, token),
                )
                mode = "cancelled"
            elif b["mode"] == "cancelled":
                raise ValueError("Cancelled batches are closed.")
            elif action == "pause":
                mode = "paused"
            elif action in ("resume", "retry", "extend", "reclaim"):
                states = {
                    "resume": (),
                    "retry": ("failed",),
                    "extend": ("held",),
                    "reclaim": ("processing",),
                }[action]
                for state in states:
                    db.execute(
                        "update items set state='waiting',claim=NULL,draft='',error='',updated=? where batch=? and state=? and (? is null or job=?)",
                        (now, token, state, job, job),
                    )
                mode = (
                    "active"
                    if action == "extend"
                    or not db.execute(
                        "select 1 from items where batch=? and state='held'", (token,)
                    ).fetchone()
                    else "trial"
                )
            else:
                raise ValueError("Unknown action")
            db.execute("update batches set mode=? where token=?", (mode, token))

    def claim(self, token, session):
        self.recover()
        with self.db(True) as db:
            b = self.batch(db, token)
            if b["mode"] not in ("active", "trial"):
                return {"status": b["mode"]}
            now = time.time()
            row = db.execute(
                """select job,length(snapshot) as chars from items where batch=?
                and (state='waiting' or (state='processing' and expires<=?)) order by rowid limit 1""",
                (token, now),
            ).fetchone()
            if not row:
                return {"status": "no_pending_items"}
            key = secrets.token_hex(16)
            db.execute(
                """update items set state='processing',attempts=attempts+1,claim=?,session=?,expires=?,
                cursor=0,draft='',part=0,error='',updated=? where batch=? and job=?""",
                (key, session, now + LEASE, now, token, row["job"]),
            )
            return {
                "status": "claimed",
                "claim": key,
                "characters": row["chars"],
                "pages": (row["chars"] + PAGE - 1) // PAGE,
            }

    @staticmethod
    def claimed(db, key, session, receipt=False):
        r = db.execute(
            "select * from items where claim=? and session=?", (key, session)
        ).fetchone()
        if r and receipt and r["state"] in ("saved", "publishing"):
            return r
        if not r or r["state"] != "processing" or r["expires"] <= time.time():
            raise ValueError("Expired, cancelled or invalid claim. Check batch status.")
        return r

    def read(self, key, session, page):
        with self.db(True) as db:
            r = self.claimed(db, key, session)
            if (
                page < 1
                or page > r["cursor"] + 1
                or (page - 1) * PAGE >= len(r["snapshot"])
            ):
                raise ValueError("Read pages in order, starting at 1.")
            now = time.time()
            db.execute(
                "update items set cursor=max(cursor,?),updated=?,expires=? where claim=?",
                (page, now, now + LEASE, key),
            )
            return {
                "page": page,
                "text": r["snapshot"][(page - 1) * PAGE : page * PAGE],
                "end": page * PAGE >= len(r["snapshot"]),
            }

    def fail(self, key, session, reason):
        with self.db(True) as db:
            self.claimed(db, key, session)
            db.execute(
                "update items set state='failed',error=?,updated=?,draft='' where claim=?",
                (reason[:500], time.time(), key),
            )
        return {"status": "failed"}

    def submit(self, key, session, text, part=1, final=True):
        if not text.strip() or "\x00" in text or part < 1:
            raise ValueError("Supply nonempty text and a positive part number.")
        signature = digest(f"{part}:{final}:{text}")
        with self.db(True) as db:
            r = self.claimed(db, key, session, True)
            if r["state"] in ("saved", "publishing"):
                if r["submission"] != signature:
                    raise ValueError(
                        "Already submitted. Create a new version for different text."
                    )
            else:
                if r["cursor"] * PAGE < len(r["snapshot"]):
                    raise ValueError("Read all input pages first.")
                if digest(r["snapshot"]) != r["fingerprint"]:
                    raise ValueError("Source snapshot is invalid.")
                if part == r["part"] and signature == r["submission"]:
                    return {"status": "staged", "part": part}
                if part != r["part"] + 1:
                    raise ValueError("Submit consecutive parts starting at 1.")
                output = r["draft"] + text
                if len(output) > LIMIT:
                    raise ValueError("Output exceeds the 8 million character limit.")
                now = time.time()
                if not final:
                    db.execute(
                        "update items set draft=?,part=?,submission=?,updated=?,expires=? where claim=?",
                        (output, part, signature, now, now + LEASE, key),
                    )
                    return {"status": "staged", "part": part}
                db.execute(
                    """update items set state='publishing',draft='',output=?,hash=?,submission=?,updated=? where claim=?""",
                    (output, digest(output), signature, now, key),
                )
        return self.finalize(key)

    def finalize(self, key):
        # The committed publishing record is a recovery journal for interrupted file writes.
        with self.db(True) as db:
            r = db.execute("select * from items where claim=?", (key,)).fetchone()
            if not r or r["state"] not in ("saved", "publishing"):
                raise ValueError("Invalid submission")
            if r["state"] == "publishing":
                try:
                    target = local(r["target"])
                    if not target.exists():
                        publish(target, r["output"])
                    if target.read_bytes() != r["output"].encode("utf8"):
                        raise ValueError("A different file already exists.")
                except (OSError, ValueError) as e:
                    db.execute(
                        "update items set state='failed',error=?,updated=? where claim=?",
                        (str(e)[:500], time.time(), key),
                    )
                    return {
                        "status": "failed",
                        "reason": "Could not save. Check the app for details.",
                    }
                db.execute(
                    "update items set state='saved',updated=? where claim=?",
                    (time.time(), key),
                )
            return {"status": "saved", "receipt": r["hash"]}

    def recover(self):
        with self.db() as db:
            keys = [
                r[0]
                for r in db.execute("select claim from items where state='publishing'")
            ]
        for key in keys:
            self.finalize(key)

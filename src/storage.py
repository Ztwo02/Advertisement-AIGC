"""Single-worker project store. Provider calls run outside database transactions."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class Missing(LookupError):
    """The requested resource does not exist in this project."""


class Conflict(RuntimeError):
    """The caller must refresh the project or wait for a running job."""


_SCHEMA = """
PRAGMA journal_mode = WAL;
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    state TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assets (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    created_at TEXT NOT NULL,
    meta TEXT NOT NULL,
    data BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS assets_project ON assets(project_id, created_at);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    token TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('running', 'succeeded', 'failed')),
    params TEXT NOT NULL,
    asset_id TEXT REFERENCES assets(id) ON DELETE SET NULL,
    error TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(project_id, token)
);
CREATE INDEX IF NOT EXISTS jobs_project ON jobs(project_id, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS jobs_running ON jobs(project_id) WHERE status = 'running';
"""

_JOB_FIELDS = "id, token, status, params, asset_id, error, created_at"
_INTERRUPTED = "服务中断，无法确认本次生成是否已扣费。请先核对百炼用量，系统不会自动重试。"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _encode(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _decode(row: sqlite3.Row, field: str) -> dict:
    result = dict(row)
    result[field] = json.loads(result[field])
    return result


def _contains(value, asset_id: str) -> bool:
    if isinstance(value, dict):
        return any(_contains(item, asset_id) for item in value.values())
    if isinstance(value, list):
        return any(_contains(item, asset_id) for item in value)
    return value == asset_id


def _check_project(db: sqlite3.Connection, pid: str, revision: int | None = None) -> None:
    row = db.execute("SELECT revision FROM projects WHERE id = ?", (pid,)).fetchone()
    if row is None:
        raise Missing("找不到该项目，可能已被删除。")
    if revision is not None and revision != row["revision"]:
        raise Conflict("项目已在其他窗口修改，请刷新后再试。")


def _require_idle(db: sqlite3.Connection, pid: str) -> None:
    if db.execute(
        "SELECT 1 FROM jobs WHERE project_id = ? AND status = 'running'", (pid,)
    ).fetchone():
        raise Conflict("该项目正在生成图片，请在生成结束后再试。")


def _job(db: sqlite3.Connection, pid: str, jid: str) -> dict:
    row = db.execute(
        f"SELECT {_JOB_FIELDS} FROM jobs WHERE project_id = ? AND id = ?", (pid, jid)
    ).fetchone()
    if row is None:
        raise Missing("找不到该生成任务。")
    return _decode(row, "params")


def _project(db: sqlite3.Connection, pid: str) -> dict:
    row = db.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
    if row is None:
        raise Missing("找不到该项目，可能已被删除。")
    result = _decode(row, "state")
    assets = db.execute(
        "SELECT id, kind, created_at, meta FROM assets "
        "WHERE project_id = ? ORDER BY created_at DESC, rowid DESC", (pid,)
    )
    jobs = db.execute(
        f"SELECT {_JOB_FIELDS} FROM jobs WHERE project_id = ? ORDER BY created_at DESC, rowid DESC",
        (pid,),
    )
    result["assets"] = [_decode(asset, "meta") for asset in assets]
    result["jobs"] = [_decode(job, "params") for job in jobs]
    return result


def _insert_asset(db: sqlite3.Connection, pid: str, data: bytes, kind: str, meta: dict) -> dict:
    aid, created = uuid4().hex, _now()
    db.execute(
        "INSERT INTO assets (id, project_id, kind, created_at, meta, data) VALUES (?, ?, ?, ?, ?, ?)",
        (aid, pid, kind, created, _encode(meta), data),
    )
    db.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (created, pid))
    return {"id": aid, "kind": kind, "created_at": created, "meta": meta}


class Store:
    """Construct once at startup. Each operation owns a short-lived connection."""

    def __init__(self, directory: Path):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = directory / "studio.sqlite3"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(_SCHEMA)
            db.execute(
                "UPDATE jobs SET status = 'failed', error = ? WHERE status = 'running'",
                (_INTERRUPTED,),
            )

    @contextmanager
    def _transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            # Claim the writer slot before checking a revision, token or concurrency limit.
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    def projects(self) -> list[dict]:
        with self._transaction() as db:
            rows = db.execute(
                "SELECT id, name, updated_at, revision FROM projects ORDER BY updated_at DESC, rowid DESC"
            )
            return [dict(row) for row in rows]

    def create(self, name: str, state: dict) -> dict:
        with self._transaction(write=True) as db:
            pid = uuid4().hex
            db.execute(
                "INSERT INTO projects (id, name, updated_at, state) VALUES (?, ?, ?, ?)",
                (pid, name, _now(), _encode(state)),
            )
            return _project(db, pid)

    def duplicate(self, pid: str, name: str, state: dict) -> dict:
        """Fork the editor snapshot, including the images it uses, in one transaction."""
        with self._transaction(write=True) as db:
            _check_project(db, pid)
            target = uuid4().hex
            doc = dict(state)
            mapping = {aid: uuid4().hex for aid in (doc.get("image"), doc.get("reference")) if aid}
            for key in ("image", "reference"):
                if doc.get(key):
                    doc[key] = mapping[doc[key]]
            db.execute(
                "INSERT INTO projects (id, name, updated_at, state) VALUES (?, ?, ?, ?)",
                (target, name, _now(), _encode(doc)),
            )
            for previous, new in mapping.items():
                copied = db.execute(
                    "INSERT INTO assets (id, project_id, kind, created_at, meta, data) "
                    "SELECT ?, ?, kind, created_at, meta, data FROM assets WHERE project_id = ? AND id = ?",
                    (new, target, pid, previous),
                )
                if not copied.rowcount:
                    raise Missing("原项目中已没有这张图片。请移除引用后重试。")
            return _project(db, target)

    def get(self, pid: str) -> dict:
        with self._transaction() as db:
            return _project(db, pid)

    def save(self, pid: str, revision: int, name: str, state: dict) -> dict:
        with self._transaction(write=True) as db:
            _check_project(db, pid, revision)
            db.execute(
                "UPDATE projects SET name = ?, state = ?, updated_at = ?, revision = revision + 1 "
                "WHERE id = ?", (name, _encode(state), _now(), pid)
            )
            return _project(db, pid)

    def delete(self, pid: str, revision: int) -> None:
        with self._transaction(write=True) as db:
            _check_project(db, pid, revision)
            _require_idle(db, pid)
            db.execute("DELETE FROM projects WHERE id = ?", (pid,))

    def add_asset(self, pid: str, data: bytes, kind: str, meta: dict) -> dict:
        with self._transaction(write=True) as db:
            _check_project(db, pid)
            return _insert_asset(db, pid, data, kind, meta)

    def get_asset(self, pid: str, aid: str) -> bytes:
        with self._transaction() as db:
            row = db.execute(
                "SELECT data FROM assets WHERE project_id = ? AND id = ?", (pid, aid)
            ).fetchone()
            if row is None:
                raise Missing("找不到该素材。")
            return row["data"]

    def delete_asset(self, pid: str, aid: str, revision: int) -> dict:
        with self._transaction(write=True) as db:
            _check_project(db, pid, revision)
            _require_idle(db, pid)
            state = db.execute("SELECT state FROM projects WHERE id = ?", (pid,)).fetchone()["state"]
            if _contains(json.loads(state), aid):
                raise Conflict("项目仍在使用该素材，请先移除引用。")
            removed = db.execute("DELETE FROM assets WHERE project_id = ? AND id = ?", (pid, aid))
            if not removed.rowcount:
                raise Missing("找不到该素材。")
            # A stale editor might still try to save a reference to the deleted asset.
            db.execute(
                "UPDATE projects SET updated_at = ?, revision = revision + 1 WHERE id = ?", (_now(), pid)
            )
            return _project(db, pid)

    def start_job(
        self, pid: str, token: str, params: dict, revision: int | None = None
    ) -> tuple[dict, bool]:
        """Only the request receiving True should make a billable provider call."""
        with self._transaction(write=True) as db:
            existing = db.execute(
                f"SELECT {_JOB_FIELDS} FROM jobs WHERE project_id = ? AND token = ?", (pid, token)
            ).fetchone()
            if existing:
                return _decode(existing, "params"), False
            _check_project(db, pid, revision)
            _require_idle(db, pid)
            if db.execute("SELECT COUNT(*) FROM jobs WHERE status = 'running'").fetchone()[0] >= 2:
                raise Conflict("已有两个项目正在生成图片，请稍后再试。")
            jid, created = uuid4().hex, _now()
            db.execute(
                "INSERT INTO jobs (id, project_id, token, status, params, created_at) "
                "VALUES (?, ?, ?, 'running', ?, ?)", (jid, pid, token, _encode(params), created)
            )
            db.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (created, pid))
            return _job(db, pid, jid), True

    def job(self, pid: str, jid: str) -> dict:
        with self._transaction() as db:
            return _job(db, pid, jid)

    def finish_job(self, pid: str, jid: str, data: bytes, meta: dict) -> dict:
        with self._transaction(write=True) as db:
            if _job(db, pid, jid)["status"] != "running":
                raise Conflict("该任务已结束。")
            asset = _insert_asset(db, pid, data, "generated", meta)
            db.execute("UPDATE jobs SET status = 'succeeded', asset_id = ? WHERE id = ?", (asset["id"], jid))
            return _job(db, pid, jid)

    def fail_job(self, pid: str, jid: str, error: str) -> dict:
        with self._transaction(write=True) as db:
            if _job(db, pid, jid)["status"] != "running":
                raise Conflict("该任务已结束。")
            db.execute("UPDATE jobs SET status = 'failed', error = ? WHERE id = ?", (error, jid))
            db.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (_now(), pid))
            return _job(db, pid, jid)

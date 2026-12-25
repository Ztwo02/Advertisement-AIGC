import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from threading import Barrier
from uuid import UUID

import pytest

from src.storage import Conflict, Missing, Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "workspace")


def test_project_roundtrip_and_stale_edits(store):
    project = store.create("春日上新", {"headline": "轻装出行"})
    pid = project["id"]
    assert UUID(hex=pid).version == 4
    assert datetime.fromisoformat(project["updated_at"]).tzinfo == timezone.utc
    assert project["revision"] == 1
    assert project["jobs"] == project["assets"] == []
    second = store.create("项目二", {})
    assert [row["id"] for row in store.projects()] == [second["id"], pid]
    updated = store.save(pid, 1, "换季", {"headline": "新品上市"})
    assert updated["revision"] == 2
    assert store.projects()[0] == {k: updated[k] for k in ("id", "name", "updated_at", "revision")}
    with pytest.raises(Conflict):
        store.save(pid, 1, "覆盖", {})
    with pytest.raises(Conflict):
        store.delete(pid, 1)
    assert Store(store.path.parent).get(pid) == updated


def test_assets_project_scope_and_references(store):
    pid, other = [store.create("海报", {})["id"] for _ in range(2)]
    image = store.add_asset(pid, b"photo", "upload", {"width": 1024})
    aid = image["id"]
    assert store.get_asset(pid, aid) == b"photo"
    with pytest.raises(Missing):
        store.get_asset(other, aid)
    with pytest.raises(Missing):
        store.delete_asset(other, aid, 1)
    with pytest.raises(Missing):
        store.add_asset("unknown", b"photo", "upload", {})
    saved = store.save(pid, 1, "海报", {"layers": [{"asset": aid}]})
    assert saved["assets"] == [image]
    with pytest.raises(Conflict, match="仍在使用"):
        store.delete_asset(pid, aid, 2)
    store.save(pid, 2, "海报", {})
    with pytest.raises(Conflict):
        store.delete_asset(pid, aid, 2)
    updated = store.delete_asset(pid, aid, 3)
    assert updated["assets"] == [] and updated["revision"] == 4
    with pytest.raises(Conflict):
        store.save(pid, 3, "海报", {"ref": aid})


def test_idempotent_concurrent_start_and_single_terminal_transition(store):
    pid = store.create("海报", {})["id"]
    params = {"prompt": "玻璃瓶置于深蓝色背景"}
    barrier = Barrier(6)

    def submit(_):
        barrier.wait(timeout=10)
        return store.start_job(pid, "first", params)

    with ThreadPoolExecutor(max_workers=6) as pool:
        requests = list(pool.map(submit, range(6)))
    assert sum(started for _, started in requests) == 1
    job = requests[0][0]
    assert all(record == job for record, _ in requests)
    assert job["params"] == params and job["status"] == "running"
    finished = store.finish_job(pid, job["id"], b"rendered", {"height": 1080})
    assert finished["status"] == "succeeded" and finished["error"] is None
    assert store.start_job(pid, "first", params) == (finished, False)
    with pytest.raises(Conflict):
        store.finish_job(pid, job["id"], b"duplicate", {})
    with pytest.raises(Conflict):
        store.fail_job(pid, job["id"], "超时")
    project = store.get(pid)
    assert project["jobs"] == [finished]
    assert len(project["assets"]) == 1
    assert project["assets"][0]["kind"] == "generated"
    assert store.get_asset(pid, finished["asset_id"]) == b"rendered"
    after = store.delete_asset(pid, finished["asset_id"], 1)
    assert after["jobs"][0]["asset_id"] is None
    assert store.start_job(pid, "first", params)[1] is False


def test_charge_only_for_current_revision(store):
    pid = store.create("海报", {})["id"]
    store.save(pid, 1, "新海报", {})
    with pytest.raises(Conflict):
        store.start_job(pid, "first", {}, revision=1)
    assert store.get(pid)["jobs"] == []
    job, started = store.start_job(pid, "first", {}, revision=2)
    assert started
    store.save(pid, 2, "编辑中", {})
    assert store.start_job(pid, "first", {}, revision=2) == (job, False)


def test_concurrency_limits_and_interrupted_work(store):
    one, two, three = [store.create(name, {})["id"] for name in ("一", "二", "三")]
    aid = store.add_asset(one, b"photo", "upload", {})["id"]
    first, _ = store.start_job(one, "key", {"ref": aid})
    with pytest.raises(Conflict):
        store.start_job(one, "next", {})
    with pytest.raises(Conflict):
        store.delete(one, 1)
    with pytest.raises(Conflict):
        store.delete_asset(one, aid, 1)
    with pytest.raises(Missing):
        store.job(two, first["id"])
    with pytest.raises(Missing):
        store.finish_job(two, first["id"], b"wrong project", {})
    assert store.start_job(two, "key", {})[1]
    with pytest.raises(Conflict):
        store.start_job(three, "key", {})
    failed = store.fail_job(one, first["id"], "额度用尽")
    assert failed["status"] == "failed" and failed["error"] == "额度用尽"
    assert store.start_job(one, "key", {}) == (failed, False)
    assert store.start_job(three, "key", {})[1]

    reopened = Store(store.path.parent)
    for pid in (two, three):
        interrupted, started = reopened.start_job(pid, "key", {})
        assert not started and interrupted["status"] == "failed"
        assert "不会自动重试" in interrupted["error"]
    assert reopened.start_job(one, "new", {})[1]
    assert reopened.get(one)["jobs"][-1] == failed


def test_rollback_then_cascade(store):
    pid = store.create("海报", {})["id"]
    upload = store.add_asset(pid, b"photo", "upload", {})
    job, _ = store.start_job(pid, "once", {})
    jid = job["id"]
    with closing(sqlite3.connect(store.path)) as db:
        db.execute(
            "CREATE TRIGGER reject_update BEFORE UPDATE ON jobs "
            "BEGIN SELECT RAISE(ABORT, 'interrupted'); END"
        )
        with pytest.raises(sqlite3.IntegrityError, match="interrupted"):
            store.finish_job(pid, jid, b"render", {})
        project = store.get(pid)
        assert project["assets"] == [upload] and project["jobs"] == [job]
        db.execute("DROP TRIGGER reject_update")
    store.finish_job(pid, jid, b"render", {})
    assert store.get(pid)["assets"][-1] == upload
    store.delete(pid, 1)
    with pytest.raises(Missing):
        store.get(pid)
    with pytest.raises(Missing):
        store.get_asset(pid, upload["id"])
    with pytest.raises(Missing):
        store.job(pid, jid)

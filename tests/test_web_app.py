"""Offline integration tests exercise the real project store and image importer."""

import subprocess
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from src import bailian, web_app
from src.studio import LAYOUTS, MAX_UPLOAD

ORIGIN = "http://127.0.0.1"
TOKEN = "image-request-001"
KEY = "local-only-offline-test"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", KEY)
    monkeypatch.setattr(bailian, "generate_image", lambda *args: pytest.fail("Unexpected image call"))
    monkeypatch.setattr(bailian, "generate_copy", lambda *args: pytest.fail("Unexpected copy call"))


@pytest.fixture
def client(tmp_path):
    with TestClient(web_app.create_app(tmp_path), base_url=ORIGIN) as session:
        yield session


def create(client):
    response = client.post("/api/projects", json={"name": "新品上架"}, headers={"Origin": ORIGIN})
    assert response.status_code == 201
    return f"/api/projects/{response.json()['id']}"


def save(client, path, revision=1, **state):
    return client.put(path, json={"name": "春日海报", "revision": revision, "state": state})


def photo():
    stream = BytesIO()
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 degrees clockwise.
    exif[315] = "private metadata"
    Image.new("RGB", (48, 64), "blue").save(stream, "JPEG", exif=exif)
    return stream.getvalue()


def test_studio_starts_without_catalog_packages():
    # A new interpreter prevents the full test suite's imports from hiding a dependency.
    code = """
import sys
from unittest.mock import patch
for package in ("langgraph", "openai", "markdown_it"):
    sys.modules[package] = None
from src import cli, web_app
with patch("uvicorn.run") as run:
    assert cli.main(["serve"]) == 0
    run.assert_called_once_with("src.web_app:app", host="127.0.0.1", port=8000)
assert cli.main(["generate", "product.json"]) == 1
"""
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1],
        capture_output=True, encoding="utf-8", timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "requirements.txt" in result.stderr


def test_app_and_public_configuration(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
    assert client.get("/static/workbench.js").status_code == 200
    config = client.get("/api/config")
    assert config.headers["Cache-Control"] == "no-store"
    assert config.headers["X-Content-Type-Options"] == "nosniff"
    assert config.json()["configured"] and KEY not in config.text
    assert set(config.json()["models"]) == {"qwen-image-2.1-turbo", "qwen-image-2.1-pro"}
    assert config.json()["formats"]["3:4"][:2] == [1080, 1440]
    assert client.get("/api/projects").json() == []


def test_requests_require_same_origin_and_bounded_input(client):
    for headers, expected in (
        ({"Host": "outside.invalid"}, 400),
        ({"Origin": "http://127.0.0.1:9999"}, 403),
        ({"Sec-Fetch-Site": "cross-site"}, 403),
        ({"Content-Length": "65537"}, 413),
        ({"Content-Type": "text/plain"}, 415),
    ):
        assert client.post("/api/projects", json={}, headers=headers).status_code == expected
    assert client.get("/api/projects").json() == []
    assert client.post("/api/projects", json={"name": "  "}).status_code == 422
    path = create(client)
    for fields in (
        {"model": "unapproved-model"}, {"ratio": "0:0"}, {"zoom": 301},
        {"image": "../file"}, {"headline": "字" * 33}, {"api_key": KEY},
    ):
        error = save(client, path, **fields)
        assert error.status_code == 422 and KEY not in error.text
    assert client.get(path).json()["revision"] == 1


def test_openapi_describes_binary_assets_and_saved_copy_brief(client):
    paths = client.get("/openapi.json").json()["paths"]
    project = "/api/projects/{pid}"
    upload = paths[project + "/assets"]["post"]["requestBody"]
    assert upload["content"]["application/octet-stream"]["schema"]["format"] == "binary"
    download = paths[project + "/assets/{aid}"]["get"]["responses"]["200"]
    assert set(download["content"]) == {"image/png"}
    copy = paths[project + "/copy"]["post"]["requestBody"]
    assert copy["required"] and "application/json" in copy["content"]

    path = create(client)
    response = client.post(path + "/assets", content=photo(), headers={"Content-Type": "application/octet-stream"})
    assert response.status_code == 201


def test_copy_declines_stale_or_invalid_brief_before_billing(client, monkeypatch):
    path = create(client)
    saved = save(client, path, product="玻璃杯", selling="容量 300 mL")
    draft = Mock(return_value={"headline": "玻璃杯"})
    monkeypatch.setattr(bailian, "generate_copy", draft)
    assert client.post(path + "/copy", json={"revision": 1}).status_code == 409
    assert client.post(path + "/copy", json={"product": "保温杯"}).status_code == 422
    draft.assert_not_called()
    response = client.post(path + "/copy", json={"revision": saved.json()["revision"]})
    assert response.status_code == 200
    draft.assert_called_once()
    assert draft.call_args.args[0]["product"] == "玻璃杯"


def test_upload_validates_content_and_strips_metadata(client):
    assets = create(client) + "/assets"
    assert client.post(assets, content=photo(), headers={"Content-Length": str(MAX_UPLOAD + 1)}).status_code == 413
    for invalid in (b"<svg></svg>", photo()[:100], b""):
        assert client.post(assets, content=invalid, headers={"Content-Type": "image/png"}).status_code == 422
    upload = client.post(assets, content=photo())
    assert upload.status_code == 201
    info = upload.json()
    assert info["kind"] == "upload" and info["meta"] == {"width": 64, "height": 48}
    response = client.get(f"{assets}/{info['id']}")
    assert response.headers["Content-Type"] == "image/png"
    assert b"private metadata" not in response.content
    with Image.open(BytesIO(response.content)) as image:
        assert image.format == "PNG" and image.size == (64, 48)
        assert not image.getexif()


def test_project_isolation_and_persistence(tmp_path):
    with TestClient(web_app.create_app(tmp_path), base_url=ORIGIN) as client:
        path, other = create(client), create(client)
        aid = client.post(path + "/assets", content=photo()).json()["id"]
        assert client.get(f"{other}/assets/{aid}").status_code == 404
        assert save(client, other, reference=aid).status_code == 404
        assert save(client, other, image=aid).status_code == 404
        assert save(client, path, image=aid, headline="轻装出游").json()["revision"] == 2
        assert save(client, path, headline="过期内容").status_code == 409
        assert client.delete(f"{path}/assets/{aid}?revision=2").status_code == 409
    with TestClient(web_app.create_app(tmp_path), base_url=ORIGIN) as client:
        saved = client.get(path).json()
        assert saved["state"]["headline"] == "轻装出游"
        assert saved["state"]["image"] == aid
        assert client.get(f"{path}/assets/{aid}").status_code == 200
        assert save(client, path, revision=2).json()["revision"] == 3
        assert client.delete(f"{path}/assets/{aid}?revision=3").json()["assets"] == []
        assert client.delete(path + "?revision=3").status_code == 409
        assert client.delete(path + "?revision=4").status_code == 204
        assert client.get(path).status_code == 404
        assert client.get(other).status_code == 200


def test_manual_edits_work_without_credentials(client, monkeypatch):
    path = create(client)
    assert client.post(path + "/copy", json={}).status_code == 422
    monkeypatch.delenv("DASHSCOPE_API_KEY")
    assert not client.get("/api/config").json()["configured"]
    assert save(client, path, product="陶瓷杯", headline="清晨一杯").status_code == 200
    assert client.post(path + "/copy", json={}).status_code == 409
    assert client.post(path + "/jobs", json={"token": TOKEN, "revision": 2}).status_code == 409
    assert client.get(path).json()["jobs"] == []


def test_copy_uses_brief_and_leaves_user_edits_intact(client, monkeypatch):
    path = create(client)
    save(client, path, product="陶瓷杯", layout="left", headline="我的标题", selling="白瓷")
    proposed = {"headline": "清晨一杯", "subhead": "白瓷映晨光", "cta": "选购", "prompt": "柔光早餐桌"}
    draft = Mock(return_value=proposed)
    monkeypatch.setattr(bailian, "generate_copy", draft)
    assert client.post(path + "/copy", json={}).json() == proposed
    brief = draft.call_args.args[0]
    assert brief["selling"] == "白瓷" and brief["placement"] == LAYOUTS["left"]
    assert client.get(path).json()["state"]["headline"] == "我的标题"
    draft.side_effect = bailian.BailianError("额度不足")
    response = client.post(path + "/copy", json={})
    assert response.status_code == 502 and response.json()["detail"] == "额度不足"


@pytest.mark.parametrize("model,with_reference", [
    ("qwen-image-2.1-turbo", False),
    ("qwen-image-2.1-pro", True),
])
def test_image_job_params_and_idempotency(client, monkeypatch, model, with_reference):
    path = create(client)
    ref, aid = None, None
    if with_reference:
        aid = client.post(path + "/assets", content=photo()).json()["id"]
        ref = client.get(f"{path}/assets/{aid}").content
    image = Mock(return_value=photo())
    monkeypatch.setattr(bailian, "generate_image", image)
    saved = save(client, path, product="陶瓷杯", prompt="晨光", model=model, ratio="9:16", reference=aid)
    assert saved.status_code == 200
    jobs = path + "/jobs"
    assert client.post(jobs, json={"token": TOKEN, "revision": 1}).status_code == 409
    assert client.post(jobs, json={"token": "bad", "revision": 2}).status_code == 422
    image.assert_not_called()
    payload = {"token": TOKEN, "revision": 2}
    response = client.post(jobs, json=payload)
    assert response.status_code == 202
    jid = response.json()["id"]
    completed = client.get(f"{jobs}/{jid}").json()
    assert completed["status"] == "succeeded"
    assert completed["params"]["reference"] == aid
    assert client.post(jobs, json=payload).json() == completed
    image.assert_called_once()
    prompt, requested_model, width, height, reference = image.call_args.args
    assert "陶瓷杯" in prompt and "晨光" in prompt
    assert (requested_model, width, height, reference) == (model, 1080, 1920, ref)
    asset = client.get(path).json()["assets"][0]
    assert asset["kind"] == "generated" and asset["meta"]["model"] == model
    assert asset["id"] == completed["asset_id"]
    assert client.get(f"{path}/assets/{asset['id']}").headers["Content-Type"] == "image/png"


@pytest.mark.parametrize("failure", [bailian.BailianError("额度不足"), RuntimeError(KEY)])
def test_failed_job_does_not_retry_or_leak_provider_details(client, monkeypatch, caplog, failure):
    path = create(client)
    save(client, path, product="陶瓷杯")
    image = Mock(side_effect=failure)
    monkeypatch.setattr(bailian, "generate_image", image)
    body = {"token": TOKEN, "revision": 2}
    client.post(path + "/jobs", json=body)
    job = client.post(path + "/jobs", json=body).json()
    assert job["status"] == "failed" and job["error"] and job["asset_id"] is None
    project = client.get(path)
    assert not project.json()["assets"]
    assert KEY not in project.text and KEY not in caplog.text
    image.assert_called_once()


def test_duplicate_preserves_current_edits_and_copies_only_used_assets(client):
    source = create(client)
    used = client.post(source + "/assets", content=photo()).json()["id"]
    client.post(source + "/assets", content=photo())
    body = {"name": "方图", "state": {"ratio": "1:1", "headline": "编辑中的版本", "reference": used, "image": used}}
    duplicate = client.post(source + "/duplicate", json=body)
    assert duplicate.status_code == 201
    copied = duplicate.json()
    assert copied["state"]["headline"] == "编辑中的版本" and copied["jobs"] == []
    assert len(copied["assets"]) == 1
    aid = copied["assets"][0]["id"]
    assert copied["state"]["image"] == copied["state"]["reference"] == aid != used
    assert client.delete(source + "?revision=1").status_code == 204
    assert client.get(f"/api/projects/{copied['id']}/assets/{aid}").status_code == 200
    path = f"/api/projects/{copied['id']}"
    assert client.post(path + "/duplicate", json=body).status_code == 404
    assert len(client.get("/api/projects").json()) == 1

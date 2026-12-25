import base64
import json
from io import BytesIO

import httpx
import pytest
from PIL import Image

from src import bailian

TURBO, PRO = bailian.IMAGE_MODELS
DRAFT = {
    "headline": "把清晨装进杯里",
    "subhead": "随身带上一杯现磨咖啡，路上慢慢喝",
    "cta": "挑选杯型",
    "prompt": "晨光下的玻璃随行杯，杯身置于画面右侧，左半幅留白。",
}


@pytest.fixture(autouse=True)
def calls(monkeypatch):
    """An unhandled request fails the test, never consuming a real token."""
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-token")
    monkeypatch.setenv("DASHSCOPE_BASE_URL", "")
    monkeypatch.setenv("DASHSCOPE_TEXT_MODEL", "")
    requests = []

    def capture(method, url, **kwargs):
        requests.append((method, url, kwargs))
        raise AssertionError("No offline response defined")

    monkeypatch.setattr(bailian.httpx, "stream", capture)
    return requests


@pytest.fixture
def reply(monkeypatch, calls):
    def respond(body=None, *, status=200, timeout=False):
        def handle(request):
            calls.append(request)
            if timeout:
                raise httpx.ReadTimeout("private diagnostic")
            return httpx.Response(status, json=body)

        def stream(method, url, **kwargs):
            assert kwargs.pop("trust_env") is False
            assert kwargs.get("follow_redirects") is False
            return client.stream(method, url, **kwargs)

        client = httpx.Client(transport=httpx.MockTransport(handle), trust_env=False)
        monkeypatch.setattr(bailian.httpx, "stream", stream)

    return respond


def picture(fmt="PNG", size=(512, 512)):
    file = BytesIO()
    Image.new("RGB", size).save(file, fmt)
    return file.getvalue()


def image_response(source):
    return {"output": {"choices": [{"message": {"content": [{"image": source}]}}]}}


def test_copy_preserves_brief_and_configured_model(monkeypatch, calls, reply):
    monkeypatch.setenv("DASHSCOPE_TEXT_MODEL", "qwen-flash")
    brief = {"product": "随行杯", "placement": "左侧", "ratio": "3:4"}
    reply({"choices": [{"message": {"content": json.dumps({**DRAFT, "extra": "discard"})}}]})
    assert bailian.generate_copy(brief) == DRAFT
    [request] = calls
    assert request.url == "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer test-token"
    body = json.loads(request.content)
    assert body["model"] == "qwen-flash"
    assert body["response_format"] == {"type": "json_object"}
    assert body["enable_thinking"] is False
    assert json.loads(body["messages"][-1]["content"]) == brief


@pytest.mark.parametrize("content", [
    None, "not JSON", "{}", json.dumps({**DRAFT, "cta": 123}),
    json.dumps({**DRAFT, "headline": "长" * 33}), json.dumps({**DRAFT, "prompt": " "}),
])
def test_bad_copy_fails_without_leaking_response(content, reply, calls):
    reply({"choices": [{"message": {"content": content}}]})
    with pytest.raises(bailian.BailianError, match="文案格式"):
        bailian.generate_copy({"product": "茶杯"})
    assert len(calls) == 1


@pytest.mark.parametrize("model,reference", [(TURBO, None), (PRO, "JPEG"), (TURBO, "WEBP")])
def test_synchronous_single_image(monkeypatch, calls, reply, model, reference):
    host = "https://ws-ab12.cn-beijing.maas.aliyuncs.com"
    monkeypatch.setenv("DASHSCOPE_BASE_URL", host + "/compatible-mode/v1/")
    expected = picture(size=(1080, 1440))
    reply(image_response("data:image/png;base64," + base64.b64encode(expected).decode()))
    ref = picture(reference) if reference else None
    assert bailian.generate_image("清晨", model, 1080, 1440, ref) == expected
    [request] = calls
    assert request.url == host + "/api/v1/services/aigc/multimodal-generation/generation"
    body = json.loads(request.content)
    assert body["model"] == model
    assert body["parameters"]["size"] == "1080*1440"
    assert body["parameters"]["n"] == 1
    assert body["parameters"]["watermark"] is False
    assert body["parameters"]["response_format"] == "b64_json"
    content = body["input"]["messages"][0]["content"]
    assert "清晨" in content[-1]["text"]
    if reference:
        assert len(content) == 2
        header, encoded = content[0]["image"].split(",")
        assert header == f"data:image/{reference.lower()};base64"
        assert base64.b64decode(encoded) == ref
    else:
        assert len(content) == 1


@pytest.mark.parametrize("params", [
    ("", TURBO, 1024, 1024), ("图", "another-model", 1024, 1024),
    ("图", PRO, 200, 200), ("图", PRO, 4096, 4096), ("图", PRO, 3000, 300),
    ("图", TURBO, 1024, 1024, b"bad"), ("图", PRO, 1024, 1024, picture(size=(11, 1))),
])
def test_invalid_requests_never_reach_provider(calls, params):
    with pytest.raises(bailian.BailianError):
        bailian.generate_image(*params)
    assert not calls


def test_configuration_checks_before_send(monkeypatch, calls):
    monkeypatch.setenv("DASHSCOPE_API_KEY", " ")
    assert not bailian.configured()
    with pytest.raises(bailian.BailianError, match="DASHSCOPE_API_KEY"):
        bailian.generate_copy({})
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-token")
    monkeypatch.setenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com.example.org")
    with pytest.raises(bailian.BailianError, match="DASHSCOPE_BASE_URL"):
        bailian.generate_copy({})
    assert not calls


def test_large_normalized_reference_is_resized_without_losing_alpha():
    buf = BytesIO()
    Image.new("RGBA", (2000, 1600)).save(buf, "PNG", compress_level=0)
    assert len(buf.getvalue()) > 10 * 1024**2
    url = bailian._reference_url(buf.getvalue())
    resized = base64.b64decode(url.split(",")[1])
    assert len(resized) <= 10 * 1024**2
    with Image.open(BytesIO(resized)) as image:
        assert image.mode == "RGBA"
        assert image.width == 1536


@pytest.mark.parametrize("source", [
    "https://example.org/file.png", "http://localhost:8080", "data:image/png;base64,AA==",
    "data:image/png;base64," + base64.b64encode(picture(size=(1, 1))).decode(),
])
def test_invalid_output_is_rejected_and_urls_are_never_fetched(calls, reply, source):
    reply(image_response(source))
    with pytest.raises(bailian.BailianError, match="可用的图片"):
        bailian.generate_image("清晨", TURBO, 1080, 1920)
    assert len(calls) == 1


@pytest.mark.parametrize("status", [301, 400, 401, 403, 429, 502, None])
def test_errors_are_redacted_and_never_retried(calls, reply, status):
    reply({"message": "private diagnostic"}, status=status, timeout=status is None)
    with pytest.raises(bailian.BailianError) as caught:
        bailian.generate_image("清晨", PRO, 1920, 1080)
    assert len(calls) == 1
    assert "private" not in str(caught.value)
    assert "test-token" not in str(caught.value)

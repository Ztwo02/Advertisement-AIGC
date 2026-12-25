"""Local, single-user ad studio. All provider access stays on the server."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import bailian
from .storage import Conflict, Missing, Store
from .studio import (
    FORMATS,
    MAX_UPLOAD,
    CopyRequest,
    Design,
    ImageRequest,
    ProjectCopy,
    ProjectCreate,
    ProjectEdit,
    normalize,
)

STATIC = Path(__file__).with_name("static")
LOG = logging.getLogger(__name__)
BINARY_IMAGE = {"schema": {"type": "string", "format": "binary"}}


def _generate(store: Store, pid: str, jid: str, state: Design):
    try:
        reference = store.get_asset(pid, state.reference) if state.reference else None
        width, height, _ = FORMATS[state.ratio]
        raw = bailian.generate_image(state.art_direction(), state.model, width, height, reference)
        image, meta = normalize(raw)
        store.finish_job(pid, jid, image, {**meta, "model": state.model})
    except bailian.BailianError as error:
        store.fail_job(pid, jid, str(error))
    except Exception as error:  # noqa: BLE001 - always record a terminal state without logging secrets
        LOG.error("Image job %s failed (%s)", jid, type(error).__name__)
        store.fail_job(pid, jid, "未能保存生成结果，请检查磁盘和百炼用量。系统不会自动重试。")


def _require_ai(state: Design):
    if not state.product.strip():
        raise HTTPException(422, "请先填写商品名称。")
    if not bailian.configured():
        raise HTTPException(409, "请在服务端配置 DASHSCOPE_API_KEY 后重启。仍可手动编辑和导出。")


def create_app(data_dir: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(data_dir or Path(os.getenv("STUDIO_DATA_DIR") or "workspace"))
        yield

    app = FastAPI(title="Advertisement 广告工作台", lifespan=lifespan, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        # The API has local file access and can spend quota. Reject cross-site
        # browser requests, including simple form posts with no CORS preflight.
        origin = request.headers.get("origin")
        if request.url.path.startswith("/api/") and (
            (origin and origin != str(request.base_url).rstrip("/"))
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "只接受本机同源请求。"}, 403)
        if request.method in {"POST", "PUT"}:
            upload = request.url.path.endswith("/assets")
            limit = MAX_UPLOAD if upload else 64 * 1024
            length = request.headers.get("content-length", "")
            if not length.isdigit() or len(length) > 10 or int(length) > limit:
                return JSONResponse({"detail": "上传图片不能超过 10 MB。" if upload else "请求过大。"}, 413)
            if not upload and request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "请提交 JSON 数据。"}, 415)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Conflict)
    @app.exception_handler(Missing)
    @app.exception_handler(bailian.BailianError)
    async def known_error(request, error):
        code = 409 if isinstance(error, Conflict) else 404 if isinstance(error, Missing) else 502
        return JSONResponse({"detail": str(error)}, code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return JSONResponse({"detail": "请检查字段长度、画布尺寸和生成参数。"}, 422)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html", headers={
            "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; object-src 'none'; "
                                       "base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
            "Cache-Control": "no-cache",
        })

    @app.get("/api/config")
    def config():
        """List supported models and sizes. Configured indicates key presence only."""
        return {"configured": bailian.configured(), "models": bailian.IMAGE_MODELS, "formats": FORMATS}

    @app.get("/api/projects")
    def projects():
        return app.state.store.projects()

    @app.post("/api/projects", status_code=201)
    def create(body: ProjectCreate):
        return app.state.store.create(body.name, Design().model_dump())

    @app.post("/api/projects/{pid}/duplicate", status_code=201)
    def duplicate(pid: str, body: ProjectCopy):
        return app.state.store.duplicate(pid, body.name, body.state.model_dump())

    @app.get("/api/projects/{pid}")
    def project(pid: str):
        return app.state.store.get(pid)

    @app.put("/api/projects/{pid}")
    def save(pid: str, body: ProjectEdit):
        """Replace the full design using the latest revision. Keep fields from GET when editing."""
        assets = {asset["id"] for asset in app.state.store.get(pid)["assets"]}
        if {body.state.image, body.state.reference} - assets - {None}:
            raise Missing("所选图片不在当前项目中。")
        saved = app.state.store.save(pid, body.revision, body.name, body.state.model_dump())
        return {"revision": saved["revision"], "updated_at": saved["updated_at"]}

    @app.delete("/api/projects/{pid}", status_code=204)
    def remove(pid: str, revision: int):
        app.state.store.delete(pid, revision)

    @app.post(
        "/api/projects/{pid}/assets",
        status_code=201,
        openapi_extra={"requestBody": {
            "required": True,
            "content": {"application/octet-stream": BINARY_IMAGE},
        }},
    )
    async def upload(pid: str, request: Request):
        """Send one static JPG, PNG or WebP as raw bytes, up to 10 MiB. No multipart wrapper."""
        raw = await request.body()
        try:
            image, meta = await run_in_threadpool(normalize, raw)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        return await run_in_threadpool(app.state.store.add_asset, pid, image, "upload", meta)

    @app.get(
        "/api/projects/{pid}/assets/{aid}",
        response_class=Response,
        responses={200: {"content": {"image/png": BINARY_IMAGE}}},
    )
    def asset(pid: str, aid: str):
        """Download the normalized PNG without any text added on the canvas."""
        return Response(app.state.store.get_asset(pid, aid), media_type="image/png")

    @app.delete("/api/projects/{pid}/assets/{aid}")
    def remove_asset(pid: str, aid: str, revision: int):
        return app.state.store.delete_asset(pid, aid, revision)

    @app.post("/api/projects/{pid}/copy")
    def draft(pid: str, body: CopyRequest):
        """Request a billable text suggestion for the saved brief. Does not change the project."""
        project = app.state.store.get(pid)
        if body.revision is not None and body.revision != project["revision"]:
            raise Conflict("商品资料已在其他窗口修改，未发起文案请求。请重新打开项目或另存副本。")
        state = Design.model_validate(project["state"])
        _require_ai(state)
        return bailian.generate_copy(state.brief())

    @app.post("/api/projects/{pid}/jobs", status_code=202)
    def start(pid: str, body: ImageRequest, background: BackgroundTasks):
        """Request one image. Reuse the same token for the same submission to avoid duplicate charges."""
        store = app.state.store
        state = Design.model_validate(store.get(pid)["state"])
        _require_ai(state)
        params = {**state.brief(), "model": state.model, "reference": state.reference, "layout": state.layout}
        job, created = store.start_job(pid, body.token, params, revision=body.revision)
        if created:
            background.add_task(_generate, store, pid, job["id"], state)
        return job

    @app.get("/api/projects/{pid}/jobs/{jid}")
    def status(pid: str, jid: str):
        return app.state.store.job(pid, jid)

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()

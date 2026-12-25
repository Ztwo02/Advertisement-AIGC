"""Ad document schema, image import and generation instructions."""

from io import BytesIO
from typing import Annotated, Literal

from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

FORMATS = {
    "3:4": (1080, 1440, "竖版海报"),
    "1:1": (1080, 1080, "商品方图"),
    "4:5": (1080, 1350, "信息流"),
    "9:16": (1080, 1920, "全屏故事"),
    "16:9": (1920, 1080, "横幅广告"),
}
LAYOUTS = {
    "top": "上方留出约三分之一简洁空间，商品主体放在中下方",
    "bottom": "下方留出约三分之一简洁空间，商品主体放在中上方",
    "left": "左侧留出简洁空间，商品主体放在右侧",
    "right": "右侧留出简洁空间，商品主体放在左侧",
    "center": "中央构图，商品主体周围保持简洁",
}
MAX_UPLOAD = 10 * 1024 * 1024
AssetId = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Color = Annotated[str, StringConstraints(pattern=r"^#[a-fA-F0-9]{6}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Design(Record):
    product: str = Field(default="", max_length=100)
    brand: str = Field(default="", max_length=40)
    selling: str = Field(default="", max_length=500)
    audience: str = Field(default="", max_length=100)
    style: Literal["商业摄影", "自然光影", "极简棚拍", "创意插画", "复古胶片", "未来科技"] = "商业摄影"
    prompt: str = Field(default="", max_length=1200)
    ratio: Literal["3:4", "1:1", "4:5", "9:16", "16:9"] = "3:4"
    model: Literal["qwen-image-2.1-turbo", "qwen-image-2.1-pro"] = "qwen-image-2.1-turbo"
    reference: AssetId | None = None
    image: AssetId | None = None
    headline: str = Field(default="", max_length=32)
    subhead: str = Field(default="", max_length=64)
    cta: str = Field(default="", max_length=12)
    layout: Literal["top", "bottom", "left", "right", "center"] = "top"
    align: Literal["left", "center", "right"] = "center"
    font: Literal["sans", "serif", "round"] = "sans"
    color: Color = "#16233f"
    background: Color = "#ffffff"
    scale: int = Field(default=100, ge=50, le=160)
    shade: int = Field(default=0, ge=0, le=85)
    zoom: int = Field(default=100, ge=100, le=300)
    fit: Literal["cover", "contain"] = "cover"
    # Relative positions allow a layout to be reused at different output sizes.
    x: float = Field(default=0.5, ge=0, le=1)
    y: float = Field(default=0.08, ge=0, le=1)
    panX: float = Field(default=0.5, ge=0, le=1)
    panY: float = Field(default=0.5, ge=0, le=1)

    def brief(self):
        inputs = self.model_dump(include={"product", "brand", "selling", "audience", "style", "prompt", "ratio"})
        return {**inputs, "placement": LAYOUTS[self.layout]}

    def art_direction(self):
        lines = [
            f"为商品「{self.product}」制作一张{self.ratio}全幅电商广告摄影底图。风格为{self.style}。",
            f"品牌：{self.brand}" if self.brand else "",
            f"商品信息：{self.selling}" if self.selling else "",
            f"目标人群：{self.audience}" if self.audience else "",
            self.prompt,
            "严格以参考图中的实物为准，保留包装图案、文字、比例、颜色和材质。" if self.reference else "",
            LAYOUTS[self.layout] + "，留白区用自然延伸的背景填满。",
            "只生成画面，不添加标题、标语、按钮、边框、角标或水印，不编造功能或认证。",
        ]
        return "\n".join(filter(None, lines))


class ProjectCreate(Record):
    name: Name = "未命名海报"


class ProjectCopy(Record):
    name: Name
    state: Design


class ProjectEdit(ProjectCopy):
    revision: int = Field(ge=1)


class CopyRequest(Record):
    """Use the saved project. Pass its revision to reject a stale brief before calling the model."""

    revision: int | None = Field(default=None, ge=1)


class ImageRequest(Record):
    token: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{16,64}$")]
    revision: int = Field(ge=1)


def normalize(data: bytes) -> tuple[bytes, dict]:
    """Decode actual pixels, apply the camera orientation, strip private metadata."""
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as source:
            w, h = source.size
            if getattr(source, "is_animated", False) or max(w, h) > 8000 or w * h > 25_000_000 or max(w, h) > 10 * min(w, h):
                raise ValueError
            image = ImageOps.exif_transpose(source)
            mode = "RGBA" if image.has_transparency_data else "RGB"
            image = image.convert(mode)
            image.thumbnail((3200, 3200), Image.Resampling.LANCZOS)
            image.info.clear()
            out = BytesIO()
            image.save(out, "PNG")
            return out.getvalue(), {"width": image.width, "height": image.height}
    except (Image.DecompressionBombError, OSError, SyntaxError, ValueError, EOFError):
        raise ValueError("请选择有效的静态 JPG、PNG 或 WebP，最长边 8000 像素，最多 2500 万像素，长宽比不超过 10 倍。") from None

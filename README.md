# Advertisement 广告工作台

**简体中文** · [English](README.en.md)　|　[快速开始](#快速开始) · [制作流程](#制作流程) · [百炼配置](#百炼配置) · [技术栈](#技术栈) · [常见问题](#常见问题)

用自己的商品照片制作电商主图、信息流广告和社交媒体海报。底图和文案分开编辑，同一张图可以换标题、改尺寸、导出不同渠道的版本，过程中无需重新生图。

**没有 API Key 也可以完成第一张海报。** 上传、排版、保存和导出都在本机完成。需要生成新场景或起草文案时，再接入阿里云百炼。

![Advertisement 工作台，左侧设置商品参考图和场景，中间预览柚子气泡水海报，右侧编辑广告文字](docs/workspace.png)

图中是用 AI 商品图制作的 3:4 海报。首次启动会打开空白画布，之后会打开最近更新的项目。

## 快速开始

需要 Git、Python 3.10 或更高版本和现代浏览器。仓库的持续集成覆盖 Python 3.10 和 3.12。前端随 Python 服务一起运行，无需安装 Node.js 或单独启动数据库。

```bash
git clone https://github.com/Ztwo02/Advertisement-AIGC.git
cd Advertisement-AIGC
```

**macOS / Linux**　先用 `python3 --version` 检查版本。如果系统 Python 版本过低，创建环境时请改用已安装的 `python3.12` 等解释器。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-studio.txt
python -m src.cli serve
```

**Windows PowerShell**　直接使用虚拟环境中的解释器，无需更改脚本执行策略。

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-studio.txt
.\.venv\Scripts\python.exe -m src.cli serve
```

保持终端运行，打开 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)。先试一次本地导出，拖入照片，在「文案排版」填写主标题，点击「导出 → PNG → 下载图片」。成图会保存到浏览器的下载位置。

按 `Ctrl+C` 停止服务。下次在仓库根目录重新激活虚拟环境并运行 `python -m src.cli serve` 即可。下文的 `python` 在 Windows 上可替换为 `.\.venv\Scripts\python.exe`。

## 制作流程

### 1. 建立项目，选择投放尺寸

点击顶部的项目名重命名，或从「我的项目 → 新建项目」开始。先在画布左上角选择比例，再安排主体和文字的位置。窄屏下可在画布下方切换「画面生成」「文案排版」「图片调整」「项目素材」。

| 用途 | 比例 | 原尺寸（像素） | 2 倍画布（像素） |
| --- | --- | --- | --- |
| 竖版海报 | 3:4 | 1080 × 1440 | 2160 × 2880 |
| 商品方图 | 1:1 | 1080 × 1080 | 2160 × 2160 |
| 信息流 | 4:5 | 1080 × 1350 | 2160 × 2700 |
| 全屏故事 | 9:16 | 1080 × 1920 | 2160 × 3840 |
| 横幅广告 | 16:9 | 1920 × 1080 | 3840 × 2160 |

### 2. 决定怎样使用商品图

一次上传一张静态 JPG、PNG 或 WebP。单张最多 10 MiB、2500 万像素，最长边不超过 8000 像素，长边与短边之比不超过 10。

上传后，照片同时成为**底图**和**参考图**。底图是画布上看到的图片，参考图是下次生成新图时交给模型的图片。两者可以不同。

| 目标 | 操作 |
| --- | --- |
| 保持实物和包装原貌 | 直接把实拍图用作底图，跳到第 4 步排版 |
| 为商品生成新场景 | 保留商品参考图，再填写画面描述 |
| 只用文字生成画面 | 点击「移除参考」。当前底图仍会保留 |
| 换回之前的图片 | 在「项目素材 → 管理素材」选择「用作底图」或「用作参考」 |

### 3. 可选，用百炼起草文案或生成底图

先完成[百炼配置](#百炼配置)。两项 AI 操作都要求填写「商品名称」，可以分别使用。展开「品牌、卖点与受众」，把已核实的商品信息与画面创意分开写。

以截图中的饮料为例，商品名称填「YUZU 柚子气泡水」，卖点填「柚子风味，冰镇饮用」，选择「商业摄影」和顶部文字版式。画面描述可以这样写。

> 橙色易拉罐从水面跃起，周围有冰块和柚子切片。午后阳光从右上方照入，罐身保留冷凝水珠。商品放在画面中下方，上方三分之一留出干净蓝天给白色标题。

- **AI 写文案** 会返回中文主标题、副标题、行动按钮和画面描述。核对建议后选「仅用文案」「仅用画面描述」或「全部采用」。采用文案不会触发生图。
- **生成底图** 会按选定模型、比例、风格和排版位置请求一张图。生成期间可继续编辑文字。结果进入「项目素材」，之前的图片仍可使用。参考图无法保证包装细节完全一致，请对照实物检查文字、颜色和形状。
- **生成记录** 可查看任务状态、切回某张底图或「复用生成参数」。复用只恢复设置，下一次点击「生成底图」才会重新发出请求。

### 4. 排版、取景与预览

在「文案排版」中填写主标题、副标题和行动按钮，输入上限依次为 32、64、12 个字符。行动按钮留空即可隐藏。它是成图上的文字图形，点击跳转需在投放平台另行配置。

- 选择顶部、底部、左侧、居中或右侧版式，再调整字体、对齐、颜色和大小。拖动文字可移动整组文案。画布获得焦点后可用方向键微调，按住 `Shift` 可加大步幅。
- 「图片调整 → 完整显示」保留整张图，「裁切填满」铺满画布。放大底图后可拖动取景。文字不够清晰时，可压暗底图或换文字颜色。
- 画布工具栏的加减号只改变查看倍率。「图片缩放」会改变导出构图。开启安全边距和三分线检查位置，再点「预览 → 查看原尺寸」检查换行和包装细节。辅助线不会导出。

### 5. 导出和复用

点击「导出」，选择无损 PNG 或高质量 JPG，再选原尺寸或 2 倍画布，点击「下载图片」。例如，名为「夏季上新」的 3:4 项目按原尺寸导出 PNG，文件名为 `夏季上新_1080x1440.png`。2 倍导出会重新绘制文字并放大底图，无法补回原片中没有的细节。导出的图片已合成，保留工作台项目才能继续编辑。

要把竖版海报改成方图，先用「我的项目 → 另存当前副本」，再在副本里切换 1:1、调整取景和换行。副本带上当前设计、底图和参考图，其他素材及生成记录留在原项目。

## 百炼配置

若启动服务的终端已有 `DASHSCOPE_API_KEY`，可直接使用。否则按[百炼密钥指南](https://help.aliyun.com/zh/model-studio/get-api-key)获取密钥，将仓库根目录的 [.env.example](.env.example) 复制为 `.env`，用编辑器填入密钥并重启服务。已有 `.env` 时直接编辑，避免覆盖原设置。系统环境变量优先。

| 变量 | 默认值 | 用途 |
| --- | --- | --- |
| `DASHSCOPE_API_KEY` | 空 | 服务端读取，留空仍可手动制作 |
| `DASHSCOPE_TEXT_MODEL` | `qwen-plus` | 工作台文案和默认的英文商品内容模型，工作台要求支持 JSON 输出 |
| `DASHSCOPE_BASE_URL` | `https://dashscope.aliyuncs.com` | 百炼北京地域服务地址，需与密钥所属地域和可用模型匹配 |
| `STUDIO_DATA_DIR` | `./workspace` | 项目数据目录，相对路径以启动目录为准 |

生图模型在界面中选择，默认 `qwen-image-2.1-turbo`，也可选 `qwen-image-2.1-pro`。模型接入方式见[千问图像 API](https://help.aliyun.com/zh/model-studio/qwen-image-generation-and-editing-api-reference)。

**数据与用量**　「AI 写文案」只发送商品资料和画面要求等文字。「生成底图」还会发送已选的一张参考图。模型请求可能计费，实际用量以百炼控制台为准。不要把密钥写入前端、项目文案或 Git。

每个项目同时最多运行 1 个生图任务，整个服务最多 2 个。提交后可以关闭网页，但要保持服务运行。重启时仍处于运行状态的任务会标记为失败，不会自动重试。若连接中断，先检查「生成记录」和百炼用量，再决定是否重新提交。

## 保存与备份

修改会自动保存。桌面端可查看顶部「已保存」，也可用 `Ctrl/⌘ + S` 立即保存。`Ctrl/⌘ + Z` 撤销，`Ctrl/⌘ + Shift + Z` 重做。文本框内使用浏览器原生撤销。重新打开项目会清空撤销历史。

- 项目设置、素材和生图记录保存在 `workspace/studio.sqlite3`。停止服务后复制整个数据目录即可备份。恢复时将 `STUDIO_DATA_DIR` 指向备份的工作副本，再启动服务。
- 导入时会校正照片方向、移除 EXIF、把长边限制在 3200 像素以内并存为 PNG。「下载原图」取得的是这份未叠加文案的素材。请另存相机原片。
- 删除项目会一并移除素材和任务记录，工作台内无法恢复。删除单张素材前，先解除底图和参考图引用并等待生图完成。
- 服务只监听 `127.0.0.1`，面向单人本机使用。一个数据目录只运行一个服务进程。工作台没有账号鉴权，不要将端口暴露到公网。

## 技术栈

浏览器负责交互和成图。本机服务保存设计参数与图片，只有用户主动请求文案或生图时才连接百炼。修改文字和导出图片都不需要调用模型。

```mermaid
flowchart LR
    UI["浏览器编辑器"] -->|预览与导出| Canvas["Canvas 2D"]
    Canvas --> File["PNG / JPG"]
    UI <-->|本机 HTTP| API["FastAPI + Uvicorn"]
    API <-->|项目、图片、任务| DB[("SQLite")]
    API <-->|可选 AI 请求| Model["阿里云百炼"]
```

| 层次 | 技术与实现 | 代码入口 |
| --- | --- | --- |
| 编辑器 | HTML、CSS、原生 JavaScript ES 模块，管理项目状态、撤销重做、自动保存和任务轮询 | [页面](src/static/index.html) · [交互](src/static/workbench.js) · [样式](src/static/workbench.css) |
| 画布与导出 | Canvas 2D、Pointer Events、Blob 下载。预览和导出共用排版、裁切和绘制逻辑 | [poster.js](src/static/poster.js) |
| 本地服务 | Python、FastAPI、Uvicorn、Pydantic v2。校验请求、托管静态文件、执行后台生图任务 | [web_app.py](src/web_app.py) |
| 图像处理 | Pillow 解码与规范化图片。设计模型定义尺寸、文字限制和构图提示 | [studio.py](src/studio.py) |
| 存储 | Python `sqlite3`、SQLite WAL 和事务。项目版本号防止覆盖，任务令牌避免重复提交 | [storage.py](src/storage.py) |
| 模型接入 | HTTPX 和 python-dotenv。文案走兼容 Chat Completions 的接口，图片走百炼原生多模态接口 | [bailian.py](src/bailian.py) |
| 英文商品内容 | LangGraph 编排生成与校验，OpenAI Python SDK 请求兼容接口，markdown-it-py 解析正文 | [graph.py](src/graph.py) · [validators.py](src/validators.py) |
| 质量保障 | pytest、Ruff、凭据扫描和 GitHub Actions | [测试](tests/) · [CI](.github/workflows/ci.yml) |

[工作台依赖](requirements-studio.txt) 已包含网页端的文案和生图功能。[完整依赖](requirements.txt) 在此基础上增加英文商品内容命令和开发工具。

### 本地 API

服务启动后可打开[交互式接口文档](http://127.0.0.1:8000/docs)或 [OpenAPI 定义](http://127.0.0.1:8000/openapi.json)。所有路径以 `http://127.0.0.1:8000` 为基址。浏览器请求须同源。除上传外，写入请求使用 `application/json`。

| 操作 | 请求与关键约定 |
| --- | --- |
| 检查配置 | `GET /api/config` 返回尺寸、模型及是否检测到密钥，不返回密钥值 |
| 创建和读取 | `POST /api/projects` 接收 `{"name":"夏季上新"}`。`GET /api/projects/{pid}` 返回 `state`、`revision`、素材和任务 |
| 上传素材 | `POST /api/projects/{pid}/assets` 直接发送图片字节，可用 `application/octet-stream`。将返回的 `id` 填入 `state.image` 或 `state.reference` |
| 保存设计 | `PUT /api/projects/{pid}` 提交 `name`、最新 `revision` 和完整 `state`。保留未修改的字段，并记录返回的新版本号 |
| 请求文案 | `POST /api/projects/{pid}/copy` 读取已保存的商品资料，建议传入当前 `revision` 防止误用旧资料。返回建议，采用后另行保存 |
| 生成与查询 | `POST /api/projects/{pid}/jobs` 提交 `revision` 和唯一 `token`，收到 HTTP 202 后用 `GET /api/projects/{pid}/jobs/{jid}` 查询。成功时用 `asset_id` 取图 |
| 下载素材 | `GET /api/projects/{pid}/assets/{aid}` 返回 PNG。最终含文案的广告由浏览器画布导出 |

同一项目重发同一笔请求时复用原 `token`，新任务换新令牌。可用 UUID，长度为 16–64 个字母、数字、下划线或连字符。文案和生图接口会调用真实模型。

## 英文商品内容命令

需要英文选购指南和商品详情页时，安装完整依赖并准备 UTF-8 商品 JSON。可参考[输入结构](src/schemas.py)和[字段示例](tests/fixtures/bottle.json)。此命令会多次请求文字模型，不生成海报。

1. 在 `brand`、`product` 和 `target_audience` 中填写品牌、商品、使用场景和受众。`product.facts` 至少包含一项可核实事实。价格如已确认，在 `product.facts.price` 中填写非负数值和三位大写币种代码，例如 `{"value":29,"currency":"USD"}`。
2. 在 `content_requests` 中设置英文主题和字数要求，在 `suggested_paths` 中填写以单个 `/` 开头的站内路径。`unsupported_claims` 可列出缺乏依据的宣传语。
3. 将文件保存为 `product.json`，指定一个尚不存在的输出目录。

```bash
python -m pip install -r requirements.txt
python -m src.cli generate product.json --output output/campaign
```

指南默认 1200–1500 个英文单词，加 `--use-json-word-count` 可改用 `content_requests.blog.target_words`。详情页按 250–400 词校验。省略 `--output` 会在 `output/` 下新建独立目录。

校验通过后写入 `blog.md`、`pdp.md`、`meta_and_schema.json`、`fact_trace.json` 和 `qa_report.json`。分别是指南、详情页、搜索元数据与 JSON-LD、事实来源及校验报告。退出码 `1` 表示输入、配置或请求错误，`2` 表示内容未通过校验，后者不会写出发布文件。

默认使用百炼。仅该命令可通过 `OPENAI_PROVIDER=openai`、`OPENAI_API_KEY`、`MODEL_NAME` 和可选的 `OPENAI_BASE_URL` 切换兼容服务。工作台仍使用百炼。

## 常见问题

| 现象 | 处理方法 |
| --- | --- |
| 8000 端口被占用 | 用 `python -m src.cli serve --port 8170`，打开 [8170 端口](http://127.0.0.1:8170/) |
| AI 按钮不可用 | 检查运行服务的终端和 `.env`，重启后查看 [配置状态](http://127.0.0.1:8000/api/config)。`configured` 只表示检测到密钥，调用还需商品名称和模型权限 |
| 生图后仍显示旧图 | 先查看「项目素材」。生成期间如果切换了底图，新图会保留在素材中，可手动选用 |
| 另一窗口修改了项目 | 先点「另存副本」保留当前编辑，再重新打开原项目。API 客户端遇到版本冲突应重新读取最新设计 |
| 换电脑后换行不同 | 画布使用本机字体。请在导出设备上查看原尺寸，必要时调整字号或手动换行 |

## 开发与测试

在仓库根目录运行。自动化测试使用隔离的数据目录和替代模型响应，不消耗百炼额度。

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python -m ruff check .
python scripts/check_secrets.py
```

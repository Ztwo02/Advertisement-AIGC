# Advertisement Studio

[简体中文](README.md) · **English**　|　[Quick start](#quick-start) · [Make an ad](#make-an-ad) · [Model Studio setup](#model-studio-setup) · [Technology stack](#technology-stack) · [Troubleshooting](#troubleshooting)

Turn product photos into listing images, feed ads and social media posters. The editor keeps copy separate from the base image, so you can change the headline, reframe the photo and export several sizes without running the image model again.

**You can finish your first ad without an API key.** Importing photos, editing, saving and exporting happen on your computer. Connect Alibaba Cloud Model Studio only when you want help writing copy or generating a new scene.

![The Advertisement editor shows a reference photo and scene description on the left, a citrus drink poster in the center, and editable copy on the right](docs/workspace.png)

The screenshot shows a 3:4 poster made with an AI-generated product photo. The first launch opens a blank canvas. Later visits reopen the most recently updated project. The interface is in Simplified Chinese, so this guide includes the exact button labels.

## Quick start

Install Git, Python 3.10 or later and a modern browser. CI runs on Python 3.10 and 3.12. The Python service serves the frontend and manages SQLite. You do not need Node.js or a separate database server.

```bash
git clone https://github.com/Ztwo02/Advertisement-AIGC.git
cd Advertisement-AIGC
```

**macOS / Linux**　Check `python3 --version` first. If the system interpreter is too old, use a supported interpreter such as `python3.12` to create the environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-studio.txt
python -m src.cli serve
```

**Windows PowerShell**　Run the virtual environment's Python directly to avoid changing your script execution policy.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-studio.txt
.\.venv\Scripts\python.exe -m src.cli serve
```

Keep the terminal open and visit [http://127.0.0.1:8000/](http://127.0.0.1:8000/). For a first local export, drag a photo onto the page, enter a headline under **文案排版 → 主标题**, then choose **导出 → PNG → 下载图片**. The browser saves the poster to your download location.

Stop the server with `Ctrl+C`. Next time, activate the environment from the repository root and run `python -m src.cli serve`. On Windows, replace `python` in the commands below with `.\.venv\Scripts\python.exe`.

## Make an ad

### 1. Name the project and choose a size

Click the project name in the header to rename it, or choose **我的项目 → 新建项目** to create another project. Pick a ratio at the top left of the canvas before positioning the product and copy. On narrow screens, use the tabs below the canvas for generation (画面生成), copy (文案排版), image adjustments (图片调整) and assets (项目素材).

| Placement | Ratio | Native size in pixels | 2× canvas in pixels |
| --- | --- | --- | --- |
| Portrait poster | 3:4 | 1080 × 1440 | 2160 × 2880 |
| Square product image | 1:1 | 1080 × 1080 | 2160 × 2160 |
| Feed ad | 4:5 | 1080 × 1350 | 2160 × 2700 |
| Full-screen story | 9:16 | 1080 × 1920 | 2160 × 3840 |
| Landscape banner | 16:9 | 1920 × 1080 | 3840 × 2160 |

### 2. Choose how to use the photo

Upload one still JPG, PNG or WebP at a time. Each image must be at most 10 MiB and 25 megapixels, with a longest edge of 8,000 pixels or less and a long-to-short edge ratio of at most 10:1.

An upload starts as both the **base image** (底图) visible on the canvas and the **reference image** (参考图) supplied to the next image request. You can assign different images to these two roles.

| Goal | What to do |
| --- | --- |
| Preserve the exact product and packaging | Use your photo as the base image and go straight to step 4 |
| Generate a new setting for the product | Keep the reference selected and describe the scene |
| Generate from text alone | Click **移除参考**. The current base image stays on the canvas |
| Switch back to an earlier image | Open **项目素材 → 管理素材** and choose **用作底图** for the base or **用作参考** for the reference |

### 3. Optionally generate copy or a new scene

Complete [Model Studio setup](#model-studio-setup) first. Both AI actions require a product name (商品名称) and can be used independently. Expand **品牌、卖点与受众** to describe the brand, confirmed selling points and target audience. Keep product facts separate from creative instructions.

For the drink in the screenshot, enter “YUZU sparkling citrus water” as the product and “yuzu flavor, served chilled” as the selling points. Choose commercial photography (商业摄影) and a top-aligned text layout. In **画面描述**, describe the shot in concrete terms.

> An orange can rises out of the water, surrounded by ice cubes and yuzu slices. Afternoon light hits the condensation from the upper right. Keep the can in the lower two thirds, with clear blue sky above for a white headline.

- **AI 写文案** proposes a Simplified Chinese headline, subheading, call to action and scene description. Review the claims, then apply only the copy (仅用文案), only the scene (仅用画面描述) or both (全部采用). Applying suggestions does not start image generation. You can also type your own copy in another language.
- **生成底图** requests one image using the chosen model, ratio, style and layout. You can edit the copy while it runs. The result joins the previous images in **项目素材**. Compare labels, colors and shapes with the actual product before publishing. A reference cannot guarantee exact packaging.
- **生成记录** shows job status and previous results. Choose **复用生成参数** to restore settings without requesting another image. Click **生成底图** again only when you want a new request.

### 4. Arrange the copy, frame the product and preview

Under **文案排版**, the headline (主标题), subheading (副标题) and call to action (行动按钮) accept up to 32, 64 and 12 characters respectively. Leave the call to action empty to hide it. It is part of the exported artwork. Configure the destination link separately on your ad platform.

- Pick a top, bottom, left, center or right layout. Adjust the font, alignment, color and size. Drag the copy as a group, or focus the canvas and use the arrow keys. Hold `Shift` for larger steps.
- Under **图片调整**, choose **完整显示** to keep the whole image or **裁切填满** to fill the frame. Zoom the image and drag to reposition it. To improve contrast, darken the image or change the text color.
- The toolbar's plus and minus buttons change only the viewing scale. The **图片缩放** slider changes the exported crop. Use the margin and thirds guides, then choose **预览 → 查看原尺寸** to inspect line breaks and packaging at full size. Guides never appear in the export.

### 5. Export and adapt the design

Choose **导出** and select lossless PNG or high-quality JPG, then native size or a 2× canvas. Click **下载图片** to download. For example, a 3:4 project named “Summer campaign” exports a native PNG as `Summer campaign_1080x1440.png`. The 2× option redraws text at a higher resolution and enlarges the base image. It cannot restore missing photo detail. Keep the project for future edits because the downloaded image is flattened.

To turn a portrait poster into a square listing, choose **我的项目 → 另存当前副本** first. In the copy, switch to 1:1, reframe the image and check where lines wrap. A copy includes the current design, base image and reference. Other assets and generation history stay in the original project.

## Model Studio setup

If the terminal launching the server already has `DASHSCOPE_API_KEY`, no file is needed. Otherwise, [obtain a Model Studio key](https://www.alibabacloud.com/help/en/model-studio/get-api-key), copy [.env.example](.env.example) to `.env` in the repository root, enter the key in an editor and restart the server. If `.env` already exists, edit it in place. Environment variables take precedence.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DASHSCOPE_API_KEY` | Empty | Read by the server. Leave empty for manual editing |
| `DASHSCOPE_TEXT_MODEL` | `qwen-plus` | Text model for web copy and the default English catalog workflow. Web copy requires JSON output |
| `DASHSCOPE_BASE_URL` | `https://dashscope.aliyuncs.com` | Beijing endpoint. Match the service region to your key and available models |
| `STUDIO_DATA_DIR` | `./workspace` | Data directory. Relative paths resolve from the server's working directory |

Choose `qwen-image-2.1-turbo` (default) or `qwen-image-2.1-pro` in the editor. See the [Qwen Image API reference](https://www.alibabacloud.com/help/en/model-studio/qwen-image-generation-and-editing-api-reference) for provider details.

**Data and cost.** Copy requests send text only, including product details and creative instructions. Image requests also send the selected reference, if any. Model calls may incur charges. Check usage in the Model Studio console. Keep keys out of frontend code, project text and Git.

One image job can run per project and up to two across the service. You can close the tab after submission while the server stays running. On restart, the service marks unfinished jobs as failed and does not automatically resubmit them. If the connection drops, check **生成记录** and provider usage before submitting again.

## Saving and backups

Edits save automatically. On desktop, look for **已保存** in the header or press `Ctrl/⌘ + S` to save now. Use `Ctrl/⌘ + Z` to undo and `Ctrl/⌘ + Shift + Z` to redo. Text fields use the browser's native undo behavior. Reopening a project resets the undo history.

- The default database is `workspace/studio.sqlite3`. It holds designs, images and generation records. Stop the server and copy the whole data directory to back it up. To restore, point `STUDIO_DATA_DIR` at a working copy of the backup and start the server.
- Import corrects photo orientation, removes EXIF metadata, limits the longest edge to 3,200 pixels and stores the result as PNG. **下载原图** downloads that stored asset without the copy overlay. Keep the original camera files separately.
- Deleting a project removes its assets and job records. The editor cannot undo deletion. To remove an individual asset, first detach it as both base and reference and wait for generation to finish.
- The service binds to `127.0.0.1` for one local user. Run one server process per data directory. The application has no account authentication. Keep it off the public internet.

## Technology stack

The browser handles editing and renders the final ad. The local server stores design settings and images. It contacts Model Studio only when you request copy or a new image. Editing text and downloading the ad do not use a model.

```mermaid
flowchart LR
    UI["Browser editor"] -->|Preview and export| Canvas["Canvas 2D"]
    Canvas --> File["PNG / JPG"]
    UI <-->|Local HTTP| API["FastAPI + Uvicorn"]
    API <-->|Projects, images and jobs| DB[("SQLite")]
    API <-->|Optional AI requests| Model["Alibaba Cloud Model Studio"]
```

| Layer | Implementation | Source |
| --- | --- | --- |
| Editor | HTML, CSS and native JavaScript ES modules for project state, undo, autosave and job polling | [Page](src/static/index.html) · [Interactions](src/static/workbench.js) · [Styles](src/static/workbench.css) |
| Canvas and export | Canvas 2D, Pointer Events and Blob downloads. Preview and export share text layout, cropping and rendering | [poster.js](src/static/poster.js) |
| Local service | Python, FastAPI, Uvicorn and Pydantic v2 for request validation, static files and background image tasks | [web_app.py](src/web_app.py) |
| Image import | Pillow for decoding and normalization. The design model defines sizes, copy limits and composition instructions | [studio.py](src/studio.py) |
| Storage | Python `sqlite3`, SQLite WAL and transactions. Revisions protect edits and tokens deduplicate image submissions | [storage.py](src/storage.py) |
| Model integration | HTTPX and python-dotenv. Copy uses a Chat Completions-compatible endpoint and images use Model Studio's native multimodal endpoint | [bailian.py](src/bailian.py) |
| English catalog content | LangGraph coordinates writing and validation, the OpenAI Python SDK calls a compatible endpoint and markdown-it-py parses the copy | [graph.py](src/graph.py) · [validators.py](src/validators.py) |
| Quality checks | pytest, Ruff, credential scanning and GitHub Actions | [Tests](tests/) · [CI](.github/workflows/ci.yml) |

The [studio dependencies](requirements-studio.txt) include the editor's AI copy and image features. The [full installation](requirements.txt) adds the English catalog command and development tools.

### Local API

With the server running, open the [interactive API docs](http://127.0.0.1:8000/docs) or the [OpenAPI schema](http://127.0.0.1:8000/openapi.json). Paths below are relative to `http://127.0.0.1:8000`. Browser requests must be same-origin. Use `application/json` for POST and PUT bodies except image uploads.

| Operation | Request and contract |
| --- | --- |
| Inspect configuration | `GET /api/config` returns sizes, models and whether a key is present. It never returns the key |
| Create and read | `POST /api/projects` accepts `{"name":"Summer campaign"}`. `GET /api/projects/{pid}` returns `state`, `revision`, assets and jobs |
| Upload an asset | `POST /api/projects/{pid}/assets` takes raw image bytes, for example as `application/octet-stream`. Assign the returned `id` to `state.image` or `state.reference` |
| Save a design | `PUT /api/projects/{pid}` takes `name`, the latest `revision` and the entire `state`. Preserve unchanged fields and keep the new revision returned by the server |
| Draft copy | `POST /api/projects/{pid}/copy` reads the saved brief. Send the current `revision` to reject stale requests. Apply the suggestion and save separately |
| Start and track an image | `POST /api/projects/{pid}/jobs` takes `revision` and a unique `token`. After HTTP 202, poll `GET /api/projects/{pid}/jobs/{jid}`. On success use `asset_id` to retrieve the image |
| Download an asset | `GET /api/projects/{pid}/assets/{aid}` returns PNG. The browser canvas exports the final ad with its copy |

Reuse the same `token` for the same submission in a project. Choose a new token for a new image. UUIDs work. Tokens must contain 16–64 letters, digits, underscores or hyphens. The copy and image endpoints call real models.

## English catalog command

For an English buying guide and product detail page, install the full dependencies and prepare a UTF-8 product JSON file. See the [input schema](src/schemas.py) and a [complete field example](tests/fixtures/bottle.json). This command makes multiple text model calls and does not generate a poster.

1. Fill in `brand`, `product` and `target_audience` with the brand, product, usage scenarios and intended audience. Include at least one verified fact in `product.facts`. For a confirmed price, supply a nonnegative value and a three-letter uppercase currency code in `product.facts.price`, for example `{"value":29,"currency":"USD"}`.
2. Set the English topic and word targets in `content_requests`. Use site-relative paths starting with a single `/` in `suggested_paths`. List unsupported marketing claims in `unsupported_claims` if needed.
3. Save the input as `product.json` and choose an output directory that does not already exist.

```bash
python -m pip install -r requirements.txt
python -m src.cli generate product.json --output output/campaign
```

The buying guide defaults to 1,200–1,500 words. Pass `--use-json-word-count` to use `content_requests.blog.target_words`. The product page is checked against 250–400 words. Omit `--output` to create a unique directory under `output/`.

A successful run writes `blog.md`, `pdp.md`, `meta_and_schema.json`, `fact_trace.json` and `qa_report.json` for the guide, product page, search metadata and JSON-LD, fact sources and validation results respectively. Exit code `1` signals an input, configuration or request error. Exit code `2` means the content failed validation and no publication files were written.

Model Studio is the default. Only this command supports an alternative compatible provider via `OPENAI_PROVIDER=openai`, `OPENAI_API_KEY`, `MODEL_NAME` and optionally `OPENAI_BASE_URL`. The editor continues to use Model Studio.

## Troubleshooting

| Symptom | What to try |
| --- | --- |
| Port 8000 is busy | Run `python -m src.cli serve --port 8170` and open [port 8170](http://127.0.0.1:8170/) |
| AI actions are unavailable | Check the launching shell and `.env`, restart and open [configuration status](http://127.0.0.1:8000/api/config). `configured` only confirms a key is present. You also need a product name and model access |
| The old base image remains after generation | Check **项目素材**. If you switched images while generation was running, you can select the new asset manually |
| Another tab changed the project | Choose **另存副本** to keep the current edits before reopening the original. API clients should fetch the latest design after a revision conflict |
| Line breaks change on another computer | The canvas uses local fonts. Preview at native size on the export device and adjust the type size or line breaks |

## Development and tests

Run these commands from the repository root. The tests use isolated storage and simulated provider responses, so they do not consume Model Studio quota.

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python -m ruff check .
python scripts/check_secrets.py
```

"""本地广告工作台与商品内容生成命令。"""

import argparse
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from pydantic import ValidationError

from .artifacts import write_artifacts

if TYPE_CHECKING:
    from .graph import NodeEvent


def _progress(event: "NodeEvent") -> None:
    if event.status == "completed":
        tokens = event.input_tokens + event.output_tokens
        print(f"{event.node}  {event.elapsed_ms} ms  {tokens} tokens", file=sys.stderr)
    elif event.status == "retry":
        print(f"{event.node} 重试 · {event.detail}", file=sys.stderr)


def generate(args: argparse.Namespace) -> int:
    # Keep the browser editor independent of the optional catalog stack.
    try:
        from .graph import run_workflow
        from .llm_client import LLMError
    except ModuleNotFoundError as error:
        if (error.name or "").partition(".")[0] not in {"langgraph", "openai", "markdown_it"}:
            raise
        raise ValueError("商品长文工具需要完整依赖，请执行 python -m pip install -r requirements.txt") from None

    output = args.output or Path("output") / uuid4().hex[:12]
    if output.exists():
        raise FileExistsError(f"输出目录已存在，请选择新目录。{output}")
    raw = json.loads(args.input.read_text(encoding="utf-8-sig"))
    try:
        result = run_workflow(raw, use_json_word_count=args.use_json_word_count, on_event=_progress)
    except LLMError as error:
        print(str(error), file=sys.stderr)
        return 1
    if not result.qa.passed:
        print(f"经过 {result.qa.attempts} 次生成，内容仍未通过校验。", file=sys.stderr)
        for issue in result.qa.checkpoints[-1].checks.issues:
            print(f"  {issue.location} / {issue.code} · {issue.detail}", file=sys.stderr)
        return 2
    write_artifacts(output, result.artifacts)
    print(output.resolve())
    return 0


def serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("src.web_app:app", host="127.0.0.1", port=args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="广告制作工作台及电商内容工具")
    subcommands = parser.add_subparsers(required=True)

    server = subcommands.add_parser("serve", help="启动本地广告制作工作台")
    server.add_argument("--port", type=int, default=8000, help="本地端口，默认 8000")
    server.set_defaults(run=serve)

    generation = subcommands.add_parser("generate", help="生成并校验英文商品选购指南和详情页")
    generation.add_argument("input", type=Path, help="商品 JSON 文件路径")
    generation.add_argument("--output", type=Path, help="新输出目录，默认写入 output 下的独立目录")
    generation.add_argument("--use-json-word-count", action="store_true", help="使用商品文件中的指南字数范围")
    generation.set_defaults(run=generate)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except ValidationError as error:
        for issue in error.errors(include_input=False, include_url=False, include_context=False):
            print(f"{'.'.join(map(str, issue['loc']))} · {issue['msg']}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

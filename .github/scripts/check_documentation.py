"""检查中文入口、内部 Markdown 链接、Mermaid 代码块和文档分支保护。"""
import ast
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = [
    "README.md", "README.en.md", "README.zh-CN.md", "docs/index.md",
    "docs/glossary.zh-CN.md", "docs/documentation-standards.zh-CN.md",
]
LINK = re.compile(r"\[[^\]\n]+\]\(([^)\s]+)(?:\s+[^)]*)?\)")
FENCE = re.compile(r"^\s*(?:```|~~~)")
MERMAID = re.compile(r"^```mermaid[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def without_docstrings(source: str) -> str:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                value = node.body[0].value
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    node.body.pop(0)
    return ast.dump(tree, include_attributes=False)


def main() -> int:
    errors = []
    for name in REQUIRED:
        if not (ROOT / name).is_file():
            errors.append(f"缺少必要文档: {name}")
    if (ROOT / "README.md").is_file() and "README.en.md" not in (ROOT / "README.md").read_text():
        errors.append("中文首页缺少英文入口")
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=True)
    count = 0
    links = 0
    docs = sorted(ROOT.glob("*.md")) + sorted((ROOT / "docs").rglob("*.md"))
    for path in docs:
        source = path.read_text(encoding="utf-8")
        for block in MERMAID.findall(source):
            count += 1
            (output / f"{count:03}.mmd").write_text(block, encoding="utf-8")
        in_fence = False
        for line in source.splitlines():
            if FENCE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for target in LINK.findall(line):
                parsed = urlsplit(target)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                links += 1
                resolved = (path.parent / unquote(parsed.path)).resolve()
                if not resolved.is_relative_to(ROOT) or not resolved.exists():
                    errors.append(f"{path.relative_to(ROOT)}: {target}")
    if count == 0:
        errors.append("未发现 Mermaid 图示")
    if os.environ.get("DOCS_PROTECT_BASE"):
        base = os.environ["DOCS_PROTECT_BASE"]
        changed = git("diff", "--name-only", base, "HEAD").splitlines()
        for name in changed:
            if name.startswith("evidence/"):
                errors.append(f"原始证据变化: {name}")
            if name.endswith(".py") and name.startswith(("src/", "tests/", "scripts/")):
                try:
                    old = git("show", f"{base}:{name}")
                    new = (ROOT / name).read_text(encoding="utf-8")
                    if without_docstrings(old) != without_docstrings(new):
                        errors.append(f"Python 非说明语义变化: {name}")
                except (OSError, SyntaxError, subprocess.CalledProcessError) as exc:
                    errors.append(f"无法核验 {name}: {exc}")
    print(f"文档 {len(docs)}；相对文件链接 {links}；Mermaid {count}；错误 {len(errors)}")
    for error in errors:
        print(error, file=sys.stderr)
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())

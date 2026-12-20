"""检查本地文档、同步内核说明中的源码行号，并为便携版生成只读源码页。"""
import ast
from collections import Counter
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt


# 使用正文链接的含义选择定义；移动代码后由语法树更新行号，缺失或重名时停止构建。
SYMBOLS = {
    "完整求解": "simulate", "界面结果更新": "_present_field", "项目字段与校验": "Project",
    "轴向面与存储槽位": "sampling_positions", "像素坐标": "coordinates", "界面参数绑定": "_build_source",
    "q_initial、radius、analytic、output_gaussian": "q_initial", "模式预设": "mode_preset",
    "_center_variance 与 _projected_sigmas": "_center_variance", "_simulate 的角谱及双轴统计": "_simulate",
    "细化焦点": "refine_focus", "扫描": "scan", "收敛": "convergence", "阈值及警告": "Propagation",
    "视野、峰值和曲面抽样": "common_scale", "卡片与双轴显示": "_present_field", "所有二维图表": "PlotCanvas",
    "A/B 观察面选择": "compare_results", "三维强度取样和等值面": "update_mode_volume",
    "传播与包围能量 CSV": "export_result", "导出元数据": "result_metadata", "界面导出": "export_data",
    "原子导出": "write_export_bundle", "设备选择": "select_backend", "预览设置": "preview_project",
    "内存估算": "estimate_memory", "结果体积": "result_storage_bytes", "磁盘映射": "allocate_intensity",
    "预置项目": "preset", "计算结果定义": "Result", "光学参考": "beam_reference", "比较与导出": "compare_reference",
    "单面扩窗": "expand_reference", "独立核验页": "ReferenceView",
}


def application_source_names(root):
    """仓库按 Git 清单收集源码；源码 ZIP 解压后可按随附用途清单重建。"""
    root = Path(root)
    try:
        names = subprocess.check_output(["git", "ls-files", "-z"], cwd=root,
                                        stderr=subprocess.DEVNULL).decode("utf-8").split("\0")
        if "gaussian_lab/__init__.py" not in names:
            raise ValueError("当前目录没有可用的 Git 源码清单")
    except (OSError, subprocess.SubprocessError, ValueError):
        rows = json.loads((root / "docs/file-inventory.json").read_text(encoding="utf-8"))
        names = [row["path"] for row in rows]
    return sorted(set(filter(None, names)))


def refresh_source_links(root, text):
    """只调整显式指向源码行号的链接，其余内容保持原样。"""
    definitions = {}

    def locate(match):
        label, source = match.groups()
        if source not in definitions:
            tree = ast.parse((root/source).read_text(encoding="utf8"))
            definitions[source] = [(n.name,n.lineno) for n in ast.walk(tree)
                                   if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
        name = SYMBOLS.get(label,label)
        hits = [line for key,line in definitions[source] if key == name]
        if len(hits) != 1:
            raise ValueError(f"无法唯一定位 {source} 中的 {name}，请检查链接「{label}」。")
        return f"[{label}](../{source}#L{hits[0]})"

    return re.sub(r"\[([^\]\n]+)\]\(\.\./(gaussian_lab/\w+\.py)#L\d+\)", locate, text)


class _Page(HTMLParser):
    """同时处理普通 HTML 与 Markdown 中直接书写的 HTML 标签。"""

    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "id":
                self.ids.add(value)
            if key in ("src","href") and value and not value.startswith("data:"):
                self.links.append(value)


def _read_page(path, md):
    page = _Page()
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".html":
        page.feed(text)
    else:
        tokens = md.parse(text)
        slugs = Counter()
        for i, token in enumerate(tokens):
            if token.type == "heading_open":
                title = tokens[i+1].content
                slug = re.sub(r"[^\w \-]", "", title.lower()).replace(" ","-")
                page.ids.add(f"{slug}-{slugs[slug]}" if slugs[slug] else slug)
                slugs[slug] += 1
        page.feed(md.renderer.render(tokens,md.options,{}))
    page.close()
    return page


def audit(root):
    """检查根目录与 docs 下的全部 Markdown、网页、本地图像、行号与 JSON，不访问互联网。"""
    root = Path(root).resolve()
    md = MarkdownIt("commonmark",{"html":True}).enable("table")
    pages, issues, counts = {}, [], Counter()
    files = [*root.glob("*.md"), *root.glob("*.html"), *(root/"docs").rglob("*")]
    for path in files:
        if not path.is_file():
            continue
        if path.suffix.lower() in (".md",".html"):
            pages[path] = _read_page(path,md)
            counts["html" if path.suffix.lower() == ".html" else "markdown"] += 1
        elif path.suffix.lower() == ".json":
            json.loads(path.read_text(encoding="utf-8-sig"))
            counts["json"] += 1
    lines = {}
    for path,page in pages.items():
        for url in page.links:
            target = urlsplit(url)
            if target.scheme in ("https","http","mailto") or url.startswith("//"):
                counts["external_links"] += 1
                continue
            counts["local_links"] += 1
            file = (path.parent / unquote(target.path)).resolve() if target.path else path
            fragment = unquote(target.fragment)
            valid = not target.scheme and file.is_relative_to(root) and file.is_file()
            if valid and fragment and file in pages:
                valid = fragment in pages[file].ids
            elif valid and fragment and file.suffix == ".py":
                if file not in lines:
                    lines[file] = len(file.read_text(encoding="utf8").splitlines())
                valid = re.fullmatch(r"L\d+",fragment) and 1 <= int(fragment[1:]) <= lines[file]
            if not valid:
                issues.append(f"{path.relative_to(root)} → {url}")
    if issues:
        raise ValueError(f"发现 {len(issues)} 处无效本地链接\n" + "\n".join(issues))
    return dict(counts)


def _source_page(path, body):
    rows = "\n".join(f'<span id="L{i}">{html.escape(line)}</span>'
                     for i,line in enumerate(body.splitlines(),1))
    title = html.escape(path)
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · GaussianLab</title>
<style>body{{margin:0;color:#193449;background:#f5f8fc}}
header{{display:flex;gap:1em;flex-wrap:wrap;padding:14px 4vw;background:#102d44;color:white}}
header a{{color:#93eee3}}pre{{font:14px/1.65 Consolas,monospace;counter-reset:line}}
span{{display:inline-block;min-width:100%;scroll-margin-top:25vh}}span:target{{background:#ffe8a1}}
span:before{{counter-increment:line;content:counter(line);display:inline-block;text-align:right;
width:4em;padding-right:1em;margin-right:1em;color:#486982;border-right:1px solid #c6d8e4;user-select:none}}
</style><header><a href="../../项目学习手册.html#kernel-calculation">返回内核说明</a>
<strong>{title}</strong>本版源码 · 只读</header><pre>{rows}</pre></html>"""


def stage_source_pages(root, bundle):
    """只读展示清单中显式链接的 Python 文件，只改写发行副本。"""
    docs = bundle/"docs"
    files = json.loads((root/"docs/file-inventory.json").read_text(encoding="utf8"))
    allowed = {row["path"] for row in files if not row.get("optional_local")}
    generated = set()

    def replace(match):
        prefix, name = match.groups()
        source = root/name
        if name not in allowed or not source.resolve().is_relative_to(root.resolve()) or not source.is_file():
            raise ValueError(f"拒绝复制未登记或越界的源码 {name}")
        if name not in generated:
            page = docs/"source"/(name+".html")
            page.parent.mkdir(parents=True,exist_ok=True)
            page.write_text(_source_page(name,source.read_text(encoding="utf8")),encoding="utf8")
            generated.add(name)
        return f"{prefix}source/{name}.html"

    link = re.compile(r'(\]\(|href=")\.\./((?:gaussian_lab|scripts|tests)/\w+\.py)(?=[#)"])')
    for page in [*docs.glob("*.md"), *docs.glob("*.html")]:
        before = page.read_text(encoding="utf8")
        after = link.sub(replace,before)
        if before != after:
            page.write_text(after,encoding="utf8")
    return len(generated)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    kernel = (root/"docs/软件内核计算说明.md").read_text(encoding="utf8")
    if kernel != refresh_source_links(root,kernel):
        raise SystemExit("内核说明的源码行号已变化，请先运行 scripts/build_handbook.py。")
    print(json.dumps(audit(root),ensure_ascii=False))

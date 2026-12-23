"""校验手册中的源码定位、全库本地链接和便携版离线阅读。"""
import json
from pathlib import Path
import shutil

import pytest

from scripts.check_docs import audit, refresh_source_links, stage_source_pages
from scripts.prepare_release import ROOT, TAG, portable_document


def test_complete_doc_audit_and_stable_source_targets():
    data = audit(ROOT)
    assert data["markdown"] >= 130 and data["html"] >= 1
    assert data["local_links"] >= 400 and data["json"] >= 20
    kernel = (ROOT/"docs/软件内核计算说明.md").read_text(encoding="utf8")
    assert refresh_source_links(ROOT, kernel) == kernel
    assert refresh_source_links(ROOT, kernel.replace("backend.py#L", "backend.py#L0")) == kernel
    assert TAG in kernel and TAG.upper() in kernel


def test_invalid_link_cannot_leave_docs_root_or_skip_anchors(tmp_path):
    docs = tmp_path/"docs"
    docs.mkdir()
    (docs/"说明.md").write_text("[越界](../../README.md)\n\n![图](no.png)\n\n[锚点](手册.html#ghost)",encoding="utf8")
    (docs/"手册.html").write_text('<i id="valid"></i>',encoding="utf8")
    with pytest.raises(ValueError) as err:
        audit(tmp_path)
    for item in ("README.md","no.png","ghost"):
        assert item in str(err.value)


def test_portable_document_links_resolve_without_source_tree(tmp_path):
    bundle = tmp_path/"应用"
    shutil.copytree(ROOT/"docs",bundle/"docs")
    for name in ("README.md","LICENSE"):
        shutil.copy2(ROOT/name,bundle/name)
    for name, target in [("USER_GUIDE","使用说明"),("release-notes","版本说明")]:
        (bundle/(target+".md")).write_text(portable_document(f"{name}-{TAG}.md"),encoding="utf8")
    with pytest.raises(ValueError,match="coupling.py"):
        audit(bundle)
    pages = stage_source_pages(ROOT,bundle)
    assert pages >= 15
    data = audit(bundle)
    assert data["html"] == 1 + pages
    assert not list(bundle.rglob("*.py"))
    page = bundle/"docs/source/gaussian_lab/backend.py.html"
    text = page.read_text(encoding="utf8")
    assert 'id="L1"' in text and "select_backend" in text
    assert "&lt;" in text and "<script>" not in text
    assert "source/gaussian_lab/backend.py.html#L" in (bundle/"docs/项目学习手册.html").read_text(encoding="utf8")
    assert "../gaussian_lab/backend.py#L" in (ROOT/"docs/软件内核计算说明.md").read_text(encoding="utf8")
    assert stage_source_pages(ROOT,bundle) == 0


def test_guard_against_unlisted_source_copy(tmp_path):
    root = tmp_path/"source"
    bundle = tmp_path/"bundle"
    (root/"gaussian_lab").mkdir(parents=True)
    (root/"docs").mkdir()
    (root/"docs/file-inventory.json").write_text(json.dumps([]),encoding="utf8")
    (root/"gaussian_lab/private.py").write_text("pass",encoding="utf8")
    (bundle/"docs").mkdir(parents=True)
    (bundle/"docs/说明.md").write_text("[非交付文件](../gaussian_lab/private.py)",encoding="utf8")
    with pytest.raises(ValueError,match="private.py"):
        stage_source_pages(root,bundle)
    assert not (bundle/"docs/source/gaussian_lab/private.py.html").exists()


def test_offline_version_and_search_do_not_depend_on_a_network():
    """离线手册展示本次操作入口，并提供键盘搜索和无脚本导航。"""
    html = (ROOT/"docs/项目学习手册.html").read_text(encoding="utf8")
    assert TAG.upper() in html and 'id="guide-search"' in html
    assert 'href="#quick-start"' in html and 'id="quick-start"' in html
    assert 'id="kernel-calculation"' in html and "F1" in html
    assert '<script src=' not in html and '<link rel="stylesheet"' not in html
    for name in ("README.md","docs/USER_GUIDE.md","docs/软件内核计算说明.md","docs/项目学习手册.md",
                 "docs/acceleration.md","docs/requirements.md"):
        assert TAG.upper() in (ROOT/name).read_text(encoding="utf8"), name


def test_inventory_keeps_the_full_source_list_without_git(tmp_path,monkeypatch):
    """模拟仅解压应用源码附件，重建时清单应与归档内容一致。"""
    from scripts import build_handbook as book
    from scripts import check_docs as checks

    docs = tmp_path/"docs"
    docs.mkdir()
    names = ["gaussian_lab/__init__.py","scripts/build_handbook.py","docs/项目学习手册.md"]
    (docs/"file-inventory.json").write_text(json.dumps([{"path": name} for name in names]),encoding="utf8")
    (docs/"file-roles.json").write_text(json.dumps({name:"源文件" for name in names}),encoding="utf8")
    monkeypatch.setattr(book,"ROOT",tmp_path)
    monkeypatch.setattr(book,"DOCS",docs)

    def unavailable(*args,**kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(checks.subprocess,"check_output",unavailable)
    rows = book.inventory()
    assert [row["path"] for row in rows] == sorted(names)
    assert checks.application_source_names(tmp_path) == sorted(names)


def test_source_link_errors_identify_the_missing_symbol():
    """避免重命名之后自动跳转到同一行的无关代码。"""
    with pytest.raises(ValueError,match="definitely_missing"):
        refresh_source_links(ROOT,"[definitely_missing](../gaussian_lab/optics.py#L1)")


def test_diagnostic_sections_and_all_fifth_generation_guides_are_embedded():
    """独立分享网页仍可从七个稳定入口继续查阅第五代分版操作指南。"""
    import base64
    import re

    html = (ROOT/"docs/项目学习手册.html").read_text(encoding="utf8")
    for topic,title in (("sampling","采样与焦面"),("power","元件与能量"),("convergence","加密对照"),
                        ("aperture","圆孔试算"),("coupling","单模耦合"),("alignment","二维对准"),
                        ("reference","独立核验")):
        anchor = "diagnose-"+topic
        assert html.count(f'id="{anchor}"')==1
        assert f'href="#{anchor}">{title}</a>' in html
        assert f'<h4 id="{anchor}">{title}</h4>' in html
    assert not re.search(r'href="USER_GUIDE-v5\.',html)
    latest = "edition-" + TAG[1:].replace(".", "-")
    assert re.search(r'<h3 id="(edition-[\d-]+)">',html)[1] == latest
    for guide in (ROOT/"docs").glob("USER_GUIDE-v5.*.md"):
        slug = "edition-"+guide.stem.split("-v")[1].replace(".","-")
        assert html.count(f'id="{slug}"')==1
        assert f'href="#{slug}"' in html
    for name in ("aperture","alignment"):
        image = (ROOT/f"docs/assets/diagnostic-{name}.png").read_bytes()
        assert html.count(base64.b64encode(image).decode("ascii"))==1
    assert '<dialog' in html and "showModal" in html and "img.alt" in html


def test_curve_controls_and_3d_reading_examples_are_available_in_portable_guide():
    """操作图须与内嵌图一致，便携版能找到环境、正视与曲线恢复的实际步骤。"""
    import base64
    from PIL import Image

    docs = ROOT/"docs"
    guide = (docs/"USER_GUIDE.md").read_text(encoding="utf8")
    offline = (docs/"项目学习手册.html").read_text(encoding="utf8")
    for word in ("只看","全部显示","明亮实验台","暗场实验台","简洁背景","返回光路","全程同标尺"):
        assert word in guide and word in offline
    for name in ("workspace-v5","curve-controls","bench-night","observer-front"):
        pic = docs/"assets"/(name+".png")
        with Image.open(pic) as image:
            image.verify()
        assert f"(assets/{pic.name})" in guide
        assert offline.count(base64.b64encode(pic.read_bytes()).decode("ascii"))==1
    assert "A/B 的四个子图" not in guide
    gpu = docs / "assets/cuda-settings.png"
    with Image.open(gpu) as image:
        image.verify()
    assert "(assets/cuda-settings.png)" in (docs / "USER_GUIDE-v5.0.21.md").read_text(encoding="utf8")
    assert offline.count(base64.b64encode(gpu.read_bytes()).decode("ascii")) == 1

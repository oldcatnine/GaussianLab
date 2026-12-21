"""目录权限错误不能造成重复卡顿，名称冲突只允许有限重试。"""
import os
from pathlib import Path
import tempfile

import pytest

from gaussian_lab import backend, model, storage


@pytest.mark.parametrize("kind", ["project", "image", "bundle", "disk", "runtime", "repair"])
def test_permission_denied_returns_once_without_touching_outputs(kind, tmp_path, monkeypatch):
    """模拟 Windows 报父目录可写，但拒绝创建子目录的情况。"""
    dst = tmp_path / "既有内容"
    dst.write_bytes(b"before")
    calls = []
    project = model.Project(storage_mode="disk")
    source = tmp_path / "runtime"
    source.mkdir()
    (source / "RUNTIME-MANIFEST.json").write_text('{"files": []}', encoding="utf8")
    original = os.mkdir

    def deny(path, *args, **kwargs):
        if Path(path).parent == tmp_path:
            calls.append(path)
            if len(calls) > 3:
                raise AssertionError("发生了重复的权限失败")
            raise PermissionError("此处拒绝新建")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(os, "mkdir", deny)
    monkeypatch.setattr(os, "access", lambda *args, **kwargs: True)
    with pytest.raises(PermissionError):
        if kind == "project":
            model.save_project(project, dst)
        elif kind == "image":
            with storage.stage_image(dst):
                pytest.fail("不应进入图片写入")
        elif kind == "bundle":
            storage.write_export_bundle([dst], lambda *_: pytest.fail("不应进入数据写入"))
        elif kind == "disk":
            storage.allocate_intensity(project)
        elif kind == "runtime":
            backend.bundled_runtime(source, tmp_path)
        else:
            backend._restore_missing_runtime_files(source, tmp_path / "field", [{"path": "missing"}])
    assert len(calls) == 1
    assert dst.read_bytes() == b"before"
    assert set(tmp_path.iterdir()) == {source, dst}


def test_collision_is_bounded_and_existing_directory_survives(tmp_path, monkeypatch):
    from gaussian_lab import temporary
    names = []
    def collide(path, *args, **kwargs):
        names.append(str(path))
        raise FileExistsError("重名")
    monkeypatch.setattr(os, "mkdir", collide)
    with pytest.raises(FileExistsError):
        temporary.reserve_directory(prefix="field-", dir=tmp_path)
    assert 1 < len(names) <= 16 and len(set(names)) == len(names)


def test_moved_temporary_directory_does_not_remove_another_owners_files(tmp_path):
    from gaussian_lab.temporary import ScratchDirectory
    dest = tmp_path / "缓存"
    with ScratchDirectory(prefix="case-", dir=tmp_path) as stage:
        (stage / "valid").write_bytes(b"complete")
        stage.rename(dest)
        stage.mkdir()
        (stage / "other").write_bytes(b"unrelated")
    assert (stage / "other").read_bytes() == b"unrelated"
    assert (dest / "valid").read_bytes() == b"complete"

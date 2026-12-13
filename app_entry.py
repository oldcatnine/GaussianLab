"""冻结打包入口；发行程序使用随附运行库，不依赖系统 Python。"""
import os
from pathlib import Path
import sys
import traceback

os.environ.setdefault("QT_API", "pyside6")


def _smoke(output):
    """先打开验收日志，即使界面模块尚未导入也能追踪启动进度。"""
    import faulthandler
    import time

    output.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with (output / "smoke-trace.log").open("w", encoding="utf-8") as log:
        def stage(message):
            print(f"{time.monotonic()-start:8.3f} s  {message}", file=log, flush=True)

        stage("进入验收，导入计算与界面模块")
        frozen = bool(getattr(sys, "frozen", False))
        # 仅在一次性冻结验收进程启用，不影响常规窗口和测试框架的故障处理。
        if frozen:
            faulthandler.enable(file=log)
            faulthandler.dump_traceback_later(90, repeat=True, file=log)
        try:
            from gaussian_lab.release_smoke import run
            return run(output, stage)
        except Exception:
            traceback.print_exc(file=log)
            raise
        finally:
            if frozen:
                faulthandler.cancel_dump_traceback_later()
                faulthandler.disable()


def main():
    if sys.argv[1:] == ["--render-plot"]:
        from gaussian_lab.export_worker import render_main
        return render_main()
    if "--smoke-test" in sys.argv:
        index = sys.argv.index("--smoke-test")
        if index + 1 >= len(sys.argv):
            raise ValueError("--smoke-test 必须指定输出目录")
        return _smoke(Path(sys.argv[index + 1]))
    from gaussian_lab.gui import main as gui_main
    return gui_main()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        # 批处理失败时不要尝试弹窗或写入用户日志目录，防止次生异常阻塞调用方。
        if "--smoke-test" in sys.argv or "--render-plot" in sys.argv:
            if sys.stderr is not None:
                traceback.print_exc()
            sys.exit(1)
        details = traceback.format_exc()
        try:
            log_dir = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GaussianLab" / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            log = log_dir / "startup-error.txt"
            log.write_text(details, encoding="utf-8")
            message = f"程序启动失败。错误记录已保存到 {log}"
        except (OSError, RuntimeError):
            message = "程序启动失败，未能写入日志。\n" + details.strip().splitlines()[-1][:300]
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance() or QApplication([])
            QMessageBox.critical(None, "GaussianLab 启动失败", message)
        except Exception:
            if sys.stderr is not None:
                print(message, file=sys.stderr)
        finally:
            sys.exit(1)

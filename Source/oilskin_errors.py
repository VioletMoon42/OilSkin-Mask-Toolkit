"""Record an unexpected error in a file the user can send, and show where it is."""
from datetime import datetime
import platform
import sys
import traceback

from oilskin_i18n import __version__, _preference_path, tr


LIMIT = 200_000


def log_path():
    return _preference_path().with_name("error.log")


def _library(name):
    module = sys.modules.get(name)
    return getattr(module, "__version__", "not loaded")


def record(kind, error, trace):
    """Append one report. Return its path, or None if the folder cannot be written."""
    lines = [
        f"==== {datetime.now().isoformat(timespec='seconds')}",
        f"OilSkin Mask Toolkit {__version__} | Python {sys.version.split()[0]} | {platform.platform()}",
        f"Pillow {_library('PIL')} | numpy {_library('numpy')} | args {sys.argv[1:]}",
        "".join(traceback.format_exception(kind, error, trace)),
    ]
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        earlier = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        path.write_text((earlier + "\n".join(lines) + "\n")[-LIMIT:], encoding="utf-8")
        return path
    except OSError:
        return None


def describe(error, path):
    summary = f"{type(error).__name__}: {error}"
    if path is None:
        return tr("예상하지 못한 오류가 발생했습니다. 파일은 바뀌지 않았을 수 있으니 INI를 다시 열어 확인하세요.\n\n{error}",
                  error=summary)
    return tr("예상하지 못한 오류가 발생했습니다. 파일은 바뀌지 않았을 수 있으니 INI를 다시 열어 확인하세요.\n\n{error}\n\n"
              "오류 기록 파일\n{path}\n\n제작자에게 문의할 때 이 파일을 함께 보내 주세요.", error=summary, path=path)


def install(window):
    """Route errors from this window's buttons and events to the report dialog."""
    root = window._root()
    if getattr(root, "_oilskin_errors", False):
        return
    root._oilskin_errors = True

    def report(kind, error, trace):
        text = describe(error, record(kind, error, trace))
        print(text, file=sys.stderr)
        try:
            from tkinter import messagebox
            messagebox.showerror(tr("OilSkin 마스크 툴킷"), text, parent=root)
        except Exception:
            pass

    root.report_callback_exception = report

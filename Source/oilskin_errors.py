"""Errors for the user: the next step for an expected one, and for an unexpected one a report file
the user can send."""
from datetime import datetime
import platform
import sys
import traceback

from oilskin_i18n import ENGLISH, Message, __version__, _preference_path, texture_error_text, tr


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


# Engine messages (English, from raise sites in the other modules) by how they begin, and the next
# step to show for them. tests check that every prefix still begins a message some module raises.
_HINTS = (
    (("File is read-only",), "파일이 읽기 전용이라 바꿀 수 없습니다. 파일 속성에서 ‘읽기 전용’을 끈 뒤 다시 시도하세요."),
    (("INI has later edits",), "설치 뒤 INI가 수정됐습니다. 현재 INI를 따로 복사하고 적용 전 백업과 비교하세요."),
    (("Could not separate the OilSkin lines",),
     "툴킷이 넣은 줄을 가려낼 수 없어 INI를 그대로 두었습니다. 같은 폴더의 적용 전 백업(.bak)과 비교해 직접 복구하세요."),
    (("Backup missing or changed", "Backup changed while reading"),
     "백업 파일을 확인할 수 없습니다. 현재 INI를 보관하고 이 설치의 원본 백업을 확인하세요."),
    (("Invalid OilSkin record", "Invalid OilSkin normal record", "Managed DDS", "Active installation is missing"),
     "설치 기록이나 DDS를 확인할 수 없습니다. 현재 모드 폴더를 따로 복사한 뒤 설치 당시 파일과 비교하세요."),
    (("Different OilSkin installation", "A different normal-detail installation", "Undo the newer normal-detail installation",
      "Finish or undo the earlier mask installation"), "기존 설치가 있습니다. 같은 INI를 열고 ‘이 INI 복구…’로 마지막 작업부터 되돌리세요."),
    (("Source changed since preview", "Enabled INIs in this mod changed", "The mod changed since preview",
      "INI changed since", "INI changed while", "File changed before replacement", "The normal preview used a different INI"),
     "미리보기 뒤 입력 파일이 바뀌었습니다. INI를 다시 열고 부위를 선택한 뒤 ‘변경 미리보기’를 누르세요."),
    (("Use a plain DDS filename",), "폴더 경로 없이 확장자가 .dds인 파일 이름을 입력하세요."),
    (("Shine + skin detail cannot add a mask",), "다른 텍스처에 광택을 더할 때는 먼저 ‘광택만’으로 적용한 뒤 잔결 노말을 따로 적용하세요."),
    (("Generated normal filename is already in use",), "같은 이름의 잔결 DDS가 있습니다. 현재 파일을 따로 보관하고 이전 설치의 복구 여부를 확인하세요."),
    (("The supplied DDS must have nonzero", "Select a non-empty skin area", "피부를 선택한 마스크가 필요", "The skin mask has no coverage"),
     "마스크에 선택된 피부가 없습니다. 편집기에서 피부를 추가하거나 흰색 피부 영역이 있는 DDS를 고르세요."),
    (("Choose a DDS texture", "Choose a single 2D mask", "Incomplete DDS header", "Invalid BC7 mask",
      "BC7 mask data does not match", "Invalid BC4 mask", "BC4 mask data does not match",
      "Incomplete BC4 mask", "Incomplete BGRA mask"),
     "마스크 DDS를 읽을 수 없습니다. ‘기존 DDS 사용’에서 2D 피부 마스크를 다시 고르거나 ‘직접 편집’으로 만드세요."),
)


def install_warning(title, error):
    """Return a translatable next step and just the context needed to locate the problem."""
    detail = error.args[0] if len(error.args) == 1 and isinstance(error.args[0], str) else str(error)
    if isinstance(error, PermissionError):
        return "파일을 읽거나 저장할 수 없습니다. 파일을 사용 중인 편집기를 닫고 폴더 권한을 확인하세요.", error.filename or ""
    if isinstance(error, FileNotFoundError):
        return "파일을 찾지 못했습니다. INI와 DDS가 있는 폴더를 확인한 뒤 다시 여세요.", error.filename or ""
    if isinstance(detail, Message) or detail in ENGLISH:
        return detail, ""
    if "BC7 textures for the game" in detail:
        return "가로와 세로가 모두 4의 배수인 DDS를 선택한 뒤 다시 미리 보세요.", texture_error_text(detail)
    if detail.startswith(("모드에서 이미 사용 중인 키", "This mod already uses that key")):
        section = detail.partition(" (")[2].removesuffix(")")
        return "이 단축키를 이미 쓰고 있습니다. ‘2 마스크’의 ‘원본 ↔ 잔결 전환 키’에 다른 키를 입력하세요.", section
    if detail.startswith("Another DDS exists at "):
        filename = detail.removeprefix("Another DDS exists at ").removesuffix(". Choose a different mask filename or undo the prior install.")
        return "같은 이름의 다른 DDS가 있습니다. 설치할 DDS 이름을 바꾸세요.", filename
    if detail.startswith("Another OilSkin install or undo is using "):
        filename = detail.removeprefix("Another OilSkin install or undo is using ").removesuffix(". Retry when it finishes.")
        return "다른 적용 또는 복구 작업이 이 파일을 사용 중입니다. 그 작업이 끝난 뒤 다시 시도하세요.", filename
    # Engine errors with a file location put it after ': '. Keep the path as supplied.
    location = detail.partition(": ")[2]
    if detail.startswith("DDS exists with different contents"):
        if title == "복구 중단":
            return "설치 뒤 DDS 내용이 달라졌습니다. 현재 DDS를 따로 복사하고 설치 당시 DDS와 비교하세요.", location
        return "출력할 DDS와 같은 이름의 다른 파일이 있습니다. 현재 파일을 보관하고 출력 이름과 설치 기록을 확인하세요.", location
    for prefixes, hint in _HINTS:
        if detail.startswith(prefixes):
            return hint, location
    if title == "복구 중단":
        hint = "현재 INI와 백업을 함께 보관하고 아래 내용을 확인하세요."
    elif title == "마스크 편집":
        hint = "텍스처 경로와 형식을 확인한 뒤 마스크 편집기를 다시 여세요."
    else:
        hint = "아래 내용을 확인하고 해당 설정을 고친 뒤 ‘변경 미리보기’를 다시 누르세요."
    return hint, tr(detail)

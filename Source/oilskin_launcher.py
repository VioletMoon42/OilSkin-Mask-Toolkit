"""Startup checks and desktop argument handling for the two source entry points."""
import os
from pathlib import Path
import sys


def notify(text, graphical, *, error=True, title="OilSkin Mask Toolkit"):
    stream = sys.stderr if error else sys.stdout
    if stream is not None:
        print(text, file=stream)
    # Tk itself might be the missing dependency. Use Windows' own message box.
    if graphical and sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, title, 0x10 if error else 0x40)


def install_packages(python, ask, run):
    """After the user agrees, let pip install the two libraries in its own console window."""
    if not ask():
        return False
    return run([str(python), "-m", "pip", "install", "Pillow", "numpy"]) == 0


def _ask_windows(text, title):
    import ctypes
    return ctypes.windll.user32.MessageBoxW(None, text, title, 0x24) == 6  # Yes / No question


def _run_console(command):
    import subprocess
    return subprocess.run(command, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0)).returncode


def launch(mode):
    args = sys.argv[1:]
    single_path = len(args) == 1 and not args[0].startswith("-")
    if mode == "mask" and args[:1] in (["editor"], ["draws"], ["install"]):
        single_path = False
    graphical = not args or single_path or args == ["editor"] or "--gui" in args
    source = Path(__file__).resolve().parent

    sys.path.insert(0, str(source))
    try:
        from oilskin_i18n import tr
    except ModuleNotFoundError:
        notify("툴킷 폴더 전체를 다시 받으세요.\nDownload the entire toolkit folder, including Source.", graphical)
        raise SystemExit(2)

    def stop(text):
        notify(text, graphical, title=tr("OilSkin 마스크 툴킷"))
        raise SystemExit(2)

    if sys.version_info < (3, 12):
        stop(tr("Python 3.12 이상으로 실행하세요. 현재 Python: {version}", version=sys.version.split()[0]))
    try:
        import tkinter
    except (ImportError, OSError):
        stop(tr("Windows용 Python 설치 프로그램의 수정 메뉴에서 Tcl/Tk를 설치한 뒤 다시 여세요."))
    try:
        from PIL import Image
        import numpy
    except (ImportError, OSError) as exc:
        python = Path(sys.executable)
        if python.name.lower() == "pythonw.exe":
            python = python.with_name("python.exe")
        manual = tr('명령 프롬프트에서 다음 명령을 실행한 뒤 다시 여세요.\n\n"{python}" -m pip install Pillow numpy\n\n{error}',
                    python=python, error=exc)
        if not (graphical and sys.platform == "win32"):
            stop(manual)
        question = tr("이 툴킷에는 Pillow와 numpy가 필요합니다.\n지금 이 Python에 설치할까요? 인터넷 연결이 필요하고 1~2분 걸립니다.\n\n{python}",
                      python=python)
        try:
            installed = install_packages(python, lambda: _ask_windows(question, tr("OilSkin 마스크 툴킷")), _run_console)
        except OSError:
            installed = False
        if not installed:
            stop(manual)
        import importlib
        importlib.invalidate_caches()
        try:
            from PIL import Image
            import numpy
        except (ImportError, OSError):
            notify(tr("설치를 마쳤습니다. 툴킷을 다시 여세요."), graphical, error=False, title=tr("OilSkin 마스크 툴킷"))
            raise SystemExit(0)

    if single_path:
        target = Path(args[0]).resolve()
        suffix = ".ini" if mode == "install" else ".dds"
        if not (target.is_dir() or (target.is_file() and target.suffix.lower() == suffix)):
            stop(tr("캐릭터 모드 폴더 또는 {suffix} 파일을 선택하세요.\n{target}", suffix=suffix, target=target))
        args = [str(target)]
    # Explorer's launch directory varies. For desktop drops, use the same output
    # location as the original launchers. CLI options keep the caller's directory.
    if not args or single_path:
        os.chdir(source.parent)
    try:
        if mode == "install":
            from oilskin_mod_install import main
            main([*args, "--gui"] if not args or single_path else args)
        else:
            from create_oilskin_body_mask import main
            sys.argv[1:] = args or ["editor"]
            output = source.parent / "OilSkin_Body_Mask.dds"
            auto_output = single_path and target.is_dir() and not output.exists()
            main(raise_missing=graphical)
            if auto_output and output.is_file():
                notify(tr("마스크 저장 완료\n{output}", output=output), graphical, error=False, title=tr("OilSkin 마스크 툴킷"))
    except ModuleNotFoundError as exc:
        stop(tr("구성 요소를 찾을 수 없습니다: {name}\n나히다에서 툴킷 폴더 전체를 다시 받아 두 실행 파일과 Source 폴더를 함께 두세요.", name=exc.name))
    except tkinter.TclError as exc:
        stop(tr("도구 창을 열 수 없습니다. Tcl/Tk 설치와 Windows 바탕화면 환경을 확인하세요.\n{error}", error=exc))
    except Exception as exc:
        from oilskin_errors import describe, record
        stop(describe(exc, record(type(exc), exc, exc.__traceback__)))

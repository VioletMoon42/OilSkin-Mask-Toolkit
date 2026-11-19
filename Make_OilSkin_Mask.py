"""Open the OilSkin DDS editor, or pass a texture, mod folder or mask command."""
import sys

sys.dont_write_bytecode = True

if __name__ == "__main__":
    try:
        from Source.oilskin_launcher import launch
    except ModuleNotFoundError as exc:
        if exc.name not in ("Source", "Source.oilskin_launcher"):
            raise
        help_text = ("Source 폴더를 찾을 수 없습니다. 나히다에서 툴킷 폴더 전체를 받고 압축을 푸세요.\n"
                     "Missing Source folder or launcher. Download and extract the entire toolkit from Nahida.")
        if sys.platform == "win32" and not any(arg.startswith("-") for arg in sys.argv[1:]):
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, help_text, "OilSkin Mask Toolkit", 0x10)
        sys.exit(help_text)
    launch("mask")

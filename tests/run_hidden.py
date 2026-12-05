"""Run the tests on a hidden Windows desktop so no test window shows up or takes focus.

    python tests/run_hidden.py            (same as: python -m unittest discover tests)
    python tests/run_hidden.py -k undo    (extra arguments go to unittest)

Tk still maps its windows there, so checks like winfo_ismapped behave as on screen.
Elsewhere than Windows this simply runs the tests (on Linux use xvfb-run for a hidden display).
"""
import os
import sys
import unittest


def hide():
    """Move this thread to a new, never-shown desktop. Must run before any window exists."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.CreateDesktopW.restype = wintypes.HANDLE
    user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p,
                                      wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
    desktop = user32.CreateDesktopW(f"oilskin-tests-{os.getpid()}", None, None, 0, 0x10000000, None)  # GENERIC_ALL
    if not desktop or not user32.SetThreadDesktop(desktop):
        raise ctypes.WinError(ctypes.get_last_error())
    return desktop


if __name__ == "__main__":
    if os.name == "nt":
        hide()
    tests = os.path.dirname(os.path.abspath(__file__))
    unittest.main(module=None, argv=[sys.argv[0], "discover", "-s", tests, *sys.argv[1:]])

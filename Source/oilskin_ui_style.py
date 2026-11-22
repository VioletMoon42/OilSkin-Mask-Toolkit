"""Shared desktop styling and live language bindings for the OilSkin windows."""
import tkinter as tk
from tkinter import ttk
from weakref import WeakSet

import oilskin_i18n as i18n


class TranslatedVar(tk.StringVar):
    """Keep the original message and arguments when the display language changes."""
    def set(self, key, **fields):
        self.key, self.fields = key, fields
        self.refresh()

    def refresh(self):
        super().set(i18n.tr(self.key, **self.fields))


class WindowLanguage:
    windows = WeakSet()

    def __init__(self, window):
        self.window = window
        self.variables = []
        self.refresh_controls = None

    def var(self, key="", **fields):
        value = TranslatedVar(self.window)
        value.set(key, **fields)
        self.variables.append(value)
        return value

    def button(self, parent):
        self.switch = ttk.Button(parent, width=8, command=self.toggle)
        return self.switch

    def ready(self, refresh_controls):
        self.refresh_controls = refresh_controls
        self.windows.add(self)
        self.window.bind("<Destroy>", self._on_destroy, add="+")
        self.refresh()

    def _on_destroy(self, event):
        if event.widget is self.window:
            self.windows.discard(self)

    def toggle(self):
        i18n.set_language(i18n.LANGUAGES[(i18n.LANGUAGES.index(i18n.language) + 1) % len(i18n.LANGUAGES)])
        for ui in tuple(self.windows):
            ui.refresh()

    def refresh(self):
        for value in self.variables:
            value.refresh()
        if hasattr(self, "switch"):
            # The button names the language that the next press switches to.
            self.switch.configure(text={"ko": "English", "en": "中文", "zh": "한국어"}[i18n.language])
        self.refresh_controls()


def configure_window(window, width, height, minimum=(700, 490)):
    from oilskin_errors import install
    install(window)
    sw, sh = window.winfo_screenwidth(), window.winfo_screenheight()
    width, height = min(width, sw - 40), min(height, sh - 90)
    window.geometry(f"{width}x{height}")
    window.minsize(min(minimum[0], width), min(minimum[1], height))
    style = ttk.Style(window)
    if style.theme_use() != "clam":
        style.theme_use("clam")
    bg, surface, ink, accent = "#f1f4f2", "#ffffff", "#203733", "#176c58"
    style.configure(".", font=("Malgun Gothic", 10), background=bg, foreground=ink)
    style.configure("TFrame", background=bg)
    style.configure("TLabel", background=bg)
    style.configure("Hint.TLabel", foreground="#50635f")
    style.configure("Section.TLabel", font=("Malgun Gothic", 14, "bold"))
    style.configure("Count.TLabel", foreground=accent, font=("Malgun Gothic", 10, "bold"))
    style.configure("Header.TFrame", background="#173b34")
    style.configure("Header.TLabel", background="#173b34", foreground="#ffffff",
                    font=("Malgun Gothic", 17, "bold"))
    style.configure("HeaderHint.TLabel", background="#173b34", foreground="#c2e4d8")
    style.configure("TButton", padding=(9, 5), background="#ffffff", foreground=ink,
                    bordercolor="#b9c9c3", lightcolor="#ffffff", darkcolor="#ffffff", relief="flat")
    style.map("TButton", background=[("disabled", "#eef1ef"), ("pressed", "#dce8e2"), ("active", "#eaf3ee")],
              foreground=[("disabled", "#687a74")])
    style.configure("Surface.TFrame", background=surface)
    style.configure("Toolbar.TFrame", background=surface)
    style.configure("Surface.TLabel", background=surface)
    style.configure("SurfaceHint.TLabel", background=surface, foreground="#50635f")
    style.configure("SurfaceTitle.TLabel", background=surface, font=("Malgun Gothic", 11, "bold"))
    for control in ("Surface.TCheckbutton", "Surface.TRadiobutton"):
        style.configure(control, background=surface)
        style.map(control, background=[("active", "#e6f2eb")])
    style.configure("Dark.TLabel", background="#173b34", foreground="#c2e4d8")
    style.configure("Quiet.TButton", background=bg, bordercolor=bg, lightcolor=bg, darkcolor=bg)
    style.configure("Selected.Toolbutton", anchor="center", padding=(8, 7), relief="flat",
                    background="#e5eee9", foreground=ink, bordercolor="#bbc9c3", font=("Malgun Gothic",10))
    style.map("Selected.Toolbutton", background=[("selected", "#cbe8da"), ("active", "#e6f2eb")],
              foreground=[("selected","#103e32")], bordercolor=[("selected","#42836e")])
    # Texture cards on tab 1: a square picture over the name, parts and tag.
    style.configure("Texture.Selected.Toolbutton", padding=(6, 6), justify="center")
    for name, selected in (("AddAction.Toolbutton", "#14634c"), ("EraseAction.Toolbutton", "#88384c")):
        style.configure(name, anchor="center", font=("Malgun Gothic", 10, "bold"), padding=(5, 5),
                        relief="solid", borderwidth=1, bordercolor="#a5b8ae", background="#f3f6f4",
                        foreground="#233b33", focuscolor="#233b33", focusthickness=1)
        style.map(name, background=[("selected", selected), ("active", "#e1eae4")],
                  bordercolor=[("selected", selected)], foreground=[("selected", "#ffffff")],
                  focuscolor=[("selected", "#ffffff")])
    style.configure("Primary.TButton", font=("Malgun Gothic", 10, "bold"), padding=(14, 6),
                    background=accent, foreground="white", bordercolor=accent, lightcolor=accent, darkcolor=accent)
    style.map("Primary.TButton", background=[("disabled", "#dbe4e0"), ("pressed", "#124838"),
              ("active", "#247d65")], foreground=[("disabled", "#53665f")])
    style.configure("TNotebook", background=bg, borderwidth=0, tabmargins=(0,0,0,0))
    style.configure("TNotebook.Tab", padding=(15, 6), background="#e4ebe7", borderwidth=0)
    style.map("TNotebook.Tab", background=[("selected", "#cce7da")],
              foreground=[("selected", "#143e34"), ("disabled", "#66746e")])
    style.configure("Treeview", background="#ffffff", fieldbackground="#ffffff",
                    rowheight=max(26, int(20 * float(window.tk.call("tk", "scaling")))))
    style.map("Treeview", background=[("selected", "#d5ece2")], foreground=[("selected", ink)])
    style.configure("Treeview.Heading", font=("Malgun Gothic", 9, "bold"), padding=(4, 4),
                    background="#e6eeea", foreground=ink)
    window.configure(background=bg)


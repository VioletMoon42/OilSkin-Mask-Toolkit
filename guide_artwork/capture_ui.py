"""Photograph the real toolkit windows for the illustrated guide.

    python capture_ui.py <toolkit folder> [--languages ko en zh] [--output <folder>]

The windows appear on screen for a moment each. The practice mod is copied to a
temporary folder first, so applying and restoring in it leaves every real file alone.
Run make_practice.py once before this.
"""
import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
FOLDER = {"ko": "KO", "en": "EN", "zh": "ZH-CN"}
INSTALLER, EDITOR = (980, 760), (1120, 770)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("toolkit", type=Path)
    parser.add_argument("--languages", nargs="+", default=["ko", "en", "zh"], choices=sorted(FOLDER))
    parser.add_argument("--output", type=Path, default=HERE / "captures33")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str((args.toolkit / "Source").resolve()))
    practice = HERE / "practice" / "neutral"
    if not (practice / "Mods" / "Practice" / "Practice.ini").is_file():
        sys.exit("Run practice/make_practice.py first.")
    with tempfile.TemporaryDirectory() as temporary:
        import oilskin_i18n
        # Keep the person's own language choice and error log out of this run.
        with mock.patch.object(oilskin_i18n, "_preference_path", return_value=Path(temporary) / "language.txt"):
            for language in args.languages:
                work = Path(temporary) / language
                shutil.copytree(practice, work)
                oilskin_i18n.language = language
                target = args.output / FOLDER[language]
                target.mkdir(parents=True, exist_ok=True)
                regions = {}
                installer(work / "Mods" / "Practice", target, regions)
                outline = json.loads((work / "hand_outline.json").read_text(encoding="utf8"))
                editor(work / "Mods" / "Practice", outline, target)
                multi_texture(work / "Mods" / "Practice", outline, target, regions)
                (target / "regions.json").write_text(json.dumps(regions), encoding="utf8")
                print(language, "->", target, sorted(p.name for p in target.glob("*.png")))


def settle(window, seconds=0.35):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        window.update()
        time.sleep(0.02)


def box(window, widget):
    x, y = widget.winfo_rootx() - window.winfo_rootx(), widget.winfo_rooty() - window.winfo_rooty()
    return x, y, x + widget.winfo_width(), y + widget.winfo_height()


def grab(window, path, widget=None):
    from PIL import ImageGrab
    settle(window)
    left, top = window.winfo_rootx(), window.winfo_rooty()
    x0, y0, x1, y1 = box(window, widget) if widget is not None else (0, 0, window.winfo_width(), window.winfo_height())
    ImageGrab.grab(bbox=(left + x0, top + y0, left + x1, top + y1)).save(path)


def marks(window, *widgets):
    width, height = window.winfo_width(), window.winfo_height()
    return [[x0 / width, y0 / height, x1 / width, y1 / height] for x0, y0, x1, y1 in (box(window, w) for w in widgets)]


def refuse(*args, **_):
    raise RuntimeError("Unexpected dialog while capturing: " + " | ".join(map(str, args[:2])))


def place(window, size):
    window.geometry(f"{size[0]}x{size[1]}+60+40")
    window.attributes("-topmost", True)
    window.lift()
    settle(window, 0.6)


SLOT_NAME = {"ko": "연습 캐릭터", "en": "Practice character", "zh": "练习角色"}


def character_slot(window, app, mod, regions):
    """Tab 1 with an INI connected by hand: the name to show in the panel and Add character slot.

    The practice INI gets one hand-written OilSkin call around the Hands draw, then everything
    the button wrote is taken back so the next pictures start from the clean practice mod.
    """
    import re
    import oilskin_i18n

    ini = mod / "Practice.ini"
    clean = ini.read_bytes()
    text = clean.decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    hands = "drawindexed = 1266, 1110, 0"
    assert text.count(hands) == 1
    ini.write_bytes(text.replace(hands, nl.join((r"run = CommandList\KatFXMatcap\OilSkin", hands,
                                                  r"run = CommandList\KatFXMatcap\Clear"))).encode("utf-8"))
    app.load_draws()
    app.panel_name.set(SLOT_NAME[oilskin_i18n.language])
    entry = app.slot_button.master.grid_slaves(row=2, column=1)[0]
    grab(window, app.target_capture_dir / "slot.png")
    regions["slot"] = marks(window, app.open_ini_button, entry, app.slot_button)
    app.add_slot()
    grab(window, app.target_capture_dir / "slot_added.png")
    from tkinter import ttk
    note = next(w for w in window.winfo_children()
                if isinstance(w, ttk.Label) and str(w.cget("textvariable")) == str(app.message))
    grab(window, app.target_capture_dir / "slot_message.png", note)
    ini.write_bytes(clean)
    for leftover in [*mod.glob("OilSkin_Name_*.dds"), *mod.glob("Practice.ini.pre-oilskin-slot*.bak")]:
        leftover.unlink()
    app.load_draws()


def installer(mod, target, regions):
    import tkinter as tk
    from tkinter import messagebox
    import oilskin_install_ui as ui

    window = tk.Tk()
    with mock.patch.object(messagebox, "showerror", refuse), mock.patch.object(messagebox, "showwarning", refuse), \
            mock.patch.object(messagebox, "askyesno", return_value=True):
        app = ui.InstallWindow(window, mod, mod / "Practice.ini")
        app.target_capture_dir = target
        # Show a typical mods path in the pictures, not this PC's temporary folder and user name.
        app.folder_name.set(r"D:\XXMI\ZZMI\Mods\Practice")
        place(window, INSTALLER)
        # 3.3: the body texture looks like skin, so it is checked when the INI opens.
        grab(window, target / "parts_start.png")
        first = app.group_buttons.winfo_children()[0]
        assert app.group_vars[0].get(), "the practice body texture should start checked"
        regions["parts_start"] = marks(window, app.open_ini_button, first, app.next_button)
        grab(window, target / "parts_chosen.png")
        app.show_list.set(True)
        app.update_list()
        grab(window, target / "parts.png")
        regions["parts"] = marks(window, first, app.table, app.next_button)

        app.tabs.select(app.recipe)
        app.mode.set("file")
        app.source.set("Skin_Mask.dds")
        grab(window, target / "modes.png")

        app.preview()
        grab(window, target / "review.png")
        regions["review"] = marks(window, app.review_summary, app.diff, app.apply_button)
        app.apply()
        app.tabs.select(app.target)
        grab(window, target / "restore_enabled.png")
        grab(window, target / "restore_strip.png", app.undo_button.master)
        app.undo()
        character_slot(window, app, mod, regions)

        if not app.group_vars[0].get():
            app.group_buttons.winfo_children()[0].invoke()
        app.tabs.select(app.recipe)
        app.mode.set("file")
        app.source.set("Skin_Mask.dds")
        app.effect.set("both")
        grab(window, target / "normal_options_full.png")
        grab(window, target / "normal_options.png", app.effects_frame)
        app.normal_intensity.set("23")
        app.preview()
        settle(window, 1.0)
        grab(window, target / "normal_review.png")
        grab(window, target / "normal_review_controls.png", app.normal_compare)
        app.normal_intensity.set("0")
        settle(window, 1.0)
        grab(window, target / "normal_review_controls_zero.png", app.normal_compare)
    window.destroy()


def editor(mod, outline, target):
    import tkinter as tk
    from tkinter import messagebox
    from create_oilskin_body_mask import dds_resources
    import oilskin_mask_editor as module

    window = tk.Tk()
    with mock.patch.object(messagebox, "showerror", refuse):
        app = module.Editor(window, mod, dds_resources(mod), accept_selection=True, prefer=mod / "Body_Diffuse.dds")
        place(window, EDITOR)
        app.load_maps()
        settle(window)
        xs, ys = [p[0] for p in outline], [p[1] for p in outline]
        palm = (round(sum(xs) / len(xs)), round(sum(ys) / len(ys)))
        app.commit(module.Edit("connected", 255, [palm], 15, "RGB"))
        if not app.mask.getbbox():
            raise RuntimeError("The practice hand was not selected.")
        grab(window, target / "editor.png")
        grab(window, target / "tool_settings.png", app.tools_panel)
        buttons = app.action_buttons[255].master
        app.action.set(255)
        grab(window, target / "action_add.png", buttons)
        app.action.set(0)
        grab(window, target / "action_erase.png", buttons)
        app.action.set(255)
        # Zoom on the fingertips: in this atlas the fingers point to the right.
        tip = max(outline, key=lambda p: p[0])
        view = app.viewport
        anchor = tuple(round(origin + texel * view.scale) for origin, texel in zip(view.origin, tip))
        view.zoom_step(5, anchor)
        app.render()
        app.update_navigation()
        grab(window, target / "hands_zoom.png")
        grab(window, target / "navigation.png", app.nav_bar)
    window.destroy()


MULTI_INI = """
[TextureOverrideLegs]
hash = 22222222
handling = skip
ib = ResourceBodyIB
vb1 = ResourceBodyTexCoord
Resource\\ZZMI\\Diffuse = ref ResourceLegsDiffuse
run = CommandList\\ZZMI\\SetTextures
; Legs
drawindexed = 1266, 1110, 0

[ResourceLegsDiffuse]
filename = Legs_Diffuse.dds
"""


def multi_texture(mod, outline, target, regions):
    """3.3: skin in two textures. The practice copy gets a mirrored second skin texture with a
    part of its own; tab 1 with both checked, the editor with a tab for each, and the review."""
    import tkinter as tk
    from tkinter import messagebox, ttk
    from PIL import Image, ImageOps
    from create_oilskin_body_mask import dds_resources
    import oilskin_install_ui as ui
    import oilskin_mask_editor as module

    with Image.open(mod / "Body_Diffuse.dds") as body:
        legs = ImageOps.mirror(body.convert("RGB"))
        width = body.width
    legs.save(mod / "Legs_Diffuse.dds", pixel_format="DXT1")
    ini = mod / "Practice.ini"
    for old in mod.glob("Practice.ini.*.bak"):   # left by the earlier pictures; the review names the backup
        old.unlink()
    text = ini.read_text(encoding="utf8")
    ini.write_text(text + MULTI_INI.replace("\n", "\r\n" if "\r\n" in text else "\n"), encoding="utf8")
    xs, ys = [p[0] for p in outline], [p[1] for p in outline]
    palm = (round(sum(xs) / len(xs)), round(sum(ys) / len(ys)))

    window = tk.Tk()
    with mock.patch.object(messagebox, "showerror", refuse), mock.patch.object(messagebox, "showwarning", refuse):
        app = ui.InstallWindow(window, mod, ini)
        app.folder_name.set(r"D:\XXMI\ZZMI\Mods\Practice")
        place(window, INSTALLER)
        names = [files[0].name for files, _ in app.groups]
        button = app.group_buttons.winfo_children()[names.index("Legs_Diffuse.dds")]
        if not app.group_vars[names.index("Legs_Diffuse.dds")].get():
            button.invoke()
        assert len(app.texture_jobs()) == 2, app.texture_jobs()
        grab(window, target / "multi_start.png")
        regions["multi_start"] = marks(window, app.group_buttons, app.next_button)

        jobs = app.texture_jobs()
        textures = [(app.groups[i][0][0].name, app.groups[i][0][0], None) for i, _ in jobs]
        window.withdraw()   # the editor window alone on screen while it is photographed
        top = tk.Toplevel(window)
        # The same resolved folder as the toolkit uses, so the editor shows paths inside the mod.
        editor = module.Editor(top, mod.resolve(), dds_resources(mod.resolve()), textures=textures)
        place(top, EDITOR)
        top.focus_force()
        settle(top, 1.5)
        for index, point in enumerate((palm, (width - 1 - palm[0], palm[1]))):
            editor.tab.set(index)
            editor.switch_tab()
            settle(top, 0.8)
            if not (editor.mask is not None and editor.mask.getbbox()):
                editor.commit(module.Edit("connected", 255, [point], 15, "RGB"))
        editor.tab.set(0)
        editor.switch_tab()
        settle(top, 0.6)
        header = next(w for w in top.grid_slaves(row=0))
        tabs = next(w for w in header.winfo_children() if isinstance(w, ttk.Frame))
        grab(top, target / "multi_editor.png")
        regions["multi_editor"] = marks(top, tabs, editor.save_button)
        editor.export()
        assert isinstance(editor.result, list) and len(editor.result) == 2
        window.deiconify()
        place(window, INSTALLER)
        app.edited_many = {index: chosen for (index, _), chosen in zip(jobs, editor.result)}
        app.tabs.select(app.recipe)
        app.update_mode()
        app.preview()
        grab(window, target / "multi_review.png")
        regions["multi_review"] = marks(window, app.thumb, app.apply_button)
    window.destroy()


if __name__ == "__main__":
    main()

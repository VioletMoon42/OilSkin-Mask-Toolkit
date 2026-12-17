"""Select draws, prepare a skin mask and review the exact pair of files to install."""
import os
from pathlib import Path
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import numpy as np
from PIL import Image, ImageTk

from oilskin_mod_files import dds_resources
from oilskin_draw_mask import ini_paths
from oilskin_flow import analyze, texture_groups
from oilskin_ini_patch import ExistingHookError, _resolve_existing, hooked_lines, hooked_mask_paths
from oilskin_install_files import (UndoBlocked, add_slot_to_ini, can_undo, ini_backup_path, installed_mask,
                                   rollback_preview, undo_install)
from oilskin_mask_editor import select_mask
from oilskin_mask_dds import read_coverage, selection_payload
from oilskin_mod_install import list_draws, make_plan, prepare_mask
from oilskin_normal import DEFAULT_NORMAL_KEY, NormalPartsError
from oilskin_optimize import (apply_optimization, describe_dds_change, describe_hook_change,
                              describe_status, inspect_ini_for_optimization, scan_mods_for_optimization)
from oilskin_slot import character_id, default_name, has_gloss, name_picture, slot_info
from oilskin_errors import install_warning
from oilskin_i18n import Message, __version__, tr
from oilskin_ui_style import WindowLanguage, configure_window
from oilskin_viewport import AtlasViewport, wheel_steps


SHIFT_MASK, CONTROL_MASK = 0x0001, 0x0004
# Texture names that usually hold skin, for the "skin candidate" tag and the first checks.
SKIN_NAME = re.compile("|".join(("body", "torso", "leg", "skin", "upper", "lower", "chest", "바디", "피부")),
                       re.IGNORECASE)
NOT_SKIN = re.compile(r"hair|face|eye|weapon|cloth|dress", re.IGNORECASE)


CARD_COLUMNS, CARD_THUMB = 6, 138   # texture cards on tab 1: one row (six at most), square picture size


def short_name(name, limit=18):
    """A texture name that fits under its card: the start and the distinctive end (BodyADiffuse)."""
    stem = Path(name).stem
    return stem if len(stem) <= limit else stem[:limit - 13] + "…" + stem[-12:]


def skin_candidate(files):
    name = files[0].stem
    return bool(SKIN_NAME.search(name)) and not NOT_SKIN.search(name)


def mask_strip(masks, height=None):
    """The masks side by side (texture order) as one picture, each scaled to the same height."""
    height = height or max(mask.height for mask in masks)
    scaled = [mask.resize((max(1, round(mask.width * height / mask.height)), height), Image.Resampling.BILINEAR)
              for mask in masks]
    gap = max(2, height // 40)
    strip = Image.new("L", (sum(m.width for m in scaled) + gap * (len(scaled) - 1), height), 40)
    x = 0
    for mask in scaled:
        strip.paste(mask, (x, 0))
        x += mask.width + gap
    return strip


class BatchOptimizeWindow(tk.Toplevel):
    """Scan a Mods folder, show the before/after preview table, and upgrade checked OilSkin mods."""
    def __init__(self, parent, initial_folder, on_done=None):
        super().__init__(parent)
        self.ui = WindowLanguage(self)
        self.transient(parent)
        configure_window(self, 960, 620, minimum=(680, 400))
        self.on_done = on_done
        self.items = []
        self.selected = set()
        self.scan_folder = tk.StringVar(self, str(initial_folder) if initial_folder else "")
        self.summary_var = self.ui.var("폴더를 열면 기존 OilSkin 모드의 변경 예정 표가 여기에 표시됩니다.")

        header = ttk.Frame(self, style="Header.TFrame", padding=(16, 8))
        header.pack(fill="x")
        self.ui.button(header).pack(side="right")
        ttk.Label(header, textvariable=self.ui.var("전체 모드 최적화 점검"), style="Header.TLabel").pack(side="left")

        top = ttk.Frame(self, style="Surface.TFrame", padding=(12, 8))
        top.pack(fill="x", padx=14, pady=(10, 6))
        top.columnconfigure(1, weight=1)
        ttk.Label(top, textvariable=self.ui.var("점검 폴더"), style="SurfaceTitle.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10))
        ttk.Entry(top, textvariable=self.scan_folder, state="readonly").grid(row=0, column=1, sticky="ew")
        ttk.Button(top, textvariable=self.ui.var("폴더 바꾸기…"), command=self.pick_folder).grid(row=0, column=2, padx=(8, 0))
        ttk.Button(top, textvariable=self.ui.var("다시 점검"), command=self.refresh_scan).grid(row=0, column=3, padx=(6, 0))

        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True, padx=14, pady=(2, 6))
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        cols = ("check", "mod", "hooks", "dds", "kept", "status")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="none")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.col_headings = (
            ("check", "선택", 52),
            ("mod", "캐릭터 / 모드 INI", 260),
            ("hooks", "INI 훅 변경 예정", 175),
            ("dds", "마스크 DDS 변경 예정", 230),
            ("kept", "보존 항목", 84),
            ("status", "상태 판정", 150),
        )
        for key, label, width in self.col_headings:
            self.tree.heading(key, text=tr(label))
            self.tree.column(key, width=width, minwidth=44, stretch=key in ("mod", "dds"),
                             anchor="w" if key in ("mod", "hooks", "dds", "status") else "center")
        self.tree.tag_configure("ready", background="#e3f1e9", foreground="#174936")
        self.tree.tag_configure("muted", foreground="#6c7a77")
        sy = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        sx = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.bind("<Button-1>", self.on_click)

        info_label = ttk.Label(self, textvariable=self.summary_var, style="Hint.TLabel", anchor="w")
        info_label.pack(fill="x", padx=16, pady=(0, 4))

        bottom = ttk.Frame(self, padding=(14, 4, 14, 12))
        bottom.pack(fill="x")
        ttk.Button(bottom, textvariable=self.ui.var("전체 선택"), command=self.select_all).pack(side="left")
        ttk.Button(bottom, textvariable=self.ui.var("전체 해제"), command=self.clear_all).pack(side="left", padx=6)
        ttk.Button(bottom, textvariable=self.ui.var("닫기"), command=self.destroy).pack(side="right")
        self.run_button = ttk.Button(bottom, textvariable=self.ui.var("선택한 모드 업데이트"),
                                     style="Primary.TButton", command=self.apply_selected)
        self.run_button.pack(side="right", padx=(0, 8))
        self.bind("<Escape>", lambda _: self.destroy())
        self.ui.ready(self.refresh_labels)
        if initial_folder:
            self.refresh_scan()
        self.grab_set()

    def refresh_labels(self):
        self.title(tr("전체 모드 최적화 점검") + f" · v{__version__}")
        for key, label, _ in self.col_headings:
            self.tree.heading(key, text=tr(label))
        self.populate_rows()

    def pick_folder(self):
        start = self.scan_folder.get() or None
        chosen = filedialog.askdirectory(parent=self, initialdir=start, title=tr("점검할 모드 폴더 선택"))
        if chosen:
            self.scan_folder.set(str(Path(chosen).resolve()))
            self.refresh_scan()

    def refresh_scan(self):
        raw = self.scan_folder.get().strip()
        if not raw:
            return
        folder = Path(raw)
        if not folder.is_dir():
            return
        self.items = scan_mods_for_optimization(folder)
        self.selected = {idx for idx, it in enumerate(self.items) if it.can_optimize}
        self.populate_rows()

    def populate_rows(self):
        self.tree.delete(*self.tree.get_children())
        for idx, it in enumerate(self.items):
            kept = []
            if it.has_slot:
                kept.append(tr("슬롯"))
            if it.has_normal:
                kept.append(tr("잔결"))
            mark = "☑" if idx in self.selected else ("☐" if it.can_optimize else "—")
            tag = "ready" if idx in self.selected else ("" if it.can_optimize else "muted")
            self.tree.insert("", "end", iid=str(idx), tags=(tag,) if tag else (), values=(
                mark, it.display_name, describe_hook_change(it), describe_dds_change(it),
                "+".join(kept) if kept else "—", describe_status(it),
            ))
        chosen = [self.items[i] for i in sorted(self.selected) if i < len(self.items)]
        saved_mb = sum(it.saved_dds_bytes for it in chosen) / 1048576
        old_h = sum(it.old_mask_hooks for it in chosen)
        new_h = sum(it.new_mask_hooks for it in chosen)
        if not self.items:
            self.summary_var.set("연결된 OilSkin 모드를 찾지 못했습니다.")
        else:
            self.summary_var.set("점검 요약: 전체 {total}개 중 선택 {opt}개 · 훅 {old_h}→{new_h}쌍 · 마스크 VRAM 절감 {saved}",
                                 total=len(self.items), opt=len(chosen), old_h=old_h, new_h=new_h,
                                 saved=f"{saved_mb:.1f} MB")
        self.run_button.state(["!disabled"] if chosen else ["disabled"])

    def on_click(self, event):
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        idx = int(row_id)
        if not self.items[idx].can_optimize:
            return
        if idx in self.selected:
            self.selected.remove(idx)
        else:
            self.selected.add(idx)
        self.populate_rows()

    def select_all(self):
        self.selected = {idx for idx, it in enumerate(self.items) if it.can_optimize}
        self.populate_rows()

    def clear_all(self):
        self.selected.clear()
        self.populate_rows()

    def apply_selected(self):
        chosen = [self.items[i] for i in sorted(self.selected) if i < len(self.items) and self.items[i].can_optimize]
        if not chosen:
            return
        saved_mb = sum(it.saved_dds_bytes for it in chosen) / 1048576
        prompt = tr("선택한 {count}개 모드를 새 양식으로 최적화할까요?\n예상 마스크 VRAM 절감    {saved}\n\n적용 전 기존 INI만 각 모드 폴더 안에 .bak으로 백업합니다.",
                    count=len(chosen), saved=f"{saved_mb:.1f} MB")
        if not messagebox.askyesno(tr("전체 모드 최적화 점검"), prompt, parent=self):
            return
        updated = 0
        actual_saved = 0
        try:
            for it in chosen:
                res = apply_optimization(it, backup_ini_in_mod=True)
                if res.changed:
                    updated += 1
                    actual_saved += res.saved_bytes
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror(tr("전체 모드 최적화 점검"), str(exc), parent=self)
        self.refresh_scan()
        if self.on_done:
            self.on_done()
        messagebox.showinfo(tr("전체 모드 최적화 점검"),
                            tr("{count}개 모드를 새 양식으로 업데이트했습니다 · 마스크 VRAM {saved} 절감\n게임에서 F10을 누르세요.",
                               count=updated, saved=f"{actual_saved / 1048576:.1f} MB"),
                            parent=self)


class MaskViewer(tk.Toplevel):
    """Inspect the original mask channel at the same scale and coordinates as the editor."""
    def __init__(self, parent, filename, mask):
        super().__init__(parent)
        self.ui = WindowLanguage(self)
        self.transient(parent)
        configure_window(self, 860, 640, minimum=(510, 300))
        self.mask = mask
        self.view = AtlasViewport(mask.size, (860, 540))
        self.pan_start = self.pending = self.photo = None

        header = ttk.Frame(self, style="Header.TFrame", padding=(14, 7))
        header.pack(fill="x")
        self.ui.button(header).pack(side="right")
        ttk.Label(header, textvariable=self.ui.var("마스크 미리보기"), style="Header.TLabel").pack(side="left")
        bar = ttk.Frame(self, padding=(10, 5), style="Toolbar.TFrame")
        bar.pack(fill="x")
        ttk.Button(bar, text="−", width=3, command=lambda: self.zoom(-1)).pack(side="left")
        self.percent = tk.StringVar(self)
        ttk.Label(bar, textvariable=self.percent, width=8, anchor="center", style="Surface.TLabel").pack(side="left")
        ttk.Button(bar, text="+", width=3, command=lambda: self.zoom(1)).pack(side="left")
        ttk.Button(bar, text="100%", command=self.actual).pack(side="left", padx=(7, 2))
        ttk.Button(bar, textvariable=self.ui.var("전체 보기"), command=self.fit).pack(side="left")
        ttk.Button(bar, textvariable=self.ui.var("닫기"), command=self.destroy).pack(side="right")
        ttk.Label(self, textvariable=self.ui.var("{width} × {height} px    ·    휠로 커서 위치 확대·축소    ·    드래그로 이동",
                                                 width=mask.width, height=mask.height),
                  style="Hint.TLabel", padding=(9, 4)).pack(side="bottom", anchor="w")
        self.canvas = tk.Canvas(self, highlightthickness=0, background="#1c2828", cursor="hand2", takefocus=True)
        self.canvas.pack(fill="both", expand=True)
        self.image_item = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        if self.tk.call("tk", "windowingsystem") == "x11":
            self.canvas.bind("<Button-4>", self.on_wheel)
            self.canvas.bind("<Button-5>", self.on_wheel)
        for n in (1, 2, 3):
            self.canvas.bind(f"<ButtonPress-{n}>", self.start_pan)
            self.canvas.bind(f"<B{n}-Motion>", self.pan)
            self.canvas.bind(f"<ButtonRelease-{n}>", self.end_pan)
        self.bind("<Escape>", lambda _: self.destroy())
        self.canvas.focus_set()
        self.ui.ready(lambda: self.title(tr("{filename} · 흰색 = 광택", filename=filename)))
        self.grab_set()

    def resize(self, event):
        self.view.resize((event.width, event.height))
        self.queue_draw()

    def queue_draw(self):
        if self.pending is None:
            self.pending = self.after_idle(self.render)

    def render(self):
        self.pending = None
        view = self.view
        # Scale only the visible source region; 100% and larger retain individual texels.
        frame = self.mask.resize(view.view_size, Image.Resampling.NEAREST, box=view.box)
        self.photo = ImageTk.PhotoImage(frame, master=self)
        self.canvas.coords(self.image_item, *view.offset)
        self.canvas.itemconfigure(self.image_item, image=self.photo)
        percent = f"{view.scale * 100:.1f}".rstrip("0").rstrip(".")
        self.percent.set(f"{percent}%")

    def zoom(self, steps, anchor=None):
        self.view.zoom_step(steps, anchor)
        self.queue_draw()

    def on_wheel(self, event):
        steps = wheel_steps(event)
        if steps:
            self.zoom(steps, (event.x, event.y))
        return "break"

    def actual(self):
        self.view.scale_to(1.0)
        self.queue_draw()

    def fit(self):
        self.view.fit()
        self.queue_draw()

    def start_pan(self, event):
        self.canvas.focus_set()
        self.pan_start = (event.x, event.y)

    def pan(self, event):
        if self.pan_start is not None:
            x, y = self.pan_start
            self.view.pan_by(event.x - x, event.y - y)
            self.pan_start = (event.x, event.y)
            self.queue_draw()

    def end_pan(self, event):
        self.pan(event)
        self.pan_start = None

    def destroy(self):
        if self.pending is not None:
            self.after_cancel(self.pending)
        super().destroy()


class InstallWindow:
    def __init__(self, window, root=None, ini=None):
        self.window = window
        self.ui = WindowLanguage(window)
        self.root = None
        self.rows = []
        self.checked = set()
        self.hooked = set()
        self.hook_masks = {}   # draw id -> the mask DDS that already connects it
        self.groups = []
        self.group_vars = []
        self.skin_indexes = []  # texture groups that look like skin: tagged, and checked on a fresh INI
        self.edited = {}        # texture group index (None: parts in no group) -> MaskSelection from the editor
        self.pictures = {}      # texture path -> small copy, to tell textures with the same picture
        self.similarities = {}  # (texture path, texture path) -> share of the same picture, 0 to 1
        self.coverages = {}     # mask DDS bytes of the plan on show -> decoded mask
        self.preferred_atlas = None
        self.range_anchor = None
        self.shown_bytes = self.plan = self.source_stamp = None
        self.detail_preview = None
        self.ini_name = tk.StringVar(window)
        self.folder_name = tk.StringVar(window)
        self.search = tk.StringVar(window)
        self.counter = self.ui.var()
        self.empty_text = self.ui.var()
        self.mode = tk.StringVar(window, "edit")
        self.source = tk.StringVar(window)
        self.mask_name = tk.StringVar(window, "OilSkin_Body_Mask.dds")
        self.panel_name = tk.StringVar(window)
        self.effect = tk.StringVar(window, "mask")
        self.normal_key = tk.StringVar(window, DEFAULT_NORMAL_KEY)
        self.normal_intensity = tk.StringVar(window, "20")
        self.intensity_slider = tk.IntVar(window, 20)
        self.mask_hint = self.ui.var()
        self.message = self.ui.var()
        self.status = self.ui.var()
        configure_window(window, 980, 760)

        header = ttk.Frame(window, style="Header.TFrame", padding=(18, 9))
        header.pack(fill="x")
        self.ui.button(header).pack(side="right", padx=(9, 0))
        self.batch_opt_button = ttk.Button(header, textvariable=self.ui.var("폴더 전체 점검…"),
                                           command=self.open_batch_optimizer)
        self.batch_opt_button.pack(side="right")
        ttk.Label(header, textvariable=self.ui.var("OilSkin 마스크 툴킷"), style="Header.TLabel").pack(side="left")
        ttk.Label(header, textvariable=self.ui.var("캐릭터 연결"), style="HeaderHint.TLabel").pack(side="left", padx=(16, 0))
        self.tabs = ttk.Notebook(window)
        self.tabs.pack(fill="both", expand=True, padx=14, pady=(12, 5))
        self.target, self.recipe, self.review = (ttk.Frame(self.tabs, padding=(0, 10, 0, 0)) for _ in range(3))
        self.pages = ((self.target, "1  적용 부위"), (self.recipe, "2  마스크"), (self.review, "3  적용 전 확인"))
        for page, title in self.pages:
            self.tabs.add(page, text=tr(title))
        self.build_target()
        self.build_recipe()
        self.build_review()
        note = ttk.Label(window, textvariable=self.message, style="Hint.TLabel", anchor="w")
        note.pack(fill="x", padx=16, pady=(2, 8))
        note.bind("<Configure>", lambda event: note.configure(wraplength=max(220, event.width - 2)))
        self.search.trace_add("write", self.filter_rows)
        self.mode.trace_add("write", self.update_mode)
        self.source.trace_add("write", self.update_mode)
        self.mask_name.trace_add("write", self.invalidate)
        self.panel_name.trace_add("write", self.invalidate)
        self.normal_key.trace_add("write", self.invalidate)
        self.intensity_slider.trace_add("write", self.slide_intensity)
        self.normal_intensity.trace_add("write", self.intensity_changed)
        self.effect.trace_add("write", self.update_effect)
        self.update_effect()
        self.update_mode()
        self.set_root(root, ini)
        self.tabs.bind("<<NotebookTabChanged>>", self.page_changed)
        self.ui.ready(self.refresh_language)

    def page_changed(self, _event):
        context = "{ini}  ·  선택한 부위 {count}개"
        active = self.tabs.select()
        if active == str(self.recipe) and self.checked:
            self.message.set(context, ini=self.ini_name.get(), count=len(self.checked))
        elif active == str(self.target) and self.message.key == context:
            self.message.set("방향키로 이동하고 Space로 체크하세요. Ctrl+Shift+클릭은 기존 선택에 범위를 더합니다.")
        if active == str(self.review):
            self.layout_review()

    def refresh_language(self):
        self.window.title(tr("OilSkin 마스크 툴킷 · 캐릭터 연결") + f" · v{__version__}")
        for page, title in self.pages:
            self.tabs.tab(page, text=tr(title))
        for key, heading in self.headings:
            self.draws.heading(key, text=tr(heading))
        self.show_groups()
        if self.search.get().strip():
            self.filter_rows()
        else:
            for draw in self.rows:
                if self.draws.exists(str(draw.id)):
                    self.draws.set(str(draw.id), "part", self.row_label(draw))
        if self.plan and not self.plan.diff:
            self.diff.configure(state="normal")
            self.diff.delete("1.0", "end")
            self.diff.insert("end", tr("INI 변경 없음") + "\n")
            self.diff.configure(state="disabled")

    def build_target(self):
        page = self.target
        page.columnconfigure(0, weight=1)
        page.rowconfigure(4, weight=1)
        files = ttk.Frame(page, style="Surface.TFrame", padding=(12, 7))
        files.grid(row=0, column=0, sticky="ew")
        files.columnconfigure(1, weight=1)
        ttk.Label(files, textvariable=self.ui.var("모드 폴더"), style="SurfaceTitle.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Entry(files, textvariable=self.folder_name, state="readonly").grid(row=0, column=1, sticky="ew")
        self.open_folder_button = ttk.Button(files, textvariable=self.ui.var("폴더 열기…"), command=self.choose_folder)
        self.open_folder_button.grid(row=0, column=2, padx=(8, 0), sticky="ew")
        ttk.Label(files, textvariable=self.ui.var("캐릭터 INI"), style="SurfaceTitle.TLabel").grid(row=1, column=0, sticky="w")
        self.inis = ttk.Combobox(files, state="readonly", textvariable=self.ini_name)
        self.inis.grid(row=1, column=1, sticky="ew", pady=5)
        self.inis.bind("<<ComboboxSelected>>", lambda _: self.load_draws())
        self.open_ini_button = ttk.Button(files, textvariable=self.ui.var("INI 열기…"), command=self.choose_ini)
        self.open_ini_button.grid(row=1, column=2, padx=(8, 0), sticky="ew")
        # The OilSkin panel shows this name when the character is on screen (character slots).
        ttk.Label(files, textvariable=self.ui.var("패널에 표시할 이름"), style="SurfaceTitle.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Entry(files, textvariable=self.panel_name).grid(row=2, column=1, sticky="ew")
        self.slot_button = ttk.Button(files, textvariable=self.ui.var("캐릭터 슬롯 추가"), command=self.add_slot)
        self.slot_button.grid(row=2, column=2, padx=(8, 0), sticky="ew")
        # The first thing to do on this page: one button per set of parts that share color textures.
        picker = ttk.Frame(page, style="Surface.TFrame", padding=(12, 9))
        picker.grid(row=1, column=0, sticky="ew", pady=(7, 0))
        picker.columnconfigure(0, weight=1)
        ttk.Label(picker, textvariable=self.ui.var("광택을 줄 텍스처를 고르세요"), style="Section.TLabel",
                  background="#ffffff").grid(row=0, column=0, sticky="w")
        self.group_hint = self.ui.var("")
        ttk.Label(picker, textvariable=self.group_hint, style="SurfaceHint.TLabel").grid(row=1, column=0, sticky="w", pady=(1, 6))
        self.group_buttons = ttk.Frame(picker, style="Surface.TFrame")
        self.group_buttons.grid(row=2, column=0, sticky="ew")
        for column in range(CARD_COLUMNS):
            self.group_buttons.columnconfigure(column, weight=1, uniform="texture")
        self.share_mask = tk.BooleanVar(page, False)
        self.share_check = ttk.Checkbutton(picker, variable=self.share_mask, command=self.selection_changed,
                                           textvariable=self.ui.var("같은 아틀라스 배치면 마스크 하나로 (모든 텍스처에 같은 마스크)"),
                                           style="Surface.TCheckbutton")
        self.share_check.grid(row=3, column=0, sticky="w", pady=(3, 0))
        self.share_check.grid_remove()
        self.group_labels = []
        self.show_list = tk.BooleanVar(page, True)
        bar = ttk.Frame(page)
        bar.grid(row=2, column=0, sticky="ew", pady=(7, 0))
        ttk.Label(bar, textvariable=self.ui.var("적용할 부위"), style="Section.TLabel").pack(side="left")
        ttk.Checkbutton(bar, textvariable=self.ui.var("목록에서 직접 고르기"), variable=self.show_list,
                        command=self.update_list).pack(side="left", padx=14)
        self.search_entry = ttk.Entry(bar, textvariable=self.search, width=20)
        self.search_entry.pack(side="right")
        self.search_label = ttk.Label(bar, textvariable=self.ui.var("부위 검색"), style="Hint.TLabel")
        self.search_label.pack(side="right", padx=6)
        self.list_hint = ttk.Label(page, textvariable=self.ui.var("같은 바디 텍스처를 쓰는 부위를 고르세요. 클릭 또는 Ctrl+클릭으로 추가·해제, Shift+클릭으로 범위 선택."),
                  style="Hint.TLabel")
        self.list_hint.grid(row=3, column=0, sticky="w", pady=(2, 6))
        self.table = table = ttk.Frame(page)
        table.grid(row=4, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        columns = ("check", "id", "part", "section", "range", "line")
        # The checkmarks also include filtered-out parts. Keep native selection in sync below.
        self.draws = ttk.Treeview(table, columns=columns, show="headings", height=5, selectmode="none")
        self.draws.grid(row=0, column=0, sticky="nsew")
        self.headings = tuple(zip(columns, ("선택", "ID", "파츠 주석", "INI 섹션", "개수 / 시작 / 기준", "줄")))
        for (key, heading), width in zip(self.headings, (48, 42, 150, 216, 154, 44)):
            self.draws.heading(key, text=tr(heading))
            self.draws.column(key, width=width, minwidth=40, stretch=key in ("part", "section"),
                              anchor="w" if key in ("part", "section") else "center")
        sy = ttk.Scrollbar(table, orient="vertical", command=self.draws.yview)
        sx = ttk.Scrollbar(table, orient="horizontal", command=self.draws.xview)
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        self.draws.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.draws.bind("<Button-1>", self.click_row)
        self.draws.bind("<space>", lambda event: self.toggle_row(self.draws.focus(), event.state))
        self.draws.bind("<Up>", self.move_row_focus)
        self.draws.bind("<Down>", self.move_row_focus)
        self.draws.tag_configure("checked", background="#e3f1e9", foreground="#174936")
        self.empty_label = ttk.Label(self.draws, textvariable=self.empty_text, style="SurfaceHint.TLabel",
                                     anchor="center", justify="center", wraplength=440)
        footer = ttk.Frame(page)
        footer.grid(row=5, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(footer, textvariable=self.counter, style="Count.TLabel").pack(side="left")
        self.undo_button = ttk.Button(footer, textvariable=self.ui.var("이 INI 복구…"), command=self.undo, style="Quiet.TButton")
        self.undo_button.pack(side="left", padx=10)
        self.backup_button = ttk.Button(footer, textvariable=self.ui.var("INI·백업 폴더"), command=self.open_backup_folder)
        self.backup_button.pack(side="left")
        self.optimize_button = ttk.Button(footer, textvariable=self.ui.var("기존 연결 최적화"), command=self.optimize_current)
        self.optimize_button.pack(side="left", padx=(8, 0))
        self.next_button = ttk.Button(footer, textvariable=self.ui.var("다음 · 마스크 선택"), style="Primary.TButton",
                                      command=lambda: self.tabs.select(self.recipe))
        self.next_button.pack(side="right")

    def build_recipe(self):
        page = self.recipe
        ttk.Label(page, textvariable=self.ui.var("마스크 준비 방법"), style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        choices = ttk.Frame(page)
        choices.pack(fill="x")
        self.mode_buttons = {}
        for column, (label, value) in enumerate((("직접 편집", "edit"), ("기존 DDS 사용", "file"), ("자동 생성", "auto"))):
            choices.columnconfigure(column, weight=1, uniform="modes")
            button = ttk.Radiobutton(choices, textvariable=self.ui.var(label), value=value,
                                     variable=self.mode, style="Selected.Toolbutton")
            button.grid(row=0, column=column, sticky="ew", padx=(0, 5 if column < 2 else 0))
            self.mode_buttons[value] = button
        instructions = ttk.Frame(page, style="Surface.TFrame", padding=(14, 12))
        instructions.pack(fill="x", pady=(8, 15))
        hint = ttk.Label(instructions, textvariable=self.mask_hint, style="Surface.TLabel", justify="left", wraplength=500)
        hint.pack(anchor="w", fill="x")
        hint.bind("<Configure>", lambda event: hint.configure(wraplength=max(220, event.width - 2)))
        self.mode_bar = ttk.Frame(instructions, style="Surface.TFrame")
        self.edit_label = self.ui.var("마스크 편집기 열기…")
        self.edit_button = ttk.Button(self.mode_bar, textvariable=self.edit_label, command=self.edit_mask)
        self.source_entry = ttk.Entry(self.mode_bar, textvariable=self.source)
        self.browse_button = ttk.Button(self.mode_bar, textvariable=self.ui.var("DDS 찾기…"), command=self.choose_source)
        output = ttk.Frame(page, style="Surface.TFrame", padding=(14, 10))
        output.pack(fill="x")
        ttk.Label(output, textvariable=self.ui.var("INI 옆에 저장할 DDS 이름"),
                  style="SurfaceTitle.TLabel").pack(anchor="w")
        ttk.Entry(output, textvariable=self.mask_name).pack(fill="x", pady=(5, 0))
        self.mask_output = output
        self.effects_frame = ttk.Frame(page, style="Surface.TFrame", padding=(14, 9))
        self.effects_frame.pack(fill="x", pady=(8, 0))
        ttk.Label(self.effects_frame, textvariable=self.ui.var("이 피부 마스크로 만들 효과"),
                  style="SurfaceTitle.TLabel").pack(anchor="w")
        options = ttk.Frame(self.effects_frame, style="Surface.TFrame")
        options.pack(fill="x", pady=(4, 0))
        self.effect_buttons = {}
        for col, (label, value) in enumerate((("광택만", "mask"), ("광택 + 잔결 노말", "both"),
                                               ("잔결 노말만", "normal"))):
            options.columnconfigure(col, weight=1, uniform="effects")
            button = ttk.Radiobutton(options, textvariable=self.ui.var(label), value=value,
                                     variable=self.effect, style="Selected.Toolbutton")
            button.grid(row=0, column=col, sticky="ew", padx=(0, 5 if col < 2 else 0))
            self.effect_buttons[value] = button
        self.normal_options = ttk.Frame(self.effects_frame, style="Surface.TFrame")
        keys = ttk.Frame(self.normal_options, style="Surface.TFrame")
        keys.pack(fill="x")
        ttk.Label(keys, textvariable=self.ui.var("원본 ↔ 잔결 전환 키"),
                  style="Surface.TLabel").pack(side="left")
        ttk.Entry(keys, textvariable=self.normal_key, width=16).pack(side="left", padx=8)
        ttk.Label(keys, textvariable=self.ui.var("마스크 안쪽에만 잔결을 만듭니다."),
                  style="SurfaceHint.TLabel").pack(side="left")
        self.noise_scale, self.noise_number = self.build_strength_control(self.normal_options)
        bar = ttk.Frame(page)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(bar, textvariable=self.ui.var("이전 · 적용 부위"), command=lambda: self.tabs.select(self.target)).pack(side="left")
        self.preview_button = ttk.Button(bar, textvariable=self.ui.var("변경 미리보기"), style="Primary.TButton", command=self.preview)
        self.preview_button.pack(side="right")

    def build_strength_control(self, parent, *, wide=False):
        row = ttk.Frame(parent, style="Surface.TFrame")
        row.pack(fill="x", pady=(5, 0))
        ttk.Label(row, textvariable=self.ui.var("노이즈 강도"), style="SurfaceTitle.TLabel").pack(side="left")
        scale = tk.Scale(row, from_=0, to=100, orient="horizontal", resolution=1,
                         variable=self.intensity_slider, showvalue=False, length=170, sliderlength=18,
                         background="white", troughcolor="#dceae4", highlightthickness=0)
        scale.pack(side="left", fill="x", expand=wide, padx=(10, 6))
        number = ttk.Spinbox(row, from_=0, to=100, increment=1, width=4, textvariable=self.normal_intensity)
        number.pack(side="left")
        ttk.Label(row, textvariable=self.ui.var("0 = 원본 · 예시 17–23"), style="SurfaceHint.TLabel").pack(side="left", padx=9)
        return scale, number

    def build_review(self):
        page = self.review_content = ttk.Frame(self.review)
        page.pack(fill="both", expand=True)
        self.conflict_panel = ttk.Frame(self.review, style="Surface.TFrame", padding=(18, 15))
        panel = self.conflict_panel
        self.conflict_title = self.ui.var()
        self.conflict_location = self.ui.var()
        self.conflict_help = self.ui.var()
        for label, style in ((self.conflict_title, "SurfaceTitle.TLabel"),
                             (self.conflict_location, "SurfaceHint.TLabel"),
                             (self.conflict_help, "Surface.TLabel")):
            field = ttk.Label(panel, textvariable=label, style=style, justify="left", wraplength=520)
            field.pack(fill="x", anchor="w", pady=(0, 8))
            field.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(220, e.width - 2)))
        self.conflict_normal = ttk.Button(panel, textvariable=self.ui.var("잔결 노말만 미리보기"),
                                          command=self.preview_normal_only, style="Primary.TButton")
        self.conflict_normal.pack(anchor="w", pady=(4, 5))
        self.conflict_undo = ttk.Button(panel, textvariable=self.ui.var("이 INI 복구…"), command=self.undo)
        self.conflict_back = ttk.Button(panel, textvariable=self.ui.var("적용 부위 다시 선택"),
                                        command=lambda: self.tabs.select(self.target))
        self.conflict_back.pack(anchor="w")
        self.review_heading = ttk.Label(page, textvariable=self.ui.var("적용할 마스크와 파일"), style="Section.TLabel")
        self.review_heading.pack(anchor="w")
        summary = self.review_summary = ttk.Frame(page, style="Surface.TFrame", padding=(12, 9))
        self.expand_summary = tk.BooleanVar(self.window, False)
        self.summary_toggle = ttk.Checkbutton(page, textvariable=self.ui.var("마스크와 파일 정보 보기"),
                                             variable=self.expand_summary, command=self.layout_review)
        self.review_layout = None
        summary.pack(fill="x", pady=(4, 8))
        self.thumb = tk.Canvas(summary, width=138, height=118, bg="#1c2828", highlightthickness=0)
        self.thumb.pack(side="left", padx=(0, 12))
        self.thumb.bind("<Button-1>", lambda _: self.expand_mask())
        self.thumb.configure(cursor="hand2")
        info = ttk.Frame(summary, style="Surface.TFrame")
        info.pack(side="left", fill="x", expand=True)
        details = ttk.Label(info, textvariable=self.status, justify="left", style="Surface.TLabel", wraplength=470)
        details.pack(anchor="w", fill="x")
        details.bind("<Configure>", lambda event: details.configure(wraplength=max(180, event.width - 4)))
        ttk.Button(info, textvariable=self.ui.var("마스크 크게 보기…"), command=self.expand_mask).pack(anchor="w", pady=(4, 0))
        self.normal_compare = ttk.Frame(page, style="Surface.TFrame", padding=(12, 4))
        self.normal_scope = self.ui.var()
        self.normal_scope_label = ttk.Label(self.normal_compare, textvariable=self.normal_scope,
                                            style="SurfaceTitle.TLabel", wraplength=580)
        pair = ttk.Frame(self.normal_compare, style="Surface.TFrame")
        self.comparison_pair = pair
        pair.pack(fill="x")
        self.comparison_labels = []
        for col, label in enumerate(("원본 노말", "잔결 노말")):
            pair.columnconfigure(col, weight=1, uniform="samples")
            ttk.Label(pair, textvariable=self.ui.var(label), style="SurfaceTitle.TLabel").grid(row=0, column=col)
            swatch = ttk.Label(pair, style="Surface.TLabel")
            swatch.grid(row=1, column=col, pady=(2, 0))
            self.comparison_labels.append(swatch)
        self.review_scale, self.review_number = self.build_strength_control(self.normal_compare, wide=True)
        bar = ttk.Frame(page)
        bar.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(bar, textvariable=self.ui.var("이전 · 마스크"), command=lambda: self.tabs.select(self.recipe)).pack(side="left")
        ttk.Button(bar, textvariable=self.ui.var("INI·백업 폴더"), command=self.open_backup_folder).pack(side="left", padx=6)
        self.review_undo = ttk.Button(bar, textvariable=self.ui.var("이 INI 복구…"), command=self.undo)
        self.review_undo.pack(side="left")
        self.apply_button = ttk.Button(bar, textvariable=self.ui.var("DDS + INI 적용"), style="Primary.TButton", command=self.apply)
        self.apply_button.pack(side="right")
        self.diff_heading = ttk.Label(page, textvariable=self.ui.var("INI 변경 내용"), style="Count.TLabel")
        self.diff_heading.pack(anchor="w")
        self.diff = ScrolledText(page, height=5, wrap="none", font=("Consolas", 10), state="disabled",
                                 bg="#ffffff", fg="#34443d", relief="flat", borderwidth=0, padx=8, pady=6)
        scroll = ttk.Scrollbar(page, orient="horizontal", command=self.diff.xview)
        scroll.pack(side="bottom", fill="x")
        self.diff.configure(xscrollcommand=scroll.set)
        self.diff.pack(fill="both", expand=True, pady=(3, 0))
        self.diff.tag_configure("add", foreground="#14563f", background="#e5f4e9")
        self.diff.tag_configure("remove", foreground="#873930", background="#fdece6")
        page.bind("<Configure>", self.layout_review)

    def layout_review(self, _event=None):
        if not self.review.winfo_ismapped() or self.conflict_panel.winfo_manager():
            return
        normal = self.detail_preview is not None
        compact = normal and self.review.winfo_height() < 445
        expanded = compact and self.expand_summary.get()
        layout = (normal, compact, expanded)
        if layout == self.review_layout:
            return
        self.review_layout = layout
        anchor = self.normal_compare if normal else self.diff_heading
        self.review_heading.pack_forget()
        self.review_summary.pack_forget()
        self.summary_toggle.pack_forget()
        if compact:
            self.summary_toggle.pack(anchor="w", before=anchor, pady=(0, 3))
        else:
            self.expand_summary.set(False)
            self.review_heading.pack(anchor="w", before=anchor)
        if not compact or expanded:
            self.review_summary.pack(fill="x", before=anchor, pady=(4, 8))

    def invalidate(self, *_):
        if self.conflict_panel.winfo_manager():
            self.conflict_panel.pack_forget()
            self.review_content.pack(fill="both", expand=True)
        self.plan = self.source_stamp = self.detail_preview = None
        self.coverages = {}
        self.apply_button.state(["disabled"])
        if self.tabs.select() == str(self.review):
            self.tabs.select(self.recipe if self.checked else self.target)
        self.tabs.tab(self.review, state="disabled")
        valid_output = self.effect.get() == "normal" or self.mask_name.get().strip()
        valid_key = self.effect.get() == "mask" or self.normal_key.get().strip()
        valid_noise = self.effect.get() == "mask" or self.noise_value() is not None
        self.preview_button.state(["!disabled"] if self.checked and valid_output and valid_key and valid_noise
                                  and (self.mode.get() != "file" or self.source.get().strip()) else ["disabled"])

    def noise_value(self):
        text = self.normal_intensity.get().strip()
        if text.isascii() and text.isdecimal() and len(text) <= 3 and int(text) <= 100:
            return int(text)

    def slide_intensity(self, *_):
        value = self.intensity_slider.get()
        if self.noise_value() != value:
            self.normal_intensity.set(str(value))

    def intensity_changed(self, *_):
        value = self.noise_value()
        if value is not None and self.intensity_slider.get() != value:
            self.intensity_slider.set(value)
        if self.detail_preview is None or self.tabs.select() != str(self.review):
            self.invalidate()
            return
        if value is None:
            self.apply_button.state(["disabled"])
            self.message.set("노이즈 강도에 0~100 사이의 정수를 입력하세요.")
            return
        self.show_swatch(1, self.detail_preview.render(value))
        self.apply_button.state(["!disabled"])
        self.message.set("피부의 같은 위치를 비교합니다. 현재 강도로 적용할 수 있습니다.")

    def update_effect(self, *_):
        if self.effect.get() == "normal":
            self.mask_output.pack_forget()
        elif not self.mask_output.winfo_manager():
            self.mask_output.pack(fill="x", before=self.effects_frame)
        if self.effect.get() == "mask":
            self.normal_options.pack_forget()
        else:
            self.normal_options.pack(fill="x", pady=(8, 0))
        self.invalidate()

    def update_mode(self, *_):
        self.invalidate()
        for widget in (self.edit_button, self.source_entry, self.browse_button):
            widget.pack_forget()
        mode = self.mode.get()
        if mode == "auto":
            self.mode_bar.pack_forget()
        else:
            self.mode_bar.pack(fill="x", pady=(9, 0))
        jobs = self.texture_jobs()
        if mode == "edit" and len(jobs) > 1:
            need = [i for i, ids in jobs if self.job_mask(ids) is None]
            done = all(i in self.edited for i in need)
            self.edit_label.set("마스크 다시 편집…" if need and done else "마스크 편집기 열기…")
            if need:
                self.edit_button.pack(side="left")
            self.mask_hint.set("텍스처 {count}개의 마스크가 준비되었습니다." if done else
                               "텍스처 {count}개를 골랐습니다. 편집기에서 텍스처마다 탭을 바꿔 가며 광택을 줄 곳을 고릅니다. 피부 후보가 미리 칠해져 있습니다.",
                               count=len(jobs))
            if len(need) < len(jobs):
                self.mask_hint.set("{hint}\n광택이 이미 있는 텍스처는 그 마스크를 그대로 씁니다.",
                                   hint=Message(self.mask_hint.key, **self.mask_hint.fields))
        elif mode == "edit":
            ready = jobs[0][0] in self.edited
            self.edit_label.set("마스크 다시 편집…" if ready else "마스크 편집기 열기…")
            self.edit_button.pack(side="left")
            self.mask_hint.set("편집한 마스크가 준비되었습니다." if ready else "피부 텍스처에서 광택을 줄 곳을 색상, 브러시 또는 아틀라스 칸으로 고릅니다.")
        elif mode == "file":
            self.source_entry.pack(side="left", fill="x", expand=True)
            self.browse_button.pack(side="right", padx=(6, 0))
            self.mask_hint.set("대상 부위와 UV가 같은 DDS를 고르세요. 빨강(R) 채널을 읽습니다.")
        else:
            self.mask_hint.set("지원하는 모드에서는 텍스처나 메시로 마스크를 만듭니다. 결과는 다음 단계에서 확인하세요.")

    def choose_folder(self):
        path = filedialog.askdirectory(parent=self.window, initialdir=self.root, title=tr("캐릭터 모드 폴더 열기"))
        if path:
            self.set_root(Path(path))

    def choose_ini(self):
        path = filedialog.askopenfilename(parent=self.window, initialdir=self.root, title=tr("캐릭터 INI 열기"),
                                          filetypes=[(tr("캐릭터 INI"), "*.ini")])
        if path:
            target = Path(path).resolve()
            root = self.root if self.root and target.is_relative_to(self.root) else target.parent
            self.set_root(root, target)

    def set_root(self, folder, ini=None):
        self.root = _resolve_existing(folder) if folder else None
        self.open_folder_button.configure(style="TButton" if self.root else "Primary.TButton")
        self.folder_name.set(str(self.root) if self.root else "")
        self.source.set("")
        files = [str(p.relative_to(self.root)) for p in ini_paths(self.root)
                 if p.resolve().is_relative_to(self.root)] if self.root else []
        self.inis.configure(values=files)
        preferred = str(Path(ini).resolve().relative_to(self.root)) if ini else None
        self.ini_name.set(preferred if preferred in files else files[0] if len(files) == 1 and not ini else "")
        self.load_draws()
        if ini and preferred not in files:
            self.message.set("비활성 INI입니다. 모드 폴더에서 사용할 INI를 선택하세요.")
        elif self.root and not files:
            self.message.set("이 폴더에는 활성 INI가 없습니다. 캐릭터 모드 폴더를 선택하세요.")

    def ini(self):
        return self.root / self.ini_name.get()

    def load_draws(self):
        self.tabs.select(self.target)
        self.rows, self.checked, self.hooked = [], set(), set()
        self.hook_masks = {}
        self.groups, self.preferred_atlas = [], None
        self.skin_indexes = []
        self.range_anchor = None
        self.shown_bytes = None
        self.edited = {}
        self.pictures, self.similarities = {}, {}
        self.share_mask.set(False)
        self.search.set("")
        self.update_mode()
        self.undo_button.state(["disabled"])
        self.review_undo.state(["disabled"])
        self.backup_button.state(["!disabled"] if self.ini_name.get() else ["disabled"])
        self.slot_button.state(["disabled"])
        self.optimize_button.state(["disabled"])
        self.opt_item = None
        if self.ini_name.get():
            ini = self.ini()
            self.panel_name.set(default_name(self.root, ini))
            if can_undo(ini):
                self.undo_button.state(["!disabled"])
                self.review_undo.state(["!disabled"])
            try:
                snapshot = ini.read_bytes()
                rows = list_draws(self.root, ini)
                if ini.read_bytes() != snapshot:
                    raise ValueError("목록을 읽는 동안 INI가 변경됐습니다. 다시 여세요.")
                self.shown_bytes, self.rows = snapshot, rows
                self.message.set("방향키로 이동하고 Space로 체크하세요. Ctrl+Shift+클릭은 기존 선택에 범위를 더합니다." if rows
                                 else "연결 가능한 고정 draw가 없습니다. 다른 캐릭터 INI를 선택하세요.")
                try:
                    self.groups = texture_groups(analyze(self.root), rows)
                except (OSError, ValueError, RecursionError):
                    self.groups = []   # The list below still works by hand.
                if self.groups:
                    self.message.set("위에서 텍스처를 고르면 그 텍스처를 쓰는 부위가 모두 선택됩니다.")
                connected = hooked_lines(snapshot)
                self.hooked = {d.id for d in rows if d.line in connected}
                masks = hooked_mask_paths(ini, snapshot)
                self.hook_masks = {d.id: masks[d.line] for d in rows if d.line in masks}
                if has_gloss(snapshot) and not slot_info(snapshot):
                    self.slot_button.state(["!disabled"])
                self.opt_item = inspect_ini_for_optimization(ini, scan_root=self.root)
                if self.opt_item is not None and self.opt_item.can_optimize:
                    self.optimize_button.state(["!disabled"])
                mask = installed_mask(ini) if self.hooked else None
                if mask is not None:
                    # More parts of a connected texture join with that texture's own mask; a texture
                    # without gloss yet (choose_group) gets a new mask of its own.
                    self.mode.set("file")
                    self.source.set(str(mask))
                    self.message.set("광택과 잔결이 연결된 INI입니다. 부위나 다른 텍스처의 마스크는 ‘광택만’으로 더할 수 있고 잔결은 그대로 남습니다. 잔결을 바꾸려면 ‘이 INI 복구…’로 잔결부터 되돌리세요."
                                     if b"$skin_detail_normal" in snapshot else
                                     "이미 광택이 연결된 INI입니다. 연결된 텍스처의 부위는 같은 마스크로 추가되고, 다른 텍스처 버튼을 누르면 그 텍스처의 마스크를 새로 만듭니다.")
            except (OSError, ValueError) as exc:
                self.message.set(exc.args[0] if len(exc.args) == 1 and isinstance(exc.args[0], str) else str(exc))
        else:
            self.message.set("캐릭터 INI를 선택하세요." if self.root else "캐릭터 모드 폴더 또는 INI를 열어 시작하세요.")
        self.skin_indexes = self.skin_groups()
        candidates = [self.groups[i][1] for i in self.skin_indexes]
        if candidates and self.shown_bytes is not None and not has_gloss(self.shown_bytes):
            # First time on this INI: start with the textures that look like skin. One click undoes it.
            for ids in candidates:
                self.checked.update(ids)
            self.preferred_atlas = self.groups[self.skin_indexes[0]][0][0]
            self.message.set("피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 아니면 체크를 해제하세요.",
                             count=len(candidates))
            if len(candidates) > 1 and len(self.split_jobs()) == 1:
                self.message.set("피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 그림이 같아서 마스크 하나로 처리합니다.",
                                 count=len(candidates))
            elif self.suggest_share():
                self.message.set("피부로 보이는 텍스처 {count}개를 미리 체크했습니다. 아틀라스 배치가 대부분 같아서 ‘마스크 하나로’를 켰습니다. 따로 만들려면 끄세요.",
                                 count=len(candidates))
        self.show_groups()
        # With texture buttons the list is only for corrections. Show it when it is all there is,
        # or when it carries the marks of an earlier installation.
        self.show_list.set(not self.groups or bool(self.hooked))
        self.update_list()
        self.filter_rows()
        self.selection_changed()

    def show_groups(self):
        """One button for each set of parts that are drawn with the same color textures."""
        for button in self.group_buttons.winfo_children():
            button.destroy()
        self.group_labels = []
        self.group_vars = []
        self.group_photos = []   # keep the thumbnails alive while the buttons show them
        for index, (files, ids) in enumerate(self.groups[:6]):
            label = (tr("{name} 외 텍스처 {more}개 · 부위 {count}개", name=files[0].name, more=len(files) - 1, count=len(ids))
                     if len(files) > 1 else tr("{name} · 부위 {count}개", name=files[0].name, count=len(ids)))
            if any(i in self.hooked for i in ids):
                label += "  ·  " + tr("광택 있음")
            elif index in self.skin_indexes:
                label += "  ·  " + tr("피부 후보")
            self.group_labels.append(label)
            var = tk.BooleanVar(self.group_buttons, bool(ids) and set(ids) <= self.checked)
            self.group_vars.append(var)
            photo = self.thumbnail(files[0], CARD_THUMB)
            self.group_photos.append(photo)
            card = short_name(files[0].name) + "\n" + tr("부위 {count}개", count=len(ids))
            if len(files) > 1:
                card += f" · +{len(files) - 1}"   # more textures drawn with the same parts
            if label != label.split("  ·  ")[0]:
                card += "\n" + label.split("  ·  ")[-1]
            ttk.Checkbutton(self.group_buttons, text=card, variable=var, style="Texture.Selected.Toolbutton",
                            image=photo, compound="top",
                            command=lambda index=index: self.toggle_group(index)
                            ).grid(row=index // CARD_COLUMNS, column=index % CARD_COLUMNS, sticky="nsew",
                                   padx=(0, 6), pady=(0, 6))
        self.group_hint.set("텍스처를 여러 개 고를 수 있습니다. 텍스처마다 마스크를 따로 만듭니다" if self.groups else
                            "텍스처 연결을 읽지 못했습니다. 아래 목록에서 직접 체크하세요." if self.rows else
                            "INI를 열면 이 모드의 텍스처가 여기에 표시됩니다.")

    def update_list(self):
        """Show or fold the part list. Its checks stay as they are either way."""
        if self.show_list.get():
            self.search_entry.pack(side="right")
            self.search_label.pack(side="right", padx=6)
            self.list_hint.grid()
            self.table.grid()
        else:
            self.search_label.pack_forget()
            self.search_entry.pack_forget()
            self.list_hint.grid_remove()
            self.table.grid_remove()

    def choose_group(self, index):
        """Only this texture: check every part drawn with it and nothing else."""
        if not 0 <= index < len(self.groups):
            return
        self.checked = set(self.groups[index][1])
        self.range_anchor = None
        self.texture_changed(index)

    def toggle_group(self, index):
        """A texture checkbox: add or remove every part drawn with that texture."""
        ids = self.groups[index][1]
        if self.group_vars[index].get():
            self.checked.update(ids)
        else:
            self.checked.difference_update(ids)
        self.range_anchor = None
        shared = self.suggest_share()
        self.texture_changed(index if self.group_vars[index].get() else None)
        if shared:
            self.message.set("체크한 텍스처들의 아틀라스 배치가 대부분 같아서 ‘마스크 하나로’를 켰습니다. 따로 만들려면 끄세요.")

    def split_jobs(self):
        """The checked parts by texture group: [(group index or None, [ids])], most used texture first.
        Parts that are in no texture group go with the first texture."""
        owner = {}
        for index, (_, ids) in enumerate(self.groups):
            for draw in ids:
                owner.setdefault(draw, index)
        split = {}
        for draw in sorted(self.checked):
            split.setdefault(owner.get(draw), []).append(draw)
        if None in split and len(split) > 1:
            rest = split.pop(None)
            first = min(split)
            split[first] = sorted(split[first] + rest)
        # Textures with the same picture under other names (AstraTorsoA and AstraLegsA, say) share a mask.
        merged = []
        for index, ids in sorted(split.items(), key=lambda item: (item[0] is None, item[0])):
            twin = next((job for job in merged if index is not None and job[0] is not None
                         and self.same_picture(self.groups[job[0]][0][0], self.groups[index][0][0])), None)
            if twin is None:
                merged.append((index, list(ids)))
            else:
                twin[1].extend(ids)
                twin[1].sort()
        return merged

    def picture(self, path):
        """(full size, a copy at most 640 px wide) of a texture, or None when it cannot be read."""
        key = str(path)
        if key not in self.pictures:
            try:
                with Image.open(path) as image:
                    small = image.convert("RGBA")
                    size = image.size
                small.thumbnail((640, 640), Image.Resampling.NEAREST)
                self.pictures[key] = size, small
            except (OSError, ValueError, SyntaxError, NotImplementedError, Image.DecompressionBombError):
                self.pictures[key] = None
        return self.pictures[key]

    def thumbnail(self, path, size):
        """A small picture of a texture for its button. An unreadable texture gets an empty square,
        so that the names still line up."""
        picture = self.picture(path)
        cell = Image.new("RGBA", (size, size))
        if picture is not None:
            small = picture[1].convert("RGB")   # many diffuse maps keep other data in alpha
            small.thumbnail((size, size), Image.Resampling.BOX)
            cell.paste(small, ((size - small.width) // 2, (size - small.height) // 2))
        return ImageTk.PhotoImage(cell, master=self.window)

    def similarity(self, first, second):
        """How much of two textures is the same picture, 0 to 1 (compared at a small size).
        Remembered per pair: every click on the part list asks again for the same pairs."""
        key = tuple(sorted((str(first), str(second))))
        if key not in self.similarities:
            a, b = self.picture(first), self.picture(second)
            if a is None or b is None or a[0] != b[0]:
                self.similarities[key] = 0.0
            else:
                a, b = (np.asarray(p[1].convert("RGB").resize((96, 96), Image.Resampling.BOX), dtype=np.int16)
                        for p in (a, b))
                self.similarities[key] = float((np.abs(a - b).max(axis=2) <= 8).mean())
        return self.similarities[key]

    def coverage(self, data):
        """A copy of the decoded mask in DDS bytes. The preview, the skin-detail comparison and the
        enlarged view all show the masks of one plan, so each is decoded once per plan."""
        if data not in self.coverages:
            self.coverages[data] = read_coverage(data)
        return self.coverages[data].copy()

    def skin_share(self, path):
        """Share of the texture the skin suggestion marks, 0 to 1."""
        from oilskin_suggest import suggest_mask
        picture = self.picture(path)
        if picture is None:
            return 0.0
        try:
            mask, _ = suggest_mask(picture[1])
        except (ValueError, ImportError):
            return 0.0
        return float((np.asarray(mask) > 127).mean())

    def skin_groups(self):
        """Texture groups that look like skin: named like skin (Body, Torso, Legs…), and by the skin
        suggestion at least a quarter skin with three or more parts. BodyB is often boots or a
        backpack. If none qualifies, the named group with the most parts."""
        named = [i for i, (files, _) in enumerate(self.groups[:6]) if skin_candidate(files)]
        strong = [i for i in named if len(self.groups[i][1]) >= 3 and self.skin_share(self.groups[i][0][0]) >= 0.25]
        return strong or named[:1]

    def same_picture(self, first, second):
        return self.similarity(first, second) >= 0.99

    def suggest_share(self):
        """Turn on one mask for all when the checked textures mostly share one atlas layout
        (only one quarter differs, say). The user can still turn it off."""
        split = self.split_jobs()
        if len(split) < 2 or self.share_mask.get() or any(i is None for i, _ in split):
            return False
        first = self.groups[split[0][0]][0][0]
        if all(self.similarity(first, self.groups[i][0][0]) >= 0.6 for i, _ in split[1:]):
            self.share_mask.set(True)
            return True
        return False

    def texture_jobs(self):
        """One (group, ids) per mask to make: one per texture, or one in all when they share a mask."""
        split = self.split_jobs()
        if len(split) > 1 and not self.share_mask.get():
            return split
        return [(split[0][0] if split else None, sorted(self.checked))]

    def job_mask(self, ids):
        """The mask that already connects some of these parts or others of their texture, or None."""
        texture = [i for _, group_ids in self.groups if set(group_ids) & set(ids) for i in group_ids]
        return next((self.hook_masks[i] for i in (*ids, *texture) if i in self.hook_masks), None)

    def connection(self):
        """(texture group, its connected mask or None) when the checked parts are of one texture."""
        jobs = self.texture_jobs()
        if len(jobs) == 1 and jobs[0][0] is not None:
            return jobs[0][0], self.job_mask(jobs[0][1])

    def follow_connection(self):
        """On a connected INI, use the checked texture's own mask, or start a new one."""
        if not self.hook_masks or self.connection() is None:
            return
        index, mask = self.connection()
        if mask is not None:
            self.mode.set("file")
            self.source.set(str(mask))
        else:
            self.mode.set("edit")
            self.source.set("")
            self.message.set("{name}에는 아직 광택이 없습니다. ‘다음 · 마스크 선택’에서 이 텍스처의 마스크를 새로 만드세요.",
                             name=self.groups[index][0][0].name)

    def texture_changed(self, index):
        self.filter_rows()
        self.selection_changed()
        jobs = self.texture_jobs()
        if index is not None:
            self.preferred_atlas = self.groups[index][0][0]
        if len(jobs) > 1:
            self.message.set("텍스처 {count}개를 골랐습니다. 텍스처마다 마스크를 만들어 한 번에 적용합니다. 같은 아틀라스 배치면 ‘마스크 하나로’를 체크하세요.",
                             count=len(jobs))
            return
        index = jobs[0][0]
        if index is None or not self.checked:
            return
        files, ids = self.groups[index]
        self.preferred_atlas = files[0]
        self.message.set("{name}을(를) 쓰는 부위 {count}개를 체크했습니다. 목록에서 빼거나 더할 수 있습니다.",
                         name=files[0].name, count=len(ids))
        same = [g for g, (_, group_ids) in enumerate(self.groups) if group_ids and set(group_ids) <= self.checked]
        if len(same) > 1 and len(self.split_jobs()) == 1:
            self.message.set("그림이 같은 텍스처 {count}개라 마스크 하나로 처리합니다. 부위 {parts}개를 체크했습니다.",
                             count=len(same), parts=len(self.checked))
        # An INI can carry one mask per texture (upper and lower body in separate textures, say).
        self.follow_connection()

    def row_label(self, draw):
        """The part's comment from the mod as it is, with our own marks in the current language."""
        label = draw.label if draw.label != "(unlabelled)" else tr("주석 없음")
        return label + "  ·  " + tr("광택 연결됨") if draw.id in self.hooked else label

    def filter_rows(self, *_):
        focus = self.draws.focus()
        self.draws.delete(*self.draws.get_children())
        query = self.search.get().strip().casefold()
        for d in self.rows:
            label = self.row_label(d)
            if query and query not in f"{d.id} {label} {d.section} {d.count} {d.first}".casefold():
                continue
            self.draws.insert("", "end", iid=str(d.id), tags=("checked",) if d.id in self.checked else (),
                              values=("✓" if d.id in self.checked else "□", d.id,
                               label, d.section, f"{d.count} / {d.first} / {d.base}", d.line))
        visible = self.draws.get_children()
        if self.range_anchor not in visible:
            self.range_anchor = None
        if visible:
            self.draws.focus(focus if focus in visible else visible[0])
            self.draws.selection_set([item for item in visible if int(item) in self.checked])
            self.empty_label.place_forget()
        else:
            self.empty_text.set("검색 결과가 없습니다." if query else "표시할 부위가 없습니다." if self.ini_name.get()
                                else "INI를 열면 적용 가능한 부위가 여기에 표시됩니다.")
            self.empty_label.place(relx=.5, rely=.62, anchor="center")
        self.update_counter()

    def update_counter(self):
        self.counter.set("표시 {shown}/{total}   ·   선택 {selected}개", shown=len(self.draws.get_children()),
                         total=len(self.rows), selected=len(self.checked))

    def click_row(self, event):
        if self.draws.identify_region(event.x, event.y) == "cell":
            return self.toggle_row(self.draws.identify_row(event.y), event.state)

    def move_row_focus(self, event):
        focus = self.draws.focus()
        if focus:
            target = self.draws.prev(focus) if event.keysym == "Up" else self.draws.next(focus)
            if target:
                self.draws.see(target)
                if event.state & SHIFT_MASK:
                    self.range_anchor = self.range_anchor or focus
                    return self.toggle_row(target, event.state)
                self.range_anchor = target
                self.draws.focus(target)
        return "break"

    def toggle_row(self, item, state=0):
        if not item:
            return "break"
        visible = self.draws.get_children()
        before, connection = self.checked.copy(), self.connection()
        if state & SHIFT_MASK:
            self.range_anchor = self.range_anchor or item
            start, end = sorted((visible.index(self.range_anchor), visible.index(item)))
            if not state & CONTROL_MASK:
                self.checked.difference_update(map(int, visible))
            self.checked.update(map(int, visible[start:end + 1]))
        else:
            self.range_anchor = item
            self.checked.symmetric_difference_update({int(item)})
        self.draws.focus_set()
        self.draws.focus(item)
        for number in before ^ self.checked:
            checked = number in self.checked
            self.draws.item(str(number), tags=("checked",) if checked else ())
            self.draws.set(str(number), "check", "✓" if checked else "□")
        self.draws.selection_set([row for row in visible if int(row) in self.checked])
        self.selection_changed()
        if self.checked and (not before or self.connection() != connection):
            self.follow_connection()   # another texture now; a mask chosen by hand stays otherwise
        return "break"

    def selection_changed(self):
        for (_, ids), var in zip(self.groups, self.group_vars):
            var.set(bool(ids) and set(ids) <= self.checked)
        if len(self.split_jobs()) > 1:
            self.share_check.grid()
        else:
            self.share_check.grid_remove()
            self.share_mask.set(False)  # A later second texture gets its own choice.
        many = len(self.texture_jobs()) > 1
        for value, button in (*self.mode_buttons.items(), *self.effect_buttons.items()):
            if value not in ("edit", "mask"):
                button.state(["disabled"] if many else ["!disabled"])
        if many and self.mode.get() != "edit":
            self.mode.set("edit")
        if many and self.effect.get() != "mask":
            self.effect.set("mask")
        self.update_mode()   # begins with invalidate()
        self.update_counter()
        self.tabs.tab(self.recipe, state="normal" if self.checked else "disabled")
        self.next_button.state(["!disabled"] if self.checked else ["disabled"])

    def choose_source(self):
        path = filedialog.askopenfilename(parent=self.window, initialdir=self.root,
                                          title=tr("기존 피부 마스크 열기"), filetypes=[(tr("DDS 마스크"), "*.dds")])
        if path:
            self.source.set(path)

    def run_editor(self, **options):
        """The mask editor's result: None when it was closed without one, False after showing its error."""
        try:
            return select_mask(self.root, dds_resources(self.root), parent=self.window, **options)
        except (OSError, ValueError, RuntimeError, NotImplementedError, Image.DecompressionBombError) as exc:
            self.error("마스크 편집", exc)
            return False

    def edit_mask(self):
        jobs = self.texture_jobs()
        if len(jobs) > 1:
            return self.edit_masks(jobs)
        index = jobs[0][0]
        selection = self.run_editor(previous=self.edited.get(index),
                                    prefer=self.preferred_atlas if index is None else self.groups[index][0][0])
        if selection is None or selection is False:
            return False
        self.edited[index] = selection
        self.update_mode()
        return True

    def edit_masks(self, jobs):
        """One editor window with a tab for each chosen texture that has no mask yet."""
        need = [index for index, ids in jobs if self.job_mask(ids) is None]
        if not need:
            return True
        textures = [(self.groups[i][0][0].name, self.groups[i][0][0], self.edited.get(i)) for i in need]
        if len(textures) == 1:
            chosen = self.run_editor(previous=textures[0][2], prefer=textures[0][1])
            chosen = [chosen] if chosen is not None and chosen is not False else chosen
        else:
            chosen = self.run_editor(textures=textures)
        if chosen is None or chosen is False:
            return False
        self.edited.update(zip(need, chosen))
        self.update_mode()
        return True

    def plan_textures(self, ini, jobs):
        """One plan that connects each texture with its own mask, or None if a mask is still missing."""
        if any(i not in self.edited for i, ids in jobs if self.job_mask(ids) is None) and not self.edit_masks(jobs):
            self.message.set("편집을 마친 뒤 미리보기를 열 수 있습니다.")
            return None
        plan = None
        for index, ids in jobs:
            existing = self.job_mask(ids)
            payload = (prepare_mask(self.root, source=existing) if existing is not None else
                       selection_payload(self.edited[index].mask, "mask"))
            plan = make_plan(self.root, ini, ids, payload,
                             mask_name=self.mask_name.get().strip() or "OilSkin_Body_Mask.dds",
                             mask_source=existing, panel_name=self.panel_name.get().strip() or None, after=plan)
        return plan

    def error(self, title, exc):
        hint, context = install_warning(title, exc)
        self.message.set(hint)
        description = tr(hint)
        if context:
            description += "\n\n" + str(context)
        messagebox.showerror(tr(title), description, parent=self.window)

    def show_hook_conflict(self, error):
        ini = self.ini()
        title = {"normal": "이미 피부 잔결 토글이 있습니다.",
                 "fx": "선택한 부위에서 다른 효과가 같은 자리를 사용합니다."}
        self.conflict_title.set(title.get(error.kind, "선택한 부위에는 이미 피부광이 연결돼 있습니다."))
        if error.line is None:
            self.conflict_location.set("{file}", file=error.path.name)
        else:
            self.conflict_location.set("{file} · [{section}] · {line}행", file=error.path.name,
                                       section=error.section, line=error.line)
        many = len(self.texture_jobs()) > 1   # skin detail is made for one texture at a time
        if error.kind == "normal" or many:
            self.conflict_normal.pack_forget()
        else:
            self.conflict_normal.pack(anchor="w", before=self.conflict_back, pady=(4, 5))
        other_normal = error.kind == "normal" and error.path.resolve() != ini.resolve()
        recoverable = not other_normal and can_undo(ini)
        if recoverable:
            self.conflict_help.set("현재 설치를 되돌리고 다시 시작하려면 ‘이 INI 복구…’를 누르세요."
                                   if error.kind == "normal" else
                                   "기존 효과를 유지하려면 잔결 노말만 미리 보세요. 처음부터 다시 하려면 이 INI의 마지막 설치를 복구하세요.")
            self.conflict_undo.pack(anchor="w", before=self.conflict_back, pady=(0, 5))
        else:
            if other_normal:
                self.conflict_help.set("토글이 들어 있는 {file}을 ‘INI 열기…’로 열어 복구 가능 여부를 확인하세요.", file=error.path.name)
            else:
                self.conflict_help.set("자동 복구에 쓸 설치 기록이나 확인된 백업이 없습니다. 처음부터 다시 하려면 직접 보관한 원본 INI를 사용하세요.")
            self.conflict_undo.pack_forget()
        if many and error.kind != "normal":
            self.conflict_help.set("텍스처를 여러 개 골랐을 때는 잔결 노말만 만들 수 없습니다. 적용 부위로 돌아가 텍스처를 하나만 고르세요.")
        self.review_content.pack_forget()
        self.conflict_panel.pack(fill="both", expand=True)
        self.tabs.tab(self.review, state="normal")
        self.tabs.select(self.review)
        self.message.set("이번 미리보기에서는 파일을 변경하지 않았습니다.")
        (self.conflict_normal if error.kind != "normal" and not many else
         self.conflict_undo if recoverable else self.conflict_back).focus_set()

    def preview_normal_only(self):
        self.effect.set("normal")
        self.preview()

    def preview(self):
        self.invalidate()
        if not self.checked:
            return
        try:
            ini = self.ini()
            if ini.read_bytes() != self.shown_bytes:
                self.load_draws()
                raise ValueError("목록을 연 뒤 INI가 변경됐습니다. 적용할 부위를 다시 선택하세요.")
            self.message.set("미리보기를 준비하고 있습니다…")
            self.window.update_idletasks()
            jobs = self.texture_jobs()
            skipped = set()
            if len(jobs) > 1:
                plan = self.plan_textures(ini, jobs)
                if plan is None:
                    return
            else:
                if self.mode.get() == "file":
                    path = _resolve_existing(self.root / self.source.get().strip())
                    stat = path.stat()
                    mask = prepare_mask(self.root, source=path)
                    self.source_stamp = (path, stat.st_size, stat.st_mtime_ns)
                elif self.mode.get() == "edit":
                    if jobs[0][0] not in self.edited and not self.edit_mask():
                        self.message.set("편집을 마친 뒤 미리보기를 열 수 있습니다.")
                        return
                    mask = selection_payload(self.edited[jobs[0][0]].mask, self.effect.get())
                else:
                    mask = prepare_mask(self.root, effect=self.effect.get())
                chosen = set(self.checked)
                reason = ""
                while chosen:
                    try:
                        plan = make_plan(self.root, ini, sorted(chosen), mask,
                                         mask_name=self.mask_name.get().strip() or "OilSkin_Body_Mask.dds",
                                         effect=self.effect.get(), normal_key=self.normal_key.get().strip(),
                                         normal_intensity=20 if self.effect.get() == "mask" else self.noise_value(),
                                         mask_source=self.source_stamp[0] if self.source_stamp else None,
                                         panel_name=self.panel_name.get().strip() or None)
                        break
                    except NormalPartsError as exc:
                        if ini.read_bytes() != self.shown_bytes:
                            self.load_draws()
                            raise ValueError("목록을 연 뒤 INI가 변경됐습니다. 적용할 부위를 다시 선택하세요.") from None
                        rejected = {p.draw_id for p in exc.issues}
                        if not rejected or not rejected.issubset(chosen):
                            raise RuntimeError("적용할 부위를 다시 선택하세요.") from None
                        reason = reason or exc.issues[0].reason
                        skipped.update(rejected)
                        chosen.difference_update(rejected)
                else:
                    return self.no_normal_parts(len(skipped), reason)
            if skipped:
                self.checked = chosen
                self.filter_rows()
            if plan.original != self.shown_bytes:
                self.load_draws()
                raise ValueError("미리보기를 만드는 동안 INI가 변경됐습니다. 적용할 부위를 다시 선택하세요.")
            if plan.effect == "mask" and plan.patched == plan.original:
                self.show_hook_conflict(ExistingHookError("managed", ini, "OilSkin is already connected."))
                return
            self.show_plan(plan)
            self.show_skipped_parts(skipped)
            self.plan = plan
            self.tabs.tab(self.review, state="normal")
            self.tabs.select(self.review)
            self.apply_button.state(["!disabled"])
            self.message.set("아직 저장하지 않았습니다. 부위와 마스크가 맞으면 적용하세요.")
        except ExistingHookError as exc:
            self.show_hook_conflict(exc)
        except (OSError, ValueError, RuntimeError, NotImplementedError, Image.DecompressionBombError) as exc:
            self.error("미리보기", exc)

    def no_normal_parts(self, count, reason):
        """No selected part has a usable normal. Say so, and keep every check as the user left it."""
        text = tr("선택한 {count}개 부위 모두 원본 노말을 확인할 수 없어 잔결 노말을 만들 수 없습니다.\n사유: {reason}\n\n체크한 부위는 그대로 두었습니다.",
                  count=count, reason=tr(reason))
        if self.effect.get() == "both":
            if messagebox.askyesno(tr("잔결 노말"), text + "\n\n" + tr("효과를 ‘광택만’으로 바꿔서 미리 볼까요?"), parent=self.window):
                self.effect.set("mask")
                return self.preview()
        else:
            messagebox.showwarning(tr("잔결 노말"), text + "\n\n" + tr("다른 부위를 고르거나 효과를 ‘광택만’으로 바꾸세요."),
                                   parent=self.window)
        self.message.set("원본 노말을 확인할 수 없어 미리보기를 만들지 않았습니다. 체크한 부위는 그대로입니다.")

    def show_plan(self, plan):
        self.review_layout = None
        masks = plan.masks()
        tw, th = (138, 118) if plan.effect == "mask" else (90, 72)
        tw = tw if len(masks) == 1 else min(330, 108 * len(masks))
        self.thumb.configure(width=tw, height=th)
        red = self.coverage(plan.payload)
        width, height = red.size
        if len(masks) > 1:
            red = mask_strip([self.coverage(data) for data in masks.values()], height=256)
        red.thumbnail((tw - 6, th - 6), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(red, master=self.window)
        self.thumb.delete("all")
        self.thumb.create_image(tw // 2, th // 2, image=self.photo)
        ids = ", ".join(map(str, plan.draw_ids[:12]))
        if len(plan.draw_ids) > 12:
            ids = Message("{ids} 외 {extra}개", ids=ids, extra=len(plan.draw_ids) - 12)
        action = "기존 DDS 사용" if all(path.exists() for path in masks) else "DDS 생성"
        backup = ini_backup_path(plan.ini, plan.original, normal=plan.effect != "mask")
        if plan.effect == "mask":
            self.normal_compare.pack_forget()
            self.status.set("{width} × {height} px   ·   흰색 = 광택   ·   부위 ID {ids}\n"
                            "캐릭터 INI    {ini}\n{action}    {dds}\n원본 백업    {backup}",
                            width=width, height=height, ids=ids, ini=plan.ini.relative_to(self.root),
                            action=Message(action), backup=backup.name,
                            dds=", ".join(str(path.relative_to(self.root)) for path in masks))
        else:
            summary = ("{width} × {height} px   ·   부위 ID {ids}   ·   {ini}\n"
                       "잔결 노말    {normals}\n원본 ↔ 잔결    {hotkey}")
            if plan.effect == "both":
                summary += "\n광택 마스크    {mask}"
            self.status.set("{summary}\n적용 직전 INI 백업    {backup}", backup=backup.name,
                            summary=Message(summary, width=width, height=height, ids=ids, ini=plan.ini.name,
                                            normals=", ".join(map(str, plan.normal_files)), hotkey=plan.normal_key,
                                            mask=plan.dds.name))
            self.show_normal_comparison(plan)
        self.diff.configure(state="normal")
        self.diff.delete("1.0", "end")
        for line in (plan.diff or tr("INI 변경 없음")).splitlines():
            tag = "add" if line.startswith("+") else "remove" if line.startswith("-") else ""
            self.diff.insert("end", line + "\n", tag)
        self.diff.configure(state="disabled")

    def show_skipped_parts(self, skipped):
        if skipped:
            values = sorted(skipped)
            ids = ", ".join(map(str, values[:8]))
            if len(values) > 8:
                ids = Message("{ids} 외 {extra}개", ids=ids, extra=len(values) - 8)
            self.normal_scope.set("원본 노말을 확인할 수 없어 {count}개 부위를 자동 해제했습니다. ID {ids}",
                                  count=len(skipped), ids=ids)
            self.normal_scope_label.pack(fill="x", before=self.comparison_pair)
        else:
            self.normal_scope_label.pack_forget()

    def show_normal_comparison(self, plan):
        from oilskin_normal import prepare_detail_preview

        name = next(iter(plan.normal_sources))
        mask = self.coverage(plan.normal_mask_payload or plan.payload)
        self.detail_preview = prepare_detail_preview(plan.read_normal_source(name), mask, size=(80, 30))
        self.show_swatch(0, self.detail_preview.original)
        self.show_swatch(1, self.detail_preview.render(plan.normal_intensity))
        self.normal_compare.pack(fill="x", before=self.diff_heading, pady=(0, 4))

    def show_swatch(self, index, patch):
        size = (patch.width * 3, patch.height * 3)
        photo = ImageTk.PhotoImage(patch.resize(size, Image.Resampling.NEAREST), master=self.window)
        label = self.comparison_labels[index]
        label.configure(image=photo)
        label.image = photo

    def expand_mask(self):
        if not self.plan:
            return
        masks = self.plan.masks()
        red = self.coverage(self.plan.payload)
        title = tr("피부 마스크") if self.plan.effect == "normal" else self.plan.dds.name
        if len(masks) > 1:
            red = mask_strip([self.coverage(data) for data in masks.values()], height=min(2048, red.height))
            title = " · ".join(path.name for path in masks)
        MaskViewer(self.window, title, red)

    def apply(self):
        if self.plan is None:
            return
        try:
            if self.source_stamp:
                path, size, timestamp = self.source_stamp
                info = path.stat()
                if (info.st_size, info.st_mtime_ns) != (size, timestamp):
                    raise ValueError("원본 마스크가 바뀌었습니다. 미리보기를 다시 확인하세요.")
            value = None if self.plan.effect == "mask" else self.noise_value()
            if self.plan.effect != "mask" and value is None:
                return
            self.apply_button.state(["disabled"])
            self.message.set("파일에 적용하고 있습니다…")
            self.window.update_idletasks()
            result = self.plan.apply(normal_intensity=value)
            name = self.plan.ini.name
            self.load_draws()
            if result.startswith("Already installed"):
                self.message.set("{name}에 이미 같은 설정이 적용돼 있습니다.", name=name)
            else:
                backup, _ = rollback_preview(self.ini())
                self.message.set("{name} 적용 완료 · 백업 {backup}\n게임에서 F10을 누르세요. 되돌리려면 ‘이 INI 복구…’를 누르세요.",
                                 name=name, backup=backup.name if backup else "—")
                self.offer_next(name)
        except (OSError, ValueError, RuntimeError) as exc:
            self.invalidate()
            self.error("적용 실패", exc)

    def offer_next(self, name):
        """After an apply: check the skin textures of this INI that still have no gloss, and say so."""
        rest = [i for i in self.skin_indexes if not any(d in self.hooked for d in self.groups[i][1])]
        if not rest:
            return
        for index in rest:
            self.checked.update(self.groups[index][1])
        self.suggest_share()
        self.texture_changed(rest[0])
        self.message.set("{name} 적용 완료 · 게임에서 F10으로 확인하세요.\n아직 광택이 없는 피부 텍스처 {texture}을(를) 체크해 두었습니다. ‘다음 · 마스크 선택’으로 이어서 하세요.",
                         name=name, texture=", ".join(self.groups[i][0][0].name for i in rest))

    def open_backup_folder(self):
        ini = self.ini()
        try:
            backup, _ = rollback_preview(ini, export_normal=True)
            os.startfile(ini.parent)
            if backup:
                self.message.set("백업 파일    {path}", path=backup)
            else:
                self.message.set("INI·백업 폴더    {path}", path=ini.parent)
        except (OSError, ValueError, RuntimeError) as exc:
            self.error("백업 폴더 열기", exc)

    def optimize_current(self):
        """Upgrade the currently opened OilSkin INI + mask DDS to the v3.4 coalesced/BC4 layout."""
        if not self.ini_name.get():
            return
        ini = self.ini()
        try:
            item = inspect_ini_for_optimization(ini, scan_root=self.root)
            if item is None or not item.can_optimize:
                self.load_draws()
                self.message.set("{name}은(는) 이미 새 양식으로 최적화돼 있습니다.", name=ini.name)
                return
            prompt = tr("{name}을(를) 새 양식으로 최적화할까요?\nINI 훅    {hooks}\n마스크 DDS    {dds}\n\n적용 전 기존 INI만 모드 폴더 안에 .bak으로 백업합니다.",
                        name=ini.name, hooks=describe_hook_change(item), dds=describe_dds_change(item))
            if not messagebox.askyesno(tr("기존 연결 최적화"), prompt, parent=self.window):
                return
            res = apply_optimization(item, backup_ini_in_mod=True)
            self.load_draws()
            if res.changed:
                bk = res.backup_ini.name if res.backup_ini else "—"
                self.message.set("{name} 최적화 완료 · INI 백업 {backup} · 마스크 {saved} 절감 · 게임에서 F10을 누르세요.",
                                 name=ini.name, backup=bk, saved=f"{res.saved_bytes / 1048576:.1f} MB")
        except (OSError, ValueError, RuntimeError) as exc:
            self.error("기존 연결 최적화", exc)

    def open_batch_optimizer(self):
        """Open the folder-wide preview table; defaults to the enclosing Mods root when found."""
        folder = self.root
        if folder is not None:
            for anc in (folder, *folder.parents):
                if anc.name.casefold() == "mods":
                    folder = anc
                    break
        BatchOptimizeWindow(self.window, folder, on_done=self.load_draws if self.ini_name.get() else None)

    def add_slot(self):
        """Give an INI with OilSkin lines but no character slot its slot in the OilSkin panel."""
        ini = self.ini()
        name = self.panel_name.get().strip() or default_name(self.root, ini)
        try:
            backup = add_slot_to_ini(ini, name_picture(name), character_id(self.root, ini))
        except (OSError, ValueError) as exc:
            self.error("캐릭터 슬롯 추가", exc)
            return
        self.load_draws()
        self.panel_name.set(name)
        if backup is None:
            self.message.set("캐릭터 슬롯을 추가했습니다. OilSkin 패널에 ‘{name}’으로 표시됩니다 · 게임에서 F10을 누르세요.", name=name)
        else:
            self.message.set("캐릭터 슬롯을 추가했습니다. 원래 INI는 {backup}에 보관했습니다 · OilSkin 패널에 ‘{name}’으로 표시됩니다 · 게임에서 F10을 누르세요.",
                             name=name, backup=backup.name)

    def undo(self):
        ini = self.ini()
        try:
            source, receipt = rollback_preview(ini)
            if source is None:
                self.load_draws()
                self.message.set("자동 복구에 쓸 설치 기록이나 확인된 백업이 없습니다. 처음부터 다시 하려면 직접 보관한 원본 INI를 사용하세요.")
                return
            prompt = (tr("{backup}을 사용해 이전 광택 연결을 되돌릴까요?\n\n현재 INI도 별도로 보관하고 DDS는 그대로 둡니다.", backup=source.name)
                      if receipt is None else tr("{name}의 마지막 적용을 되돌릴까요?\n적용 직전 백업    {backup}\n\n툴킷이 만든 DDS 중 더 이상 쓰이지 않는 파일도 정리합니다.", name=ini.name, backup=source.name))
            if not messagebox.askyesno(tr("설치 복구"), prompt, parent=self.window):
                return
            kept = False
            try:
                result = undo_install(ini, expected_legacy=source if receipt is None else None, expected_record=receipt)
            except UndoBlocked:
                if receipt is None:
                    raise
                if not messagebox.askyesno(tr("설치 복구"), tr(
                        "적용한 뒤 INI나 DDS가 바뀌어서 적용 전 상태 그대로는 되돌릴 수 없습니다.\n\n"
                        "툴킷이 넣은 줄만 지우고, 직접 고친 내용과 바뀐 DDS는 그대로 둘까요?\n"
                        "지금 INI는 같은 폴더에 {name}.before-oilskin-undo.bak으로 보관합니다.", name=ini.name),
                        parent=self.window):
                    self.message.set("복구하지 않았습니다. INI와 DDS는 그대로입니다.")
                    return
                result = undo_install(ini, expected_record=receipt, keep_edits=True)
                kept = True
            self.load_draws()
            if kept:
                self.message.set("툴킷이 넣은 줄만 지웠습니다. 직접 고친 내용은 그대로입니다 · 게임에서 F10을 누르세요.")
            elif receipt is None:
                self.message.set(result)
            elif result.startswith("Restored"):
                self.message.set("최근 적용을 되돌렸습니다. 백업 {backup} · 게임에서 F10을 누르세요.", backup=source.name)
            else:
                self.message.set("이 INI의 설치 기록이 없습니다.")
        except (OSError, ValueError, RuntimeError) as exc:
            self.error("복구 중단", exc)


def launch_install_ui(root=None, ini=None):
    window = tk.Tk()
    try:
        InstallWindow(window, root, ini)
        window.mainloop()
    finally:
        try:
            window.destroy()
        except tk.TclError:
            pass

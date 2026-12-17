"""Author an OilSkin mask from an arbitrary mod's textures at the atlas resolution."""

from collections import deque
from dataclasses import dataclass
import io
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from oilskin_i18n import Message, __version__, tr, texture_error_text
from oilskin_tiles import cell_at, cell_bounds, paint_cells, parse_cells
from oilskin_viewport import AtlasViewport, wheel_steps


def color_selection(reference, point, channel, tolerance):
    """Select texels within the given per-channel distance of the clicked texel."""
    sampled = reference.getpixel(point)
    channels = list(range(3)) if channel == "RGB" else ["RGBA".index(channel)]
    mask = None
    for index in channels:
        value = sampled[index]
        lut = [255 if abs(i - value) <= tolerance else 0 for i in range(256)]
        match = reference.getchannel(index).point(lut)
        mask = match if mask is None else ImageChops.darker(mask, match)
    return mask


def connected_selection(mask, point):
    """Keep the four-connected component. Visit complete scanline runs at a time."""
    width, height = mask.size
    pending = deque()
    source = bytearray(mask.tobytes())
    result = bytearray(len(source))

    def mark(seed):
        row = seed - seed % width
        left = max(row, source.rfind(b"\x00", row, seed) + 1)
        right = source.find(b"\x00", seed, row + width)
        if right < 0:
            right = row + width
        source[left:right] = b"\x00" * (right - left)
        result[left:right] = b"\xff" * (right - left)
        pending.append((row, left - row, right - row))
        return right

    seed = point[1] * width + point[0]
    if source[seed]:
        mark(seed)
    while pending:
        row, left, right = pending.popleft()
        for neighbor in (row - width, row + width):
            if not 0 <= neighbor < width * height:
                continue
            cursor, end = neighbor + left, neighbor + right
            while cursor < end:
                seed = source.find(b"\xff", cursor, end)
                if seed < 0:
                    break
                cursor = mark(seed)
    return Image.frombytes("L", mask.size, bytes(result))


def brush_stroke(mask, points, radius, value):
    draw = ImageDraw.Draw(mask)
    if len(points) > 1:
        draw.line(points, fill=value, width=2 * radius + 1)
    for x, y in points:
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=value)


@dataclass
class Edit:
    mode: str
    value: int
    points: list
    amount: int
    channel: str = "RGB"

    def apply(self, mask, reference):
        if self.mode == "brush":
            brush_stroke(mask, self.points, self.amount, self.value)
        else:
            point = self.points[0]
            selected = color_selection(reference, point, self.channel, self.amount)
            if self.mode == "connected":
                selected = connected_selection(selected, point)
            mask.paste(self.value, (0, 0), selected)


@dataclass
class Suggestion:
    mask: Image.Image

    def apply(self, mask, reference):
        mask.paste(self.mask, (0, 0))


@dataclass
class TileEdit:
    columns: int
    rows: int
    indices: tuple
    value: int

    def apply(self, mask, reference):
        paint_cells(mask, self.columns, self.rows, self.indices, self.value)


@dataclass
class MaskSelection:
    atlas: Path
    reference: Path | None
    edits: tuple
    mask: Image.Image


def save_mask(mask, output, preview=None):
    from oilskin_mod_files import write_new
    from oilskin_mask_dds import dds_bytes_bc4, read_coverage

    output = Path(output)
    targets = [output]
    if preview is not None:
        preview = Path(preview)
        if preview.suffix.lower() != ".png":
            raise ValueError(tr("PNG 경로의 확장자는 .png여야 합니다."))
        targets.append(preview)
    if output.suffix.lower() != ".dds":
        raise ValueError(tr("DDS 경로의 확장자는 .dds여야 합니다."))
    for path in targets:
        if path.exists() or path.is_symlink():
            raise FileExistsError(tr("이미 있는 파일입니다. 새 이름을 선택하세요.\n{path}", path=path))
    if not mask.getbbox():
        raise ValueError(tr("현재 선택된 피부 영역이 없습니다."))
    payload = dds_bytes_bc4(mask, max_dim=2048, half_res=True)
    write_new(output, payload)
    if preview is not None:
        try:
            with io.BytesIO() as buffer:
                read_coverage(payload).save(buffer, format="PNG")
                write_new(preview, buffer.getvalue())
        except BaseException:
            output.unlink(missing_ok=True)
            raise


def read_texture(path):
    with Image.open(path) as image:
        return image.convert("RGBA")


def texture_priority(path):
    name = path.stem.lower()
    diffuse = any(x in name for x in ("diffuse", "albedo", "basecolor"))
    body = any(x in name for x in ("body", "skin", "바디", "피부"))
    other_map = any(x in name for x in ("normal", "lightmap", "material", "mask"))
    return (other_map, not (body and diffuse), not diffuse, not body, str(path).casefold())


def action_icon(add, color, size):
    """Brush or eraser with a separate +/- mark, drawn without a symbol font."""
    shape = Image.new("L", (112, 96))
    pen = ImageDraw.Draw(shape)
    if add:
        # Tapered handle, ferrule and bristles.
        pen.polygon([(31,46),(60,9),(67,5),(71,9),(70,15),(40,54)], fill=255)
        pen.polygon([(20,53),(29,44),(41,55),(32,64)], fill=255)
        pen.polygon([(9,81),(12,73),(13,62),(19,56),(28,57),
                     (32,64),(29,71),(22,77)], fill=255)
    else:
        pen.polygon([(6,54),(43,12),(52,12),(71,28),(71,35),
                     (34,78),(26,78),(6,61)], fill=255)
        pen.polygon([(15,55),(29,39),(49,56),(35,72),(29,72),(15,60)], fill=0)
    pen.rounded_rectangle((61,65,97,74), radius=3, fill=255)
    if add:
        pen.rounded_rectangle((74,52,83,88), radius=3, fill=255)
    alpha = shape.resize((round(size * 28 / 24), size), Image.Resampling.LANCZOS)
    icon = Image.new("RGBA", alpha.size, color)
    icon.putalpha(alpha)
    return icon


class Editor:
    SAME = "(표시 텍스처 사용)"
    VIEWS = ("선택 겹쳐 보기", "원본 보기", "흑백 마스크")

    # One tab's selection while another texture tab is shown.
    TAB_STATE = ("base", "reference", "mask", "loaded", "viewport", "edits", "redo_edits", "suggestion", "previous")

    def __init__(self, window, mod, resources, output=None, preview=None, accept_selection=False, previous=None,
                 prefer=None, textures=None):
        """textures: [(tab label, diffuse path, previous MaskSelection or None)] to choose one mask for each
        texture of a mod in one window (an upper and a lower body, say). The result is then a list."""
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        from PIL import ImageTk
        from oilskin_ui_style import WindowLanguage, configure_window

        self.tk, self.dialog, self.message, self.ImageTk = tk, filedialog, messagebox, ImageTk
        self.window, self.mod = window, Path(mod)
        self.ui = WindowLanguage(window)
        self.textures = list(textures or ())
        if self.textures:
            accept_selection = True
            _, prefer, previous = self.textures[0]
        self.current = 0
        self.tab_states = {}
        self.accept_selection = accept_selection
        self.result = None
        self.output = Path(output).resolve() if output else None
        self.preview = Path(preview).resolve() if preview else None
        self.paths = {}
        for path in sorted((Path(p) for p in resources if Path(p).is_file()), key=texture_priority):
            self.add_path(path)
        self.base = self.reference = self.mask = None
        self.loaded = None
        self.edits = []
        self.redo_edits = []
        self.undo_snapshots = []  # (edit, mask just before it) for the last few edits; see undo()
        self.previous = previous
        self.suggestion = None
        self.stroke = []
        self.viewport = None
        self.pan_anchor = None
        self.pan_button = None
        self.space_down = False
        self.scheduled = None
        configure_window(window, 1090, 740, minimum=(760, 510))
        window.columnconfigure(0, weight=1)
        window.rowconfigure(2, weight=1)

        header = ttk.Frame(window, style="Header.TFrame", padding=(16, 7))
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, textvariable=self.ui.var("OilSkin 마스크 편집기"),
                  style="Header.TLabel").pack(side="left")
        self.ui.button(header).pack(side="right")
        self.tab = tk.IntVar(window, 0)
        if self.textures:
            tabs = ttk.Frame(header, style="Header.TFrame")
            tabs.pack(side="left", padx=(18, 0))
            for index, (label, _, _) in enumerate(self.textures):
                ttk.Radiobutton(tabs, text=label, value=index, variable=self.tab, style="Selected.Toolbutton",
                                command=self.switch_tab).pack(side="left", padx=(0, 3))

        self.atlas = tk.StringVar(window, self.add_path(previous.atlas) if previous else
                                  self.add_path(prefer) if prefer else next(iter(self.paths), ""))
        self.source = tk.StringVar(window, self.add_path(previous.reference) if previous and previous.reference else self.SAME)
        self.view_ref = tk.BooleanVar(window)
        self.pick_widgets = []
        self.sources_bar = ttk.Frame(window, style="Surface.TFrame", padding=(15, 6, 15, 9))
        self.sources_bar.grid(row=1, column=0, sticky="ew")
        for col, (title, variable) in enumerate((("표시할 디퓨즈 / 아틀라스", self.atlas),
                                                 ("판정할 텍스처 (같은 UV)", self.source))):
            self.sources_bar.columnconfigure(col, weight=1, uniform="texture")
            item = ttk.Frame(self.sources_bar, style="Surface.TFrame")
            item.grid(row=0, column=col, sticky="ew", padx=(0, 8) if col == 0 else (8, 0))
            item.columnconfigure(0, weight=1)
            ttk.Label(item, textvariable=self.ui.var(title), style="Surface.TLabel").grid(row=0,column=0,sticky="w")
            combo = ttk.Combobox(item, textvariable=variable, state="readonly", width=18)
            combo.grid(row=1, column=0, sticky="ew")
            self.pick_widgets.append(combo)
            combo.bind("<<ComboboxSelected>>", lambda _: self.load_maps())
            ttk.Button(item, textvariable=self.ui.var("찾기…"), width=-6, style="Quiet.TButton",
                       command=lambda v=variable: self.browse(v)).grid(row=1, column=1, padx=(4, 0))
        self.update_choices()

        body = ttk.Frame(window, padding=(12, 9, 12, 0))
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        workspace = ttk.Frame(body, style="Surface.TFrame")
        workspace.grid(row=0, column=0, sticky="nsew")
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(1, weight=1)

        self.view_bar = ttk.Frame(workspace, style="Surface.TFrame", padding=(7, 5))
        self.view_bar.grid(row=0, column=0, sticky="ew")
        self.view = tk.StringVar(window, self.VIEWS[0])
        self.view_box = ttk.Combobox(self.view_bar, textvariable=self.view, state="readonly", width=14, values=self.VIEWS)
        self.view_box.pack(side="left")
        self.view_box.bind("<<ComboboxSelected>>", lambda _: self.render())
        ttk.Checkbutton(self.view_bar, textvariable=self.ui.var("판정 텍스처 보기"), variable=self.view_ref,
                        command=self.render, style="Surface.TCheckbutton").pack(side="left", padx=(5, 0))
        self.redo_button = ttk.Button(self.view_bar, textvariable=self.ui.var("다시 실행"), width=-6,
                                      style="Quiet.TButton", command=self.redo)
        self.redo_button.pack(side="right")
        self.undo_button = ttk.Button(self.view_bar, textvariable=self.ui.var("실행 취소"), width=-6,
                                      style="Quiet.TButton", command=self.undo)
        self.undo_button.pack(side="right", padx=(0, 3))

        self.canvas = tk.Canvas(workspace, width=1, height=1, background="#202b2d",
                                highlightthickness=0, takefocus=True)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.open_texture = ttk.Button(self.canvas, textvariable=self.ui.var("디퓨즈 열기…"),
                                       command=lambda: self.browse(self.atlas), style="Primary.TButton")
        self.nav_bar = ttk.Frame(workspace, style="Surface.TFrame", padding=(7, 5))
        self.nav_bar.grid(row=2, column=0, sticky="ew")
        self.hand_mode = tk.BooleanVar(window)
        self.zoom_label = tk.StringVar(window, "—")
        self.nav_widgets = []
        for title, width, command in (("−", 2, lambda: self.zoom_step(-1)), ("+", 2, lambda: self.zoom_step(1)),
                                      ("전체 보기", 7, self.fit), ("100%", 5, lambda: self.scale_to(1))):
            button = ttk.Button(self.nav_bar, textvariable=self.ui.var(title), width=-width,
                                style="Quiet.TButton", command=command)
            button.pack(side="left", padx=(0, 3))
            self.nav_widgets.append(button)
            if title == "−":
                ttk.Label(self.nav_bar, textvariable=self.zoom_label, anchor="center",
                          style="Surface.TLabel", width=7).pack(side="left")
        hand = ttk.Checkbutton(self.nav_bar, textvariable=self.ui.var("손 이동"), variable=self.hand_mode,
                               command=self.update_cursor, style="Surface.TCheckbutton")
        hand.pack(side="left", padx=6)
        self.nav_widgets.append(hand)
        nav_hint = ttk.Label(self.nav_bar, textvariable=self.ui.var("휠 확대·축소  ·  Space + 드래그 이동"),
                             style="SurfaceHint.TLabel")
        def fit_nav_hint(_):
            if self.nav_bar.winfo_width() - hand.winfo_x() - hand.winfo_width() > nav_hint.winfo_reqwidth() + 20:
                nav_hint.place(relx=1, rely=.5, x=-7, anchor="e")
            else:
                nav_hint.place_forget()
        self.nav_bar.bind("<Configure>", fit_nav_hint)
        hand.bind("<Configure>", fit_nav_hint)

        self.tools_panel = ttk.Frame(body, padding=(10, 8), style="Surface.TFrame")
        self.tools_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.tools_panel.columnconfigure(0, weight=1)
        self.tool = tk.StringVar(window, "connected")
        self.action = tk.IntVar(window, 255)
        self.channel = tk.StringVar(window, "RGB")
        self.tolerance = tk.StringVar(window, "15")
        self.radius = tk.StringVar(window, "20")
        ttk.Label(self.tools_panel, textvariable=self.ui.var("선택 도구"), style="SurfaceTitle.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 4))
        self.tool_buttons = ttk.Frame(self.tools_panel, style="Surface.TFrame")
        self.tool_buttons.grid(row=1, column=0, sticky="ew")
        for col in (0, 1):
            self.tool_buttons.columnconfigure(col, weight=1, uniform="tool", minsize=106)
        for i, (title, value) in enumerate((("연결된 색", "connected"), ("같은 색 전체", "color"),
                                             ("브러시", "brush"), ("아틀라스 칸", "tiles"))):
            ttk.Radiobutton(self.tool_buttons, textvariable=self.ui.var(title), value=value, variable=self.tool,
                            style="Selected.Toolbutton", width=-10).grid(row=i//2, column=i%2, sticky="ew",
                            padx=(0, 2) if i%2 == 0 else (2, 0), pady=(0, 3))
        modes = ttk.Frame(self.tools_panel, style="Surface.TFrame")
        modes.grid(row=2, column=0, sticky="ew", pady=(2, 7))
        self.action_buttons = {}
        self.action_icons = []
        icon_size = round(window.winfo_fpixels("18p"))
        for column, (title, value, style) in enumerate((("추가", 255, "AddAction.Toolbutton"),
                                                      ("지우기", 0, "EraseAction.Toolbutton"))):
            modes.columnconfigure(column, weight=1, uniform="action")
            normal, selected = [ImageTk.PhotoImage(action_icon(value == 255, ink, icon_size), master=window)
                                for ink in ("#233b33", "#ffffff")]
            self.action_icons.extend((normal, selected))
            button = ttk.Radiobutton(modes, style=style, textvariable=self.ui.var(title), takefocus=True,
                                     value=value, variable=self.action, image=(normal, "selected", selected),
                                     compound="left")
            button.grid(row=0, column=column, sticky="ew", padx=(0, 2) if column == 0 else (2, 0))
            self.action_buttons[value] = button
            button.bind("<Left>", lambda _: self.focus_action(255))
            button.bind("<Right>", lambda _: self.focus_action(0))
            button.bind("<Return>", lambda _, v=value: self.focus_action(v))
        ttk.Separator(self.tools_panel).grid(row=3, column=0, sticky="ew", pady=(0, 6))

        self.color_bar = ttk.Frame(self.tools_panel, style="Surface.TFrame")
        self.color_bar.grid(row=4, column=0, sticky="ew")
        self.color_bar.columnconfigure(1, weight=1)
        ttk.Label(self.color_bar, textvariable=self.ui.var("채널"), style="Surface.TLabel").grid(row=0, column=0, sticky="w")
        channel_box = ttk.Combobox(self.color_bar, textvariable=self.channel, values=("RGB","R","G","B","A"),
                                   state="readonly", width=5)
        channel_box.grid(row=0, column=1, sticky="e")
        channel_box.bind("<<ComboboxSelected>>", lambda _: self.render())
        ttk.Label(self.color_bar, textvariable=self.ui.var("색 허용차"), style="Surface.TLabel").grid(
            row=1, column=0, sticky="w", pady=(3, 0))
        ttk.Spinbox(self.color_bar, from_=0, to=255, width=5, textvariable=self.tolerance).grid(
            row=1, column=1, sticky="e", pady=(3, 0))
        self.brush_bar = ttk.Frame(self.tools_panel, style="Surface.TFrame")
        self.brush_bar.grid(row=4, column=0, sticky="ew")
        ttk.Label(self.brush_bar, textvariable=self.ui.var("붓 반경 (원본 px)"), style="Surface.TLabel").pack(side="left")
        ttk.Spinbox(self.brush_bar, from_=1, to=8192, width=5, textvariable=self.radius).pack(side="right")
        self.grid_bar = ttk.Frame(self.tools_panel, style="Surface.TFrame")
        self.grid_bar.grid(row=4, column=0, sticky="ew")
        self.grid_bar.columnconfigure(1, weight=1)
        self.columns = tk.StringVar(window, "2")
        self.rows = tk.StringVar(window, "2")
        self.tile_numbers = tk.StringVar(window)
        self.grid_spins = []
        for row, (title, variable) in enumerate((("가로 칸(열)", self.columns), ("세로 칸(행)", self.rows))):
            ttk.Label(self.grid_bar, textvariable=self.ui.var(title), style="Surface.TLabel").grid(row=row,column=0,sticky="w")
            spin = ttk.Spinbox(self.grid_bar, from_=1, to=64, width=5, textvariable=variable)
            spin.grid(row=row, column=1, sticky="e", pady=(0, 2))
            self.grid_spins.append(spin)
        ttk.Label(self.grid_bar, textvariable=self.ui.var("칸 번호"), style="Surface.TLabel").grid(row=2,column=0,sticky="w")
        entry = ttk.Entry(self.grid_bar, textvariable=self.tile_numbers, width=11)
        entry.grid(row=2, column=1, sticky="e")
        entry.bind("<Return>", lambda _: self.apply_tile_numbers())
        ttk.Label(self.grid_bar, textvariable=self.ui.var("예: 1, 3-4"), style="SurfaceHint.TLabel").grid(
            row=3,column=0,sticky="w",pady=(3,0))
        ttk.Button(self.grid_bar, textvariable=self.ui.var("번호 적용"), command=self.apply_tile_numbers,
                   style="Quiet.TButton").grid(row=3, column=1, sticky="e", pady=(3,0))

        self.suggest_button = ttk.Button(self.tools_panel, textvariable=self.ui.var("피부 후보 제안"),
                                         command=self.suggest, style="Quiet.TButton")
        self.suggest_button.grid(row=5, column=0, sticky="ew", pady=(9, 0))
        self.import_button = ttk.Button(self.tools_panel, textvariable=self.ui.var("기존 마스크 불러오기…"),
                                        command=self.import_mask, style="Quiet.TButton")
        self.import_button.grid(row=6, column=0, sticky="ew", pady=(3, 0))
        self.dirty = False
        window.protocol("WM_DELETE_WINDOW", self.close)
        footer = ttk.Frame(window, padding=(14, 7))
        footer.grid(row=3, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        self.status = self.ui.var("표시할 디퓨즈를 고르세요.")
        status_label = ttk.Label(footer, textvariable=self.status, style="Hint.TLabel", wraplength=470)
        status_label.grid(row=0, column=0, sticky="w")
        self.with_png = tk.BooleanVar(window, bool(preview))
        save_label = (self.ui.var("마스크 {count}개 사용", count=len(self.textures)) if self.textures else
                      self.ui.var("이 마스크 사용" if accept_selection else "DDS 저장…"))
        self.save_button = ttk.Button(footer, textvariable=save_label, command=self.export, style="Primary.TButton")
        self.save_button.grid(row=0, column=2, sticky="e")
        if not accept_selection:
            ttk.Checkbutton(footer, textvariable=self.ui.var("PNG도 저장"), variable=self.with_png,
                            state="disabled" if self.preview else "normal").grid(row=0, column=1, padx=(6, 8))
        for event, function in (("<ButtonPress-1>", self.start), ("<B1-Motion>", self.drag),
                                ("<ButtonRelease-1>", self.end), ("<Configure>", self.resize),
                                ("<MouseWheel>", self.zoom),
                                ("<ButtonPress-2>", self.start_pan), ("<ButtonPress-3>", self.start_pan),
                                ("<B2-Motion>", self.pan), ("<B3-Motion>", self.pan),
                                ("<ButtonRelease-2>", self.end_pan), ("<ButtonRelease-3>", self.end_pan),
                                ("<Enter>", self.enter_canvas), ("<KeyPress-space>", self.press_space),
                                ("<KeyRelease-space>", self.release_space), ("<FocusOut>", self.leave_focus),
                                ("<Destroy>", self.cancel_resize)):
            self.canvas.bind(event, function)
        if window.tk.call("tk", "windowingsystem") == "x11":
            self.canvas.bind("<Button-4>", self.zoom)
            self.canvas.bind("<Button-5>", self.zoom)
        self.tool.trace_add("write", self.tool_changed)
        self.columns.trace_add("write", lambda *_: self.draw_grid())
        self.rows.trace_add("write", lambda *_: self.draw_grid())
        window.bind("<Control-z>",lambda _: self.undo())
        window.bind("<Control-y>",lambda _: self.redo())
        self.tool_changed()
        self.update_navigation()
        self.update_buttons()
        self.ui.ready(self.refresh_language)
        if self.atlas.get():
            window.after_idle(self.load_maps)

    def refresh_language(self):
        self.window.title(tr("OilSkin 피부 마스크 편집기") + f" · v{__version__}")
        index = self.view_box.current()
        self.view_box.configure(values=tuple(tr(item) for item in self.VIEWS))
        self.view_box.current(max(0, index))
        previous_same = self.SAME
        self.SAME = tr(Editor.SAME)
        if self.source.get() == previous_same:
            self.source.set(self.SAME)
        if self.loaded and self.loaded[1] == previous_same:
            self.loaded = (self.loaded[0], self.SAME)
        for state in self.tab_states.values():
            if state["source"] == previous_same:
                state["source"] = self.SAME
            if state["loaded"] and state["loaded"][1] == previous_same:
                state["loaded"] = (state["loaded"][0], self.SAME)
        self.update_choices()
        # Only an empty canvas contains translatable text; keep the current painted frame otherwise.
        if self.base is None:
            self.render()

    def add_path(self, path):
        try:
            name = str(path.relative_to(self.mod))
        except ValueError:
            name = str(path)
        self.paths[name] = path
        return name

    def update_choices(self):
        names = tuple(self.paths)
        self.pick_widgets[0]["values"] = names
        self.pick_widgets[1]["values"] = (self.SAME,) + names

    def focus_action(self, value):
        button = self.action_buttons[value]
        button.focus_set()
        button.invoke()
        return "break"

    def browse(self, variable):
        path = self.dialog.askopenfilename(parent=self.window, initialdir=self.mod,
                   title=tr("텍스처 이미지 열기"),
                   filetypes=[(tr("텍스처 이미지"), "*.dds *.png *.tga *.tif *.tiff"), (tr("모든 파일"), "*.*")])
        if path:
            variable.set(self.add_path(Path(path)))
            self.update_choices()
            self.load_maps()

    def load_maps(self):
        key = (self.atlas.get(), self.source.get())
        if not key[0] or key == self.loaded:
            return
        if self.edits and not self.message.askyesno(tr("텍스처 변경"), tr("현재 선택을 지우고 다른 텍스처를 열까요?"), parent=self.window):
            self.atlas.set(self.loaded[0])
            self.source.set(self.loaded[1])
            return
        try:
            base = read_texture(self.paths[key[0]])
            reference = base if key[1] in (key[0], self.SAME) else read_texture(self.paths[key[1]])
            if base.size != reference.size:
                reference = reference.resize(base.size, Image.Resampling.NEAREST)
        except (KeyError, OSError, ValueError, NotImplementedError, Image.DecompressionBombError) as error:
            self.atlas.set(self.loaded[0] if self.loaded else "")
            self.source.set(self.loaded[1] if self.loaded else self.SAME)
            self.message.showerror(tr("텍스처 열기 실패"),str(error),parent=self.window)
            return
        self.base, self.reference, self.loaded = base, reference, key
        self.viewport = AtlasViewport(base.size, (self.canvas.winfo_width(), self.canvas.winfo_height()))
        self.pan_anchor = self.pan_button = None
        self.mask = Image.new("L",base.size)
        for spin, variable, length in zip(self.grid_spins, (self.columns, self.rows), base.size):
            spin.configure(to=min(64, length))
            if not variable.get().isdigit() or not 1 <= int(variable.get()) <= min(64, length):
                variable.set(str(min(2, length)))
        self.tile_numbers.set("")
        self.edits.clear()
        self.redo_edits.clear()
        if self.previous is not None:
            prior, self.previous = self.previous, None
            if (prior.atlas == self.paths[key[0]] and prior.reference == self.paths.get(key[1])
                    and prior.mask.size == base.size):
                self.mask = prior.mask.copy()
                self.edits = list(prior.edits)
        self.suggestion = None
        self.render()
        self.update_navigation()
        self.update_buttons()
        self.status.set("{width} × {height} px · 피부를 클릭하거나 ‘아틀라스 칸’으로 영역을 고르세요.",
                        width=base.width, height=base.height)
        if self.textures and not self.edits:
            # With a tab for each texture, every tab starts from the skin suggestion.
            self.window.after_idle(self.suggest)

    def tab_state(self):
        state = {name: getattr(self, name) for name in self.TAB_STATE}
        state.update(atlas=self.atlas.get(), source=self.source.get(), tiles=self.tile_numbers.get(),
                     grid=(self.columns.get(), self.rows.get()))
        return state

    def switch_tab(self):
        index = self.tab.get()
        if index == self.current:
            return
        self.tab_states[self.current] = self.tab_state()
        self.current = index
        state = self.tab_states.get(index)
        if state is None:
            _, prefer, previous = self.textures[index]
            for name in self.TAB_STATE:
                setattr(self, name, None)
            self.edits, self.redo_edits, self.previous = [], [], previous
            self.atlas.set(self.add_path(Path(previous.atlas if previous else prefer)) if previous or prefer else "")
            self.source.set(self.add_path(previous.reference) if previous and previous.reference else self.SAME)
            self.tile_numbers.set("")
            self.update_choices()
        else:
            for name in self.TAB_STATE:
                setattr(self, name, state[name])
            self.atlas.set(state["atlas"])
            self.source.set(state["source"])
            self.tile_numbers.set(state["tiles"])
            for spin, length in zip(self.grid_spins, self.base.size if self.base is not None else ()):
                spin.configure(to=min(64, length))
            self.columns.set(state["grid"][0])
            self.rows.set(state["grid"][1])
        self.render()
        self.update_navigation()
        self.update_buttons()
        if state is None and self.atlas.get():
            self.load_maps()
        elif state is None:
            self.status.set("표시할 디퓨즈를 고르세요.")
        else:
            self.status.set("작업 {count}개 · 흑백 마스크에서 흰색 부분에 광택이 적용됩니다.", count=len(self.edits))

    def close(self):
        if self.dirty and not self.message.askyesno(
                tr("편집기 닫기"), tr("저장하지 않은 마스크가 있습니다. 저장하지 않고 닫을까요?"), parent=self.window):
            return
        self.window.destroy()

    def import_mask(self):
        if self.mask is None:
            return
        if self.loaded != (self.atlas.get(),self.source.get()):
            self.status.set("마스크를 불러오려면 먼저 ‘텍스처 열기’를 누르세요.")
            return
        path = self.dialog.askopenfilename(parent=self.window, initialdir=self.mod,
                                           title=tr("이어서 고칠 마스크 열기"), filetypes=[(tr("DDS 마스크"), "*.dds")])
        if not path:
            return
        if self.edits and not self.message.askyesno(tr("기존 마스크 불러오기"), tr("현재 선택을 불러온 마스크로 바꿀까요? 한 단계 취소로 되돌릴 수 있습니다."), parent=self.window):
            return
        try:
            from oilskin_mask_dds import read_coverage

            loaded = read_coverage(Path(path).read_bytes())
            if loaded.size != self.mask.size:
                loaded = loaded.resize(self.mask.size, Image.Resampling.BILINEAR)
            self.commit(Suggestion(loaded))
            self.status.set("마스크를 불러왔습니다. 이어서 고친 뒤 저장하세요 · {name}", name=Path(path).name)
        except (OSError, ValueError, NotImplementedError, Image.DecompressionBombError) as error:
            self.message.showerror(tr("마스크 불러오기 실패"), texture_error_text(error), parent=self.window)

    def suggest(self):
        if self.mask is None:
            return
        if self.loaded != (self.atlas.get(),self.source.get()):
            self.status.set("선택한 텍스처로 제안하려면 먼저 ‘텍스처 열기’를 누르세요.")
            return
        if self.edits and not self.message.askyesno(tr("피부 후보 제안"), tr("현재 선택을 자동 제안으로 바꿀까요? 한 단계 취소로 되돌릴 수 있습니다."), parent=self.window):
            return
        self.window.config(cursor="watch")
        self.window.update_idletasks()
        try:
            if self.suggestion is None:
                from oilskin_suggest import suggest_mask

                reference = None if self.reference is self.base else self.reference
                candidate, info = suggest_mask(self.base, reference)
                self.suggestion = Suggestion(candidate), info
            edit, info = self.suggestion
            if not edit.mask.getbbox():
                self.status.set(info)
                return
            self.commit(edit)
            self.status.set(info)
        except (ImportError, OSError, ValueError) as error:
            self.message.showerror(tr("후보 제안 실패"),str(error),parent=self.window)
        finally:
            self.window.config(cursor="")

    def cancel_resize(self, _=None):
        if self.scheduled:
            self.window.after_cancel(self.scheduled)
            self.scheduled = None

    def resize(self, _):
        if self.viewport:
            self.viewport.resize((self.canvas.winfo_width(), self.canvas.winfo_height()))
        self.queue_render()

    def queue_render(self):
        if self.scheduled is None:
            self.scheduled = self.window.after_idle(self.finish_resize)

    def finish_resize(self):
        self.scheduled = None
        self.render()

    def fit(self):
        if self.viewport is not None and not self.stroke:
            self.viewport.fit()
            self.render()

    def zoom_step(self, steps, anchor=None):
        if self.viewport is not None and not self.stroke and self.pan_anchor is None:
            self.viewport.zoom_step(steps, anchor)
            self.queue_render()

    def scale_to(self, scale):
        if self.viewport is not None and not self.stroke:
            self.viewport.scale_to(scale)
            self.render()

    def update_navigation(self):
        for widget in self.nav_widgets:
            widget.state(["!disabled"] if self.viewport is not None else ["disabled"])
        self.update_cursor()

    def update_cursor(self):
        self.canvas.configure(cursor="fleur" if self.hand_mode.get() or self.space_down or self.pan_anchor else "crosshair")

    def enter_canvas(self, _):
        # Let text fields retain the keyboard while the user types a cell number.
        focused = self.window.focus_get()
        if focused is None or focused.winfo_class() not in ("TEntry", "TSpinbox", "TCombobox", "Entry", "Text"):
            self.canvas.focus_set()

    def press_space(self, _):
        self.space_down = True
        self.update_cursor()
        return "break"

    def release_space(self, _):
        self.space_down = False
        self.update_cursor()

    def leave_focus(self, event):
        self.pan_anchor = self.pan_button = None
        self.release_space(event)

    def render(self):
        if self.base is None:
            self.canvas.delete("all")
            self.canvas.create_window(self.canvas.winfo_width() // 2, self.canvas.winfo_height() // 2,
                                      window=self.open_texture)
            return
        viewport = self.viewport
        viewport.resize((self.canvas.winfo_width(), self.canvas.winfo_height()))
        percent = viewport.scale * 100
        self.zoom_label.set(f"{percent:.1f}%" if percent < 100 and not percent.is_integer() else f"{percent:.0f}%")
        reference_view = self.view_ref.get()
        mask_only = self.view_box.current() == 2
        source = self.mask if mask_only else self.reference if reference_view else self.base
        # Resize before channel extraction to avoid a second full-sized image for display.
        image = source.resize(viewport.view_size,Image.Resampling.NEAREST,box=viewport.box)
        if not mask_only and reference_view and self.channel.get() != "RGB":
            image = image.getchannel(self.channel.get()).convert("RGB")
        else:
            image = image.convert("RGB")
        if self.view_box.current() == 0:
            marked = self.mask.resize(viewport.view_size,Image.Resampling.NEAREST,box=viewport.box).point(lambda n: n//2)
            image.paste((0,235,151),(0,0),marked)
        self.photo = self.ImageTk.PhotoImage(image)
        self.canvas.delete("all")
        self.canvas.create_image(*viewport.offset,image=self.photo,anchor="nw")
        self.draw_grid()

    def uv_point(self, event):
        return self.viewport.uv_point(event.x, event.y) if self.viewport is not None else None

    def tool_changed(self, *_):
        mode = self.tool.get()
        self.hand_mode.set(False)
        self.update_cursor()
        for bar in (self.color_bar, self.brush_bar, self.grid_bar):
            bar.grid_remove()
        {"brush": self.brush_bar, "tiles": self.grid_bar}.get(mode, self.color_bar).grid()
        self.status.set({"tiles": "왼쪽 위부터 1번입니다. 칸을 클릭하거나 칸 번호를 입력하세요.",
                         "brush": "캔버스에서 드래그해 선택 영역을 더하거나 덜어내세요.",
                         "color": "클릭한 색과 비슷한 픽셀을 그림 전체에서 선택합니다.",
                         "connected": "클릭한 색과 연결된 영역을 선택합니다."}[mode])
        if self.base is None:
            self.status.set("표시할 디퓨즈를 고르세요.")
        self.draw_grid()

    def grid_dimensions(self):
        try:
            columns, rows = int(self.columns.get()), int(self.rows.get())
        except ValueError:
            raise ValueError(tr("가로·세로 칸 수를 정수로 입력하세요.")) from None
        max_columns, max_rows = (min(64, length) for length in self.mask.size)
        if not (1 <= columns <= max_columns and 1 <= rows <= max_rows):
            raise ValueError(tr("가로는 1~{columns}칸, 세로는 1~{rows}칸을 지정하세요.", columns=max_columns, rows=max_rows))
        return columns, rows

    def draw_grid(self):
        self.canvas.delete("atlas_grid")
        if self.tool.get() != "tiles" or self.mask is None:
            return
        try:
            columns, rows = self.grid_dimensions()
        except ValueError:
            return
        x0, y0, x1, y1 = self.viewport.box
        cw, ch = self.viewport.view_size
        ox, oy = self.viewport.offset
        # Reuse the rasterizer's exact boundaries for odd-sized/non-square DDS.
        lefts = [cell_bounds(self.mask.size, columns, rows, col + 1)[0] for col in range(columns)]
        tops = [cell_bounds(self.mask.size, columns, rows, row * columns + 1)[1] for row in range(rows)]
        xs = [ox + (x - x0) * cw / (x1 - x0) for x in (*lefts, self.mask.width)]
        ys = [oy + (y - y0) * ch / (y1 - y0) for y in (*tops, self.mask.height)]
        for x in xs[1:-1]:
            if ox < x < ox + cw:
                self.canvas.create_line(x, oy, x, oy + ch, fill="#ffffff", tags="atlas_grid")
                self.canvas.create_line(x, oy, x, oy + ch, fill="#1e293b", dash=(3, 3), tags="atlas_grid")
        for y in ys[1:-1]:
            if oy < y < oy + ch:
                self.canvas.create_line(ox, y, ox + cw, y, fill="#ffffff", tags="atlas_grid")
                self.canvas.create_line(ox, y, ox + cw, y, fill="#1e293b", dash=(3, 3), tags="atlas_grid")
        for row in range(rows):
            top, bottom = max(oy, ys[row]), min(oy + ch, ys[row + 1])
            if bottom - top < 20:
                continue
            for col in range(columns):
                left, right = max(ox, xs[col]), min(ox + cw, xs[col + 1])
                index = row * columns + col + 1
                label_width = 12 + 8 * len(str(index))
                if right - left < label_width + 3:
                    continue
                self.canvas.create_rectangle(left+2, top+2, left+label_width, top+18,
                                             fill="#17202d", outline="", tags="atlas_grid")
                self.canvas.create_text(left + 1 + label_width/2, top + 10, text=str(index),
                                        fill="white", font=("TkDefaultFont", 9, "bold"), tags="atlas_grid")

    def commit_tiles(self, columns, rows, indices):
        indices = tuple(indices)
        value = self.action.get()
        self.commit(TileEdit(columns, rows, indices, value))
        verb = "추가" if value else "지우기"
        self.status.set("{columns}×{rows} 격자 · {count}개 칸 {verb} · Ctrl+Z로 되돌릴 수 있습니다.",
                        columns=columns, rows=rows, count=len(indices), verb=Message(verb))

    def apply_tile_numbers(self):
        if self.mask is None:
            return
        if self.loaded != (self.atlas.get(), self.source.get()):
            self.status.set("선택한 아틀라스를 먼저 ‘텍스처 열기’로 여세요.")
            return
        try:
            columns, rows = self.grid_dimensions()
            try:
                cells = parse_cells(self.tile_numbers.get())
            except ValueError:
                cells = None
            if cells is None or cells[-1] > columns * rows:
                raise ValueError(tr("1~{last} 사이의 칸 번호를 입력하세요. 예: 1, 3-4", last=columns * rows))
            self.commit_tiles(columns, rows, cells)
        except ValueError as error:
            self.message.showerror(tr("칸 번호 확인"), str(error), parent=self.window)

    def start_pan(self, event):
        if self.viewport is not None and not self.stroke and self.pan_anchor is None:
            self.canvas.focus_set()
            self.pan_button = event.num
            self.pan_anchor = (event.x, event.y)
            self.update_cursor()

    def pan(self, event):
        if self.pan_anchor is None:
            return
        x, y = self.pan_anchor
        self.viewport.pan_by(event.x - x, event.y - y)
        self.pan_anchor = (event.x, event.y)
        self.queue_render()

    def end_pan(self, event):
        if self.pan_button == event.num:
            self.pan(event)
            self.pan_anchor = self.pan_button = None
            self.update_cursor()

    def zoom(self,event):
        self.zoom_step(wheel_steps(event), (event.x, event.y))
        return "break"

    def start(self,event):
        self.canvas.focus_set()
        if self.pan_anchor is not None:
            return
        if self.hand_mode.get() or self.space_down:
            self.start_pan(event)
            return
        if self.scheduled is not None:
            self.cancel_resize()
            self.render()
        if self.mask is None:
            return
        if self.loaded != (self.atlas.get(),self.source.get()):
            self.status.set("텍스처 선택이 바뀌었습니다. ‘텍스처 열기’를 누르세요.")
            return
        point = self.uv_point(event)
        if point is None:
            return
        mode = self.tool.get()
        if mode == "tiles":
            try:
                columns, rows = self.grid_dimensions()
                index = cell_at(self.mask.size, columns, rows, *point)
                self.commit_tiles(columns, rows, (index,))
            except ValueError as error:
                self.message.showerror(tr("격자 확인"), str(error), parent=self.window)
            return
        try:
            amount = int(self.radius.get() if mode == "brush" else self.tolerance.get())
            lo,hi = (1,8192) if mode == "brush" else (0,255)
            if not lo <= amount <= hi:
                raise ValueError
        except ValueError:
            self.message.showerror(tr("입력 범위"),tr("색 허용차는 0~255, 붓 반경은 1~8192 정수입니다."),parent=self.window)
            return
        edit = Edit(mode,self.action.get(),[point],amount,self.channel.get())
        if mode == "brush":
            self.stroke = edit.points
            self.current_brush = edit
            self.draw_cursor(event)
        else:
            self.commit(edit)

    def draw_cursor(self,event):
        r = self.current_brush.amount*self.viewport.scale
        self.canvas.create_oval(event.x-r,event.y-r,event.x+r,event.y+r,
                    outline="#00eb97" if self.current_brush.value else "#ff6a75")

    def drag(self,event):
        if self.pan_button == 1:
            self.pan(event)
        elif self.stroke:
            point = self.uv_point(event)
            if point is not None and point != self.stroke[-1]:
                self.stroke.append(point)
                self.draw_cursor(event)

    def end(self,event):
        if self.pan_button == 1:
            self.end_pan(event)
        elif self.stroke:
            self.drag(event)
            self.stroke = []
            self.commit(self.current_brush)

    def commit(self, edit):
        self.window.config(cursor="watch")
        self.window.update_idletasks()
        try:
            self.remember_before(edit)
            edit.apply(self.mask,self.reference)
            self.edits.append(edit)
            self.redo_edits.clear()
            self.dirty = True
            self.update_buttons()
            self.status.set("작업 {count}개 · 흑백 마스크에서 흰색 부분에 광택이 적용됩니다.", count=len(self.edits))
            self.render()
        finally:
            self.window.config(cursor="")

    def remember_before(self, edit):
        """Keep the mask as it is before edit, so undoing edit needs no replay. Kept for the last few
        edits only, about 128 MB of masks at most."""
        keep = max(1, (128 << 20) // (self.mask.width * self.mask.height))
        self.undo_snapshots.append((edit, self.mask.copy()))
        del self.undo_snapshots[:-keep]

    def undo(self):
        if not self.edits:
            return
        edit = self.edits.pop()
        self.redo_edits.append(edit)
        self.dirty = True
        if self.undo_snapshots and self.undo_snapshots[-1][0] is edit:
            # The snapshot was taken just before this very edit object was applied to this mask.
            self.mask = self.undo_snapshots.pop()[1]
        else:
            # Another tab's history, or older than the kept snapshots: replay from an empty mask.
            self.undo_snapshots = []
            self.mask = Image.new("L",self.base.size)
            for edit in self.edits:
                edit.apply(self.mask,self.reference)
        self.render()
        self.update_buttons()
        self.status.set("한 단계 취소 · 남은 작업 {count}개", count=len(self.edits))

    def redo(self):
        if self.redo_edits:
            edit = self.redo_edits.pop()
            self.dirty = True
            self.remember_before(edit)
            edit.apply(self.mask, self.reference)
            self.edits.append(edit)
            self.render()
            self.update_buttons()
            self.status.set("다시 실행 · 작업 {count}개", count=len(self.edits))

    def update_buttons(self):
        self.suggest_button.state(["!disabled"] if self.base is not None else ["disabled"])
        self.import_button.state(["!disabled"] if self.base is not None else ["disabled"])
        self.undo_button.state(["!disabled"] if self.edits else ["disabled"])
        self.redo_button.state(["!disabled"] if self.redo_edits else ["disabled"])
        ready = self.mask is not None and (self.textures or self.mask.getbbox())
        self.save_button.state(["!disabled"] if ready else ["disabled"])

    def export(self):
        if self.mask is None:
            return
        if self.textures:
            return self.accept_all()
        if self.accept_selection:
            if not self.mask.getbbox():
                self.message.showerror(tr("마스크 선택"), tr("피부 영역을 선택하세요."), parent=self.window)
                return
            self.result = MaskSelection(self.paths[self.loaded[0]], self.paths.get(self.loaded[1]),
                                        tuple(self.edits), self.mask)
            self.window.destroy()
            return
        path = self.output
        if path is None:
            name = self.paths[self.loaded[0]].stem
            result = self.dialog.asksaveasfilename(parent=self.window, title=tr("DDS 마스크 저장"), defaultextension=".dds",
                     initialfile=f"{name}_OilSkin_Mask.dds", filetypes=[("DDS","*.dds")])
            if not result:
                return
            path = Path(result)
        preview = self.preview or (path.with_suffix(".png") if self.with_png.get() else None)
        try:
            save_mask(self.mask,path,preview)
        except (OSError, ValueError) as error:
            self.message.showerror(tr("저장 실패"),texture_error_text(error),parent=self.window)
            return
        self.dirty = False
        self.status.set("저장 완료 · {path}", path=path)
        self.message.showinfo(tr("저장 완료"),str(path) + (f"\n{preview}" if preview else ""),parent=self.window)


    def accept_all(self):
        """One selection for each texture tab, in tab order. An empty tab is shown again."""
        self.tab_states[self.current] = self.tab_state()
        chosen = []
        for index, (label, _, _) in enumerate(self.textures):
            state = self.tab_states.get(index)
            if state is None or state["mask"] is None or not state["mask"].getbbox():
                self.tab.set(index)
                self.switch_tab()
                self.message.showerror(tr("마스크 선택"), tr("{name}의 피부 영역을 선택하세요.", name=label),
                                       parent=self.window)
                return
            atlas, reference = state["loaded"]
            chosen.append(MaskSelection(self.paths[atlas], self.paths.get(reference), tuple(state["edits"]),
                                        state["mask"]))
        self.result = chosen
        self.window.destroy()


def launch_editor(root, resources, output=None, preview=None):
    import tkinter as tk

    window = tk.Tk()
    editor = Editor(window,root,resources,output=output,preview=preview)
    window.mainloop()


def edit_mask(root, resources, parent=None):
    """Return the chosen full-resolution L mask, or None if the user closes the editor."""
    chosen = select_mask(root, resources, parent)
    return chosen.mask if chosen else None


def select_mask(root, resources, parent=None, previous=None, prefer=None, textures=None):
    """The chosen MaskSelection, or with textures a list of them, one per texture; None if closed."""
    import tkinter as tk

    window = tk.Toplevel(parent) if parent is not None else tk.Tk()
    editor = Editor(window, root, resources, accept_selection=True, previous=previous, prefer=prefer,
                    textures=textures)
    if parent is None:
        window.mainloop()
    else:
        window.transient(parent)
        window.grab_set()
        parent.wait_window(window)
    return editor.result

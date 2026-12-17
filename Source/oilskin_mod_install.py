"""Build a skin mask and wire it to selected draws of one ZZMI character INI."""

import argparse
import difflib
from functools import lru_cache
import hashlib
import ntpath
from dataclasses import dataclass, field, replace
from itertools import count, groupby
from pathlib import Path, PureWindowsPath
import re
import sys

from PIL import Image

from create_oilskin_body_mask import (
    auto_sources, grid_shape, mask_from_atlas,
    mesh_profile, pixel_point, select_channel, suggest_from_files,
)
from oilskin_draw_mask import bake_draws, scan_draws
from oilskin_mask_dds import game_mask, read_coverage, selection_payload
from oilskin_mod_files import dds_resources
from oilskin_ini_patch import DRAW, MARK, ExistingHookError, _code, _decode, _lines, _resolve_existing, _sections, block_masks, plan_ini
from oilskin_normal import DEFAULT_NORMAL_KEY, NormalPartsError
from oilskin_install_files import UndoBlocked, add_slot_to_ini, commit_under_normal, normal_base, check_sources, commit_normal, commit_pair, undo_install
from oilskin_slot import character_id, default_name, name_picture, slot_info
from oilskin_i18n import Message, __version__, tr


def _is_reserved_windows_name(name):
    check_reserved = getattr(ntpath, "isreserved", None)
    if check_reserved is not None:
        return check_reserved(name)
    return PureWindowsPath(name).is_reserved()


def active_ini(root, ini):
    root = _resolve_existing(root)
    path = _resolve_existing(root / Path(ini))
    if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() != ".ini":
        raise ValueError("Choose a character INI inside the selected mod folder.")
    if any(part.casefold().startswith("disabled") for part in path.relative_to(root).parts):
        raise ValueError("Choose an enabled character INI.")
    return path


def list_draws(root, ini):
    """IDs are local to this INI, including when its buffers are declared in another INI."""
    root = _resolve_existing(root)
    ini = active_ini(root, ini)
    matches = (draw for draw in scan_draws(root) if draw.ini.resolve() == ini)
    return [replace(draw, id=n) for n, draw in enumerate(matches, 1)]


def selected_draws(root, ini, ids):
    wanted = set(ids)
    selected = [d for d in list_draws(root, ini) if d.id in wanted]
    missing = wanted.difference(d.id for d in selected)
    if missing or not selected:
        raise ValueError(f"Choose valid draw IDs using --list for {ini.name}. Missing IDs: {sorted(missing)}")
    return selected


def prepare_mask(root, *, source=None, edit=False, parent=None, effect="mask"):
    root = _resolve_existing(root)
    if source:
        path = root / Path(source)
        # Retain source bytes for the stale-input guard; output conversion is part of planning.
        payload = path.read_bytes()
        if not read_coverage(payload).getbbox():
            raise ValueError("The supplied DDS must have nonzero red-channel mask values.")
        return payload

    if edit:
        from oilskin_mask_editor import edit_mask

        mask = edit_mask(root, dds_resources(root), parent=parent)
        return selection_payload(mask, effect) if mask is not None else None
    profile = mesh_profile(root)
    if profile:
        return selection_payload(profile[1](), effect)
    sources = auto_sources(dds_resources(root))
    if len(sources) == 1:
        texture, channel, _ = sources[0]
        return selection_payload(select_channel(texture, channel, False), effect)
    raise ValueError(Message("검증된 자동 마스크가 없는 모드입니다. 피부색·아틀라스 편집 또는 기존 DDS를 선택하세요."))


@dataclass
class Plan:
    root: Path
    ini: Path
    dds: Path
    draw_ids: tuple
    original: bytes
    patched: bytes
    payload: bytes
    effect: str = "mask"
    normal_key: str = DEFAULT_NORMAL_KEY
    normal_intensity: int = 20
    normal_files: dict = field(default_factory=dict)
    normal_sources: dict = field(default_factory=dict)
    source_hashes: dict = field(default_factory=dict)
    mask_patch: bytes | None = None
    slot_id: int | None = None  # character number of the panel's character slot
    extra: dict = field(default_factory=dict)  # new name picture: {filename: DDS bytes}
    base_patched: bytes | None = None  # with a skin-detail layer on top: the INI before it, with the new parts
    more: dict = field(default_factory=dict)  # masks of other textures in the same patch: {DDS path: bytes}
    parts: tuple = ()  # ((draw ids, DDS path), ...) in the order they were planned; empty = one mask
    normal_mask_payload: bytes | None = None  # full-resolution mask retained for normal-detail generation

    def masks(self):
        """Every mask this patch connects, the first one first."""
        return {self.dds: self.payload, **self.more}

    @property
    def diff(self):
        def display_lines(data):
            return _lines(_decode(data)[2], False)
        return "\n".join(difflib.unified_diff(
            display_lines(self.original), display_lines(self.patched),
            fromfile=self.ini.name, tofile=self.ini.name + " (OilSkin)", lineterm="",
        ))

    def read_normal_source(self, name):
        path = self.normal_sources[name]
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != self.source_hashes[path]:
            raise ValueError(Message("원본 노말이 바뀌었습니다. 미리보기를 다시 확인하세요."))
        return data

    def apply(self, *, normal_intensity=None):
        current = self.ini.read_bytes()
        if current == self.original and self.effect != "normal":
            checked = current
            for number, (ids, dds) in enumerate(self.parts or ((self.draw_ids, self.dds),)):
                draws = selected_draws(self.root, self.ini, ids)
                if number:
                    draws = _draws_in(self.ini, current, checked, draws)
                checked = plan_ini(self.ini, checked, draws, dds, mod_root=self.root,
                                   slot=self.slot_id if number == 0 else None)
            if checked != (self.mask_patch if self.mask_patch is not None else self.patched):
                raise ValueError("The mod changed since preview. Review the patch again.")
        if self.effect != "mask":
            if normal_intensity is not None and (type(normal_intensity) is not int or not 0 <= normal_intensity <= 100):
                raise ValueError("Normal detail intensity must be a whole number from 0 to 100.")
            if normal_intensity is None or normal_intensity == self.normal_intensity:
                files = dict(self.normal_files)
            else:
                from oilskin_normal import make_detail

                mask = read_coverage(self.normal_mask_payload or self.payload)
                files = {name: make_detail(self.read_normal_source(name), mask, normal_intensity)
                         for name in self.normal_sources}
            if self.effect == "both":
                files[self.dds.name] = self.payload
                files.update(self.extra)
            return commit_normal(self.ini, self.original, self.patched, files, self.source_hashes, mod_root=self.root)
        if self.base_patched is not None:
            return commit_under_normal(self.ini, self.original, self.patched, self.base_patched, self.dds, self.payload,
                                       more=self.more)
        return commit_pair(self.ini, self.original, self.patched, self.dds, self.payload, sources=self.source_hashes,
                           extra=self.extra, more=self.more)


@lru_cache(maxsize=4)
def _draw_lines(source):
    """{(section, (count, first, base)): [1-based lines]} of the drawindexed lines in INI bytes. Cached:
    a plan of several parts asks again for the same INI. Callers only read the result."""
    found = {}
    for section, entries in _sections(_lines(_decode(source)[2]))[1].items():
        for index, code in entries:
            match = DRAW.fullmatch(code)
            if match:
                found.setdefault((section, tuple(map(int, match.groups()))), []).append(index + 1)
    return found


def _draws_in(ini, current, base, draws):
    """The same draws, numbered by their lines in base (the INI before a skin-detail layer).

    The detail layer adds no draw lines, so the n-th identical drawindexed of a section is the
    same draw in both versions."""
    now, before = _draw_lines(current), _draw_lines(base)
    mapped = []
    for draw in draws:
        key = (draw.section.casefold(), (draw.count, draw.first, draw.base))
        if draw.line not in now.get(key, []) or len(now[key]) != len(before.get(key, [])):
            raise ValueError("Could not find the selected parts in the INI before its skin-detail layer.")
        mapped.append(replace(draw, line=before[key][now[key].index(draw.line)]))
    return mapped


def _holds(path, data):
    """Whether the file at path holds exactly data. Hashed while reading, so a large DDS is not loaded."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").digest() == hashlib.sha256(data).digest()


def _same_bytes(path, data):
    return path.is_file() and not path.is_symlink() and _holds(path, data)


def _mask_for_this_texture(ini, dds, mask_bytes, known, pending=None):
    """The DDS name for this mask. When the INI already has a toolkit mask under that name with
    other contents, this is a mask for another texture of the INI (a separate lower body, say):
    reuse a block mask with the same bytes, or take the next free name (OilSkin_Body_Mask_2.dds).
    pending holds the masks that earlier textures of the same patch will write: {path: bytes}."""
    pending = pending or {}

    def key(path):
        return path.relative_to(ini.parent).as_posix().casefold()

    def same(path):
        return pending[path] == mask_bytes if path in pending else _same_bytes(path, mask_bytes)

    def taken(path):
        return path in pending or path.exists() or path.is_symlink()
    if key(dds) not in known or same(dds) or not taken(dds):
        return dds
    for name in known.values():
        path = ini.parent / name.replace("\\", "/")
        if same(path):
            return path
    for number in count(2):
        candidate = dds.with_name(f"{dds.stem}_{number}{dds.suffix}")
        if key(candidate) not in known and not taken(candidate):
            return candidate


def make_plan(root, ini, draw_ids, mask_bytes, *, mask_name="OilSkin_Body_Mask.dds", effect="mask",
              normal_key=DEFAULT_NORMAL_KEY, normal_intensity=20, mask_source=None,
              character_slot=True, panel_name=None, after=None):
    """character_slot: let the OilSkin panel save a look for this character (shared FX with
    character slots). panel_name is the name it shows, by default the mod folder name.

    after: the plan for another texture of the same INI (a separate lower body, say). The result
    is one plan that connects both, each with its own mask, applied and undone together."""
    root = _resolve_existing(root)
    ini = active_ini(root, ini)
    if effect not in ("mask", "normal", "both"):
        raise ValueError("Choose a mask, a normal toggle, or both effects.")
    if effect != "mask" and (type(normal_intensity) is not int or not 0 <= normal_intensity <= 100):
        raise ValueError("Normal detail intensity must be a whole number from 0 to 100.")
    name = Path(mask_name)
    if (name.name != mask_name or name.suffix.lower() != ".dds" or _is_reserved_windows_name(mask_name)
            or re.search(r'[<>:"/\\|?*;\x00-\x1f]', mask_name)):
        raise ValueError("Use a plain DDS filename next to the INI, for example OilSkin_Body_Mask.dds.")
    dds = ini.parent / name
    source = _resolve_existing(root / mask_source) if mask_source is not None else None
    source_hash = hashlib.sha256(mask_bytes).hexdigest() if source is not None else None
    original = ini.read_bytes()
    if after is not None and (effect != "mask" or after.effect != "mask" or after.ini != ini
                              or after.original != original):
        raise ValueError("Only shine masks for the same INI can be connected together. Review the preview again.")
    start = original if after is None else after.patched
    draws = selected_draws(root, ini, draw_ids)
    ids = tuple(d.id for d in draws)
    if after is not None and set(ids) & set(after.draw_ids):
        raise ValueError("Each part can take one mask. Review the selected parts again.")
    here = draws if after is None else _draws_in(ini, original, start, draws)
    patched = start
    slot_id = None
    extra = {}
    base = base_patched = None
    full_mask_payload = mask_bytes
    if effect != "normal":
        # Halve mask resolution when building from a raw selection (e.g. `effect == "both"` memory DDS),
        # while keeping an already-compressed supplied `--mask` DDS at its stored resolution (capped at 2048).
        is_raw_selection = source is None and len(mask_bytes) >= 128 and mask_bytes[84:88] != b"DX10"
        exported = game_mask(mask_bytes, half_res=is_raw_selection)
        if source == dds and exported != mask_bytes:
            dds = dds.with_name(dds.stem + "_sRGB.dds")
        mask_bytes = exported
        # A gloss connected before the slots existed gets its slot from add_character_slot,
        # so that adding parts keeps matching its installation record.
        fresh = MARK not in _decode(start)[2]
        known = {} if fresh else {m.replace("\\", "/").casefold(): m for m in block_masks(start)}
        dds = _mask_for_this_texture(ini, dds, mask_bytes, known, None if after is None else after.masks())
        new_mask = not fresh and dds.relative_to(ini.parent).as_posix().casefold() not in known
        if effect == "both" and new_mask:
            raise ValueError("Shine + skin detail cannot add a mask for another texture. "
                             "Apply Shine only first, then add skin detail.")
        slot_id = character_id(root, ini) if character_slot and fresh else None
        patched = plan_ini(ini, start, here, dds, mod_root=root, slot=slot_id)
        base = None if MARK not in _decode(original)[2] else normal_base(ini)
        if base is not None:
            if effect != "mask":
                raise ValueError("Undo the newer normal-detail installation before editing this mask: " + str(ini))
            # A skin-detail layer is on top: the same parts go into the INI from before it as well.
            lower = base if after is None else after.base_patched
            base_patched = (plan_ini(ini, lower, _draws_in(ini, original, lower, draws), dds, mod_root=root)
                            if MARK in _decode(lower)[2] else lower)
        info = slot_info(patched)
        if info and not slot_info(original):
            extra[info[2]] = name_picture(panel_name or default_name(root, ini))
        if effect == "both" and patched == original:
            raise ExistingHookError("managed", ini, "This OilSkin mask is already connected. "
                                    "Choose the normal toggle only to keep the existing gloss.")
        if dds.is_symlink():
            raise ValueError("Choose a DDS filename without a symbolic link.")
        if dds.exists() and (after is None or dds not in after.masks()):
            if not _holds(dds, mask_bytes):
                raise ValueError(f"Another DDS exists at {dds}. Choose a different mask filename or undo the prior install.")
    for name, contents in extra.items():
        path = ini.parent / name
        if path.is_file() and not _holds(path, contents):
            raise ValueError(f"Another file uses the name picture filename. Preserving it: {path}")
    plan = Plan(root, ini, dds, ids, original, patched, mask_bytes, effect, normal_key, normal_intensity,
                slot_id=slot_id, extra=extra,
                base_patched=base_patched if effect == "mask" and base is not None else None,
                normal_mask_payload=full_mask_payload)
    if after is not None:
        more = dict(after.more)
        if dds not in after.masks():
            more[dds] = mask_bytes
        plan = replace(after, draw_ids=after.draw_ids + ids, patched=patched, base_patched=plan.base_patched,
                       extra={**after.extra, **extra}, more=more, source_hashes=dict(after.source_hashes),
                       parts=(after.parts or ((after.draw_ids, after.dds),)) + ((ids, dds),))
    if source is not None:
        plan.source_hashes[source] = source_hash
    if effect != "mask":
        from oilskin_normal import build_normal_plan

        mask = read_coverage(full_mask_payload)
        if not mask.getbbox():
            raise ValueError("Select a non-empty skin area for the normal detail.")
        try:
            normal = build_normal_plan(ini, ids, mask, normal_key, ini_bytes=patched, mod_root=root,
                                       intensity=normal_intensity, source_draws=draws)
        except NormalPartsError:
            if ini.read_bytes() != original:
                raise ValueError("INI changed while inspecting the normal bindings. Review the part list again.") from None
            raise
        if normal.old_text != patched:
            raise ValueError("The normal preview used a different INI. Review its draws again.")
        if effect == "both" and any(ini.parent / name == dds for name in normal.files):
            raise ValueError("The mask and normal textures need different DDS filenames.")
        for name, contents in normal.files.items():
            path = ini.parent / name
            if path.is_file() and not _holds(path, contents):
                raise ValueError(f"Generated normal filename is already in use. Preserving it: {path}")
        plan.mask_patch = patched
        plan.patched = normal.new_text
        plan.normal_files = normal.files
        plan.normal_sources = normal.normal_sources
        plan.source_hashes.update({Path(p): digest for p, digest in normal.source_hashes.items() if Path(p) != ini})
    check_sources(plan.source_hashes)
    if ini.read_bytes() != original:
        raise ValueError("INI changed while building the preview. Review its draws again.")
    return plan


def parse_draw_ids(text):
    ids = set()
    for token in text.split(","):
        m = re.fullmatch(r"\s*([1-9]\d*)(?:\s*-\s*([1-9]\d*))?\s*", token)
        if not m:
            raise argparse.ArgumentTypeError("Use draw IDs such as 1,3-5.")
        start, end = int(m[1]), int(m[2] or m[1])
        if end < start or end > 100000:
            raise argparse.ArgumentTypeError(f"Invalid draw ID range: {token}")
        ids.update(range(start, end + 1))
    return sorted(ids)


def choose_root():
    from tkinter import Tk, filedialog
    window = Tk()
    window.withdraw()
    try:
        selected = filedialog.askdirectory(parent=window, title=tr("테스트할 캐릭터 모드 폴더를 고르세요"))
        return Path(selected) if selected else None
    finally:
        window.destroy()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"OilSkin Mask Toolkit {__version__}")
    parser.add_argument("mod", type=Path, nargs="?", help="character mod directory or target INI")
    parser.add_argument("--ini", type=Path, help="target INI relative to the mod")
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--gui", action="store_true", help="open combined mask + INI editor")
    operation.add_argument("--list", action="store_true", help="list selectable draw IDs for each INI")
    operation.add_argument("--undo", action="store_true", help="undo the most recent OilSkin installation on this INI")
    operation.add_argument("--apply", action="store_true", help="install the previewed INI and textures (default: preview only)")
    parser.add_argument("--keep-edits", action="store_true",
                        help="with --undo: when the INI or a DDS changed after installation, remove only the toolkit's lines")
    parser.add_argument("--draws", type=parse_draw_ids, help="select listed draw IDs in the target INI, e.g. 1,3-5")
    parser.add_argument("--mask-name", default="OilSkin_Body_Mask.dds", help="DDS filename beside the target INI")
    parser.add_argument("--effect", choices=("mask", "normal", "both"), help="install the OilSkin mask, a detail-normal toggle, or both (default: mask)")
    parser.add_argument("--normal-key", help=f"3DMigoto key for the normal toggle (default: {DEFAULT_NORMAL_KEY})")
    parser.add_argument("--normal-intensity", type=int, help="normal detail noise strength from 0 to 100 (default: 20)")
    parser.add_argument("--panel-name", help="name of this character in the OilSkin panel (default: the mod folder name)")
    parser.add_argument("--no-slot", action="store_true", help="do not add the character slot of the OilSkin panel")
    operation.add_argument("--add-slot", action="store_true",
                           help="add the character slot to an INI this toolkit already connected")
    parser.add_argument("--optimize", action="store_true",
                        help="scan one mod or an entire Mods folder to preview/apply v3.4 INI+BC4 DDS optimizations")
    parser.add_argument("--max-mask-size", type=int, default=2048,
                        help="with --optimize: maximum mask DDS dimension (default 2048, 0 keeps original size)")
    recipe = parser.add_mutually_exclusive_group()
    recipe.add_argument("--mask", type=Path, help="bind an existing DDS skin mask")
    recipe.add_argument("--edit", action="store_true", help="select skin in the visual atlas editor")
    recipe.add_argument("--grid", type=grid_shape, help="fill whole atlas cells, for example 4x2")
    recipe.add_argument("--skin-at", type=pixel_point, action="append", metavar="X,Y", help="sample a diffuse color, repeatable")
    recipe.add_argument("--suggest", action="store_true", help="use the estimated skin colors of a diffuse")
    recipe.add_argument("--draw-mask", action="store_true", help="paint the UVs of the selected skin-only draws")
    parser.add_argument("--diffuse", type=Path, help="diffuse DDS relative to the mod for grid/color/suggestion")
    parser.add_argument("--cells", help="atlas cells for --grid, numbering from 1 at top left")
    parser.add_argument("--tolerance", type=int, help="per-channel color tolerance (0..255)")
    parser.add_argument("--reference", type=Path, help="optional aligned LightMap for --suggest")
    parser.add_argument("--size", type=int, help="square --draw-mask size (default 4096, maximum 8192)")
    args = parser.parse_args(argv)
    if (args.normal_key is not None or args.normal_intensity is not None) and args.effect not in ("normal", "both"):
        parser.error("--normal-key and --normal-intensity require --effect normal or both.")
    if args.normal_intensity is not None and not 0 <= args.normal_intensity <= 100:
        parser.error("--normal-intensity must be a whole number from 0 to 100.")
    texture_recipe = bool(args.grid or args.skin_at or args.suggest)
    if bool(args.diffuse) != texture_recipe or (args.reference and not args.suggest):
        parser.error("Use --diffuse with --grid, --skin-at or --suggest. --reference requires --suggest.")
    if bool(args.grid) != (args.cells is not None):
        parser.error("--grid and --cells must be specified together")
    if args.tolerance is not None and (not args.skin_at or not 0 <= args.tolerance <= 255):
        parser.error("--tolerance (0..255) requires --skin-at")
    if args.size is not None and (not args.draw_mask or not 1 <= args.size <= 8192):
        parser.error("--size (1..8192) requires --draw-mask")
    recipe_given = bool(texture_recipe or args.mask or args.edit or args.draw_mask)
    if (args.list or args.undo or args.gui) and (args.draws or recipe_given or args.effect or args.mask_name != "OilSkin_Body_Mask.dds"):
        parser.error("--list, --undo and --gui accept only a mod and an optional --ini")
    if args.keep_edits and not args.undo:
        parser.error("--keep-edits requires --undo.")
    if args.add_slot and (args.draws or recipe_given or args.effect or args.no_slot):
        parser.error("--add-slot accepts only a mod, an optional --ini and --panel-name.")
    if args.optimize and (args.gui or args.list or args.undo or args.add_slot or args.draws or recipe_given or args.effect or args.no_slot):
        parser.error("--optimize accepts only a mod/Mods folder, optional --ini, --max-mask-size and --apply.")
    if args.max_mask_size < 0 or (args.max_mask_size and args.max_mask_size % 4):
        parser.error("--max-mask-size must be 0 or a positive multiple of 4.")
    if args.effect and (args.mod is None or not args.draws):
        parser.error("--effect requires a target mod/INI and one or more --draws.")
    try:
        if args.gui and args.mod is None and args.ini is None:
            from oilskin_install_ui import launch_install_ui
            return launch_install_ui()
        target = args.mod or choose_root()
        if target is None:
            return
        target = _resolve_existing(target)
        if target.is_file() and args.ini:
            parser.error("Choose either an INI directly or a mod folder with --ini.")
        root = target if target.is_dir() else target.parent
        ini = args.ini if target.is_dir() else target
        ini = active_ini(root, ini) if ini is not None else None
        if args.optimize:
            from oilskin_optimize import apply_optimization, format_optimization_table, scan_mods_for_optimization
            scan_target = ini if ini is not None else root
            items = scan_mods_for_optimization(scan_target, max_dim=args.max_mask_size)
            print(format_optimization_table(items))
            optimizable = [it for it in items if it.can_optimize]
            if not optimizable:
                return
            if not args.apply:
                print("Preview only. Add --apply to install these changes.")
                return
            updated = 0
            saved_total = 0
            for it in optimizable:
                res = apply_optimization(it, backup_ini_in_mod=True)
                if res.changed:
                    updated += 1
                    saved_total += res.saved_bytes
                    bk = f" (INI backup: {res.backup_ini.name})" if res.backup_ini else ""
                    print(f"Optimized: {it.display_name}{bk}")
            print(f"Completed: {updated} INI(s) updated, {saved_total / 1048576:.1f} MB mask DDS saved.")
            return
        if args.gui or not (args.list or args.undo or args.add_slot or args.optimize or args.apply or args.draws or recipe_given or args.effect):
            from oilskin_install_ui import launch_install_ui
            launch_install_ui(root, ini)
            return
        if args.list:
            for path, group in groupby(scan_draws(root), key=lambda d: d.ini):
                if not path.resolve().is_relative_to(root) or (ini and path.resolve() != ini):
                    continue
                print(f"\n{path.relative_to(root)}")
                for index, d in enumerate(group, 1):
                    print(f"{index:4}  [{d.section}]  {d.label}  |  {d.count}, {d.first}, {d.base}  (line {d.line})")
            return
        if ini is None:
            parser.error("Specify --ini for the target shown by --list, or give the INI path as the input.")
        if args.add_slot:
            if slot_info(ini.read_bytes()):
                print(f"Already has a character slot: {ini}")
                return
            backup = add_slot_to_ini(ini, name_picture(args.panel_name or default_name(root, ini)), character_id(root, ini))
            print(f"Added a character slot to {ini}" + (f" (original INI kept as {backup.name})" if backup else ""))
            return
        if args.undo:
            try:
                print(undo_install(ini, keep_edits=args.keep_edits))
            except UndoBlocked as error:
                parser.exit(2, f"Error: {error}\nAdd --keep-edits to remove only the toolkit's lines and keep everything else.\n")
            return
        if not args.draws:
            parser.error("Choose one or more draw IDs with --draws; see --list.")
        original = ini.read_bytes()
        draws = selected_draws(root, ini, args.draws)
        if args.grid or args.skin_at:
            payload = selection_payload(mask_from_atlas(root / args.diffuse, args), args.effect)
        elif args.suggest:
            mask, note = suggest_from_files(root, args.diffuse, args.reference)
            if not mask.getbbox():
                raise ValueError("No skin candidates found. Use the visual editor to select skin.")
            print(note)
            payload = selection_payload(mask, args.effect)
        elif args.draw_mask:
            payload = selection_payload(bake_draws(draws, size=args.size or 4096), args.effect)
        else:
            payload = prepare_mask(root, source=args.mask, edit=args.edit, effect=args.effect)
        if payload is None:
            return
        plan = make_plan(root, ini, args.draws, payload, mask_name=args.mask_name, mask_source=args.mask,
                         effect=args.effect or "mask", normal_key=args.normal_key or DEFAULT_NORMAL_KEY,
                         normal_intensity=20 if args.normal_intensity is None else args.normal_intensity,
                         character_slot=not args.no_slot, panel_name=args.panel_name)
        if plan.original != original:
            raise ValueError("INI changed during mask generation. List the draws again.")
        print(f"INI: {ini}\nDraw IDs: {plan.draw_ids}")
        if plan.effect != "normal":
            print(f"Mask DDS: {plan.dds}")
        for name in plan.extra:
            print(f"Panel name picture: {ini.parent / name}")
        if plan.normal_files:
            print(f"Normal toggle key: {plan.normal_key}")
            print(f"Normal detail intensity: {plan.normal_intensity}%")
            for name in plan.normal_files:
                print(f"Detail DDS: {ini.parent / name}")
        print(plan.diff or "(no INI changes)")
        print(plan.apply() if args.apply else "Preview only. Add --apply to install these changes.")
    except (OSError, ValueError, RuntimeError, NotImplementedError, Image.DecompressionBombError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()

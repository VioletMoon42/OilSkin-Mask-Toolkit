#!/usr/bin/env python3
r"""Build or edit a KatMatcapFX OilSkin UV mask from a ZZMI mod.

Python 3.12+, Pillow and NumPy are required (python -m pip install Pillow numpy).

Open an individual DDS in the visual editor:
    python create_oilskin_body_mask.py "BodyDiffuse.dds"
Use complete atlas cells (1 = top left, numbered row by row):
    python create_oilskin_body_mask.py "BodyDiffuse.dds" --grid 2x2 --cells 1,4 -o "BodyMask.dds"
Create a mask and connect selected INI draws:
    python create_oilskin_body_mask.py install "My Mod" --gui

Inspect DDS resources declared in a mod's INIs:
    python create_oilskin_body_mask.py "Phoenix_Slider" --inspect
Generate from a recognized skin mask or the verified Phoenix diffuse:
    python create_oilskin_body_mask.py "Phoenix_Slider" -o "SkinMask.dds"
Choose a source and channel after checking their meaning on that mod's UVs:
    python create_oilskin_body_mask.py "My Mod" --source "Textures/Mask.dds" \
        --channel R -o "SkinMask.dds" --preview "SkinMask.png"

Output uses R for the mask (white applies OilSkin) and keeps the original UV
resolution and grayscale weights. Use --invert if the source uses black for
skin. The DDS can be bound to ps-t126 before CommandList\KatFXMatcap\OilSkinMasked.
The default uses a recognized mesh or texture profile, or opens the visual editor.
Use --suggest to export an approximate color-based draft for an unknown atlas.
Mask-only operations create new outputs. The install subcommand previews changes
until --apply or the GUI Apply button is used; --undo restores a recorded installation.
"""

import argparse
from dataclasses import dataclass
import hashlib
import io
import os
from pathlib import Path
import re
import sys

try:
    from PIL import Image, ImageChops, ImageOps
except ImportError:
    sys.exit("Pillow is required. Install it with: python -m pip install Pillow")

from oilskin_ini_patch import _decode, _lines
from oilskin_mask_dds import dds_bytes, read_coverage


# The A channel of this exact Phoenix Body.dds matches the checked test mask.
PHOENIX_BODY_SHA256 = "5b5eaaf0da325cbd4cf1e768a1f3de0eeb4200bdba7da9049fd96ed8f1a39a04"
SECTION = re.compile(r"^\s*\[([^\]]+)\]")
FILENAME = re.compile(r'^\s*filename\s*=\s*(?:"([^"]+)"|([^;]+))', re.I)


@dataclass(frozen=True)
class Resource:
    ini: Path
    line: int
    section: str


def read_ini(path):
    raw = path.read_bytes()
    try:
        # The same decoding as the installer, so listed line numbers match the patch.
        return _decode(raw)[2]
    except ValueError:
        pass
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("cp1252", errors="replace")


def dds_resources(root):
    resources = {}
    loose = set()
    for folder, dirs, files in os.walk(root):
        here = Path(folder)
        dirs[:] = [
            name for name in sorted(dirs)
            if not name.casefold().startswith("disabled")
            and not (here / name).is_symlink()
            and not (here / name).is_junction()
        ]
        for name in sorted(files):
            ini = here / name
            if ini.suffix.casefold() == ".dds" and not name.casefold().startswith("disabled"):
                path = ini.resolve()
                if path.is_relative_to(root):
                    loose.add(path)
                continue
            if ini.suffix.casefold() != ".ini" or name.casefold().startswith("disabled"):
                continue
            if not ini.resolve().is_relative_to(root):
                continue
            section = ""
            for line_number, line in enumerate(_lines(read_ini(ini), False), 1):
                heading = SECTION.match(line)
                if heading:
                    section = heading[1].strip()
                match = FILENAME.match(line) if section.casefold().startswith("resource") else None
                if not match:
                    continue
                filename = Path((match[1] or match[2]).strip().replace("\\", "/"))
                if filename.suffix.casefold() != ".dds":
                    continue
                texture = (here / filename).resolve()
                if texture.is_relative_to(root):
                    resources.setdefault(texture, []).append(Resource(ini, line_number, section))
    for texture in sorted(loose):
        resources.setdefault(texture, [])
    return resources


def texture_names(texture, declarations):
    names = [texture.stem, *(resource.section for resource in declarations)]
    return [re.sub(r"[^a-z0-9]", "", name.casefold()) for name in names]


def named_skin_mask(names):
    excluded = (
        "face", "head", "eye", "mouth", "lip", "nonskin", "noskin", "excludeskin",
        "invert", "inverse", "reverse",
    )
    return (
        any("skinmask" in name or "maskskin" in name for name in names)
        and not any(part in name for name in names for part in excluded)
    )


def verified_phoenix(texture):
    if texture.name.casefold() != "body.dds" or not texture.is_file():
        return False
    with texture.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == PHOENIX_BODY_SHA256


def grayscale_mask(texture):
    try:
        with Image.open(texture) as image:
            if image.format != "DDS" or not {"R", "G", "B"}.issubset(image.getbands()):
                return False
            red = image.getchannel("R")
            low, high = red.getextrema()
            pixels = red.tobytes()
            return (
                low != high
                and pixels == image.getchannel("G").tobytes()
                and pixels == image.getchannel("B").tobytes()
                and ("A" not in image.getbands() or image.getchannel("A").getextrema() == (255, 255))
            )
    except (OSError, ValueError, NotImplementedError, Image.DecompressionBombError):
        return False


def auto_sources(resources):
    candidates = []
    for texture, declarations in resources.items():
        if verified_phoenix(texture):
            candidates.append((texture, "A", "verified Phoenix Body.dds"))
        elif declarations and texture.is_file() and named_skin_mask(texture_names(texture, declarations)):
            if grayscale_mask(texture):
                candidates.append((texture, "R", "INI-declared grayscale SkinMask"))
    return candidates


def inspect(root, resources, candidates, has_mesh_profile=False):
    known = {texture: f"{channel} auto ({why})" for texture, channel, why in candidates}
    print(f"{len(resources)} DDS paths in the mod and its INIs")
    for texture, declarations in sorted(resources.items()):
        relative = texture.relative_to(root)
        names = texture_names(texture, declarations)
        hint = "choose source/channel manually"
        if named_skin_mask(names):
            hint = "skin mask name, confirm the encoded channel"
        elif any("mask" in name for name in names):
            hint = "mask texture, check which areas it covers"
        elif any(part in name for name in names for part in ("body", "skin", "diffuse", "albedo")):
            hint = "color texture, confirm alpha semantics"
        try:
            with Image.open(texture) as image:
                info = f"{image.width}x{image.height} {''.join(image.getbands())}"
        except (OSError, ValueError, NotImplementedError, Image.DecompressionBombError) as error:
            info = f"unreadable ({error})"
        print(f"{relative} | {info} | {known.get(texture, hint)}")
        if declarations:
            entry = declarations[0]
            print(f"  {entry.ini.relative_to(root)}:{entry.line} [{entry.section}]")
        else:
            print("  DDS found on disk without a local INI resource declaration")
    if not candidates and not has_mesh_profile:
        print("No verified source. Open the editor with --edit, or select a DDS and channel.")
    elif len(candidates) > 1:
        print("More than one automatic candidate. Use --source and --channel to select one.")


def select_channel(texture, channel, invert):
    mask = read_coverage(Path(texture).read_bytes(), channel)
    low, high = mask.getextrema()
    if low == high:
        raise ValueError(f"{texture.name} channel {channel} is constant ({low})")
    return ImageOps.invert(mask) if invert else mask


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = path.open("xb")
    try:
        with stream:
            stream.write(data)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def mesh_profile(root):
    # Only import the mesh dependencies for mods whose resource names match.
    if (root / "ZhuYuanBodyA.ib").is_file():
        from zhuyuan_bikini_mask import make_mask, matches

        if matches(root):
            return "Zhu Yuan Bikini ver.1", lambda: make_mask(root)
    if (root / "0SEED.ini").is_file() or (root / "Body/0SEED.ini").is_file():
        from make_seed_oilskin_mask import check_mod, make_mask

        try:
            body = check_mod(root)
        except (OSError, ValueError):
            return None
        return "Seed Agent Bunny Miku v1.102", lambda: make_mask(body)
    return None


def save_mask(mask, output, preview):
    targets = [(output, ".dds")]
    if preview:
        targets.append((preview, ".png"))
    for path, suffix in targets:
        if path.suffix.casefold() != suffix:
            raise ValueError(f"Expected an output ending in {suffix}: {path}")
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"Output already exists: {path}. Choose another name with -o or --preview.")
    payload = dds_bytes(mask)
    write_new(output, payload)
    if preview:
        try:
            with io.BytesIO() as buffer:
                read_coverage(payload).save(buffer, format="PNG")
                write_new(preview, buffer.getvalue())
        except BaseException:
            output.unlink(missing_ok=True)
            raise
    print(f"Mask: {output.resolve()} ({mask.width}x{mask.height}; white = apply)")
    if preview:
        print(f"Preview: {preview.resolve()}")


def choose_mod():
    # Supports a portable tool copied beside the INI and a toolkit kept outside Mods.
    for directory in dict.fromkeys((Path(sys.argv[0]).resolve().parent, Path.cwd())):
        if any(not ini.name.lower().startswith("disabled") for ini in directory.glob("*.ini")):
            return directory
    import tkinter as tk
    from tkinter import filedialog
    from oilskin_i18n import tr

    window = tk.Tk()
    window.withdraw()
    try:
        folder = filedialog.askdirectory(parent=window, title=tr("마스크를 만들 캐릭터 모드 폴더를 선택하세요"))
    finally:
        window.destroy()
    return Path(folder) if folder else None


def suggest_from_files(root, diffuse, reference):
    from oilskin_suggest import suggest_mask

    with Image.open((root / diffuse).resolve(strict=True)) as color:
        if color.format != "DDS":
            raise ValueError("--diffuse expects the diffuse/albedo DDS of the target atlas.")
        if reference:
            with Image.open((root / reference).resolve(strict=True)) as material:
                if material.format != "DDS":
                    raise ValueError("--reference expects a matching LightMap or MaterialMap DDS.")
                return suggest_mask(color, material)
        return suggest_mask(color)


def grid_shape(text):
    match = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", text)
    if not match or not all(1 <= int(v) <= 64 for v in match.groups()):
        raise argparse.ArgumentTypeError("Use columns x rows, e.g. 4x2 (each from 1 to 64).")
    return tuple(map(int, match.groups()))


def pixel_point(text):
    match = re.fullmatch(r"\s*(\d+)\s*,\s*(\d+)\s*", text)
    if not match:
        raise argparse.ArgumentTypeError("Use zero-based pixel coordinates x,y from the top left.")
    return tuple(map(int, match.groups()))


def mask_from_atlas(texture, args):
    with Image.open(texture) as image:
        if image.format != "DDS":
            raise ValueError(f"Expected a DDS atlas: {texture}")
        if args.grid:
            from oilskin_tiles import parse_cells, tile_mask

            # Tile filling only needs the dimensions; no DDS color decode is required.
            return tile_mask(image.size, *args.grid, parse_cells(args.cells))

        from oilskin_mask_editor import color_selection

        color = image.convert("RGB")
        tolerance = args.tolerance if args.tolerance is not None else 15
        mask = None
        for x, y in dict.fromkeys(args.skin_at):
            if not (0 <= x < color.width and 0 <= y < color.height):
                raise ValueError(f"Pixel ({x}, {y}) is outside the {color.width}x{color.height} atlas.")
            selection = color_selection(color, (x, y), "RGB", tolerance)
            mask = selection if mask is None else ImageChops.lighter(mask, selection)
        return mask


def run(args, root, atlas=None):
    output = args.output or Path("OilSkin_Body_Mask.dds")
    if args.grid or args.skin_at:
        texture = atlas or (root / args.diffuse).resolve(strict=True)
        mask = mask_from_atlas(texture, args)
        print(f"Atlas: {texture}")
    elif args.source:
        texture = (root / args.source).resolve(strict=True)
        mask = select_channel(texture, args.channel, args.invert)
        print(f"Source: {texture} [{args.channel}, manual]")
    elif args.suggest:
        mask, explanation = suggest_from_files(root, atlas or args.diffuse, args.reference)
        print(explanation)
    else:
        resources = {atlas: []} if atlas else dds_resources(root)
        profile = None if args.edit or atlas else mesh_profile(root)
        if args.inspect:
            if profile:
                print(f"Automatic mesh profile: {profile[0]}")
            inspect(root, resources, auto_sources(resources), has_mesh_profile=bool(profile))
            return
        candidates = [] if profile or args.edit or atlas else auto_sources(resources)
        if profile:
            print(f"Verified mesh profile: {profile[0]}")
            mask = profile[1]()
        elif len(candidates) == 1:
            texture, channel, reason = candidates[0]
            mask = select_channel(texture, channel, False)
            print(f"Source: {texture} [{channel}, {reason}]")
        else:
            if args.invert:
                raise ValueError("Use --invert with a known source or an automatic profile.")
            from oilskin_mask_editor import launch_editor

            print("Opening the atlas editor. Select skin and check the overlay before saving.", flush=True)
            launch_editor(root, resources, output=args.output, preview=args.preview)
            return
        if args.invert:
            mask = ImageOps.invert(mask)
    save_mask(mask, output, args.preview)


def main(*, raise_missing=False):
    if sys.argv[1:2] == ["install"]:
        from oilskin_mod_install import main as install
        return install(sys.argv[2:])
    if sys.argv[1:2] == ["draws"]:
        from oilskin_draw_mask import main as draw_tool
        return draw_tool(sys.argv[2:])
    if sys.argv[1:] == ["editor"]:
        from oilskin_mask_editor import launch_editor
        return launch_editor(Path.cwd(), ())
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                     epilog="Commands: editor (open a blank mask editor), install --help (connect an INI), draws --help (bake indexed draws).")
    from oilskin_i18n import __version__
    parser.add_argument("--version", action="version", version=f"OilSkin Mask Toolkit {__version__}")
    parser.add_argument("mod", nargs="?", type=Path, help="mod folder or a single atlas DDS (opens editor)")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--inspect", action="store_true", help="list DDS resources and recognized mesh profile")
    action.add_argument("--edit", action="store_true", help="open the visual mask editor for any mod")
    action.add_argument("--suggest", action="store_true", help="export an approximate skin mask from a diffuse atlas")
    action.add_argument("--source", type=Path, help="extract a known mask channel from a DDS")
    action.add_argument("--grid", type=grid_shape, metavar="COLSxROWS", help="mask whole atlas tiles selected with --cells")
    action.add_argument("--skin-at", type=pixel_point, action="append", metavar="X,Y",
                        help="select all colors matching this diffuse pixel; repeat for multiple skin tones")
    parser.add_argument("--cells", help="1-based atlas tile IDs from the top left, e.g. 1,3-5")
    parser.add_argument("--tolerance", type=int, help="per-channel RGB tolerance for --skin-at (0..255, default 15)")
    parser.add_argument("--diffuse", type=Path, help="diffuse DDS inside a mod folder for --grid, --skin-at or --suggest")
    parser.add_argument("--reference", type=Path, help="optional UV-aligned LightMap/MaterialMap DDS for --suggest")
    parser.add_argument("--channel", type=str.upper, choices=tuple("RGBA"), help="source channel for --source")
    parser.add_argument("--invert", action="store_true", help="invert a profile or an extracted channel")
    parser.add_argument("-o", "--output", type=Path, help="new DDS path (default: OilSkin_Body_Mask.dds)")
    parser.add_argument("--preview", type=Path, help="also save the grayscale mask as PNG")
    args = parser.parse_args()
    if bool(args.source) != bool(args.channel):
        parser.error("--source and --channel must be used together")
    if bool(args.grid) != (args.cells is not None):
        parser.error("--grid and --cells must be used together")
    if args.tolerance is not None and (not args.skin_at or not 0 <= args.tolerance <= 255):
        parser.error("--tolerance requires --skin-at and a value between 0 and 255")
    atlas_operation = args.suggest or args.grid or args.skin_at
    if (args.diffuse and not atlas_operation) or (args.reference and not args.suggest):
        parser.error("--diffuse needs --grid, --skin-at or --suggest; --reference needs --suggest")
    if args.inspect and (args.output or args.preview or args.invert):
        parser.error("--inspect lists inputs only")
    if args.invert and (args.edit or atlas_operation):
        parser.error("--invert applies to a profile or --source")
    try:
        chosen = args.mod if args.mod is not None else choose_mod()
        if chosen is None:
            return
        target = chosen.resolve(strict=True)
        atlas = target if target.is_file() and target.suffix.lower() == ".dds" else None
        if not atlas and not target.is_dir():
            raise ValueError(f"Choose a mod folder or a DDS atlas: {target}")
        if atlas and (args.diffuse or args.source or args.invert):
            parser.error("With a DDS input use --grid, --skin-at, --suggest, --edit or --inspect.")
        if atlas_operation and not (atlas or args.diffuse):
            parser.error("Choose a DDS directly, or specify --diffuse relative to the mod folder.")
        run(args, atlas.parent if atlas else target, atlas)
    except ModuleNotFoundError as error:
        if raise_missing:
            raise
        parser.exit(2, f"Missing component: {error.name}. Keep all toolkit files together. "
                    "Install Pillow and numpy for this Python interpreter.\n")
    except (OSError, ValueError, NotImplementedError, Image.DecompressionBombError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()

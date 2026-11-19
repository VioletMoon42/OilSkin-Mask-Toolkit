"""Bake selected indexed draws from an XXMI character mod into a linear UV mask."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import os
import re

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from create_oilskin_body_mask import dds_bytes, read_ini, write_new
from oilskin_ini_patch import _lines


@dataclass(frozen=True)
class Buffer:
    name: str
    path: Path
    stride: int | None
    fmt: str


@dataclass(frozen=True)
class Draw:
    id: int
    ini: Path
    section: str
    line: int
    label: str
    count: int
    first: int
    base: int
    ib: Buffer | None
    vb: Buffer | None


def ini_paths(path):
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise ValueError(f"Missing mod folder or INI: {path}")
    paths = []
    for parent, folders, files in os.walk(path):
        root = Path(parent)
        folders[:] = sorted(n for n in folders if not n.casefold().startswith("disabled")
                            and not (root / n).is_symlink() and not (root / n).is_junction())
        paths.extend(root / n for n in sorted(files) if n.casefold().endswith(".ini")
                     and not n.casefold().startswith("disabled"))
    return paths


def split_sections(ini):
    sections = []
    namespace = ""
    for line_number, line in enumerate(_lines(read_ini(ini), False), 1):
        code, _, comment = line.partition(";")
        code = code.strip()
        if code.startswith("[") and code.endswith("]"):
            sections.append((code[1:-1].strip(), []))
        elif sections:
            sections[-1][1].append((line_number, code, comment.strip()))
        elif code.partition("=")[0].strip().casefold() == "namespace":
            namespace = code.partition("=")[2].strip().strip("\\").casefold()
    return namespace, sections


def fields(lines):
    for _, code, _ in lines:
        key, sep, value = code.partition("=")
        if sep:
            yield key.strip().casefold(), value.strip()


def name_ref(value):
    return value.casefold().removeprefix("ref ").strip()


def read_buffers(ini, sections):
    buffers = {}
    uv_streams = {}
    for section, lines in sections:
        name = section.casefold()
        if name.startswith("resource"):
            values = dict(fields(lines))
            filename = values.get("filename", "").strip('"')
            if filename:
                path = Path(filename.replace("\\", "/"))
                stride = values.get("stride", "")
                buffers[name] = Buffer(section, ini.parent / path, int(stride) if stride.isdecimal()
                                       else None, values.get("format", "").upper())
        if name.startswith("textureoverride") and name.endswith("texcoord"):
            stem = name[len("textureoverride"):-len("texcoord")]
            refs = {name_ref(value) for key, value in fields(lines) if key == "vb1"}
            # Only unambiguous buffer assignments are inferred.
            if len(refs) == 1 and not any(code.lower().startswith(("if ", "else", "elif "))
                                          for _, code, _ in lines):
                uv_streams.setdefault(stem, set()).update(refs)
    return buffers, uv_streams


def standard_uv(section, ib, uv_streams, buffers):
    # The exporter places IB and VB1 in separate overrides: BodyA / BodyTexcoord.
    # Match both the component section AND the declared IB resource before pairing.
    if not ib or not section.casefold().startswith("textureoverride"):
        return None
    component = section[len("TextureOverride"):].casefold()
    if ib.name.casefold() != f"resource{component}ib":
        return None
    refs = set()
    for stem, candidates in uv_streams.items():
        if stem and re.fullmatch(re.escape(stem) + r"(?:[a-z]|\d+)?", component):
            refs.update(candidates)
    return buffers.get(next(iter(refs))) if len(refs) == 1 else None


def merge_states(alternatives):
    return {k: frozenset().union(*(state[k] for state in alternatives)) for k in ("ib", "vb1")}


def scan_draws(mod_or_ini):
    """List literal drawindexed count, first, base in file/section/command order."""
    draws = []
    parsed = []
    resources = {}
    streams = {}
    qualified = {}
    for ini in ini_paths(Path(mod_or_ini)):
        namespace, sections = split_sections(ini)
        scope = namespace or ini
        local_buffers, local_streams = read_buffers(ini, sections)
        for name, buffer in local_buffers.items():
            resources.setdefault(scope, {}).setdefault(name, set()).add(buffer)
            if namespace:
                qualified.setdefault(f"resource\\{namespace}\\{name[len('resource'):]}", set()).add(buffer)
        for stem, references in local_streams.items():
            streams.setdefault(scope, {}).setdefault(stem, set()).update(references)
        parsed.append((ini, scope, sections))
    explicit = {name: next(iter(values)) for name, values in qualified.items() if len(values) == 1}
    for ini, scope, sections in parsed:
        # Only explicitly shared namespaces may resolve unqualified names across files.
        buffers = {name: next(iter(values)) for name, values in resources.get(scope, {}).items()
                   if len(values) == 1}
        buffers.update(explicit)
        uv_streams = streams.get(scope, {})
        commands = {s.casefold(): list(fields(lines)) for s, lines in sections
                    if s.casefold().startswith("commandlist")}

        def possibly_changes(command, seen):
            if command in seen:
                return set()
            changed = set()
            for key, value in commands.get(command, ()):
                if key in ("ib", "vb1"):
                    changed.add(key)
                elif key == "run":
                    changed.update(possibly_changes(name_ref(value), seen | {command}))
            return changed

        for section, lines in sections:
            if not section.casefold().startswith(("textureoverride", "commandlist", "customshader")):
                continue
            state = {"ib": frozenset({None}), "vb1": frozenset({None})}
            stack = []
            label = ""
            for line_number, code, comment in lines:
                if not code:
                    if comment:
                        label = re.sub(r"\s*\([\d, ]+\)\s*$", "", comment)
                    continue
                command = code.casefold()
                if command.startswith("if "):
                    stack.append((state.copy(), [], False))
                elif command.startswith(("elif ", "else if ")) or command == "else":
                    if stack:
                        entry, branches, _ = stack[-1]
                        branches.append(state.copy())
                        stack[-1] = (entry, branches, command == "else")
                        state = entry.copy()
                elif command == "endif" and stack:
                    entry, branches, has_else = stack.pop()
                    state = merge_states(branches + [state] + ([] if has_else else [entry]))
                key, _, value = code.partition("=")
                key, value = key.strip().casefold(), value.strip()
                if key in state:
                    state[key] = frozenset({name_ref(value)})
                elif key == "run":
                    for changed in possibly_changes(name_ref(value), set()):
                        state[changed] = frozenset({"<command-list>"})
                elif key == "drawindexed":
                    parts = re.fullmatch(r"(\d+)\s*,\s*(\d+)\s*,\s*(-?\d+)", value)
                    if parts:
                        def bound(slot):
                            refs = state[slot]
                            return buffers.get(next(iter(refs))) if len(refs) == 1 else None

                        ib = bound("ib")
                        vb = (standard_uv(section, ib, uv_streams, buffers)
                              if state["vb1"] == {None} else bound("vb1"))
                        draws.append(Draw(len(draws) + 1, ini, section, line_number,
                                          comment or label or "(unlabelled)", *map(int, parts.groups()), ib, vb))
                    label = ""
    return draws


INDEX_FORMATS = {"r16_uint": "<u2", "r32_uint": "<u4"}
UV_FORMATS = {"half2": "<f2", "float2": "<f4"}


def get_triangles(draw, *, ib=None, index_format=None, uv_buffer=None, uv_stride=None,
                  uv_offset=None, uv_format=None):
    """Read one literal triangle-list draw, including its signed base vertex."""
    index_path = Path(ib) if ib is not None else (draw.ib.path if draw.ib else None)
    uv_path = Path(uv_buffer) if uv_buffer is not None else (draw.vb.path if draw.vb else None)
    if index_path is None or uv_path is None:
        raise ValueError(f"Draw {draw.id}: missing/ambiguous buffer binding. Supply --ib or --uv-buffer.")
    index_fmt = (index_format or (draw.ib.fmt if ib is None and draw.ib else "")).lower()
    dtype = INDEX_FORMATS.get(index_fmt.removeprefix("dxgi_format_"))
    if not dtype:
        raise ValueError(f"Draw {draw.id}: specify --index-format r16_uint or r32_uint.")
    stride = uv_stride if uv_stride is not None else (draw.vb.stride if uv_buffer is None and draw.vb else None)
    if not stride or stride <= 0:
        raise ValueError(f"Draw {draw.id}: specify --uv-stride in bytes.")
    standard = (uv_buffer is None and draw.vb and draw.vb.name.casefold().endswith("texcoord")
                and stride in (20, 24))
    if (uv_offset is None or uv_format is None) and not standard:
        raise ValueError(f"Draw {draw.id}: specify --uv-offset and --uv-format for this vertex layout.")
    offset = 4 if uv_offset is None else uv_offset
    uv_type = np.dtype(UV_FORMATS[uv_format or "half2"])
    if offset < 0 or offset + 2 * uv_type.itemsize > stride:
        raise ValueError(f"Draw {draw.id}: the UV field falls outside the vertex stride.")
    if draw.count == 0 or draw.count % 3:
        raise ValueError(f"Draw {draw.id}: expected a non-empty triangle-list index count.")
    index_size = np.dtype(dtype).itemsize
    file_size = index_path.stat().st_size
    if file_size % index_size or (draw.first + draw.count) * index_size > file_size:
        raise ValueError(f"Draw {draw.id}: index range exceeds or misaligns the IB.")
    indices = np.fromfile(index_path, dtype=dtype, count=draw.count,
                          offset=draw.first * index_size).astype(np.int64) + draw.base
    vertex_count, remainder = divmod(uv_path.stat().st_size, stride)
    if remainder or indices.min() < 0 or indices.max() >= vertex_count:
        raise ValueError(f"Draw {draw.id}: invalid VB stride or vertex index outside VB.")
    vertices = np.memmap(uv_path, mode="r", dtype=np.uint8, shape=(vertex_count, stride))
    uv = vertices[indices, offset:offset + 2 * uv_type.itemsize].copy().view(uv_type)
    tris = uv.astype(np.float32).reshape(-1, 3, 2)
    if not np.isfinite(tris).all() or tris.min() < 0 or tris.max() > 1:
        raise ValueError(f"Draw {draw.id}: UV0 is outside [0,1] or nonfinite. Check the layout; tiled UVs require an atlas-specific bake.")
    return tris


def bake_draws(included, excluded=(), size=4096, *, pad=0, **layout):
    """Paint selected UV triangles; excluded triangles win wherever UVs overlap."""
    included = list(included)
    if not included:
        raise ValueError("Select at least one draw to include.")
    dimensions = (size, size) if isinstance(size, int) else tuple(size)
    if len(dimensions) != 2 or not all(1 <= v <= 8192 for v in dimensions):
        raise ValueError("Choose dimensions between 1 and 8192.")
    if not 0 <= pad <= 8:
        raise ValueError("Padding must be between 0 and 8 pixels.")
    mask = Image.new("L", dimensions)
    for group, fill in ((included, 255), (excluded, 0)):
        if fill == 0 and pad:
            mask = mask.filter(ImageFilter.MaxFilter(2 * pad + 1))
        painter = ImageDraw.Draw(mask)
        for draw in group:
            tris = get_triangles(draw, **layout)
            scale = np.asarray(dimensions, dtype=np.float32)
            coords = np.minimum(np.floor(tris * scale), scale - 1).astype(np.int32)
            for triangle in coords.reshape(-1, 6).tolist():
                painter.polygon(triangle, fill=fill)
    return mask


def intersect_channels(mask, texture, rules):
    """Keep pixels that pass every specified inclusive 8-bit range on a shared UV atlas."""
    with Image.open(texture) as source:
        if source.format != "DDS":
            raise ValueError("--gate-dds must be a DDS texture on the same UV atlas.")
        for rule in rules:
            match = re.fullmatch(r"([RGBA]):(\d{1,3}):(\d{1,3})", rule.upper())
            if not match:
                raise ValueError(f"Invalid channel range {rule!r}; use e.g. R:248:255.")
            channel, low, high = match[1], int(match[2]), int(match[3])
            if channel not in source.getbands() or not 0 <= low <= high <= 255:
                raise ValueError(f"Channel/range {rule!r} is unavailable or outside 0..255.")
            band = source.getchannel(channel)
            if band.mode != "L":
                raise ValueError("Channel thresholds require an 8-bit DDS.")
            selected = band.point([255 if low <= value <= high else 0 for value in range(256)])
            if selected.size != mask.size:
                selected = selected.resize(mask.size, Image.Resampling.NEAREST)
            mask = ImageChops.darker(mask, selected)
    return mask


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mod", type=Path, help="mod folder or individual INI")
    parser.add_argument("--list", action="store_true", help="list literal indexed draws with labels")
    parser.add_argument("--include", type=int, nargs="+", help="draw IDs to paint white on one UV atlas")
    parser.add_argument("--exclude", type=int, nargs="+", default=[], help="draw IDs to paint black on the same atlas")
    parser.add_argument("--size", type=int, default=4096, help="square texture side in pixels")
    parser.add_argument("--pad", type=int, default=0, help="extend selected UV coverage by 0 to 8 pixels")
    parser.add_argument("-o", "--output", type=Path, help="new, linear RGBA8 DDS")
    parser.add_argument("--ib", type=Path, help="explicit IB path for selected draws")
    parser.add_argument("--index-format", choices=INDEX_FORMATS)
    parser.add_argument("--uv-buffer", type=Path, help="explicit vertex buffer")
    parser.add_argument("--uv-stride", type=int)
    parser.add_argument("--uv-offset", type=int)
    parser.add_argument("--uv-format", choices=UV_FORMATS)
    parser.add_argument("--gate-dds", type=Path, help="optional material DDS using the same atlas")
    parser.add_argument("--gate", action="append", default=[], metavar="CHANNEL:MIN:MAX",
                        help="inclusive 8-bit material channel range; repeat to combine with AND")
    args = parser.parse_args(argv)
    try:
        if bool(args.gate_dds) != bool(args.gate):
            raise ValueError("Use --gate-dds and one or more --gate ranges together.")
        draws = scan_draws(args.mod)
        if args.list or not args.include:
            for draw in draws:
                print(f"{draw.id:3}  {draw.ini.name}:{draw.line} [{draw.section}]  {draw.label}  | "
                      f"{draw.count}, {draw.first}, {draw.base}  | "
                      f"IB={draw.ib.path.name if draw.ib else '?'}  "
                      f"VB1={draw.vb.path.name if draw.vb else '?'}")
            print("Standard XXMI *Texcoord buffers with stride 20/24 use UV0 half2 at offset 4. "
                  "Override --uv-stride/--uv-offset/--uv-format for custom layouts. "
                  "Combine draws only when they use the same UV atlas.")
        if not args.include:
            if args.output or args.exclude:
                raise ValueError("Use --include with at least one draw ID to generate a mask.")
            return
        if not args.output or args.output.suffix.casefold() != ".dds":
            raise ValueError("Specify a new .dds path with -o.")
        if args.output.exists() or args.output.is_symlink():
            raise FileExistsError(f"Output exists: {args.output}")
        if any(i < 1 or i > len(draws) for i in args.include + args.exclude):
            raise ValueError("Unknown draw ID; run --list on the same folder or INI.")
        if set(args.include) & set(args.exclude):
            raise ValueError("A draw ID appears in both include and exclude.")
        layout = {key: getattr(args, key) for key in
                  ("ib", "index_format", "uv_buffer", "uv_stride", "uv_offset", "uv_format")}
        mask = bake_draws([draws[i-1] for i in args.include], [draws[i-1] for i in args.exclude],
                          size=args.size, pad=args.pad, **layout)
        if args.gate_dds:
            mask = intersect_channels(mask, args.gate_dds, args.gate)
        if mask.getbbox() is None:
            raise ValueError("No selected UV pixels remain after exclusions.")
        write_new(args.output, dds_bytes(mask))
        print(f"Created {args.output.resolve()} ({mask.width} x {mask.height})")
    except (ValueError, OSError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()

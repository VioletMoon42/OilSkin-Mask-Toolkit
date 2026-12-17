"""Build a reversible, draw-local skin-detail normal toggle without writing to disk."""
from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
import re
import struct

import numpy as np
from PIL import Image

import oilskin_i18n
from oilskin_bc7 import dds_header, encode_blocks, require_game_size
from oilskin_ini_patch import DRAW, ExistingHookError, _branch_lines, _decode, _eol, _flow, _indent, _lines, _newline, _resolve_existing, _sections, mod_files


@dataclass
class NormalPlan:
    old_text: bytes
    new_text: bytes
    files: dict[str, bytes]
    source_hashes: dict[Path, str]
    normal_sources: dict[str, Path]


@dataclass(frozen=True)
class NormalPartIssue:
    draw_id: int
    label: str
    section: str
    line: int
    reason: oilskin_i18n.Message


class NormalPartsError(ValueError):
    """The user must choose how to handle parts with no usable normal binding."""

    def __init__(self, issues, valid_ids):
        self.issues = tuple(issues)
        self.valid_ids = tuple(valid_ids)
        detail = "\n".join(f"#{p.draw_id} [{p.section}] ({p.line}) — {p.reason}" for p in self.issues)
        hint = ("Choose different part IDs for skin detail or use shine only."
                if oilskin_i18n.language != "ko" else "잔결을 넣을 부위를 다시 고르거나 광택만 선택하세요.")
        super().__init__(f"{detail}\n{hint}")


class _UnavailableNormal(ValueError):
    """One draw has no definite source DDS. Other selected draws may still work."""


def _error(ko, en, detail=""):
    return ValueError((en if oilskin_i18n.language != "ko" else ko) + (f" ({detail})" if detail else ""))


def _bad_dds(detail):
    return _error("선형 2D 노말 DDS가 필요합니다. 지원 형식은 RGBA8, BGRA8, BC3, BC7입니다.",
                  "Use a linear, single-surface 2D RGBA8, BGRA8, BC3 or BC7 normal DDS.", detail)


def _dds_layout(data):
    if len(data) < 128 or data[:4] != b"DDS " or struct.unpack_from("<I", data, 4)[0] != 124:
        raise _bad_dds("DDS header")
    flags, height, width, pitch, depth, mip = struct.unpack_from("<6I", data, 8)
    size, pf, fourcc, bits, *masks = struct.unpack_from("<II4sIIIII", data, 76)
    caps2 = struct.unpack_from("<I", data, 112)[0]
    mip = max(mip, 1)
    if not width or not height or depth > 1 or caps2 or size != 32 or mip > max(width, height).bit_length():
        raise _bad_dds("texture geometry")
    offset, layout, block = 128, None, 0
    if pf == 4 and fourcc == b"DX10" and len(data) >= 148:
        fmt, dim, misc, count, alpha = struct.unpack_from("<5I", data, 128)
        if dim != 3 or misc or count != 1 or alpha not in (0, 1, 3, 4):
            raise _bad_dds("DDS DX10 geometry / alpha mode")
        offset = 148
        if fmt == 28:
            layout = (0, 1)
        elif fmt in (87, 88):
            layout = (2, 1)
        elif fmt in (77, 98):
            block = 16
        else:
            raise _bad_dds(f"DXGI {fmt}")
    elif pf == 4 and fourcc == b"DXT5":
        block = 16
    elif pf in (64, 65) and bits == 32 and fourcc == b"\0\0\0\0":
        if masks[:3] == [255, 65280, 16711680]:
            layout = (0, 1)
        elif masks[:3] == [16711680, 65280, 255]:
            layout = (2, 1)
        if layout is None or masks[3] not in (0, 4278190080):
            raise _bad_dds("channel masks")
    else:
        raise _bad_dds(fourcc.decode("ascii", "replace"))
    if not block and flags & 8 and pitch != width * 4:
        raise _bad_dds("non-packed pixel pitch")
    levels = []
    pos = offset
    for i in range(mip):
        w, h = max(1, width >> i), max(1, height >> i)
        length = ((w + 3) // 4) * ((h + 3) // 4) * block if block else w * h * 4
        levels.append((pos, length, w, h))
        pos += length
    if pos != len(data):
        raise _bad_dds("DDS mip sizes")
    return data[:offset], layout, levels


def _is_bc7(header):
    return len(header) == 148 and struct.unpack_from("<I", header, 128)[0] == 98


def _decode_bc(header, payload, width, height):
    head = bytearray(header)
    struct.pack_into("<III", head, 12, height, width, len(payload))
    struct.pack_into("<I", head, 28, 1)
    with Image.open(io.BytesIO(head + payload)) as im:
        return np.array(im.convert("RGBA"))


def _mask_axis(mask, count, axis):
    """Use nearest on enlargement and minimum over each full footprint on reduction."""
    size = mask.shape[axis]
    if size == count:
        return mask
    edges = np.arange(count + 1, dtype=np.int64) * size
    starts = edges[:-1] // count
    if count > size:
        return np.take(mask, starts, axis=axis)
    result = np.minimum.reduceat(mask, starts, axis=axis)
    # Adjacent footprints share an input pixel at noninteger boundaries.
    ends = edges[1:]
    overlap = np.flatnonzero(ends % count)
    if overlap.size:
        moved = result.swapaxes(0, axis)
        moved[overlap] = np.minimum(moved[overlap], mask.swapaxes(0, axis)[ends[overlap] // count])
    return result


def _mask_red(mask, width, height):
    mw, mh = mask.size
    if mw * height != mh * width:
        raise _error("마스크와 노말의 가로세로 비율이 다릅니다.", "Mask and normal aspect ratios differ.",
                     f"{mw}×{mh}, {width}×{height}")
    red = np.asarray(mask if mask.mode == "L" else mask.convert("RGB").getchannel("R"))
    if not np.any(red):
        raise _error("피부를 선택한 마스크가 필요합니다.", "The skin mask has no coverage.")
    return red


def _noise_bands(width, height):
    # Keep the same reproducible sequence and row order in the preview and every mip.
    rng = np.random.default_rng(0x52A7B013 + width * 65537 + height)
    for y in range(0, height, 128):
        rows = min(128, height - y)
        yield y, rng.standard_normal((rows, width, 2), dtype=np.float32)


def _add_grain(pixels, coverage, noise, channels, intensity):
    keep = coverage != 0
    if not keep.any() or intensity == 0:
        return
    # Overlay changes only the two direction components of a ZZZ normal.
    layer = np.rint(128.0 + intensity**2 / 64.0 * noise[keep]).clip(0, 255)
    opacity = coverage[keep].astype(np.float32) / 255.0
    for idx, channel in enumerate(channels):
        before = pixels[:, :, channel][keep].astype(np.float32)
        overlay = np.where(before < 128, (2.0 / 255) * before * layer[:, idx],
                           255 - (2.0 / 255) * (255 - before) * (255 - layer[:, idx]))
        after = np.rint(before + (overlay - before) * opacity).clip(0, 255).astype(np.uint8)
        pixels[:, :, channel][keep] = after


def _validate_intensity(intensity):
    if type(intensity) is not int or not 0 <= intensity <= 100:
        raise _error("노이즈 강도는 0~100 사이 정수로 입력하세요.", "Noise intensity must be an integer from 0 to 100.")


def _read_region(header, channels, source, width, height, box):
    """Decode a block-aligned region. Its right/bottom can be the actual mip edge."""
    left, top, right, bottom = box
    if channels:
        raw = np.frombuffer(source, np.uint8).reshape(height, width, 4)[top:bottom, left:right]
        pixels = np.ascontiguousarray(raw[:, :, [2, 1, 0, 3]]) if channels[0] == 2 else raw
        no_alpha = (struct.unpack_from("<I", header, 128)[0] == 88 if len(header) == 148 else
                    not (struct.unpack_from("<I", header, 80)[0] & 1 and struct.unpack_from("<I", header, 104)[0]))
        if no_alpha:
            pixels = pixels.copy()
            pixels[:, :, 3] = 255
        return pixels, None
    grid = np.frombuffer(source, np.uint8).reshape((height + 3)//4, (width + 3)//4, 16)
    blocks = grid[top//4:(bottom + 3)//4, left//4:(right + 3)//4]
    pixels = _decode_bc(header, blocks.tobytes(), right-left, bottom-top)
    return pixels, blocks if _is_bc7(header) else None


def _block_error(decoded, intended, coverage):
    # Prefer to preserve packed occlusion/alpha and texels outside the mask
    # when choosing between a lossy re-encode and the original BC7 bytes.
    delta = decoded.astype(np.int32) - intended
    squared = delta*delta
    error = squared[:,:,0] + squared[:,:,1] + 4*(squared[:,:,2] + squared[:,:,3])
    error *= np.where(coverage == 0, 4, 1).astype(np.int32)
    h,w = error.shape
    padded = np.pad(error, ((0,-h%4), (0,-w%4)))
    return padded.reshape((h+3)//4, 4, (w+3)//4, 4).sum(axis=(1,3), dtype=np.int32)


def _detail_blocks(pixels, coverage, noise, intensity, original_blocks):
    """Apply grain to R/G and encode this region using the same rules for files and previews."""
    if intensity == 0 or not np.any(coverage):
        return original_blocks.tobytes() if original_blocks is not None else encode_blocks(pixels)
    edited = pixels.copy()
    _add_grain(edited, coverage, noise, (0, 1), intensity)
    if original_blocks is None:
        return encode_blocks(edited)

    # Never re-encode a BC7 block with no changed direction components, even
    # if it is surrounded by selected texels or contains partial gray coverage.
    height, width = coverage.shape
    changed = np.any(edited[:, :, :2] != pixels[:, :, :2], axis=2)
    padded = np.pad(changed, ((0, -height % 4), (0, -width % 4)))
    changed_blocks = padded.reshape((height+3)//4, 4, (width+3)//4, 4).any(axis=(1, 3))
    rows, cols = np.nonzero(changed_blocks)
    if not rows.size:
        return original_blocks.tobytes()
    y0, y1 = rows.min(), rows.max()+1
    x0, x1 = cols.min(), cols.max()+1
    area = np.s_[4*y0:4*y1, 4*x0:4*x1]
    intended, weights = edited[area], coverage[area]
    encoded = encode_blocks(intended)
    h,w = weights.shape
    decoded = _decode_bc(dds_header(w,h,1), encoded, w, h)
    better = _block_error(decoded,intended,weights) < _block_error(pixels[area],intended,weights)
    replacements = np.frombuffer(encoded, np.uint8).reshape(y1-y0, x1-x0, 16)
    output = original_blocks.copy()
    region = output[y0:y1, x0:x1]
    active = changed_blocks[y0:y1, x0:x1] & better
    region[active] = replacements[active]
    return output.tobytes()


def make_detail(data, mask, intensity):
    """Export the original mip chain as linear BC7, reusing untouched source BC7 blocks."""
    _validate_intensity(intensity)
    header, channels, levels = _dds_layout(data)
    _, _, width, height = levels[0]
    red = _mask_red(mask, width, height)
    if _is_bc7(header) and intensity == 0:
        return data
    alpha = struct.unpack_from("<I", header, 144)[0] if len(header) == 148 else 0
    result = bytearray(header if _is_bc7(header) else dds_header(width, height, len(levels), alpha_mode=alpha))
    for pos, length, w, h in levels:
        source = memoryview(data)[pos:pos + length]
        weight = _mask_axis(_mask_axis(red, h, 0), w, 1)
        bands = _noise_bands(w, h) if intensity else ((y, None) for y in range(0, h, 128))
        for y, noise in bands:
            bottom = min(y+128, h)
            band = weight[y:bottom]
            if _is_bc7(header) and not band.any():
                stride = ((w+3)//4) * 16
                result.extend(source[y//4*stride : (bottom+3)//4*stride])
                continue
            pixels, blocks = _read_region(header, channels, source, w, h, (0, y, w, bottom))
            result.extend(_detail_blocks(pixels, band, noise, intensity, blocks))
    return bytes(result)


@dataclass
class DetailPreview:
    original: Image.Image
    box: tuple[int, int, int, int]
    _coverage: np.ndarray
    _noise: np.ndarray
    _pixels: np.ndarray
    _original_blocks: np.ndarray | None
    _crop: tuple[int, int, int, int]
    _header: bytes

    def render(self, intensity):
        """Render this fixed skin patch at native texel size without reading the DDS again."""
        _validate_intensity(intensity)
        if intensity == 0 and self._original_blocks is not None:
            return self.original.copy()
        encoded = _detail_blocks(self._pixels, self._coverage, self._noise, intensity, self._original_blocks)
        height, width = self._coverage.shape
        pixels = _decode_bc(self._header, encoded, width, height)
        left, top, right, bottom = self._crop
        return Image.fromarray(pixels[top:bottom, left:right, :3].copy())


def _preview_box(coverage, size):
    height, width = coverage.shape
    pw, ph = min(size[0], width), min(size[1], height)
    if min(pw, ph) <= 0:
        raise ValueError("Preview dimensions must be positive.")
    grid = min(48, width), min(48, height)
    scores = np.asarray(Image.fromarray(coverage).resize(grid, Image.Resampling.BOX))
    candidates = np.argwhere(scores == scores.max())
    distances = np.abs(candidates - np.array((grid[1] - 1, grid[0] - 1)) / 2).sum(axis=1)
    gy, gx = candidates[np.argmin(distances)]
    cx, cy = int((gx + .5) * width / grid[0]), int((gy + .5) * height / grid[1])
    # A tiny skin island can round down to zero in every cell of the overview.
    if not scores.any():
        cy, cx = np.unravel_index(np.argmax(coverage), coverage.shape)
    elif not coverage[cy, cx]:
        left, top = gx * width // grid[0], gy * height // grid[1]
        tile = coverage[top:(gy+1)*height//grid[1]+1, left:(gx+1)*width//grid[0]+1]
        dy, dx = np.unravel_index(np.argmax(tile), tile.shape)
        cx, cy = left + dx, top + dy
    x = int(np.clip(cx - pw // 2, 0, width - pw))
    y = int(np.clip(cy - ph // 2, 0, height - ph))
    return x, y, x + pw, y + ph


def prepare_detail_preview(data, mask, *, size=(72, 48)):
    """Cache only the selected level-zero texels and their exact export noise field."""
    header, channels, levels = _dds_layout(data)
    offset, length, width, height = levels[0]
    red = _mask_red(mask, width, height)
    coverage = _mask_axis(_mask_axis(red, height, 0), width, 1)
    left, top, end_x, end_y = box = _preview_box(coverage, size)
    x, y = left//4*4, top//4*4
    right, bottom = min(width,(end_x+3)//4*4), min(height,(end_y+3)//4*4)
    crop = left-x, top-y, end_x-x, end_y-y
    source = memoryview(data)[offset:offset + length]
    pixels, blocks = _read_region(header, channels, source, width, height, (x,y,right,bottom))
    noise = np.empty((bottom-y, right-x, 2), dtype=np.float32)
    for start, band in _noise_bands(width, height):
        first, end = max(start, y), min(start + len(band), bottom)
        if end > first:
            noise[first-y:end-y] = band[first-start:end-start, x:right]
        if end == bottom:
            break
    original = Image.fromarray(np.ascontiguousarray(pixels[top-y:end_y-y, left-x:end_x-x, :3]))
    return DetailPreview(original, box, coverage[y:bottom, x:right].copy(), noise, pixels.copy(),
                         None if blocks is None else blocks.copy(), crop, dds_header(right-x,bottom-y,1))


ZZMI_NORMAL = r"resource\zzmi\normalmap"
SET_TEXTURES = r"commandlist\zzmi\settextures"
SLOTS = ("ps-t1", "ps-t3", "ps-t4", "ps-t6")  # Current ZZMI SlotFix normal destinations.
NORMAL_NAME = re.compile(r"(?<!ab)(?:normals?(?:map)?|nrm)(?:[._ -]?\d+)?$|(?:^|[_. -])n$", re.I)
RESOURCE = re.compile(r"(?:ref\s+)?(resource[\w.-]+)(?:\s+unless_null)?$", re.I)
SLOT = re.compile(r"ps-t([0-9]+)$", re.I)
DEFAULT_NORMAL_KEY = "Shift + Insert"
KEY_SECTION = "KeySkinDetailNormal"
STATE, VISIBLE = "$skin_detail_normal", "$skin_detail_visible"


def _keys(value):
    aliases = {"control": "ctrl", "menu": "alt", "vk_control": "ctrl", "vk_menu": "alt",
               "vk_shift": "shift", "ins": "vk_insert", "insert": "vk_insert", ",": "vk_oem_comma", "comma": "vk_oem_comma",
               "oem_comma": "vk_oem_comma", ".": "vk_oem_period", "period": "vk_oem_period",
               "dot": "vk_oem_period", "oem_period": "vk_oem_period"}
    return [aliases.get(x, x) for x in value.casefold().replace("+", " ").split()]


def _key(value):
    tokens = _keys(value)
    mods = {"ctrl", "alt", "shift"}
    if (not tokens or len(set(tokens)) != len(tokens) or any(x not in mods for x in tokens[:-1])
            or not re.fullmatch(r"[a-z0-9]|f(?:[1-9]|1[0-9]|2[0-4])|vk_(?:numpad[0-9]|home|end|insert|delete|prior|next|multiply|divide|add|subtract|decimal|space|tab|back|return|left|right|up|down|oem_comma|oem_period)", tokens[-1])):
        raise _error("예: Shift + Insert 또는 F8처럼 키 한 개와 보조 키를 입력하세요.",
                     "Enter one key with optional modifiers, e.g. Shift + Insert or F8.")
    return " ".join([m if m in tokens[:-1] else "no_" + m for m in ("ctrl", "alt", "shift")]
                    + [tokens[-1].upper()])


def _conflicts(assigned, chosen):
    want = _keys(chosen)
    existing = _keys(assigned)
    if not existing or existing[-1].removeprefix("vk_") != want[-1].removeprefix("vk_"):
        return False
    for mod in ("ctrl", "alt", "shift"):
        required = mod in existing
        excluded = "no_" + mod in existing or "no_modifiers" in existing
        if required and mod not in want or excluded and mod in want:
            return False
    return True


def _binding(section, entries, index, ranges):
    """The ZZMI normal resources this draw can receive, and the slots to check.

    Several names when a key picks one of them (a color swap, say: if $Color == 0 ... else ...).
    The inserted lines compare each slot at run time, so only the bound one is replaced."""
    _flow(entries, section)
    tags = list(_branch_lines(entries))
    branch = next(arm for line, _, arm in tags if line == index)
    current, bound, direct = (), (), {}
    for line, code, arm in tags:
        if line >= index:
            break
        if any(dict(branch).get(start, n) != n for start, n in arm):
            continue
        certain = all((start, n) in branch for start, n in arm)
        target, _, rhs = code.partition("=")
        target, rhs = target.strip().casefold(), rhs.strip()
        ref = RESOURCE.fullmatch(rhs)
        name = ref[1] if ref else ""
        if target == ZZMI_NORMAL:
            # A branch of an if may or may not assign: keep every name this draw can see.
            current = (name,) if certain else tuple(dict.fromkeys((*current, name))) if name else None
            if current is not None and not all(current):
                current = None
        elif target == "run" and rhs.casefold() == SET_TEXTURES:
            bound = current if certain else None
            current = ()  # SetTextures consumes the temporary ZZMI resource.
            for slot in SLOTS:
                direct.pop(slot, None)
        elif SLOT.fullmatch(target):
            prev = direct.pop(target, None)
            # Direct slots have no semantic type. Require an explicitly named normal.
            normal = name and (NORMAL_NAME.search(name) or any(
                NORMAL_NAME.search(Path(v.partition("=")[2].strip().replace("\\", "/")).stem)
                for _, v in ranges.get(name.casefold(), ()) if v.partition("=")[0].strip().casefold() == "filename"))
            if normal:
                direct[target] = name if certain else None
            elif not certain and prev is not None:
                direct[target] = None
    if bound and not direct:
        return bound, SLOTS
    if not bound and len(direct) == 1 and all(direct.values()):
        slot, name = next(iter(direct.items()))
        return (name,), (slot,)
    raise _UnavailableNormal(oilskin_i18n.Message("원본 노말을 하나로 확인할 수 없습니다."))


def _called_binding(uses, ini, row):
    """The ZZMI normal assigned by the section that runs this draw's command list."""
    use = uses.get((ini, row.line)) if row else None
    if not use or not use.normals:
        raise _UnavailableNormal(oilskin_i18n.Message("원본 노말을 하나로 확인할 수 없습니다."))
    return tuple(sorted(use.normals)), SLOTS


def _source(ini, root, resource, starts, ranges):
    rows = ranges.get(resource.casefold(), [])
    values = [code.partition("=")[2].strip() for _, code in rows
              if code.partition("=")[0].strip().casefold() == "filename"]
    if (len(starts.get(resource.casefold(), [])) != 1 or len(values) != 1
            or any(code and code.partition("=")[0].strip().casefold() not in {"filename", "type", "color_space"} for _, code in rows)):
        raise _UnavailableNormal(oilskin_i18n.Message("단일 노말 DDS를 지정하는 리소스가 아닙니다 ({resource}).", resource=resource))
    value = Path(values[0].replace("\\", "/"))
    path = (ini.parent / value).resolve()
    if value.suffix.casefold() != ".dds":
        # Some mods load JPG or PNG normals. The detail is made from DDS only.
        raise _UnavailableNormal(oilskin_i18n.Message("노말맵이 DDS가 아니라서 잔결을 만들 수 없습니다 ({file}).", file=values[0]))
    if value.is_absolute() or not path.is_relative_to(root):
        raise _error("노말 DDS를 모드 폴더 안에서 찾을 수 없습니다.", "Normal DDS missing or outside the mod folder.",
                     resource)
    if not path.is_file():
        raise _UnavailableNormal(oilskin_i18n.Message("노말 DDS 파일이 없습니다 ({file}).", file=values[0]))
    return path


def _apply_lines(original, detail, slots, *, restore):
    source, dest = (detail, original) if restore else (original, detail)
    body = [f"if {STATE} == 1 && @{source}"]
    for slot in slots:
        body.extend((f"    if @{slot} == @{source}", f"        {slot} = ref {dest}", "    endif"))
    return body + ["endif"]


def build_normal_plan(ini, draw_ids, mask, key=DEFAULT_NORMAL_KEY, *, ini_bytes=None, mod_root=None,
                      intensity=20, source_draws=()):
    """Return proposed original/detail DDS and INI changes. IDs follow the per-INI draw list."""
    ini = _resolve_existing(ini)
    root = _resolve_existing(mod_root or ini.parent)
    if not ini.is_relative_to(root):
        raise _error("모드 폴더 안의 INI를 고르세요.", "Choose an INI inside the selected mod folder.")
    _validate_intensity(intensity)
    data = ini.read_bytes() if ini_bytes is None else ini_bytes
    bom, encoding, text = _decode(data)
    lines = _lines(text)
    starts, ranges, scope = _sections(lines)
    wanted = set(draw_ids)
    binding = _key(key)
    if not wanted:
        raise _error("노말을 적용할 부위를 선택하세요.", "Choose a draw for the skin detail normal.")
    inputs, files, sources = {}, {}, {}
    local_refs = [key for key in ranges if key.startswith("resource")]
    # All enabled INIs in this mod share shortcuts; shared namespaces can also
    # redeclare the current mod's names. Keep every inspected input in the apply guard.
    def check_ini(path, names, contents, shared):
        if shared and KEY_SECTION.casefold() in names:
            line = names[KEY_SECTION.casefold()][0] + 1
            raise ExistingHookError("normal", path, f"An existing skin detail toggle was found in {path.name}, line {line}.",
                                    section=KEY_SECTION, line=line)
        if shared and any(
            re.search(r"\$skin_detail_(?:normal|visible)\b", code, re.I)
            for rows in contents.values() for _, code in rows):
            raise _error("잔결 토글에 필요한 변수 이름을 이미 사용 중입니다.",
                         "A variable name needed for the skin detail toggle is already in use.", path.name)
        for section, rows in contents.items():
            if section.startswith("key"):
                for _, code in rows:
                    lhs, _, value = code.partition("=")
                    if lhs.strip().casefold() in ("key", "back") and _conflicts(value, binding):
                        raise _error("모드에서 이미 사용 중인 키입니다. 다른 키를 고르세요.",
                                     "This mod already uses that key. Choose another shortcut.", f"{path.name} · [{section}]")
    check_ini(ini, starts, ranges, True)
    for sibling in mod_files(root):
        resolved = sibling.resolve()
        if resolved == ini or not resolved.is_relative_to(root):
            continue
        sibling_data = sibling.read_bytes()
        names, content, namespace = _sections(_lines(_decode(sibling_data)[2], False))
        shared = bool(scope) and scope == namespace
        if shared and set(local_refs).intersection(names):
            raise _error("공유 네임스페이스에 중복 리소스가 있습니다.", "Duplicate resource in a shared namespace.",
                         sibling.name)
        check_ini(sibling, names, content, shared)
        inputs[resolved] = hashlib.sha256(sibling_data).hexdigest()

    draws = sorted((i, section) for section, entries in ranges.items()
                   if section.startswith(("textureoverride", "commandlist", "customshader"))
                   for i, code in entries if DRAW.fullmatch(code))
    if not all(isinstance(i, int) and 1 <= i <= len(draws) for i in wanted):
        raise _error("부위 번호를 다시 확인하세요.", "Choose valid draw IDs from this INI.")
    # The proposed gloss patch can have already shifted source line numbers.
    # Report the rows shown in the picker, and defer all expensive DDS work until the choice is clear.
    source_rows = {draw.id: draw for draw in source_draws}
    issues = []
    selected = {}
    uses = None
    for ordinal in sorted(wanted):
        index, section = draws[ordinal - 1]
        if len(starts[section]) != 1:
            raise _error("그리기 구문 이름이 중복됩니다.", "Ambiguous draw section.", section)
        row = source_rows.get(ordinal)
        try:
            try:
                original, slots = _binding(section, ranges[section], index, ranges)
            except _UnavailableNormal:
                # The normal may be assigned by a section that runs this draw's command list.
                # The inserted lines compare each slot with it at run time before swapping.
                if uses is None:
                    from oilskin_flow import analyze
                    uses = analyze(root)
                original, slots = _called_binding(uses, ini, row)
            paths = tuple(_source(ini, root, name, starts, ranges) for name in original)
        except _UnavailableNormal as exc:
            issues.append(NormalPartIssue(ordinal, row.label if row else "", row.section if row else section,
                                          row.line if row else index + 1, exc.args[0]))
            continue
        selected[ordinal] = index, original, slots, paths
    if issues:
        raise NormalPartsError(issues, selected)

    before, after, names_for = {}, {}, {}
    declarations = []
    for index, originals, slots, paths in selected.values():
        for original, path in zip(originals, paths):
            if path not in names_for:
                token = hashlib.sha256((ini.name.casefold() + "/" + path.relative_to(root).as_posix().casefold()).encode()).hexdigest()[:10]
                detail = f"ResourceOilSkinDetailNormal{token}"
                filename = f"OilSkin_DetailNormal_{token}.dds"
                if detail.casefold() in starts or (ini.parent / filename).resolve() == path:
                    raise _error("출력 리소스가 기존 노말과 겹칩니다.", "The output would collide with an existing resource.", filename)
                source = path.read_bytes()
                inputs[path] = hashlib.sha256(source).hexdigest()
                try:
                    _, _, mips = _dds_layout(source)
                    require_game_size(*mips[0][2:])
                    files[filename] = make_detail(source, mask, intensity)
                except (ValueError, OSError) as exc:
                    raise ValueError(f"{path.name}: {exc}") from exc
                # XXMI-Tools 1.8+ states each texture's color space; read the detail the same way.
                space = [code.strip() for _, code in ranges.get(original.casefold(), ())
                         if code.partition("=")[0].strip().casefold() == "color_space"]
                declarations.extend(("", f"[{detail}]", *space, f"filename = {filename}"))
                names_for[path] = detail
                sources[filename] = path
        pairs = [(original, names_for[path]) for original, path in zip(originals, paths)]
        before[index] = [f"{VISIBLE} = 1"] + [line for original, detail in pairs
                                                 for line in _apply_lines(original, detail, slots, restore=False)]
        after[index] = [line for original, detail in pairs for line in _apply_lines(original, detail, slots, restore=True)]
    footer = []
    for header, body in (("Constants", [f"global persist {STATE} = 0", f"global {VISIBLE} = 0"]),
                         ("Present", [f"post {VISIBLE} = 0"])):
        if header.casefold() in starts:
            # Some character INIs repeat these shared sections. Add our lines
            # once, directly under the first header, before any existing commands.
            after[starts[header.casefold()][0]] = body
        else:
            footer.extend(("", f"[{header}]", *body))
    footer.extend(("", f"[{KEY_SECTION}]", f"condition = {VISIBLE} == 1", f"key = {binding}",
                   "type = cycle", f"{STATE} = 0,1", *declarations))
    newline = _newline(lines)
    out = []
    for i, line in enumerate(lines):
        indent = _indent(line) if i in before else ""
        ending = _eol(line, newline)
        out.extend(indent + item + ending for item in before.get(i, ()))
        out.append(line)
        if i in after:
            if not line.endswith(("\r", "\n")):
                out.append(ending)
            out.extend(indent + item + ending for item in after[i])
    if out and not out[-1].endswith(("\n", "\r")):
        out.append(newline)
    out.extend((newline.join(footer), newline))
    return NormalPlan(data, bom + "".join(out).encode(encoding), files, inputs, sources)

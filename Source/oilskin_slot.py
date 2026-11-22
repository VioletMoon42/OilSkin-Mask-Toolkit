"""Character slots: let the OilSkin panel save a look for one character mod.

A connected INI gets a second managed block beside the gloss hook, and every hooked draw is wrapped:

    run = CommandListOilSkinSlotTK<token>Begin
    run = CommandListOilSkinMaskTK<token>Begin
    drawindexed = ...
    run = CommandListOilSkinMaskTK<token>End
    run = CommandListOilSkinSlotTK<token>End

The slot lists tell the shared FX (OilSkin_Compat.ini of KatMatcapFX_v12 + ZZZOilSkin) which
character is drawing and what look it saved. The FX swaps that look in for the gloss hook in between
and keeps panel edits in two persist variables of this INI. A small name picture beside the INI
shows the character in the panel. The gloss block itself stays exactly as in toolkit 3.1.
"""
import os
import re
import secrets
import struct
from pathlib import Path

from oilskin_ini_patch import HEADER, MARK, _code, _decode, _eol, _lines


SLOT_MARK = "; OilSkinMaskToolkit slot "
NAME_SIZE = (197, 26)  # panel pixels of the name; the picture is twice as large
NAME_SCALE = 2
MAX_ID = 9_999_999  # character numbers stay exact in 3DMigoto's float variables
_ID = re.compile(r"\$\\katfxmatcap\\char_id\s*=\s*(\d+)")


def names(token):
    return dict(begin=f"CommandListOilSkinSlotTK{token}Begin", end=f"CommandListOilSkinSlotTK{token}End",
                resource=f"ResourceOilSkinNameTK{token}", style=f"$oilskin_style_tk{token}",
                strength=f"$oilskin_strength_tk{token}", picture=f"OilSkin_Name_{token[:8]}.dds")


def constants(token):
    n = names(token)
    return [f"global persist {n['style']} = -1", f"global persist {n['strength']} = -1"]


def block(token, char_id, *, with_constants=False):
    n = names(token)
    lines = [f"{SLOT_MARK}begin {token}"]
    if with_constants:
        lines += ["[Constants]", *constants(token), ""]
    lines += [
        f"[{n['resource']}]", f"filename = {n['picture']}", "",
        f"[{n['begin']}]", rf"$\KatFXMatcap\char_id = {int(char_id)}",
        rf"$\KatFXMatcap\char_style = {n['style']}", rf"$\KatFXMatcap\char_strength = {n['strength']}",
        rf"Resource\KatOilUI\CharName = ref {n['resource']}", r"run = CommandList\KatFXMatcap\Character",
        rf"{n['style']} = $\KatFXMatcap\char_style", rf"{n['strength']} = $\KatFXMatcap\char_strength", "",
        f"[{n['end']}]", r"run = CommandList\KatFXMatcap\CharacterEnd",
        f"{SLOT_MARK}end {token}",
    ]
    return lines


def _run(code):
    match = re.fullmatch(r"run\s*=\s*(\S+)", code, re.I)
    return match[1].casefold() if match else None


def _mask_token(lines):
    markers = [line.strip() for line in lines if line.strip().startswith(MARK)]
    found = re.fullmatch(re.escape(MARK) + r"begin ([0-9A-F]{16})", markers[0]) if len(markers) == 2 else None
    if not found or markers[1] != f"{MARK}end {found[1]}":
        raise ValueError("Connect the gloss with this toolkit before adding a character slot.")
    return found[1]


def _slot_range(lines, token):
    marks = [i for i, line in enumerate(lines) if line.strip().startswith(SLOT_MARK)]
    if not marks:
        return None
    if (len(marks) != 2 or lines[marks[0]].strip() != f"{SLOT_MARK}begin {token}"
            or lines[marks[1]].strip() != f"{SLOT_MARK}end {token}"):
        raise ValueError("The character slot lines in this INI were changed. Restore the INI first.")
    return marks[0], marks[1]


def slot_info(source):
    """(token, character number, picture filename) of the slot in these INI bytes, or None."""
    lines = _lines(_decode(source)[2])
    marks = [line.strip() for line in lines if line.strip().startswith(SLOT_MARK)]
    if not marks:
        return None
    found = re.fullmatch(re.escape(SLOT_MARK) + r"begin ([0-9A-F]{16})", marks[0])
    if not found:
        raise ValueError("The character slot lines in this INI were changed. Restore the INI first.")
    token = found[1]
    first, last = _slot_range(lines, token)
    ids = [int(m[1]) for line in lines[first:last] if (m := _ID.fullmatch(_code(line).casefold()))]
    if len(ids) != 1:
        raise ValueError("The character slot lines in this INI were changed. Restore the INI first.")
    return token, ids[0], names(token)["picture"]


def add_slot(source, char_id):
    """Return INI bytes with the character slot around every gloss hook.

    Lines that are already there are kept, so this also wraps draws added to an installation
    that has a slot. The character number of an existing slot wins over char_id.
    """
    bom, encoding, text = _decode(source)
    lines = _lines(text)
    token = _mask_token(lines)
    n = names(token)
    existing = _slot_range(lines, token)
    newline = next((_eol(line, "\n") for line in lines if line.endswith(("\r", "\n"))), "\r\n")
    hook_begin = re.compile(rf"commandlistoilskinmasktk{token.casefold()}begin\d*")  # every mask of the block
    hook_end = f"commandlistoilskinmasktk{token}end".casefold()
    slot_begin, slot_end = n["begin"].casefold(), n["end"].casefold()
    constants_at = None
    if existing is None:
        for i, line in enumerate(lines):
            heading = HEADER.fullmatch(_code(line))
            if heading and heading[1].strip().casefold() == "constants":
                constants_at = i
                break
    out = []
    for i, line in enumerate(lines):
        target = _run(_code(line))
        indent = line[:len(line) - len(line.lstrip(" \t"))]
        ending = _eol(line, newline)
        if target and hook_begin.fullmatch(target) and (i == 0 or _run(_code(lines[i - 1])) != slot_begin):
            out.append(f"{indent}run = {n['begin']}{ending}")
        out.append(line)
        if i == constants_at:
            if not line.endswith(("\r", "\n")):
                out.append(ending)
            out.extend(item + ending for item in constants(token))
        if target == hook_end and (i + 1 >= len(lines) or _run(_code(lines[i + 1])) != slot_end):
            if not line.endswith(("\r", "\n")):
                out.append(ending)
            out.append(f"{indent}run = {n['end']}{ending}")
    if existing is None:
        if out and not out[-1].endswith(("\r", "\n")):
            out.append(newline)
        out.extend((newline, newline.join(block(token, char_id, with_constants=constants_at is None)), newline))
    return bom + "".join(out).encode(encoding)


_OIL_CALL = re.compile(r"commandlist\\(?:katfxmatcap|katmatcapfx)\\oilskin(?:masked)?")
_CLEAR_CALL = re.compile(r"commandlist\\(?:katfxmatcap|katmatcapfx)\\clear")
_IF = re.compile(r"if\b", re.I)
_ELSE = re.compile(r"(?:else|elif)\b", re.I)
_ENDIF = re.compile(r"endif\b", re.I)


def has_gloss(source):
    """Whether these INI bytes call the OilSkin gloss anywhere (toolkit block or hand-written lines)."""
    return any(_OIL_CALL.fullmatch(_run(_code(line)) or "") for line in _lines(_decode(source)[2]))


def add_manual_slot(source, char_id, token):
    """The character slot for an INI whose OilSkin lines were written by hand.

    Each place that starts the gloss (a direct OilSkin call, or a call of a command list that makes
    one) gets the slot Begin just before it, and the slot End right after the next Clear (direct or
    through a list) in the same section, so that a guard on the shared look in either list sees
    this character's look. Without a Clear before the section's next start or end, End follows the
    start directly.
    """
    bom, encoding, text = _decode(source)
    lines = _lines(text)
    if any(line.strip().startswith(SLOT_MARK) for line in lines):
        return source
    n = names(token)
    newline = next((_eol(line, "\n") for line in lines if line.endswith(("\r", "\n"))), "\r\n")
    section_of, sections, current = [], {}, None
    for line in lines:
        heading = HEADER.fullmatch(_code(line))
        if heading:
            current = heading[1].strip().casefold()
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(_code(line))
        section_of.append(current)
    # Command lists that make or clear the gloss are wrapped where they are called; a draw section
    # (TextureOverride and so on) is wrapped around its own calls.
    def lists(pattern):
        return {name for name, body in sections.items() if name.startswith("commandlist")
                and any(pattern.fullmatch(_run(code) or "") for code in body)}
    oil_lists, clear_lists = lists(_OIL_CALL), lists(_CLEAR_CALL)

    def kind(i):
        target = _run(_code(lines[i]))
        if not target or section_of[i] in oil_lists or section_of[i] in clear_lists:
            return None
        if _OIL_CALL.fullmatch(target) or target in oil_lists:
            return "start"
        if _CLEAR_CALL.fullmatch(target) or target in clear_lists:
            return "clear"
        return None

    # End must run whenever Begin ran, so only a Clear in the same if branch counts. Without one,
    # a direct OilSkin call has already bound the look and End follows it; a call of the mod's own
    # list goes on to the end of the branch, so a guard in the mod's clearing list still sees
    # this character's look.
    begins, ends = set(), set()
    for i in range(len(lines)):
        if kind(i) != "start":
            continue
        begins.add(i)
        end = last = i
        depth = 0
        for j in range(i + 1, len(lines)):
            code = _code(lines[j]).strip()
            if section_of[j] != section_of[i] or kind(j) == "start":
                break
            if depth == 0 and (_ELSE.match(code) or _ENDIF.match(code)):
                break
            if _IF.match(code):
                depth += 1
            elif _ENDIF.match(code):
                depth -= 1
            if depth == 0 and kind(j) == "clear":
                end = last = j
                break
            if depth == 0 and code:
                last = j
        if end == i and not _OIL_CALL.fullmatch(_run(_code(lines[i])) or ""):
            end = last
        ends.add(end)
    if not begins:
        raise ValueError("No OilSkin call found in this INI.")
    constants_at = next((i for i, line in enumerate(lines)
                         if (h := HEADER.fullmatch(_code(line))) and h[1].strip().casefold() == "constants"), None)
    out = []
    for i, line in enumerate(lines):
        indent = line[:len(line) - len(line.lstrip(" \t"))]
        ending = _eol(line, newline)
        if i in begins:
            out.append(f"{indent}run = {n['begin']}{ending}")
        out.append(line)
        if not line.endswith(("\r", "\n")) and (i in ends or i == constants_at):
            out.append(ending)
        if i == constants_at:
            out.extend(item + ending for item in constants(token))
        if i in ends:
            out.append(f"{indent}run = {n['end']}{ending}")
    if out and not out[-1].endswith(("\r", "\n")):
        out.append(newline)
    out.extend((newline, newline.join(block(token, char_id, with_constants=constants_at is None)), newline))
    return bom + "".join(out).encode(encoding)


def _ini_files(root):
    root = Path(root)
    for directory, folders, files in os.walk(root):
        parent = Path(directory)
        folders[:] = sorted(f for f in folders if not f.casefold().startswith("disabled")
                            and not (parent / f).is_symlink())
        for name in sorted(files):
            if name.casefold().endswith(".ini") and not name.casefold().startswith("disabled"):
                yield parent / name


def character_id(root, ini=None):
    """The number of this character mod: the one another INI of the mod uses, or a new one.

    Searched: the INI's folder with its subfolders, and the INIs directly in each folder above it
    up to the opened folder. Sibling folders are not, so mods side by side in an opened collection
    folder get numbers of their own.
    """
    def candidates():
        if not ini:
            yield from _ini_files(root)
            return
        here = Path(ini).resolve().parent
        yield from _ini_files(here)
        top = Path(root).resolve() if root else here
        if here.is_relative_to(top):
            for folder in here.parents:
                if not folder.is_relative_to(top):
                    break
                yield from sorted(p for p in folder.iterdir() if p.is_file() and not p.is_symlink()
                                  and p.suffix.casefold() == ".ini" and not p.name.casefold().startswith("disabled"))

    for path in candidates():
        try:
            info = slot_info(path.read_bytes())
        except (OSError, ValueError):
            continue
        if info:
            return info[1]
    return 1 + secrets.randbelow(MAX_ID)


def default_name(root, ini):
    """The mod folder name. The user can type another one."""
    return (Path(root) if root else Path(ini).parent).name


def _font(text, size):
    from PIL import ImageFont

    if re.search(r"[\u3040-\u30ff]", text):
        candidates = ("YuGothB.ttc", "meiryob.ttc", "msgothic.ttc", "malgunbd.ttf")
    elif re.search(r"[\uac00-\ud7a3\u3131-\u318e]", text):
        candidates = ("malgunbd.ttf", "malgun.ttf")
    elif re.search(r"[\u4e00-\u9fff]", text):
        candidates = ("msyhbd.ttc", "msyh.ttc", "malgunbd.ttf")
    else:
        candidates = ("segoeuib.ttf", "malgunbd.ttf")
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for name in candidates:
        try:
            return ImageFont.truetype(str(fonts / name), size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def name_picture(text):
    """The character's name for the panel as an uncompressed 32-bit DDS, left aligned, shrunk to fit."""
    from PIL import Image, ImageDraw

    text = " ".join(str(text).split())
    if not text:
        raise ValueError("Enter a name to show in the OilSkin panel.")
    w, h = NAME_SIZE[0] * NAME_SCALE, NAME_SIZE[1] * NAME_SCALE
    colour = (246, 248, 250)
    image = Image.new("RGBA", (w, h), colour + (0,))
    draw = ImageDraw.Draw(image)
    size = 17 * NAME_SCALE
    font = _font(text, size)
    while draw.textlength(text, font=font) > w and size > 12 * NAME_SCALE:
        size -= NAME_SCALE
        font = _font(text, size)
    shown = text
    while draw.textlength(shown, font=font) > w and len(shown) > 1:
        shown = shown[:-2] + "\u2026"
    draw.text((0, h / 2), shown, font=font, fill=colour + (255,), anchor="lm")
    return dds_bgra(image)


def dds_bgra(image):
    """A plain DDS (A8R8G8B8, no mipmaps) that 3DMigoto loads as B8G8R8A8_UNORM."""
    image = image.convert("RGBA")
    w, h = image.size
    header = struct.pack("<4s7I11I8I5I", b"DDS ", 124, 0x100F, h, w, w * 4, 0, 0, *([0] * 11),
                         32, 0x41, 0, 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000,
                         0x1000, 0, 0, 0, 0)
    return header + image.tobytes("raw", "BGRA")

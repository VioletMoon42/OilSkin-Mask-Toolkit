"""Remove this toolkit's own INI lines from an INI that was edited after installation."""
import re

from oilskin_ini_patch import HEADER, MARK, _code, _decode, _lines


_IF = re.compile(r"if(?:\s|\()")
_NORMAL_IF = re.compile(r"if\s+\$skin_detail_normal\s*==\s*1\s*&&\s*@\S+")
_NORMAL_LINE = re.compile(r"global\s+persist\s+\$skin_detail_normal\s*=\s*0|global\s+\$skin_detail_visible\s*=\s*0"
                          r"|post\s+\$skin_detail_visible\s*=\s*0|\$skin_detail_visible\s*=\s*1")
_NORMAL_SECTION = ("keyskindetailnormal", "resourceoilskindetailnormal")


class UnclearHooks(ValueError):
    """The toolkit's lines cannot be told apart from later edits."""


def _unclear():
    return UnclearHooks("Could not separate the OilSkin lines from later edits; preserving the INI.")


def _blank(line):
    return not line.strip()


def _section(line):
    heading = HEADER.fullmatch(_code(line))
    return heading[1].strip().casefold() if heading else None


def _drop_mask(lines):
    markers = [i for i, line in enumerate(lines) if line.strip().startswith(MARK)]
    if not markers:
        if any("oilskinmasktk" in _code(line).casefold() for line in lines):
            raise _unclear()
        return lines
    if len(markers) != 2:
        raise _unclear()
    first, last = markers
    begin = re.fullmatch(re.escape(MARK) + r"begin ([0-9A-F]{16})", lines[first].strip())
    if not begin or lines[last].strip() != f"{MARK}end {begin[1]}":
        raise _unclear()
    token = begin[1].casefold()
    call = re.compile(rf"(?:pre\s+|post\s+)?run\s*=\s*commandlistoilskinmasktk{token}(?:begin\d*|end)")
    # The installer put one empty line between the INI and its definitions.
    start = first - 1 if first and _blank(lines[first - 1]) else first
    kept = [line for i, line in enumerate(lines)
            if not start <= i <= last and not call.fullmatch(_code(line).casefold())]
    if any("oilskinmasktk" in _code(line).casefold() for line in kept):
        raise _unclear()
    return kept


def _drop_slot(lines):
    """Remove the character slot block, the lines around each hook and the two persist variables."""
    from oilskin_slot import SLOT_MARK

    markers = [i for i, line in enumerate(lines) if line.strip().startswith(SLOT_MARK)]
    if not markers:
        if any("oilskinslottk" in _code(line).casefold() or "$oilskin_style_tk" in _code(line).casefold()
               for line in lines):
            raise _unclear()
        return lines
    if len(markers) != 2:
        raise _unclear()
    first, last = markers
    begin = re.fullmatch(re.escape(SLOT_MARK) + r"begin ([0-9A-F]{16})", lines[first].strip())
    if not begin or lines[last].strip() != f"{SLOT_MARK}end {begin[1]}":
        raise _unclear()
    token = begin[1].casefold()
    call = re.compile(rf"(?:pre\s+|post\s+)?run\s*=\s*commandlistoilskinslottk{token}(?:begin|end)")
    variable = re.compile(rf"global\s+persist\s+\$oilskin_(?:style|strength)_tk{token}\s*=\s*-1")
    start = first - 1 if first and _blank(lines[first - 1]) else first
    kept = [line for i, line in enumerate(lines)
            if not start <= i <= last and not call.fullmatch(_code(line).casefold())
            and not variable.fullmatch(_code(line).casefold())]
    if any(f"oilskinslottk{token}" in _code(line).casefold() or f"_tk{token}" in _code(line).casefold()
           for line in kept):
        raise _unclear()
    return kept


def _drop_normal(lines, original_sections):
    out = []
    depth = 0
    dropping = False
    for line in lines:
        code = _code(line)
        low = code.casefold()
        if depth:
            depth += 1 if _IF.match(low) else -1 if low == "endif" else 0
            continue
        name = _section(line)
        if name is not None:
            dropping = name.startswith(_NORMAL_SECTION)
            if dropping:
                if out and _blank(out[-1]):
                    out.pop()
                continue
        elif dropping and code:
            continue
        elif _NORMAL_IF.fullmatch(low):
            depth = 1
            continue
        elif _NORMAL_LINE.fullmatch(low):
            continue
        out.append(line)
    if depth:
        raise _unclear()
    # The installer created these two sections only when the INI had none.
    for name in ("constants", "present"):
        if name in original_sections:
            continue
        i = 0
        while i < len(out):
            if _section(out[i]) == name:
                end = next((j for j in range(i + 1, len(out)) if _section(out[j]) is not None), len(out))
                if not any(_code(line) for line in out[i + 1:end]):
                    start = i - 1 if i and _blank(out[i - 1]) else i
                    del out[start:i + 1]
                    i = start
                    continue
            i += 1
    if any("$skin_detail_" in _code(line).casefold() or "resourceoilskindetailnormal" in _code(line).casefold()
           for line in out):
        raise _unclear()
    return out


def strip_hooks(current, original, *, normal=False):
    """Return current INI bytes without the lines of one installed layer.

    original is the INI as it was before that layer. A mask layer removes the
    marked gloss hook. A normal layer removes the detail toggle, and also the
    gloss hook when both were installed together (original has no hook).
    A character slot added with or after that layer goes too.
    """
    from oilskin_slot import SLOT_MARK

    bom, encoding, text = _decode(current)
    before = _decode(original)[2]
    lines = _lines(text)
    if SLOT_MARK not in before:
        lines = _drop_slot(lines)
    if normal:
        sections = {name for name in map(_section, _lines(before)) if name is not None}
        lines = _drop_normal(lines, sections)
    if not normal or MARK not in before:
        lines = _drop_mask(lines)
    result = "".join(lines)
    # The installer ends the last original line before appending its own sections.
    if result in (before + "\r\n", before + "\n", before + "\r"):
        result = before
    return bom + result.encode(encoding)

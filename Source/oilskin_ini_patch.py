"""Plan a masked OilSkin hook around user-selected ZZMI draw calls. Does not write files."""

from collections import defaultdict
from pathlib import Path
import codecs
import hashlib
import os
import re


MARK = "; OilSkinMaskToolkit v3 "
HEADER = re.compile(r"^\[([^\]]+)\]$")
DRAW = re.compile(r"^drawindexed\s*=\s*(\d+)\s*,\s*(\d+)\s*,\s*(-?\d+)$", re.I)
RUN = re.compile(r"^(?:pre\s+|post\s+)?run\s*=\s*(\S+)\s*$", re.I)
FX_NAMESPACE = re.compile(r"\\(?:katfxmatcap|katmatcapfx)\\", re.I)
MASK_SLOT = re.compile(r"^(?:pre\s+|post\s+)?ps-t126\s*=", re.I)
OILSKIN_CALL = re.compile(r"CommandList\\(?:KatFXMatcap|KatMatcapFX)\\OilSkin(?:Masked)?", re.I)


class ExistingHookError(ValueError):
    """An existing hook or conflicting slot encountered while planning a gloss patch."""

    def __init__(self, kind, path, message, *, section=None, line=None):
        self.kind = kind
        self.path = Path(path)
        self.section = section
        self.line = line
        super().__init__(message)


_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")
_KANA = re.compile(r"[\u3041-\u30ff]")
_HALF_KANA = re.compile(r"[\uff61-\uff9f]")


def _lines(text, keepends=True):
    """Split on INI line endings only. str.splitlines also breaks on \x85, \x0c and similar,
    which occur inside legacy double-byte text and would shift every later line number."""
    found = _LINE.findall(text)
    return found if keepends else [line.rstrip("\r\n") for line in found]


def _legacy_order():
    # Bytes alone cannot tell Korean, Chinese and Japanese code pages apart.
    # Prefer the user's own language; any choice below keeps the bytes intact.
    import oilskin_i18n
    if oilskin_i18n.language == "zh":
        return "gb18030", "big5", "cp949"
    return "cp949", "gb18030", "big5"


def _decode(data):
    for prefix, encoding in ((codecs.BOM_UTF8, "utf-8"), (codecs.BOM_UTF16_LE, "utf-16-le"),
                             (codecs.BOM_UTF16_BE, "utf-16-be")):
        if data.startswith(prefix):
            return prefix, encoding, data[len(prefix):].decode(encoding)
    if b"\x00" in data:
        raise ValueError("Unsupported INI encoding. Use UTF-8 or UTF-16 with a BOM.")
    candidates = ["utf-8", *_legacy_order(), "latin-1"]
    try:
        # Japanese is recognizable: real kana, and none of the half-width kana that
        # Korean or Chinese bytes turn into under this code page.
        japanese = data.decode("cp932")
        if len(_KANA.findall(japanese)) >= 2 and not _HALF_KANA.search(japanese):
            candidates.insert(1, "cp932")
    except UnicodeDecodeError:
        pass
    for encoding in candidates:
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        if text.encode(encoding) == data:
            return b"", encoding, text
    raise ValueError("Unable to preserve INI encoding.")


_HOOK_BEGIN = re.compile(r"run\s*=\s*commandlistoilskinmasktk([0-9a-f]{16})begin(\d*)")


def _hook_begins(codes):
    """(line index, token, mask number) of each gloss Begin call. codes are lines without comments."""
    for index, code in enumerate(codes):
        hook = _HOOK_BEGIN.fullmatch(code.casefold())
        if hook:
            yield index, hook[1], int(hook[2] or 1)


def _reach(index, count):
    """Line indexes after index that belong to its hook. A detail-normal layer puts its own lines
    between the hook, the draw and the End call, so the draw need not be the next line."""
    return range(index + 1, min(index + 80, count))


def _next_draw(codes, index):
    return next((i for i in _reach(index, len(codes)) if DRAW.fullmatch(codes[i])), None)


def hooked_lines(source):
    """1-based line numbers of the draws that already run this toolkit's gloss hook."""
    codes = [_code(line) for line in _lines(_decode(source)[2])]
    found = set()
    for start, token, _ in _hook_begins(codes):
        end = re.compile(rf"run\s*=\s*commandlistoilskinmasktk{token}end")
        for index in _reach(start, len(codes)):
            if DRAW.fullmatch(codes[index]):
                found.add(index + 1)
            elif end.fullmatch(codes[index].casefold()):
                break
    return found


def _code(line):
    return line.partition(";")[0].strip()


def _eol(line, default):
    return "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else "\r" if line.endswith("\r") else default


def _newline(lines):
    """The INI's own line ending: that of its first ended line, or CRLF."""
    return next((_eol(line, "\n") for line in lines if line.endswith(("\r", "\n"))), "\r\n")


def _indent(line):
    """The spaces and tabs a line starts with."""
    return line[:len(line) - len(line.lstrip(" \t"))]


def _names(token, number=1):
    """Names of mask number (1, 2, ...) in one managed block. All masks share the End list."""
    suffix = "" if number == 1 else str(number)
    return (f"ResourceOilSkinMaskTK{token}{suffix}", f"CommandListOilSkinMaskTK{token}Begin{suffix}",
            f"CommandListOilSkinMaskTK{token}End")


_GUARD = r"if $\KatFXMatcap\oilSkin != 0 && $\KatFXMatcap\oilStrength > 0"


def _definitions(token, relative, *more):
    """The managed block. relative is the first mask; more masks (other textures of this INI,
    such as a separate lower-body texture) follow with their own resource and Begin list.
    With one mask the block is exactly as written by toolkit 3.1."""
    resource, begin, end = _names(token)
    lines = [
        f"{MARK}begin {token}", f"[{resource}]", f"filename = {relative}", "",
        f"[{begin}]", _GUARD, f"    ps-t126 = {resource}",
        r"    run = CommandList\KatFXMatcap\OilSkinMasked", "endif", "",
        f"[{end}]", _GUARD, r"    run = CommandList\KatFXMatcap\Clear", "endif",
    ]
    for number, path in enumerate(more, 2):
        resource, begin, _ = _names(token, number)
        lines += ["", f"[{resource}]", f"filename = {path}", "",
                  f"[{begin}]", _GUARD, f"    ps-t126 = {resource}",
                  r"    run = CommandList\KatFXMatcap\OilSkinMasked", "endif"]
    return lines + [f"{MARK}end {token}"]


_BLOCK_MASK = re.compile(r"filename\s*=\s*(.+)")


def hooked_masks(source):
    """{1-based draw line: mask filename} for draws hooked by this INI's managed block."""
    lines = _lines(_decode(source)[2])
    masks = _block_masks(lines)
    codes = [_code(line) for line in lines]
    found = {}
    for start, _, number in _hook_begins(codes):
        draw = _next_draw(codes, start)
        if draw is not None and number <= len(masks):
            found[draw + 1] = masks[number - 1]
    return found


def hooked_mask_paths(ini, source):
    """{1-based draw line: mask path} for draws hooked by this INI's managed block; the INI's
    backslash names resolved against its folder."""
    folder = Path(ini).parent
    return {line: folder / name.replace("\\", "/") for line, name in hooked_masks(source).items()}


def block_masks(source):
    """The mask filenames (INI-relative, in order) of this INI's managed block, or []."""
    return _block_masks(_lines(_decode(source)[2]))


def _block_masks(lines):
    markers = [i for i, line in enumerate(lines) if line.strip().startswith(MARK)]
    if len(markers) != 2:
        return []
    found = []
    for i in range(markers[0], markers[1]):
        heading = HEADER.fullmatch(_code(lines[i]))
        if heading and heading[1].strip().casefold().startswith("resourceoilskinmasktk"):
            value = _BLOCK_MASK.fullmatch(_code(lines[i + 1])) if i + 1 < markers[1] else None
            if value:
                found.append(value[1].strip())
    return found


def _sections(lines):
    ranges = defaultdict(list)
    starts = {}
    namespace = ""
    current = ""
    for i, line in enumerate(lines):
        code = _code(line)
        heading = HEADER.fullmatch(code)
        if heading:
            current = heading[1].strip().casefold()
            starts.setdefault(current, []).append(i)
        elif not current and code.partition("=")[0].strip().casefold() == "namespace":
            namespace = code.partition("=")[2].strip().strip("\\").casefold()
        elif current:
            ranges[current].append((i, code))
    return starts, ranges, namespace


def _conditional(code):
    """The kind of a conditional line of code: "if", "elif" (also "else if"), "else", "endif", or None."""
    code = code.casefold()
    if re.match(r"if(?:\s|\()", code):
        return "if"
    if code == "else":
        return "else"
    if re.match(r"(?:elif|else\s+if)(?:\s|\()", code):
        return "elif"
    return "endif" if code == "endif" else None


def _flow(lines, section):
    # Refuse ambiguous branches before inserting a command on either side of a draw.
    branches = []
    for line, original in lines:
        kind = _conditional(original)
        if kind == "if":
            branches.append(False)
        elif kind in ("else", "elif"):
            if not branches or branches[-1]:
                raise ValueError(f"Unexpected conditional at line {line + 1} in [{section}].")
            branches[-1] = kind == "else"
        elif kind == "endif":
            if not branches:
                raise ValueError(f"Unexpected endif at line {line + 1} in [{section}].")
            branches.pop()
    if branches:
        raise ValueError(f"Unclosed INI conditional in [{section}].")


def _branch_lines(entries):
    """Tag commands by their enclosing if and arm so exclusive arms do not collide."""
    stack = []
    for number, code in entries:
        kind = _conditional(code)
        if kind == "if":
            stack.append((number, 0))
        elif kind in ("else", "elif"):
            if stack:
                first, arm = stack[-1]
                stack[-1] = (first, arm + 1)
        elif kind == "endif":
            if stack:
                stack.pop()
        elif code:
            yield number, code, tuple(stack)


def marked_block(lines, mark):
    """(first, last, token) of the begin/end marker pair that starts with mark, or None when no line
    has the mark. Raises ValueError unless the marks are exactly one "begin TOKEN" … "end TOKEN" pair."""
    marks = [i for i, line in enumerate(lines) if line.strip().startswith(mark)]
    if not marks:
        return None
    begin = re.fullmatch(re.escape(mark) + r"begin ([0-9A-F]{16})", lines[marks[0]].strip()) if len(marks) == 2 else None
    if not begin or lines[marks[1]].strip() != f"{mark}end {begin[1]}":
        raise ValueError(f"Expected one pair of {mark.strip()!r} lines.")
    return marks[0], marks[1], begin[1]


def mod_files(root, suffixes=(".ini",)):
    """Files of a mod folder ending in one of suffixes (lower case), in a stable order.

    Skips files and folders whose name starts with "disabled" (3DMigoto's off switch) and does not
    follow folder symlinks or junctions.
    """
    for directory, folders, files in os.walk(root):
        parent = Path(directory)
        folders[:] = sorted(name for name in folders if not name.casefold().startswith("disabled")
                            and not (parent / name).is_symlink() and not (parent / name).is_junction())
        for name in sorted(files):
            if name.casefold().endswith(suffixes) and not name.casefold().startswith("disabled"):
                yield parent / name


def _siblings(root, ini):
    if root is None:
        return
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or not ini.is_relative_to(root):
        raise ValueError("Target INI is outside the selected mod root.")
    for path in mod_files(root):
        candidate = path.resolve()
        if candidate == ini or not candidate.is_relative_to(root):
            continue
        _, _, text = _decode(candidate.read_bytes())
        _, ranges, namespace = _sections(_lines(text))
        yield candidate, namespace, ranges


def _check_fx(ini, ranges, namespace, positions, allowed, mod_root):
    # Nodes carry the actual declaring file as two sibling INIs may use the same
    # local section name while having distinct namespaces. An explicit shared
    # namespace, in contrast, may deliberately split a mod across several INIs.
    files = [(ini, namespace, ranges), *_siblings(mod_root, ini)]
    by_name = defaultdict(set)
    nodes = set()
    for path, scope, sections in files:
        for section in sections:
            node = path, section
            nodes.add(node)
            if scope:
                by_name[scope, section].add(node)

    calls = defaultdict(list)
    callers = defaultdict(list)
    direct = defaultdict(list)
    contexts = set()
    for path, scope, sections in files:
        for section, entries in sections.items():
            node = path, section
            for number, code, branch in _branch_lines(entries):
                if path == ini:
                    if number in positions:
                        contexts.add((node, branch))
                    if number in allowed:
                        continue
                match = RUN.fullmatch(code)
                if FX_NAMESPACE.search(code) or MASK_SLOT.match(code) or (match and "oilskin" in match[1].casefold()):
                    is_oilskin = match is not None and OILSKIN_CALL.fullmatch(match[1]) is not None
                    direct[node].append((number, branch, is_oilskin))
                if not match:
                    continue
                name = match[1].casefold()
                parts = name.split("\\")
                if len(parts) >= 3:
                    targets = by_name.get(("\\".join(parts[1:-1]), parts[0] + parts[-1]), ())
                elif len(parts) == 1 and scope:
                    targets = by_name.get((scope, name), ())
                elif len(parts) == 1 and (path, name) in nodes:
                    targets = [(path, name)]
                else:
                    targets = ()
                for target in targets:
                    calls[node].append((target, branch))
                    callers[target].append((node, branch))

    # A caller may set FX in its own INI and then run the selected draw in a
    # sibling list. Include its calling context and only compatible branches.
    pending = list(contexts)
    while pending:
        node, _ = pending.pop()
        for context in callers[node]:
            if context not in contexts:
                contexts.add(context)
                pending.append(context)
    constrained = {node for node, _ in contexts}

    def compatible(context, branch):
        arms = dict(context)
        return all(arms.get(first, arm) == arm for first, arm in branch)

    pending = sorted(contexts)
    seen = set()
    conflict = None
    while pending:
        node, branch = pending.pop()
        if (node, branch) in seen:
            continue
        seen.add((node, branch))
        for number, fx_branch, is_oilskin in direct[node]:
            if compatible(branch, fx_branch):
                path, section = node
                where = f"{path.name} [{section}], line {number + 1}"
                if is_oilskin:
                    raise ExistingHookError("oilskin", path, f"Existing OilSkin call in {where}. "
                                            "Keep the existing gloss and use the normal-only option, "
                                            "or review the existing installation before changing gloss.",
                                            section=section, line=number + 1)
                # A local wrapper or mask assignment alone does not identify an OilSkin install.
                # Keep following compatible calls so a verified OilSkin target takes precedence.
                if conflict is None:
                    conflict = ExistingHookError("fx", path, f"Existing FX or ps-t126 assignment in {where}. "
                                                 "Review this draw and its command lists before adding OilSkin.",
                                                 section=section, line=number + 1)
        for target, call_branch in calls[node]:
            if target not in constrained and compatible(branch, call_branch):
                pending.append((target, ()))
    if conflict is not None:
        raise conflict


def plan_ini(ini, source, selected_draws, mask, *, mod_root=None, slot=None):
    """Return proposed INI bytes. Draw.line is 1-based, from scanning this INI version.

    mask may be absolute, or relative to ini.parent. All calls stay in the
    original draw's current conditional branch, directly adjacent to that draw.
    Supply mod_root to check named command lists in active sibling INIs as well.
    slot is a character number: also add the character slot (oilskin_slot). An INI
    that already has a slot keeps it, and newly connected draws join it.
    """
    ini = Path(ini).resolve()
    path = Path(mask)
    if not path.is_absolute():
        path = ini.parent / path
    relative = os.path.relpath(path.resolve(), ini.parent).replace("/", "\\")
    if path.suffix.casefold() != ".dds" or any(c in relative for c in '";\r\n\0'):
        raise ValueError("The resource must have a representable relative DDS filename.")
    bom, encoding, text = _decode(source)
    try:
        relative.encode(encoding)
    except UnicodeEncodeError as exc:
        raise ValueError(f"The mask filename cannot be stored in this {encoding} INI. Use an ASCII filename.") from exc
    lines = _lines(text)
    starts, ranges, namespace = _sections(lines)
    selected = set()
    positions = set()
    for draw in selected_draws:
        section = draw.section.casefold()
        if Path(draw.ini).resolve() != ini or len(starts.get(section, [])) != 1:
            raise ValueError(f"Missing or ambiguous section [{draw.section}]. Scan the target INI again.")
        pos = draw.line - 1
        match = DRAW.fullmatch(_code(lines[pos])) if 0 <= pos < len(lines) else None
        if (not match or tuple(map(int, match.groups())) != (draw.count, draw.first, draw.base)
                or not any(index == pos for index, _ in ranges[section])):
            raise ValueError(f"Draw changed at line {draw.line} in [{draw.section}]. Scan the INI again.")
        if not section.startswith(("textureoverride", "customshader", "commandlist")):
            raise ValueError(f"Unsupported draw section [{draw.section}].")
        selected.add(section)
        positions.add(pos)
    if not positions:
        raise ValueError("Choose at least one literal drawindexed to hook.")
    for section in selected:
        _flow(ranges[section], section)

    markers = [i for i, line in enumerate(lines) if line.strip().startswith(MARK)]
    if markers:
        error = ExistingHookError("managed", ini, "Existing managed hooks differ from this selection or mask path. "
                                  "Check the earlier installation before changing gloss.",
                                  line=markers[0] + 1)
        try:
            first, last, token = marked_block(lines, MARK)
        except ValueError:
            raise error from None
        masks = _block_masks(lines)
        if not masks or [line.rstrip("\r\n") for line in lines[first:last + 1]] != _definitions(token, *masks):
            raise error
        for number in range(1, len(masks) + 1):
            if any(len(starts.get(name.casefold(), [])) != 1 for name in _names(token, number)):
                raise error
        # A mask already in the block is reused; a new one (another texture) is added to it.
        known = [m.casefold() for m in masks]
        number = known.index(relative.casefold()) + 1 if relative.casefold() in known else len(masks) + 1
        resource, begin, end = _names(token, number)
        if number > len(masks):
            if any(name.casefold() in text.casefold() for name in (resource, begin)):
                raise ValueError("Generated INI names are already in use. Review the existing patch.")
            block = _definitions(token, *masks, relative)
        else:
            block = None
        codes = [_code(line) for line in lines]
        begins = {i for i, found, _ in _hook_begins(codes) if found == token.casefold()}
        ends = {i for i, code in enumerate(codes) if code.casefold() == f"run = {end}".casefold()}
        # Begin, the draw, End. A detail-normal layer may put its own lines on either side of the draw.
        hooked, closed = set(), set()
        for b in begins:
            draw = _next_draw(codes, b)
            close = next((i for i in _reach(draw, len(lines)) if i in ends), None) if draw is not None else None
            if close is None or any(i in begins for i in range(b + 1, close)):
                raise error
            hooked.add(draw)
            closed.add(close)
        if closed != ends:
            raise error
        slot_names = {f"run = commandlistoilskinslottk{token}{part}".casefold() for part in ("begin", "end")}
        slots = {i for i, line in enumerate(lines) if re.sub(r"\s*=\s*", " = ", _code(line)).casefold() in slot_names}
        _check_fx(ini, ranges, namespace, positions, begins | ends | slots, mod_root)
        # Keep every connected draw and wrap only the newly selected ones.
        positions = positions - hooked
        if not positions:
            return source
        definitions = ()
        if block is not None:
            newline_here = _eol(lines[first], "\r\n")
            lines = lines[:first] + [line + newline_here for line in block[:-1]] + [lines[last].rstrip("\r\n") + _eol(lines[last], "")] + lines[last + 1:]
            # Line numbers after the block move; the block sits after every draw it hooks.
            shift = len(block) - (last - first + 1)
            positions = {p + shift if p > last else p for p in positions}
    else:
        _check_fx(ini, ranges, namespace, positions, set(), mod_root)
        # Use a file-specific suffix so separate INIs sharing a namespace do not
        # redeclare the same resource or lists. Keep it stable when a mod is moved.
        token = hashlib.sha256(ini.name.casefold().encode("utf-8") + b"\0" + source).hexdigest()[:16].upper()
        resource, begin, end = _names(token)
        if any(name.casefold() in text.casefold() for name in (resource, begin, end)):
            raise ValueError("Generated INI names are already in use. Review the existing patch.")
        definitions = _definitions(token, relative)
    newline = _newline(lines)
    output = []
    for pos, line in enumerate(lines):
        if pos not in positions:
            output.append(line)
            continue
        indent = _indent(line)
        ending = _eol(line, newline)
        output.extend((indent + "run = " + begin + ending, line))
        if not line.endswith(("\r", "\n")):
            output.append(ending)
        output.append(indent + "run = " + end + ending)
    if definitions:
        if not output[-1].endswith(("\r", "\n")):
            output.append(newline)
        output.extend((newline, newline.join(definitions), newline))
    result = bom + "".join(output).encode(encoding)
    from oilskin_slot import SLOT_MARK, add_slot
    if slot is not None or SLOT_MARK in text:
        result = add_slot(result, slot)
    return result

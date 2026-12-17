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


def _span_draws(codes, start, token):
    """0-based draw line indexes inside one Begin..End span of token."""
    end = re.compile(rf"(?:pre\s+|post\s+)?run\s*=\s*commandlistoilskinmasktk{re.escape(token)}end", re.I)
    begin_any = re.compile(rf"(?:pre\s+|post\s+)?run\s*=\s*commandlistoilskinmasktk{re.escape(token)}begin\d*", re.I)
    for index in range(start + 1, len(codes)):
        code = codes[index]
        if HEADER.fullmatch(code) or begin_any.fullmatch(code):
            break
        if end.fullmatch(code):
            break
        if DRAW.fullmatch(code):
            yield index


def hooked_lines(source):
    """1-based line numbers of the draws that already run this toolkit's gloss hook."""
    codes = [_code(line) for line in _lines(_decode(source)[2])]
    found = set()
    for start, token, _ in _hook_begins(codes):
        for draw in _span_draws(codes, start, token):
            found.add(draw + 1)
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
    for start, token, number in _hook_begins(codes):
        if number <= len(masks):
            for draw in _span_draws(codes, start, token):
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


def _resolve_existing(path):
    """Resolve symlinks when permitted, falling back cleanly on Windows junction/volume WinError 5."""
    p = Path(path)
    try:
        return p.resolve(strict=True)
    except PermissionError:
        if not p.exists():
            raise
        return p.resolve()


def _siblings(root, ini):
    if root is None:
        return
    root = _resolve_existing(root)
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


_DETAIL_IF = re.compile(r"if\s+\$skin_detail_normal\s*==\s*1\s*&&\s*@\S+", re.I)
_DETAIL_VIS = re.compile(r"\$skin_detail_visible\s*=\s*1", re.I)


def _parse_block_nodes(codes, start, limit, draw_masks):
    """Parse one section or branch arm into AST nodes for safe span coalescing.

    Node tuples:
      ("skin", first_line, last_line, mask_num)
      ("detail", first_line, last_line)
      ("barrier", first_line, last_line)
      ("if", if_line, endif_line, [arm_node_lists...])
    """
    nodes = []
    i = start
    while i < limit:
        code = codes[i]
        if not code:
            i += 1
            continue
        if _DETAIL_VIS.fullmatch(code):
            nodes.append(("detail", i, i))
            i += 1
            continue
        if _DETAIL_IF.fullmatch(code):
            depth = 1
            j = i + 1
            while j < limit and depth > 0:
                kind = _conditional(codes[j])
                if kind == "if":
                    depth += 1
                elif kind == "endif":
                    depth -= 1
                j += 1
            nodes.append(("detail", i, j - 1))
            i = j
            continue
        kind = _conditional(code)
        if kind == "if":
            arms = []
            arm_start = i + 1
            depth = 1
            j = i + 1
            while j < limit:
                ck = _conditional(codes[j])
                if ck == "if":
                    depth += 1
                elif ck in ("elif", "else") and depth == 1:
                    arms.append(_parse_block_nodes(codes, arm_start, j, draw_masks))
                    arm_start = j + 1
                elif ck == "endif":
                    depth -= 1
                    if depth == 0:
                        arms.append(_parse_block_nodes(codes, arm_start, j, draw_masks))
                        break
                j += 1
            nodes.append(("if", i, min(j, limit - 1), arms))
            i = j + 1
            continue
        if i in draw_masks:
            nodes.append(("skin", i, i, draw_masks[i]))
        else:
            nodes.append(("barrier", i, i))
        i += 1
    return _attach_detail_nodes(nodes)


def _attach_detail_nodes(nodes):
    """Attach adjacent detail-normal guard nodes around their hooked skin draw."""
    merged = []
    i = 0
    while i < len(nodes):
        if (nodes[i][0] == "detail" and i + 1 < len(nodes)):
            j = i
            while j < len(nodes) and nodes[j][0] == "detail":
                j += 1
            if j < len(nodes) and nodes[j][0] == "skin":
                _, _, s_end, mask_num = nodes[j]
                first_line = nodes[i][1]
                last_line = s_end
                k = j + 1
                while k < len(nodes) and nodes[k][0] == "detail":
                    last_line = nodes[k][2]
                    k += 1
                merged.append(("skin", first_line, last_line, mask_num))
                i = k
                continue
        if nodes[i][0] == "skin":
            _, first_line, last_line, mask_num = nodes[i]
            k = i + 1
            while k < len(nodes) and nodes[k][0] == "detail":
                last_line = nodes[k][2]
                k += 1
            merged.append(("skin", first_line, last_line, mask_num))
            i = k
            continue
        merged.append(nodes[i])
        i += 1
    return merged


def _classify_if_node(if_node):
    """If an if..endif block has zero barriers and >=1 skin draws all using the same mask, return mask_num."""
    _, _, _, arms = if_node
    masks = set()
    for arm in arms:
        for child in arm:
            ck = child[0]
            if ck == "barrier" or ck == "detail":
                return None
            if ck == "skin":
                masks.add(child[3])
            elif ck == "if":
                cm = _classify_if_node(child)
                if cm is None:
                    return None
                masks.add(cm)
        if len(masks) > 1:
            return None
    return next(iter(masks)) if len(masks) == 1 else None


def _emit_spans(nodes, spans):
    """Collect maximal consecutive (first_line, last_line, mask_num) spans without crossing barriers."""
    run_mask = None
    run_start = run_end = None

    def flush():
        nonlocal run_mask, run_start, run_end
        if run_mask is not None:
            spans.append((run_start, run_end, run_mask))
            run_mask = run_start = run_end = None

    for node in nodes:
        nk = node[0]
        if nk == "skin":
            _, f, l, m = node
            if run_mask == m:
                run_end = l
            else:
                flush()
                run_mask, run_start, run_end = m, f, l
        elif nk == "if":
            hoisted = _classify_if_node(node)
            if hoisted is not None:
                _, f, l, _ = node
                if run_mask == hoisted:
                    run_end = l
                else:
                    flush()
                    run_mask, run_start, run_end = hoisted, f, l
            else:
                flush()
                for arm in node[3]:
                    _emit_spans(arm, spans)
        else:
            flush()
    flush()


def _coalesce_spans(lines, draw_masks):
    """Return sorted [(start_line, end_line, mask_num), ...] across all sections of lines."""
    codes = [_code(l) for l in lines]
    sec_bounds = [i for i, c in enumerate(codes) if HEADER.fullmatch(c)] + [len(lines)]
    spans = []
    for s_idx in range(len(sec_bounds) - 1):
        sec_start = sec_bounds[s_idx] + 1
        sec_end = sec_bounds[s_idx + 1]
        if not any(sec_start <= p < sec_end for p in draw_masks):
            continue
        nodes = _parse_block_nodes(codes, sec_start, sec_end, draw_masks)
        _emit_spans(nodes, spans)
    return spans


def _apply_spans(lines, spans, token, newline, definitions=()):
    """Wrap each (start, end, mask_num) span with Begin..End lines and optional trailing definitions."""
    starts_at = defaultdict(list)
    ends_at = defaultdict(list)
    _, _, end_name = _names(token, 1)
    for s, e, num in spans:
        _, begin_name, _ = _names(token, num)
        starts_at[s].append(begin_name)
        ends_at[e].append(end_name)

    output = []
    for pos, line in enumerate(lines):
        if pos not in starts_at and pos not in ends_at:
            output.append(line)
            continue
        indent = _indent(line)
        ending = _eol(line, newline)
        for bname in starts_at.get(pos, ()):
            output.append(indent + "run = " + bname + ending)
        output.append(line)
        if pos in ends_at:
            if not line.endswith(("\r", "\n")):
                output.append(ending)
            for ename in ends_at[pos]:
                output.append(indent + "run = " + ename + ending)
    if definitions:
        if output and not output[-1].endswith(("\r", "\n")):
            output.append(newline)
        output.extend((newline, newline.join(definitions), newline))
    return output


def _strip_hook_calls_with_map(lines, token):
    """Remove existing MaskTK/SlotTK Begin/End call lines for token and map surviving line indexes."""
    t_low = token.casefold()
    mask_call = re.compile(rf"(?:pre\s+|post\s+)?run\s*=\s*commandlistoilskinmasktk{re.escape(t_low)}(?:begin\d*|end)", re.I)
    slot_call = re.compile(rf"(?:pre\s+|post\s+)?run\s*=\s*commandlistoilskinslottk{re.escape(t_low)}(?:begin|end)", re.I)
    clean = []
    old_to_new = {}
    for idx, line in enumerate(lines):
        c = _code(line)
        if mask_call.fullmatch(c) or slot_call.fullmatch(c):
            continue
        old_to_new[idx] = len(clean)
        clean.append(line)
    return clean, old_to_new


def _line_branch_blocks(codes):
    """Assign each line the unique ID of its innermost enclosing if/elif/else arm (0 = section root)."""
    stack = [0]
    next_id = 0
    blocks = []
    for code in codes:
        low = code.casefold()
        if HEADER.fullmatch(code):
            stack = [0]
        if low.startswith("if ") or low.startswith("if\t"):
            next_id += 1
            stack.append(next_id)
            blocks.append(stack[-1])
        elif low.startswith("elif ") or low.startswith("elif\t") or low.startswith("else if ") or low == "else":
            if len(stack) > 1:
                stack.pop()
            next_id += 1
            stack.append(next_id)
            blocks.append(stack[-1])
        elif low == "endif":
            blocks.append(stack[-1])
            if len(stack) > 1:
                stack.pop()
        else:
            blocks.append(stack[-1])
    return blocks


def repack_hooks(source):
    """Re-coalesce an already toolkit-patched INI in place, preserving token, masks, slot and detail-normal."""
    from oilskin_slot import SLOT_MARK, add_slot, slot_info

    bom, encoding, text = _decode(source)
    lines = _lines(text)
    first, last, token = marked_block(lines, MARK)
    masks = _block_masks(lines)
    if not masks or [line.rstrip("\r\n") for line in lines[first:last + 1]] != _definitions(token, *masks):
        raise ValueError("Managed OilSkin block was modified by hand.")
    codes = [_code(l) for l in lines]
    branch_blocks = _line_branch_blocks(codes)
    _, _, end_name = _names(token, 1)
    begins = [(i, num) for i, found, num in _hook_begins(codes) if found == token.casefold()]
    ends = {i for i, code in enumerate(codes) if code.casefold() == f"run = {end_name}".casefold()}
    draw_masks = {}
    closed = set()
    begin_lines = {i for i, _ in begins}
    for b, num in begins:
        if not 1 <= num <= len(masks):
            raise ValueError("Invalid mask index in managed hook.")
        close = None
        for j in range(b + 1, len(lines)):
            if HEADER.fullmatch(codes[j]) or j in begin_lines:
                break
            if j in ends:
                close = j
                break
        span_d = list(_span_draws(codes, b, token))
        if close is None or not span_d or branch_blocks[b] != branch_blocks[close]:
            raise ValueError("Incomplete Begin/End pair in managed hook.")
        closed.add(close)
        for d in span_d:
            draw_masks[d] = num
    if closed != ends or not draw_masks:
        raise ValueError("Unmatched End call in managed hook.")

    for sec_idx, code in enumerate(codes):
        h = HEADER.fullmatch(code)
        if h:
            sec_name = h[1].strip().casefold()
            sec_entries = []
            for j in range(sec_idx + 1, len(lines)):
                if HEADER.fullmatch(codes[j]):
                    break
                if codes[j]:
                    sec_entries.append((j, codes[j]))
            if any(sec_idx < d < (sec_entries[-1][0] + 1 if sec_entries else sec_idx) for d in draw_masks):
                _flow(sec_entries, sec_name)

    has_slot = SLOT_MARK in text
    s_info = slot_info(source) if has_slot else None
    clean_lines, old_to_new = _strip_hook_calls_with_map(lines, token)
    mapped_draws = {old_to_new[d]: num for d, num in draw_masks.items()}
    spans = _coalesce_spans(clean_lines, mapped_draws)
    newline = _newline(clean_lines)
    wrapped = _apply_spans(clean_lines, spans, token, newline)
    result = bom + "".join(wrapped).encode(encoding)
    if has_slot:
        result = add_slot(result, s_info[1] if s_info else 1)
    return result


def plan_ini(ini, source, selected_draws, mask, *, mod_root=None, slot=None):
    """Return proposed INI bytes. Draw.line is 1-based, from scanning this INI version.

    mask may be absolute, or relative to ini.parent. Consecutive selected draws and pure skin
    conditional blocks sharing the same mask are coalesced into a single Begin..End span.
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

    newline = _newline(lines)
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
        branch_blocks = _line_branch_blocks(codes)
        begins_list = [(i, num) for i, found, num in _hook_begins(codes) if found == token.casefold()]
        begins = {i for i, _ in begins_list}
        ends = {i for i, code in enumerate(codes) if code.casefold() == f"run = {end}".casefold()}
        hooked_map = {}
        closed = set()
        for b, num in begins_list:
            close = None
            for j in range(b + 1, len(lines)):
                if HEADER.fullmatch(codes[j]) or j in begins:
                    break
                if j in ends:
                    close = j
                    break
            span_d = list(_span_draws(codes, b, token))
            if close is None or not span_d or branch_blocks[b] != branch_blocks[close]:
                raise error
            closed.add(close)
            for d in span_d:
                hooked_map[d] = num
        if closed != ends:
            raise error
        slot_names = {f"run = commandlistoilskinslottk{token}{part}".casefold() for part in ("begin", "end")}
        slots = {i for i, line in enumerate(lines) if re.sub(r"\s*=\s*", " = ", _code(line)).casefold() in slot_names}
        _check_fx(ini, ranges, namespace, positions, begins | ends | slots, mod_root)
        # Keep every connected draw's mask and join only the newly selected ones.
        new_positions = positions - set(hooked_map)
        if not new_positions:
            return source
        if block is not None:
            newline_here = _eol(lines[first], "\r\n")
            lines = lines[:first] + [line + newline_here for line in block[:-1]] + [lines[last].rstrip("\r\n") + _eol(lines[last], "")] + lines[last + 1:]
            shift = len(block) - (last - first + 1)
            hooked_map = {(p + shift if p > last else p): num for p, num in hooked_map.items()}
            new_positions = {p + shift if p > last else p for p in new_positions}
        combined = dict(hooked_map)
        for p in new_positions:
            combined[p] = number
        clean_lines, old_to_new = _strip_hook_calls_with_map(lines, token)
        mapped_draws = {old_to_new[d]: num for d, num in combined.items()}
        spans = _coalesce_spans(clean_lines, mapped_draws)
        output = _apply_spans(clean_lines, spans, token, newline)
    else:
        _check_fx(ini, ranges, namespace, positions, set(), mod_root)
        # Use a file-specific suffix so separate INIs sharing a namespace do not
        # redeclare the same resource or lists. Keep it stable when a mod is moved.
        token = hashlib.sha256(ini.name.casefold().encode("utf-8") + b"\0" + source).hexdigest()[:16].upper()
        resource, begin, end = _names(token)
        if any(name.casefold() in text.casefold() for name in (resource, begin, end)):
            raise ValueError("Generated INI names are already in use. Review the existing patch.")
        definitions = _definitions(token, relative)
        draw_masks = {p: 1 for p in positions}
        spans = _coalesce_spans(lines, draw_masks)
        output = _apply_spans(lines, spans, token, newline, definitions=definitions)

    result = bom + "".join(output).encode(encoding)
    from oilskin_slot import SLOT_MARK, add_slot
    if slot is not None or SLOT_MARK in text:
        result = add_slot(result, slot)
    return result

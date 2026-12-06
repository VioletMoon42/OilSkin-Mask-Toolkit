"""Follow a mod's command lists to learn which textures can be bound when each draw runs.

A draw often sits in a command list, while its textures are assigned by the section
that runs the list. Conditions are not evaluated: every branch is taken, so a draw
gets every texture it can ever be drawn with.
"""
from dataclasses import dataclass
from pathlib import Path
import re

from oilskin_draw_mask import ini_paths, split_sections
from oilskin_ini_patch import _conditional


ZZMI_RESOURCE = re.compile(r"resource\\zzmi\\(\w+)")
# A numbered slot, or a texture-filtered one (XXMI-Tools 1.8+: ps-t[FilterBodyADiffuse] = ref ...)
SLOT = re.compile(r"ps-t(?:\d+|\[\s*(filter[\w.-]*)\s*\])")
DRAW = re.compile(r"drawindexed\s*=")
SET_TEXTURES = "commandlist\\zzmi\\settextures"
ENTRY = ("textureoverride", "shaderoverride", "customshader")
DIFFUSE = re.compile(r"diffuse|albedo|basecolor")
OWN = "resourceoilskin"   # this toolkit's mask and detail resources are not the mod's textures


@dataclass(frozen=True)
class DrawUse:
    files: frozenset      # every texture file that can be bound when the draw runs
    diffuse: frozenset    # the color textures among them
    normals: frozenset    # declared names of resources applied as the ZZMI normal map


def _resource(value):
    name = value.casefold().strip()
    for prefix in ("ref ", "copy "):
        name = name.removeprefix(prefix).strip()
    return name.removesuffix("unless_null").strip()


class _Mod:
    def __init__(self, root):
        self.lists = {}       # (scope, section) -> (scope, ini, lines)
        self.resources = {}   # (scope, resource) -> (declared name, file)
        self.entries = []
        self.seen = {}        # (ini, line) -> [files, diffuse, normals]
        self.memo = {}
        for ini in ini_paths(Path(root)):
            ini = ini.resolve()
            namespace, sections = split_sections(ini)
            scope = namespace or ini
            for section, lines in sections:
                name = section.casefold()
                node = (scope, name)
                if name.startswith("resource"):
                    for _, code, _ in lines:
                        key, _, value = code.partition("=")
                        if key.strip().casefold() == "filename" and value.strip():
                            file = (ini.parent / value.strip().strip('"').replace("\\", "/")).resolve()
                            self.resources.setdefault(node, (section, file))
                elif node not in self.lists:
                    self.lists[node] = (scope, ini, lines)
                    if name.startswith(ENTRY):
                        self.entries.append(node)

    def target(self, scope, value):
        name = _resource(value)
        parts = name.split("\\")
        if len(parts) >= 3:
            node = ("\\".join(parts[1:-1]), parts[0] + parts[-1])
        else:
            node = (scope, name)
        return node if node in self.lists else None

    def run(self, node, state, stack=()):
        if node in stack or len(stack) > 40:
            return state
        key = (node, frozenset(state.items()))
        if key in self.memo:
            return self.memo[key]
        scope, ini, lines = self.lists[node]
        state = dict(state)
        branches = []
        for line, code, _ in lines:
            command = code.casefold()
            if not command:
                continue
            branch = _conditional(command)
            if branch == "if":
                branches.append((dict(state), [], False))
                continue
            if branch in ("else", "elif"):
                if branches:
                    entry, done, _ = branches[-1]
                    done.append(state)
                    branches[-1] = (entry, done, branch == "else")
                    state = dict(entry)
                continue
            if branch == "endif":
                if branches:
                    entry, done, has_else = branches.pop()
                    state = _merge(done + [state] + ([] if has_else else [entry]))
                continue
            target, _, value = command.partition("=")
            target, value = target.strip(), value.strip()
            kind = ZZMI_RESOURCE.fullmatch(target)
            if kind or SLOT.fullmatch(target):
                name = _resource(value)
                where = ("pending", kind[1]) if kind else ("slot", target)
                state[where] = frozenset() if name in ("null", "") else frozenset({(scope, name)})
            elif target in ("run", "pre run", "post run"):
                if _resource(value) == SET_TEXTURES:
                    for where in [k for k in state if k[0] == "pending"]:
                        if state[where]:
                            state[("applied", where[1])] = state[where]
                        del state[where]
                else:
                    called = self.target(scope, value)
                    if called:
                        state = dict(self.run(called, state, stack + (node,)))
            elif DRAW.match(command):
                self.record(ini, line, state)
        if branches:   # an unclosed conditional: keep everything seen so far
            state = _merge([state] + [entry for entry, _, _ in branches])
        self.memo[key] = state
        return state

    def record(self, ini, line, state):
        files, diffuse, normals = self.seen.setdefault((ini, line), (set(), set(), set()))
        for (where, kind), values in state.items():
            if where == "pending":
                continue
            for token in values:
                if token[1].startswith(OWN):
                    continue
                declared = self.resources.get(token)
                slot = SLOT.fullmatch(kind) if where == "slot" else None
                if (where == "applied" and kind == "normalmap"
                        or slot and slot[1] and "normal" in slot[1]):
                    normals.add(declared[0] if declared else token[1])
                if declared:
                    files.add(declared[1])
                    # A filter is named after the texture slot it matches, so its name decides.
                    if (kind == "diffuse" if where == "applied" else
                            DIFFUSE.search(slot[1]) if slot and slot[1] else
                            DIFFUSE.search(token[1]) or DIFFUSE.search(declared[1].name.casefold())):
                        diffuse.add(declared[1])


def _merge(states):
    merged = {}
    for state in states:
        for key, values in state.items():
            merged[key] = merged.get(key, frozenset()) | values
    return merged


def analyze(root):
    """Return {(ini, line): DrawUse} for every literal drawindexed in the mod's enabled INIs."""
    mod = _Mod(root)
    for node in mod.entries:
        mod.run(node, {})
    for node, (_, ini, lines) in mod.lists.items():
        # Lists that nothing in the mod runs still get their draws listed, without textures.
        if any(DRAW.match(code.casefold()) and (ini, line) not in mod.seen for line, code, _ in lines):
            mod.run(node, {})
    return {key: DrawUse(*map(frozenset, sets)) for key, sets in mod.seen.items()}


def texture_groups(uses, draws):
    """Group draws that share color textures. Returns [(files, draw ids)], most draws first."""
    parent = {}

    def find(item):
        while parent.setdefault(item, item) != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    members = {}
    for draw in draws:
        use = uses.get((Path(draw.ini).resolve(), draw.line))
        files = use and (use.diffuse or use.files)
        if not files:
            continue
        first, *rest = sorted(files)
        for other in rest:
            parent[find(other)] = find(first)
        members.setdefault(first, []).append((draw.id, files))
    groups = {}
    for first, rows in members.items():
        files, ids = groups.setdefault(find(first), (set(), set()))
        for draw_id, used in rows:
            ids.add(draw_id)
            files.update(used)
    return sorted(((sorted(files), sorted(ids)) for files, ids in groups.values()),
                  key=lambda group: (-len(group[1]), group[0]))

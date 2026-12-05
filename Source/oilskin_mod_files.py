"""Reading a mod folder: its INIs, the DDS resources they declare, and writing new files.

Shared by the command line (create_oilskin_body_mask.py), the windows and the installer.
"""
from dataclasses import dataclass
from pathlib import Path
import re

from oilskin_ini_patch import _decode, _lines, mod_files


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
    for ini in mod_files(root, (".ini", ".dds")):
        here = ini.parent
        resolved = ini.resolve()
        if not resolved.is_relative_to(root):
            continue
        if ini.suffix.casefold() == ".dds":
            loose.add(resolved)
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


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = path.open("xb")
    try:
        with stream:
            stream.write(data)
    except BaseException:
        path.unlink(missing_ok=True)
        raise

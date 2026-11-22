"""Install a generated DDS and patched INI together; undo restores the original INI."""

from base64 import b64decode, b64encode
from contextlib import contextmanager, ExitStack
from itertools import count
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import tempfile

import oilskin_i18n
from oilskin_ini_patch import MARK as MASK_MARK, _code, _decode, _lines, HEADER
from oilskin_unpatch import strip_hooks


BACKUP_SUFFIX = ".pre-oilskin-mask.bak"
NORMAL_BACKUP_SUFFIX = ".pre-oilskin-normal.bak"
STATE_SUFFIX = ".oilskin-mask.json"
REFS_SUFFIX = ".oilskin-refs.json"
NORMAL_SUFFIX = ".oilskin-normal.json"
# The published pre-toolkit Seed patch added seven draw wrappers and their
# three definitions. It had no receipt; only this verified byte pair is known.
EDITED_BACKUP_SUFFIX = ".before-oilskin-undo.bak"
SLOT_BACKUP_SUFFIX = ".pre-oilskin-slot.bak"
_SEED_BACKUP_SUFFIX = ".pre-seed-oilskin.bak"
_SEED_ORIGINAL = "0eb41b27ef40ca2b29d77e14a11a718e9be9f7c1db5bb60a255ffdb667f244b5"
_SEED_PATCHED = "b8d4fbfb845c6704abbb294515209ba5a91f782329660a9efc6250f401ba04eb"


class UndoBlocked(ValueError):
    """Exact undo is refused because the INI or a managed DDS changed after installation.

    undo_install(..., keep_edits=True) can still remove just this toolkit's lines.
    """


def _sidecar(path, suffix):
    return path.with_name(path.name + suffix)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _digest_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def _lock(target):
    # A killed process releases its OS lock. Keep lock files outside the mod.
    key = _digest(os.fsencode(os.path.normcase(str(target))))[:32]
    lock = Path(tempfile.gettempdir()) / f"zzmi-oilskin-{key}.lock"
    with lock.open("a+b") as file:
        if not file.tell():
            file.write(b"0")
            file.flush()
        file.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError(f"Another OilSkin install or undo is using {target}. Retry when it finishes.") from error
        yield


def _regular(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"Expected a regular file: {path}")
    return path.is_file()


def _ini_path(ini):
    ini = Path(ini)
    ini = ini.parent.resolve(strict=True) / ini.name
    if ini.suffix.lower() != ".ini" or not _regular(ini):
        raise ValueError(f"Expected an existing INI: {ini}")
    return ini


def _dds_path(ini, candidate):
    candidate = ini.parent / candidate
    path = candidate.parent.resolve() / candidate.name
    if (path.suffix.lower() != ".dds" or not path.is_relative_to(ini.parent)
            or any(":" in part for part in path.relative_to(ini.parent).parts)):
        raise ValueError(f"The mask DDS must be inside {ini.parent}: {path}")
    _regular(path)
    return path


def _write(path, data, *, replace=False, expected=None):
    """Stage and flush in the destination directory before publishing."""
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".oilskin-", suffix=".tmp",
                                     delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if replace:
            if expected is not None and (not _regular(path) or path.read_bytes() != expected):
                raise ValueError(f"File changed before replacement: {path}")
            shutil.copymode(path, temp)
            os.replace(temp, path)
        elif os.name == "nt":
            os.rename(temp, path)  # Windows rename refuses existing destinations.
        else:
            os.link(temp, path)  # Atomic create without clobber on POSIX.
    finally:
        temp.unlink(missing_ok=True)


def _encode(record):
    return (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def ini_backup_path(ini, original, *, normal=False, save=False):
    """Reuse the same snapshot or pick a free numbered sibling without overwriting any copy."""
    suffix = NORMAL_BACKUP_SUFFIX if normal else BACKUP_SUFFIX
    digest = _digest(original)
    for version in count(1):
        ending = suffix if version == 1 else f"{suffix[:-4]}.{version}.bak"
        path = _sidecar(ini, ending)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            continue
        if path.is_file():
            if _digest_file(path) == digest:
                return path
            continue
        if save:
            try:
                _write(path, original)
            except FileExistsError:
                continue
        return path


def _save_edited(ini, current):
    """Keep the INI as it was just before a keep-edits undo."""
    digest = _digest(current)
    for version in count(1):
        ending = EDITED_BACKUP_SUFFIX if version == 1 else f"{EDITED_BACKUP_SUFFIX[:-4]}.{version}.bak"
        path = _sidecar(ini, ending)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            continue
        if path.is_file():
            if _digest_file(path) == digest:
                return path
            continue
        try:
            _write(path, current)
        except FileExistsError:
            continue
        return path


def _forget_claim(ini, dds, expected):
    """Drop this INI's claim without trusting the record. Remove the DDS only if it is provably ours."""
    path = _sidecar(dds, REFS_SUFFIX)
    try:
        refs = _record(path, "mask")
    except ValueError:
        return False
    key = _user(ini, dds)
    if refs is None or key not in refs["users"]:
        return False
    refs["users"].remove(key)
    if refs["users"]:
        _write(path, _encode(refs), replace=True)
        return False
    removed = False
    if (refs["created"] and refs["mask_hash"] == expected and _regular(dds)
            and _digest_file(dds) == expected):
        dds.unlink()
        removed = True
    path.unlink()
    return removed


def _mask_backup(ini, state):
    suffix = state.get("backup_suffix", BACKUP_SUFFIX)
    if not isinstance(suffix, str) or not re.fullmatch(r"\.pre-oilskin-mask(?:\.[1-9]\d*)?\.bak", suffix):
        raise ValueError(f"Invalid OilSkin backup name in the installation record for {ini}")
    return _sidecar(ini, suffix)


def _record(path, kind):
    if not _regular(path):
        return None
    try:
        data = json.loads(path.read_bytes())
        if data["kind"] != kind or data["version"] != 1:
            raise ValueError
        hashes = ("mask_hash", "before", "after") if kind == "install" else ("mask_hash",)
        for field in hashes:
            if not re.fullmatch(r"[0-9a-f]{64}", data[field]):
                raise ValueError
        if kind == "install":
            relative = Path(data["mask"])
            if relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() != ".dds":
                raise ValueError
            extra = data.get("extra", {})
            if not isinstance(extra, dict):
                raise ValueError
            for name, digest in extra.items():
                relative = Path(name)
                if (not name or relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() != ".dds"
                        or not re.fullmatch(r"[0-9a-f]{64}", digest)):
                    raise ValueError
        else:
            if (type(data["created"]) is not bool or not isinstance(data["users"], list)
                    or not data["users"] or not all(isinstance(v, str) for v in data["users"])):
                raise ValueError
        return data
    except (ValueError, KeyError, TypeError, UnicodeError) as error:
        raise ValueError(f"Invalid OilSkin record; inspect before making changes: {path}") from error


def _user(ini, dds):
    return os.path.normcase(os.path.relpath(ini, dds.parent))


def _verify_mask(dds, expected):
    exists = _regular(dds)
    if exists and _digest_file(dds) != expected:
        raise ValueError(f"DDS exists with different contents; preserving it: {dds}")
    return exists


def check_sources(sources):
    for path, digest in sources.items():
        if not path.is_file() or _digest_file(path) != digest:
            raise ValueError(f"Source changed since preview. Review the patch again: {path}")


def _check_normal_inputs(ini, root, sources):
    check_sources(sources)
    if root is None:
        return
    siblings = {p.resolve() for p in root.rglob("*.ini")
                if p.resolve() != ini and p.resolve().is_relative_to(root)
                and not any(part.casefold().startswith("disabled") for part in p.relative_to(root).parts)}
    if siblings != {p for p in sources if p.suffix.casefold() == ".ini"}:
        raise ValueError("Enabled INIs in this mod changed since preview. Review the normal toggle again.")


def _refs(dds, expected):
    info = _record(_sidecar(dds, REFS_SUFFIX), "mask")
    if info and info["mask_hash"] != expected:
        raise ValueError(f"Another installation manages a different mask here: {dds}")
    return info


def _claim(ini, dds, mask_hash, exists):
    path = _sidecar(dds, REFS_SUFFIX)
    refs = _refs(dds, mask_hash)
    key = _user(ini, dds)
    if refs is None:
        refs = dict(version=1, kind="mask", mask_hash=mask_hash, created=not exists, users=[key])
        _write(path, _encode(refs))
    elif key not in refs["users"]:
        if not exists:
            raise ValueError(f"Another installation expects a missing DDS here: {dds}")
        refs["users"].append(key)
        _write(path, _encode(refs), replace=True)


def _release(ini, dds, refs, *, remove_owned):
    path = _sidecar(dds, REFS_SUFFIX)
    refs["users"].remove(_user(ini, dds))
    if refs["users"]:
        _write(path, _encode(refs), replace=True)
    else:
        if remove_owned and refs["created"] and _verify_mask(dds, refs["mask_hash"]):
            dds.unlink()
        path.unlink()


def _undo_kept(ini, state, current, original, outputs, *, normal):
    """Remove this layer's INI lines, keep later edits, and keep any DDS that is not provably ours."""
    restored = strip_hooks(current, original, normal=normal)
    saved = _save_edited(ini, current) if restored != current else None
    if restored != current:
        _write(ini, restored, replace=True, expected=current)
    kept = [dds.name for dds, digest in outputs if not _forget_claim(ini, dds, digest) and _regular(dds)]
    _sidecar(ini, NORMAL_SUFFIX if normal else STATE_SUFFIX).unlink()
    note = f" Previous INI: {saved.name}." if saved else ""
    if kept:
        note += " Kept DDS: " + ", ".join(kept) + "."
    return f"Restored {ini} without the OilSkin lines; later edits were kept.{note}"


def _extras(ini, state):
    return [(_dds_path(ini, name), digest) for name, digest in state.get("extra", {}).items()]


def _undo(ini, state, keep_edits=False):
    backup = _mask_backup(ini, state)
    if not _regular(backup) or _digest_file(backup) != state["before"]:
        raise ValueError(f"Backup missing or changed; inspect before undo: {backup}")
    original = backup.read_bytes()
    if _digest(original) != state["before"]:
        raise ValueError(f"Backup changed while reading: {backup}")
    current = ini.read_bytes()
    active = _digest(current) == state["after"]
    dds = _dds_path(ini, state["mask"])
    if not active and current != original:
        if keep_edits:
            return _undo_kept(ini, state, current, original, [(dds, state["mask_hash"]), *_extras(ini, state)], normal=False)
        raise UndoBlocked(f"INI has later edits; preserving it: {ini}")
    try:
        exists = _verify_mask(dds, state["mask_hash"])
        refs = _refs(dds, state["mask_hash"])
    except ValueError as error:
        if keep_edits:
            return _undo_kept(ini, state, current, original, [(dds, state["mask_hash"]), *_extras(ini, state)], normal=False)
        raise UndoBlocked(str(error)) from error
    key = _user(ini, dds)
    claimed = refs is not None and key in refs["users"]
    if active and (not claimed or not exists):
        if keep_edits:
            return _undo_kept(ini, state, current, original, [(dds, state["mask_hash"]), *_extras(ini, state)], normal=False)
        raise UndoBlocked(f"Managed DDS or ownership record missing; inspect before undo: {dds}")
    if active:
        _write(ini, original, replace=True, expected=current)
    # On restart the INI can already be restored, and the DDS can be unlinked.
    if claimed:
        _release(ini, dds, refs, remove_owned=exists)
    for path, digest in _extras(ini, state):
        _forget_claim(ini, path, digest)
    _sidecar(ini, STATE_SUFFIX).unlink()
    return f"Restored {ini}. Original backup: {backup}"


def legacy_backup_for(ini):
    """Find a verified pre-toolkit rollback for this INI, below managed layers."""
    if not ini or Path(ini).name.casefold() != "0seed.ini":
        return None
    try:
        ini = _ini_path(ini)
        if any(_regular(_sidecar(ini, suffix)) for suffix in (NORMAL_SUFFIX, STATE_SUFFIX)):
            return None
        backup = _sidecar(ini, _SEED_BACKUP_SUFFIX)
        if _regular(backup) and _digest_file(ini) == _SEED_PATCHED and _digest_file(backup) == _SEED_ORIGINAL:
            return backup
    except (OSError, ValueError):
        pass
    return None


def installed_mask(ini):
    """The mask DDS of this INI's recorded gloss installation, when it is still in place."""
    try:
        ini = _ini_path(ini)
        state = _record(_sidecar(ini, STATE_SUFFIX), "install")
        if state:
            dds = _dds_path(ini, state["mask"])
            if _verify_mask(dds, state["mask_hash"]):
                return dds
    except (OSError, ValueError):
        pass
    return None


def can_undo(ini):
    if not ini:
        return False
    return (any(_sidecar(Path(ini), suffix).is_file() for suffix in (NORMAL_SUFFIX, STATE_SUFFIX))
            or legacy_backup_for(ini) is not None)


def _normal_rebind_hash(data):
    """Ignore just the key value in our own single generated key section."""
    bom, encoding, text = _decode(data)
    lines = _lines(text)
    sections = 0
    target = False
    found = False
    for index, line in enumerate(lines):
        code = _code(line)
        header = HEADER.fullmatch(code)
        if header:
            target = header[1].strip().casefold() == "keyskindetailnormal"
            sections += int(target)
        elif target and code.partition("=")[0].strip().casefold() == "key":
            match = re.fullmatch(r"([ \t]*key[ \t]*=[ \t]*)([^;\r\n]*?)([ \t]*(?:;[^\r\n]*)?)(\r\n|\n|\r)?",
                                 line, re.IGNORECASE)
            if found or not match or not match[2].strip():
                return None
            lines[index] = match[1] + "<binding>" + match[3] + (match[4] or "")
            found = True
    if sections == 1 and found:
        return _digest(bom + "".join(lines).encode(encoding))
    return None


def _normal_active(state, current):
    if _digest(current) == state["after"]:
        return True
    return bool(state.get("rebind_hash") and _normal_rebind_hash(current) == state["rebind_hash"])


def _normal_record(ini):
    path = _sidecar(ini, NORMAL_SUFFIX)
    if not _regular(path):
        return None
    try:
        state = json.loads(path.read_bytes())
        if (state["version"] != 1 or state["kind"] != "normal-detail"
                or not isinstance(state["files"], dict) or not state["files"]
                or not re.fullmatch(r"[0-9a-f]{64}", state["after"])
                or ("rebind_hash" in state and not re.fullmatch(r"[0-9a-f]{64}", state["rebind_hash"]))
                or _digest(b64decode(state["original"], validate=True)) != state["before"]):
            raise ValueError
        for name, digest in state["files"].items():
            if (Path(name).is_absolute() or ".." in Path(name).parts or not name
                    or not re.fullmatch(r"[0-9a-f]{64}", digest)):
                raise ValueError
            _dds_path(ini, name)
        return state
    except (ValueError, KeyError, TypeError, UnicodeError) as error:
        raise ValueError(f"Invalid OilSkin normal record. Inspect before making changes: {path}") from error


@contextmanager
def _lock_outputs(paths):
    with ExitStack() as locks:
        for path in sorted(set(paths)):
            locks.enter_context(_lock(path))
        yield


def _undo_normal(ini, state, keep_edits=False):
    original = b64decode(state["original"], validate=True)
    current = ini.read_bytes()
    active = _normal_active(state, current)
    outputs = [(_dds_path(ini, name), digest) for name, digest in state["files"].items()]
    if not active and current != original:
        if keep_edits:
            return _undo_kept(ini, state, current, original, outputs, normal=True)
        raise UndoBlocked(f"INI has later edits; preserving it: {ini}")
    claimed = []
    try:
        for output, digest in outputs:
            refs = _refs(output, digest)
            if refs and _user(ini, output) in refs["users"]:
                exists = _verify_mask(output, digest)
                if active and not exists:
                    raise ValueError(f"Managed DDS missing. Inspect before undo: {output}")
                claimed.append((output, refs, exists))
            elif active:
                raise ValueError(f"Managed DDS ownership missing. Inspect before undo: {output}")
    except ValueError as error:
        if keep_edits:
            return _undo_kept(ini, state, current, original, outputs, normal=True)
        raise UndoBlocked(str(error)) from error
    # Validate everything before restoring the INI or removing any owned DDS.
    ini_backup_path(ini, original, normal=True, save=True)
    if active:
        _write(ini, original, replace=True, expected=current)
    for output, refs, exists in claimed:
        _release(ini, output, refs, remove_owned=exists)
    _sidecar(ini, NORMAL_SUFFIX).unlink()
    return f"Restored {ini} to its state before the normal-detail install."


def _legacy_changed():
    return ValueError("The INI or its rollback files changed. Reopen the INI before restoring."
                      if oilskin_i18n.language != "ko"
                      else "INI 또는 복구 파일이 달라졌습니다. INI를 다시 열어 복구 가능 여부를 확인하세요.")


def _restore_legacy(ini, backup):
    original, current = backup.read_bytes(), ini.read_bytes()
    if _digest(original) != _SEED_ORIGINAL or _digest(current) != _SEED_PATCHED:
        raise _legacy_changed()
    for version in count(1):
        number = "" if version == 1 else f".{version}"
        saved = _sidecar(ini, f".before-legacy-oilskin-restore{number}.bak")
        if saved.is_symlink() or (saved.exists() and not saved.is_file()):
            continue
        if not saved.exists():
            try:
                _write(saved, current)
            except FileExistsError:
                continue
        if _regular(saved) and _digest_file(saved) == _SEED_PATCHED:
            break
    if not _regular(backup) or _digest_file(backup) != _SEED_ORIGINAL:
        raise _legacy_changed()
    _write(ini, original, replace=True, expected=current)
    if oilskin_i18n.language != "ko":
        return f"Restored {ini.name} from {backup.name}. Previous INI saved as {saved.name}. DDS files kept."
    return f"{backup.name}에서 {ini.name}를 복구했습니다. 직전 INI는 {saved.name}에 보관했습니다. DDS는 그대로입니다."


def undo_install(ini, *, expected_legacy=None, expected_record=None, keep_edits=False):
    """Undo the newest layer, retaining earlier masks and user-owned files."""
    ini = _ini_path(ini)
    with _lock(ini):
        if expected_legacy is not None:
            backup = legacy_backup_for(ini)
            if backup is None or backup != Path(expected_legacy):
                raise _legacy_changed()
            return _restore_legacy(ini, backup)
        normal = _normal_record(ini)
        if normal:
            if expected_record is not None and expected_record != (NORMAL_SUFFIX, _digest(_encode(normal))):
                raise _legacy_changed()
            with _lock_outputs(_dds_path(ini, name) for name in normal["files"]):
                return _undo_normal(ini, normal, keep_edits)
        state = _record(_sidecar(ini, STATE_SUFFIX), "install")
        if expected_record is not None and (not state or expected_record != (STATE_SUFFIX, _digest(_encode(state)))):
            raise _legacy_changed()
        if state is None:
            backup = legacy_backup_for(ini)
            if backup is not None:
                return _restore_legacy(ini, backup)
            return f"No managed installation for {ini}."
        with _lock(_dds_path(ini, state["mask"])), _lock_outputs(path for path, _ in _extras(ini, state)):
            return _undo(ini, state, keep_edits)


undo_pair = undo_install


def rollback_preview(ini, *, export_normal=False):
    """Return the backup path and identify the layer that the user is about to confirm."""
    ini = _ini_path(ini)
    with _lock(ini):
        normal = _normal_record(ini)
        if normal:
            original = b64decode(normal["original"], validate=True)
            return ini_backup_path(ini, original, normal=True, save=export_normal), (NORMAL_SUFFIX, _digest(_encode(normal)))
        state = _record(_sidecar(ini, STATE_SUFFIX), "install")
        if state:
            return _mask_backup(ini, state), (STATE_SUFFIX, _digest(_encode(state)))
        return legacy_backup_for(ini), None


def commit_normal(ini, original, patched, files, sources, *, mod_root=None):
    """Publish all DDS assets before activating the INI; the journal also enables interrupted undo."""
    ini = _ini_path(ini)
    outputs = {_dds_path(ini, name): payload for name, payload in files.items()}
    if len(outputs) != len(files) or not outputs or original == patched:
        raise ValueError("The normal plan needs distinct DDS outputs and a new INI toggle.")
    hashes = {path: _digest(payload) for path, payload in outputs.items()}
    for path in set(outputs).intersection(sources):
        if hashes[path] != sources[path]:
            raise ValueError(f"A generated DDS conflicts with a source. Original textures must stay separate: {path}")
    state = dict(kind="normal-detail", version=1, original=b64encode(original).decode("ascii"),
                 before=_digest(original), after=_digest(patched),
                 files={path.relative_to(ini.parent).as_posix(): digest for path, digest in hashes.items()})
    with _lock(ini), _lock_outputs(outputs):
        receipt = _normal_record(ini)
        # Receipts from versions without the restricted rebind fingerprint remain exact-match only.
        fingerprint = _normal_rebind_hash(patched)
        if fingerprint and (receipt is None or "rebind_hash" in receipt):
            state["rebind_hash"] = fingerprint
        if receipt and receipt != state:
            raise ValueError(f"A different normal-detail installation is recorded. Undo it first: {ini}")
        current = ini.read_bytes()
        _check_normal_inputs(ini, mod_root, sources)
        if receipt and _normal_active(state, current):
            for path, digest in hashes.items():
                refs = _refs(path, digest)
                if not _verify_mask(path, digest) or not refs or _user(ini, path) not in refs["users"]:
                    raise ValueError(f"Managed DDS or ownership missing: {path}")
            ini_backup_path(ini, original, normal=True, save=True)
            return f"Already installed: {ini}"
        if current != original:
            raise ValueError(f"INI changed since preview. Review the patch again: {ini}")
        lower = _record(_sidecar(ini, STATE_SUFFIX), "install")
        if lower and (lower["before"] == _digest(current)
                      or _dds_path(ini, lower["mask"]) in outputs):
            raise ValueError(f"Finish or undo the earlier mask installation before applying this plan: {ini}")
        for path, digest in hashes.items():
            _verify_mask(path, digest)
            _refs(path, digest)
        backup = ini_backup_path(ini, original, normal=True, save=True)
        if receipt is None:
            _write(_sidecar(ini, NORMAL_SUFFIX), _encode(state))
        try:
            for path, payload in outputs.items():
                digest = hashes[path]
                path.parent.mkdir(parents=True, exist_ok=True)
                exists = _verify_mask(path, digest)
                _claim(ini, path, digest, exists)
                if not exists:
                    try:
                        _write(path, payload)
                    except FileExistsError:
                        # An external writer won the creation race; its file must survive rollback.
                        _release(ini, path, _refs(path, digest), remove_owned=False)
                        raise
            for path, digest in hashes.items():
                if not _verify_mask(path, digest):
                    raise ValueError(f"DDS disappeared before activation: {path}")
            _check_normal_inputs(ini, mod_root, sources)
            _write(ini, patched, replace=True, expected=original)
        except BaseException:
            _undo_normal(ini, state)
            raise
    return f"Installed {len(outputs)} DDS file(s) and the normal toggle in {ini}. Original backup: {backup}"


def _publish(ini, outputs):
    """Claim and write each output DDS that is not there yet."""
    for path, data in outputs.items():
        digest = _digest(data)
        path.parent.mkdir(parents=True, exist_ok=True)
        exists = _verify_mask(path, digest)
        _claim(ini, path, digest, exists)
        if not exists:
            try:
                _write(path, data)
            except FileExistsError:
                # An external writer won the creation race; its file must survive rollback.
                _release(ini, path, _refs(path, digest), remove_owned=False)
                raise


def commit_pair(ini, original, patched, dds, payload, *, sources=None, extra=None, more=None):
    """Install bytes for one INI. Call with an absolute or INI-relative DDS path.

    extra maps more INI-relative DDS names to their bytes, such as the character name picture.
    They are owned and removed on undo like the mask. more maps the masks of other textures that
    the same patch connects (an upper and a lower body in separate textures, say).
    """
    ini = _ini_path(ini)
    dds = _dds_path(ini, dds)
    extra = {_dds_path(ini, name): data for name, data in (extra or {}).items()}
    more = {_dds_path(ini, name): data for name, data in (more or {}).items()}
    if dds in extra or dds in more or set(extra) & set(more):
        raise ValueError("The mask and the name picture need different DDS filenames.")
    state_path = _sidecar(ini, STATE_SUFFIX)
    mask_hash = _digest(payload)
    with _lock(ini), _lock(dds), _lock_outputs([*extra, *more]):
        if _normal_record(ini):
            raise ValueError(f"Undo the newer normal-detail installation before editing this mask: {ini}")
        check_sources(sources or {})
        current = ini.read_bytes()
        receipt = _record(state_path, "install")
        state = dict(version=1, kind="install", mask=dds.relative_to(ini.parent).as_posix(),
                     mask_hash=mask_hash, before=_digest(original), after=_digest(patched))
        if extra:
            state["extra"] = {path.relative_to(ini.parent).as_posix(): _digest(data) for path, data in extra.items()}
        owned = {} if receipt is None else {receipt["mask"]: receipt["mask_hash"], **receipt.get("extra", {})}
        same_install = (receipt is not None and original != patched and current == original and not extra
                        and receipt["after"] == state["before"])
        masks = {dds: payload, **more}
        new = {path: data for path, data in masks.items() if path.relative_to(ini.parent).as_posix() not in owned}
        if same_install and all(owned[path.relative_to(ini.parent).as_posix()] == _digest(data)
                                for path, data in masks.items() if path not in new):
            # More draws for recorded masks, and masks for other textures of this INI (a separate
            # lower body, say). New masks join the recorded installation, so one undo restores the
            # original INI and removes every mask.
            backup = _mask_backup(ini, receipt)
            if not _regular(backup) or _digest_file(backup) != receipt["before"]:
                raise ValueError(f"Backup missing or changed; inspect before undo: {backup}")
            for path, data in masks.items():
                if path in new:
                    continue
                refs = _refs(path, _digest(data))
                if not _verify_mask(path, _digest(data)) or not refs or _user(ini, path) not in refs["users"]:
                    raise ValueError(f"Active installation is missing its DDS or record: {path}")
            check_sources(sources or {})
            for path, data in new.items():
                _verify_mask(path, _digest(data))
                _refs(path, _digest(data))
            _publish(ini, new)
            try:
                _write(ini, patched, replace=True, expected=original)
            except BaseException:
                for path, data in new.items():
                    _forget_claim(ini, path, _digest(data))
                raise
            added = {path.relative_to(ini.parent).as_posix(): _digest(data) for path, data in new.items()}
            _write(state_path, _encode(dict(receipt, after=state["after"],
                                            **({"extra": dict(receipt.get("extra", {}), **added)} if added else {}))),
                   replace=True)
            if not new:
                return f"Installed more draws in {ini}. Original backup: {backup}"
            return f"Installed {', '.join(map(str, new))} for more draws in {ini}. Original backup: {backup}"
        if receipt is None:
            # A first installation that connects several textures at once owns all their masks.
            extra.update(more)
            if extra:
                state["extra"] = {path.relative_to(ini.parent).as_posix(): _digest(data)
                                  for path, data in extra.items()}
        if receipt is not None:
            # A second planner may see the already patched INI as its input.
            if "backup_suffix" in receipt:
                state["backup_suffix"] = receipt["backup_suffix"]
            if original == patched and current == patched and "extra" in receipt and not extra:
                state["extra"] = receipt["extra"]
            if original == patched and current == patched:
                state["before"] = receipt["before"]
            if state != receipt:
                raise ValueError(f"Different OilSkin installation already recorded. Undo it first: {ini}")
        elif original == patched:
            raise ValueError(f"No new INI hook and no prior installation record: {ini}")
        if current != original and not (receipt and current == patched):
            raise ValueError(f"INI changed since the patch was prepared: {ini}")
        exists = _verify_mask(dds, mask_hash)
        refs = _refs(dds, mask_hash)
        for path, data in extra.items():
            _verify_mask(path, _digest(data))
            _refs(path, _digest(data))
        if receipt:
            backup = _mask_backup(ini, receipt)
            if not _regular(backup) or _digest_file(backup) != state["before"]:
                raise ValueError(f"Backup missing or changed; inspect before undo: {backup}")
        else:
            backup = ini_backup_path(ini, original, save=True)
            suffix = backup.name[len(ini.name):]
            if suffix != BACKUP_SUFFIX:
                state["backup_suffix"] = suffix
        if receipt and current == patched:
            if not exists or not refs or _user(ini, dds) not in refs["users"]:
                raise ValueError(f"Active installation is missing its DDS or record: {dds}")
            return f"Already installed: {ini}"
        if receipt is None:
            _write(state_path, _encode(state))
        lost_create = False
        try:
            dds.parent.mkdir(parents=True, exist_ok=True)
            _claim(ini, dds, mask_hash, exists)
            if not exists:
                try:
                    _write(dds, payload)
                except FileExistsError:
                    lost_create = True
                    raise
            elif not _verify_mask(dds, mask_hash):
                raise ValueError(f"DDS disappeared before activation: {dds}")
            _publish(ini, extra)
            check_sources(sources or {})
            _write(ini, patched, replace=True, expected=original)
        except BaseException:
            # Failure before activation normally leaves the original in place.
            # If external edits prevent rollback, the journal still supports inspection.
            if lost_create:
                # A different writer published the DDS after inspection. Even if
                # its bytes happen to match, it never belonged to this install.
                _release(ini, dds, _refs(dds, mask_hash), remove_owned=False)
                state_path.unlink()
            else:
                _undo(ini, state)
            raise
        return f"Installed {dds} and {ini}. Original backup: {backup}"


def normal_base(ini):
    """The INI as it was before its active skin-detail layer, or None when there is no such layer."""
    state = _normal_record(_ini_path(ini))
    return None if state is None else b64decode(state["original"], validate=True)


def commit_under_normal(ini, current, final, base_patched, dds, payload, more=None):
    """Add gloss parts (and their mask, if new) to an INI that has a skin-detail layer on top.

    The detail lines stay. final is the current INI with the new parts; base_patched is the INI from
    before the detail layer with the same parts. The detail record learns base_patched as its
    original and final as its result, and the mask is owned by the lower gloss record (or, when gloss
    and detail were installed together, by the detail record), so each undo still restores exactly.
    more maps the masks of other textures that the same parts connect.
    """
    ini = _ini_path(ini)
    if final == current:
        return f"Already installed: {ini}"
    dds = _dds_path(ini, dds)
    masks = {dds: payload, **{_dds_path(ini, name): data for name, data in (more or {}).items()}}
    hashes = {path.relative_to(ini.parent).as_posix(): (path, _digest(data)) for path, data in masks.items()}
    normal_path, mask_path = _sidecar(ini, NORMAL_SUFFIX), _sidecar(ini, STATE_SUFFIX)
    with _lock(ini), _lock_outputs(masks):
        normal = _normal_record(ini)
        if normal is None or ini.read_bytes() != current or not _normal_active(normal, current):
            raise ValueError(f"INI changed since the patch was prepared: {ini}")
        base = b64decode(normal["original"], validate=True)
        lower = _record(mask_path, "install")
        if lower is not None:
            if lower["after"] != normal["before"]:
                raise ValueError(f"Different OilSkin installation already recorded. Undo it first: {ini}")
            owned = {lower["mask"]: lower["mask_hash"], **lower.get("extra", {})}
        else:
            if MASK_MARK not in _decode(base)[2] and base_patched != base:
                # Gloss and detail were installed together: the detail undo removes all of it.
                base_patched = base
            owned = dict(normal["files"])
        for relative, (path, digest) in hashes.items():
            if relative in owned and owned[relative] != digest:
                raise ValueError(f"Another DDS exists at {path}. Choose a different mask filename or undo the prior install.")
        # Undo must still land exactly: detail undo gives base_patched, then gloss undo the original.
        from oilskin_unpatch import strip_hooks
        if strip_hooks(final, base_patched, normal=True) != base_patched:
            raise ValueError(f"Could not separate the OilSkin lines from the skin-detail layer; preserving the INI: {ini}")
        new = {relative: (path, digest) for relative, (path, digest) in hashes.items() if relative not in owned}
        for path, digest in new.values():
            _verify_mask(path, digest)
            _refs(path, digest)
        _publish(ini, {path: masks[path] for path, _ in new.values()})
        try:
            _write(ini, final, replace=True, expected=current)
        except BaseException:
            for path, digest in new.values():
                _forget_claim(ini, path, digest)
            raise
        updated = dict(normal, after=_digest(final))
        if "rebind_hash" in normal:
            updated["rebind_hash"] = _normal_rebind_hash(final)
        if lower is not None:
            updated.update(original=b64encode(base_patched).decode("ascii"), before=_digest(base_patched))
            extra = dict(lower.get("extra", {}), **{relative: digest for relative, (_, digest) in new.items()})
            _write(mask_path, _encode(dict(lower, after=_digest(base_patched), **({"extra": extra} if extra else {}))),
                   replace=True)
        elif new:
            updated["files"] = dict(normal["files"], **{relative: digest for relative, (_, digest) in new.items()})
        _write(normal_path, _encode(updated), replace=True)
    return f"Installed {', '.join(path.name for path in masks)} for more draws in {ini}; the skin-detail layer was kept."


def add_character_slot(ini, name_picture, char_id):
    """Add the character slot to the newest recorded layer of an INI connected by this toolkit.

    The layer's record learns the new INI bytes and the name picture, so that undo still restores
    the INI exactly and removes the picture.
    """
    from oilskin_slot import add_slot, names, slot_info

    ini = _ini_path(ini)
    with _lock(ini):
        current = ini.read_bytes()
        if slot_info(current):
            return f"Already has a character slot: {ini}"
        patched = add_slot(current, char_id)
        token = slot_info(patched)[0]
        picture = _dds_path(ini, names(token)["picture"])
        digest = _digest(name_picture)
        normal = _normal_record(ini)
        if normal:
            path, state = _sidecar(ini, NORMAL_SUFFIX), normal
            if not _normal_active(state, current):
                raise ValueError(f"INI has later edits. Restore it before adding a character slot: {ini}")
        else:
            path = _sidecar(ini, STATE_SUFFIX)
            state = _record(path, "install")
            if state is None or _digest(current) != state["after"]:
                raise ValueError(f"No active OilSkin installation of this toolkit in {ini}")
        with _lock(picture):
            _verify_mask(picture, digest)
            _refs(picture, digest)
            updated = dict(state, after=_digest(patched))
            if normal:
                updated["files"] = dict(state["files"], **{picture.relative_to(ini.parent).as_posix(): digest})
                if "rebind_hash" in state:
                    updated["rebind_hash"] = _normal_rebind_hash(patched)
            else:
                updated["extra"] = dict(state.get("extra", {}), **{picture.relative_to(ini.parent).as_posix(): digest})
            _publish(ini, {picture: name_picture})
            try:
                _write(ini, patched, replace=True, expected=current)
            except BaseException:
                _forget_claim(ini, picture, digest)
                raise
            _write(path, _encode(updated), replace=True)
    return f"Added a character slot to {ini}"


def _slot_recorded(ini, current):
    """Whether add_character_slot can record the slot, because a toolkit record still matches the INI."""
    normal = _normal_record(ini)
    if normal:
        return _normal_active(normal, current)
    state = _record(_sidecar(ini, STATE_SUFFIX), "install")
    return state is not None and _digest(current) == state["after"]


def add_slot_to_ini(ini, name_picture, char_id):
    """Add the character slot to any INI with OilSkin lines. Returns the backup path or None.

    A toolkit installation whose record still matches gets the slot through add_character_slot, so
    undo stays exact. Any other INI (edited after its installation, or connected by hand) is first
    copied beside itself as .pre-oilskin-slot.bak, and the name picture is a plain file beside it.
    """
    from oilskin_slot import add_manual_slot, add_slot, has_gloss, names, slot_info

    ini = _ini_path(ini)
    current = ini.read_bytes()
    if slot_info(current):
        raise ValueError(f"Already has a character slot: {ini}")
    if not has_gloss(current):
        raise ValueError(f"No OilSkin line in this INI: {ini}")
    if _slot_recorded(ini, current):
        add_character_slot(ini, name_picture, char_id)
        return None
    with _lock(ini):
        if ini.read_bytes() != current:
            raise ValueError(f"File changed before replacement: {ini}")
        try:
            patched = add_slot(current, char_id)   # a toolkit block whose record no longer matches
        except ValueError:
            patched = add_manual_slot(current, char_id, secrets.token_hex(8).upper())
        picture = _dds_path(ini, names(slot_info(patched)[0])["picture"])
        for version in count(1):
            backup = _sidecar(ini, SLOT_BACKUP_SUFFIX if version == 1 else f"{SLOT_BACKUP_SUFFIX[:-4]}.{version}.bak")
            if not backup.exists() and not backup.is_symlink():
                break
        _write(backup, current)
        _write(picture, name_picture, replace=picture.is_file())
        _write(ini, patched, replace=True, expected=current)
    return backup

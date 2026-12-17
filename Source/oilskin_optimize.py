"""Scan installed mods, preview hook/DDS optimization tables, and upgrade existing OilSkin mods safely."""
from dataclasses import dataclass, field
from datetime import datetime
from base64 import b64decode, b64encode
import hashlib
import json
import os
from pathlib import Path
import re

from oilskin_i18n import tr
from oilskin_ini_patch import (HEADER, MARK, _BLOCK_MASK, _code, _decode, _hook_begins,
                               _lines, _resolve_existing, block_masks, mod_files, repack_hooks)
from oilskin_install_files import (NORMAL_SUFFIX, REFS_SUFFIX, STATE_SUFFIX, _digest,
                                   _lock, _lock_outputs, _normal_active, _normal_rebind_hash,
                                   _normal_record, _record, _regular, _sidecar, _write)
from oilskin_mask_dds import optimize_mask_bytes
from oilskin_slot import SLOT_MARK, has_gloss, slot_info


_TK_RES_HEADER = re.compile(r"^resourceoilskinmasktk([0-9a-f]{16})(\d*)$", re.I)
_SLOT_BEGIN_CALL = re.compile(r"^(?:pre\s+|post\s+)?run\s*=\s*commandlistoilskinslottk[0-9a-f]{16}begin$", re.I)
_UTILITY_INIS = {"katmatcapfx.ini", "oilskin_catalog.ini", "oilskin_compat.ini", "oilskin_ui.ini"}


@dataclass
class MaskOptPlan:
    rel_name: str
    path: Path
    old_bytes_raw: bytes
    new_bytes_raw: bytes
    old_format: str
    new_format: str
    old_width: int
    old_height: int
    new_width: int
    new_height: int
    changed: bool
    shared_outside_oilskin: bool = False

    @property
    def old_size_bytes(self) -> int:
        return len(self.old_bytes_raw)

    @property
    def new_size_bytes(self) -> int:
        return len(self.new_bytes_raw)


@dataclass
class OptItem:
    mod_root: Path
    ini: Path
    display_name: str
    status: str  # "optimizable" | "dds_only" | "already_optimized" | "manual_protected" | "modified_protected"
    old_ini_bytes: bytes
    new_ini_bytes: bytes
    old_mask_hooks: int = 0
    new_mask_hooks: int = 0
    old_slot_hooks: int = 0
    new_slot_hooks: int = 0
    has_slot: bool = False
    has_normal: bool = False
    receipt_kind: str = "none"
    mask_plans: list[MaskOptPlan] = field(default_factory=list)
    note: str = ""

    @property
    def will_change_ini(self) -> bool:
        return self.new_ini_bytes != self.old_ini_bytes

    @property
    def will_change_dds(self) -> bool:
        return any(m.changed and not m.shared_outside_oilskin for m in self.mask_plans)

    @property
    def can_optimize(self) -> bool:
        return self.status in ("optimizable", "dds_only") and (self.will_change_ini or self.will_change_dds)

    @property
    def old_dds_bytes(self) -> int:
        return sum(m.old_size_bytes for m in self.mask_plans)

    @property
    def new_dds_bytes(self) -> int:
        return sum(m.old_size_bytes if m.shared_outside_oilskin else m.new_size_bytes for m in self.mask_plans)

    @property
    def saved_dds_bytes(self) -> int:
        return max(0, self.old_dds_bytes - self.new_dds_bytes)


@dataclass
class OptResult:
    ini: Path
    changed: bool
    ini_changed: bool
    dds_changed: list[Path]
    backup_ini: Path | None
    saved_bytes: int


def _encode_json(record: dict) -> bytes:
    return (json.dumps(record, indent=2) + "\n").encode("utf-8")


def _count_hooks(codes: list[str]) -> tuple[int, int]:
    m_cnt = sum(1 for _ in _hook_begins(codes))
    s_cnt = sum(1 for c in codes if _SLOT_BEGIN_CALL.fullmatch(c))
    return m_cnt, s_cnt


def _find_tk_mask_resources(lines: list[str]) -> list[str]:
    """Fallback mask resource finder even if the 'v3 begin' comment line was deleted."""
    names = block_masks("".join(lines).encode("utf-8", errors="ignore")) if any(l.strip().startswith(MARK) for l in lines) else []
    if names:
        return names
    found = []
    codes = [_code(l) for l in lines]
    for i, code in enumerate(codes):
        h = HEADER.fullmatch(code)
        if h and _TK_RES_HEADER.fullmatch(h[1].strip()):
            for j in range(i + 1, min(i + 5, len(codes))):
                if HEADER.fullmatch(codes[j]):
                    break
                val = _BLOCK_MASK.fullmatch(codes[j])
                if val:
                    found.append(val[1].strip())
                    break
    return found


def _count_filename_refs(codes: list[str], rel_name: str) -> int:
    norm_target = rel_name.replace("/", "\\").casefold()
    cnt = 0
    for code in codes:
        val = _BLOCK_MASK.fullmatch(code)
        if val and val[1].strip().replace("/", "\\").casefold() == norm_target:
            cnt += 1
    return cnt


def _plan_masks(ini: Path, codes: list[str], rel_names: list[str], max_dim: int) -> list[MaskOptPlan]:
    plans = []
    seen = set()
    for rel in rel_names:
        key = rel.replace("/", "\\").casefold()
        if key in seen:
            continue
        seen.add(key)
        dds_path = (ini.parent / rel.replace("\\", "/")).resolve()
        if not dds_path.is_file() or dds_path.is_symlink() or not dds_path.is_relative_to(ini.parent.resolve()):
            continue
        raw_dds = dds_path.read_bytes()
        shared = _count_filename_refs(codes, rel) > 1
        try:
            opt_bytes, meta = optimize_mask_bytes(raw_dds, max_dim=max_dim)
        except Exception:
            continue
        plans.append(MaskOptPlan(
            rel_name=rel,
            path=dds_path,
            old_bytes_raw=raw_dds,
            new_bytes_raw=raw_dds if shared else opt_bytes,
            old_format=meta["old_format"],
            new_format=meta["old_format"] if shared else meta["new_format"],
            old_width=meta["old_width"],
            old_height=meta["old_height"],
            new_width=meta["old_width"] if shared else meta["new_width"],
            new_height=meta["old_height"] if shared else meta["new_height"],
            changed=(not shared and meta["changed"]),
            shared_outside_oilskin=shared,
        ))
    return plans


def _detect_receipt_kind(ini: Path, raw: bytes) -> str:
    state_p = _sidecar(ini, STATE_SUFFIX)
    norm_p = _sidecar(ini, NORMAL_SUFFIX)
    parts = []
    if _regular(state_p):
        try:
            st = _record(state_p, "install")
            parts.append("mask_exact" if st and _digest(raw) == st["after"] else "mask_edited")
        except ValueError:
            parts.append("mask_invalid")
    if _regular(norm_p):
        try:
            ns = _normal_record(ini)
            parts.append("normal_exact" if ns and _normal_active(ns, raw) else "normal_edited")
        except ValueError:
            parts.append("normal_invalid")
    return "+".join(parts) if parts else "none"


def inspect_ini_for_optimization(ini: Path, *, scan_root: Path | None = None, max_dim: int = 2048) -> OptItem | None:
    """Inspect one INI file. Returns None if this INI has no OilSkin connection at all."""
    ini = _resolve_existing(ini)
    base = _resolve_existing(scan_root) if scan_root else ini.parent
    raw = ini.read_bytes()
    try:
        _, _, text = _decode(raw)
    except ValueError:
        return None
    lines = _lines(text)
    codes = [_code(l) for l in lines]
    has_tk_mark = any(l.strip().startswith(MARK) for l in lines)
    has_slot_mark = any(l.strip().startswith(SLOT_MARK) for l in lines)
    has_tk_res = any((h := HEADER.fullmatch(c)) and _TK_RES_HEADER.fullmatch(h[1].strip()) for c in codes)
    gloss = has_gloss(raw)
    has_normal = "$skin_detail_normal" in text.casefold()
    if not (gloss or has_tk_mark or has_slot_mark or has_tk_res):
        return None

    rel_display = str(ini.relative_to(base)) if ini.is_relative_to(base) and base != ini.parent else f"{ini.parent.name}\\{ini.name}"
    old_m, old_s = _count_hooks(codes)
    try:
        has_slot_ok = slot_info(raw) is not None
    except ValueError:
        has_slot_ok = has_slot_mark
    rcpt = _detect_receipt_kind(ini, raw)

    # Pure manual OilSkin without any toolkit mask resource
    if not has_tk_mark and not has_tk_res:
        return OptItem(
            mod_root=base,
            ini=ini,
            display_name=rel_display,
            status="manual_protected",
            old_ini_bytes=raw,
            new_ini_bytes=raw,
            old_mask_hooks=old_m,
            new_mask_hooks=old_m,
            old_slot_hooks=old_s,
            new_slot_hooks=old_s,
            has_slot=has_slot_ok,
            has_normal=has_normal,
            receipt_kind=rcpt,
        )

    mask_names = _find_tk_mask_resources(lines)
    m_plans = _plan_masks(ini, codes, mask_names, max_dim=max_dim)
    any_dds_change = any(m.changed and not m.shared_outside_oilskin for m in m_plans)

    try:
        proposed = repack_hooks(raw)
        _, _, p_text = _decode(proposed)
        new_m, new_s = _count_hooks([_code(l) for l in _lines(p_text)])
        ini_changed = proposed != raw
        if ini_changed or any_dds_change:
            status = "optimizable" if ini_changed else "dds_only"
        else:
            status = "already_optimized"
        return OptItem(
            mod_root=base,
            ini=ini,
            display_name=rel_display,
            status=status,
            old_ini_bytes=raw,
            new_ini_bytes=proposed,
            old_mask_hooks=old_m,
            new_mask_hooks=new_m,
            old_slot_hooks=old_s,
            new_slot_hooks=new_s,
            has_slot=has_slot_ok,
            has_normal=has_normal,
            receipt_kind=rcpt,
            mask_plans=m_plans,
        )
    except ValueError:
        # Modified or custom-bucketed block (e.g., missing 'v3 begin' marker after custom refactoring)
        status = "dds_only" if any_dds_change else ("already_optimized" if old_m <= 1 and m_plans else "modified_protected")
        return OptItem(
            mod_root=base,
            ini=ini,
            display_name=rel_display,
            status=status,
            old_ini_bytes=raw,
            new_ini_bytes=raw,
            old_mask_hooks=old_m,
            new_mask_hooks=old_m,
            old_slot_hooks=old_s,
            new_slot_hooks=old_s,
            has_slot=has_slot_ok,
            has_normal=has_normal,
            receipt_kind=rcpt,
            mask_plans=m_plans,
        )


def scan_mods_for_optimization(root: Path, *, max_dim: int = 2048) -> list[OptItem]:
    """Scan all active INIs under root (a single mod folder or the whole Mods folder)."""
    root = _resolve_existing(root)
    if root.is_file():
        item = inspect_ini_for_optimization(root, scan_root=root.parent, max_dim=max_dim)
        return [item] if item is not None else []

    items = []
    for ini in mod_files(root):
        rel_parts = ini.relative_to(root).parts
        if ini.name.casefold() in _UTILITY_INIS:
            continue
        if rel_parts and (rel_parts[0].casefold() == "zzz-mod-fixer-source-code"
                          or rel_parts[0].casefold().startswith("oilskin_mask_toolkit")):
            continue
        item = inspect_ini_for_optimization(ini, scan_root=root, max_dim=max_dim)
        if item is not None:
            items.append(item)
    return items


def _ensure_ini_backup_in_mod(ini: Path, current_bytes: bytes) -> Path:
    """Create <name>.bak-YYYYMMDD-HHMM inside ini.parent (or reuse an identical existing .bak)."""
    for existing in sorted(ini.parent.glob(ini.name + ".*bak*")):
        if existing.is_file() and not existing.is_symlink():
            try:
                if existing.read_bytes() == current_bytes:
                    return existing
            except OSError:
                continue
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    candidate = ini.with_name(f"{ini.name}.bak-{stamp}")
    seq = 1
    while candidate.exists():
        candidate = ini.with_name(f"{ini.name}.bak-{stamp}-{seq}")
        seq += 1
    _write(candidate, current_bytes)
    return candidate


def _update_sidecars_after_upgrade(ini: Path, old_ini: bytes, new_ini: bytes, dds_hashes: dict[str, str]):
    """Keep .oilskin-mask.json, .oilskin-normal.json and .oilskin-refs.json consistent so --undo works."""
    for rel_posix, new_hash in dds_hashes.items():
        dds_p = ini.parent / rel_posix
        refs_p = _sidecar(dds_p, REFS_SUFFIX)
        if _regular(refs_p):
            try:
                refs = _record(refs_p, "mask")
                if refs is not None:
                    refs = dict(refs, mask_hash=new_hash)
                    _write(refs_p, _encode_json(refs), replace=True)
            except ValueError:
                pass

    state_p = _sidecar(ini, STATE_SUFFIX)
    norm_p = _sidecar(ini, NORMAL_SUFFIX)
    mask_state = None
    norm_state = None
    if _regular(state_p):
        try:
            mask_state = _record(state_p, "install")
        except ValueError:
            mask_state = None
    if _regular(norm_p):
        try:
            norm_state = _normal_record(ini)
        except ValueError:
            norm_state = None

    def _remap_hash_dict(mapping: dict) -> dict:
        out = dict(mapping)
        for k in list(out):
            norm_k = Path(k.replace("\\", "/")).as_posix().casefold()
            for rel_posix, nh in dds_hashes.items():
                if rel_posix.casefold() == norm_k:
                    out[k] = nh
        return out

    # Two-layer install: mask record underneath normal record
    if mask_state is not None and norm_state is not None:
        if _normal_active(norm_state, old_ini) and mask_state["after"] == norm_state["before"]:
            base_old = b64decode(norm_state["original"], validate=True)
            try:
                base_new = repack_hooks(base_old) if new_ini != old_ini else base_old
            except ValueError:
                base_new = base_old
            upd_mask = dict(mask_state, after=_digest(base_new))
            m_rel = Path(upd_mask["mask"].replace("\\", "/")).as_posix().casefold()
            for rp, nh in dds_hashes.items():
                if rp.casefold() == m_rel:
                    upd_mask["mask_hash"] = nh
            if "extra" in upd_mask:
                upd_mask["extra"] = _remap_hash_dict(upd_mask["extra"])
            _write(state_p, _encode_json(upd_mask), replace=True)

            upd_norm = dict(
                norm_state,
                original=b64encode(base_new).decode("ascii"),
                before=_digest(base_new),
                after=_digest(new_ini),
                files=_remap_hash_dict(norm_state["files"]),
            )
            if "rebind_hash" in upd_norm:
                rh = _normal_rebind_hash(new_ini)
                if rh:
                    upd_norm["rebind_hash"] = rh
            _write(norm_p, _encode_json(upd_norm), replace=True)
        return

    if mask_state is not None and _digest(old_ini) == mask_state["after"]:
        upd_mask = dict(mask_state, after=_digest(new_ini))
        m_rel = Path(upd_mask["mask"].replace("\\", "/")).as_posix().casefold()
        for rp, nh in dds_hashes.items():
            if rp.casefold() == m_rel:
                upd_mask["mask_hash"] = nh
        if "extra" in upd_mask:
            upd_mask["extra"] = _remap_hash_dict(upd_mask["extra"])
        _write(state_p, _encode_json(upd_mask), replace=True)

    if norm_state is not None and _normal_active(norm_state, old_ini):
        upd_norm = dict(norm_state, after=_digest(new_ini), files=_remap_hash_dict(norm_state["files"]))
        if "rebind_hash" in upd_norm:
            rh = _normal_rebind_hash(new_ini)
            if rh:
                upd_norm["rebind_hash"] = rh
        _write(norm_p, _encode_json(upd_norm), replace=True)


def apply_optimization(item: OptItem, *, backup_ini_in_mod: bool = True) -> OptResult:
    """Apply the previewed INI hook coalescing and/or BC4 mask DDS optimization atomically."""
    ini = item.ini
    if not item.can_optimize:
        return OptResult(ini=ini, changed=False, ini_changed=False, dds_changed=[], backup_ini=None, saved_bytes=0)

    dds_targets = [m for m in item.mask_plans if m.changed and not m.shared_outside_oilskin]
    lock_paths = [m.path for m in dds_targets]
    with _lock(ini), _lock_outputs(lock_paths):
        if ini.read_bytes() != item.old_ini_bytes:
            raise ValueError(f"File changed before replacement: {ini}")
        for m in dds_targets:
            if not m.path.is_file() or m.path.read_bytes() != m.old_bytes_raw:
                raise ValueError(f"Source changed since preview. Review the patch again: {m.path}")

        backup_path = None
        if backup_ini_in_mod:
            backup_path = _ensure_ini_backup_in_mod(ini, item.old_ini_bytes)

        dds_hashes = {}
        written_dds = []
        for m in dds_targets:
            _write(m.path, m.new_bytes_raw, replace=True, expected=m.old_bytes_raw)
            rel_posix = m.path.relative_to(ini.parent.resolve()).as_posix()
            dds_hashes[rel_posix] = _digest(m.new_bytes_raw)
            written_dds.append(m.path)

        if item.will_change_ini:
            _write(ini, item.new_ini_bytes, replace=True, expected=item.old_ini_bytes)

        _update_sidecars_after_upgrade(ini, item.old_ini_bytes, item.new_ini_bytes, dds_hashes)

    return OptResult(
        ini=ini,
        changed=True,
        ini_changed=item.will_change_ini,
        dds_changed=written_dds,
        backup_ini=backup_path,
        saved_bytes=item.saved_dds_bytes,
    )


def _mb(n_bytes: int) -> str:
    return f"{n_bytes / 1048576:.1f} MB"


def describe_hook_change(item: OptItem) -> str:
    if item.status == "manual_protected":
        return tr("수동 연결 (원본 유지)")
    if item.status == "modified_protected":
        return tr("수동 수정 감지 (보호)")
    if not item.will_change_ini:
        return tr("유지 ({count}쌍)", count=item.old_mask_hooks)
    return tr("마스크 {old_m}→{new_m}쌍 · 슬롯 {old_s}→{new_s}",
              old_m=item.old_mask_hooks, new_m=item.new_mask_hooks,
              old_s=item.old_slot_hooks, new_s=item.new_slot_hooks)


def describe_dds_change(item: OptItem) -> str:
    if not item.mask_plans:
        return "—"
    if not item.will_change_dds:
        m = item.mask_plans[0]
        return tr("유지 ({w}×{h} {fmt}, {mb})", w=m.old_width, h=m.old_height,
                  fmt=m.old_format, mb=_mb(item.old_dds_bytes))
    m = item.mask_plans[0]
    return tr("{ow}×{oh} {ofmt} ({omb}) → {nw}×{nh} BC4 ({nmb})",
              ow=m.old_width, oh=m.old_height, ofmt=m.old_format.replace("_UNORM_SRGB", ""),
              omb=_mb(item.old_dds_bytes), nw=m.new_width, nh=m.new_height, nmb=_mb(item.new_dds_bytes))


def describe_status(item: OptItem) -> str:
    labels = {
        "optimizable": "최적화 예정 (INI+DDS)" if item.will_change_dds else "최적화 예정 (INI 병합)",
        "dds_only": "최적화 예정 (DDS만)",
        "already_optimized": "이미 최적 상태",
        "manual_protected": "수동 연결 (FX 가속 적용)",
        "modified_protected": "수동 수정됨 (건너뜀)",
    }
    return tr(labels.get(item.status, "이미 최적 상태"))


def format_optimization_table(items: list[OptItem]) -> str:
    """Human-readable table summarizing every scanned OilSkin mod and what will change."""
    if not items:
        return tr("연결된 OilSkin 모드를 찾지 못했습니다.")
    rows = []
    headers = (tr("캐릭터 / 모드 INI"), tr("INI 훅 변경 예정"), tr("마스크 DDS 변경 예정"), tr("보존 항목"), tr("상태 판정"))
    for it in items:
        kept = []
        if it.has_slot:
            kept.append(tr("슬롯"))
        if it.has_normal:
            kept.append(tr("잔결"))
        kept_str = "+".join(kept) if kept else "—"
        rows.append((it.display_name, describe_hook_change(it), describe_dds_change(it), kept_str, describe_status(it)))

    widths = [max(len(h), *(len(r[c]) for r in rows)) for c, h in enumerate(headers)]
    sep = " | "
    out = [sep.join(h.ljust(widths[c]) for c, h in enumerate(headers)),
           "-+-".join("-" * w for w in widths)]
    for r in rows:
        out.append(sep.join(r[c].ljust(widths[c]) for c in range(len(headers))))

    targets = [it for it in items if it.can_optimize]
    saved = sum(it.saved_dds_bytes for it in targets)
    old_h = sum(it.old_mask_hooks for it in targets)
    new_h = sum(it.new_mask_hooks for it in targets)
    out.append("")
    out.append(tr("점검 요약: 전체 {total}개 중 최적화 대상 {opt}개 · 훅 {old_h}→{new_h}쌍 · 마스크 VRAM 절감 {saved}",
                  total=len(items), opt=len(targets), old_h=old_h, new_h=new_h, saved=_mb(saved)))
    return "\n".join(out)

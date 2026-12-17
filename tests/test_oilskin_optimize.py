# -*- coding: utf-8-sig -*-
"""Tests for OilSkin v3.4 span coalescing, slot hoisting, BC4 mask encoding, and real-world mod migration."""
import hashlib
import json
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLKIT = Path(__file__).resolve().parent.parent
SOURCE = TOOLKIT / "Source"
sys.path.insert(0, str(SOURCE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from PIL import Image

from test_oilskin_toolkit import cli, make_mod
from oilskin_ini_patch import hooked_lines, hooked_masks, plan_ini
from oilskin_mask_dds import dds_bytes, dds_bytes_bc4, optimize_mask_bytes, read_coverage
from oilskin_unpatch import strip_hooks
import oilskin_optimize as opt


def _legacy_per_draw_patch(ini_bytes: bytes, token: str = "AABBCCDDEEFF0011", char_id: int = 123456,
                           mask_name: str = "OilSkin_Body_Mask.dds", with_slot: bool = True,
                           hook_draw_indices=(0, 1, 2)) -> bytes:
    """Simulate a v3.2/v3.3 toolkit INI where every hooked drawindexed was wrapped individually."""
    text = ini_bytes.decode("utf-8")
    lines = text.splitlines(keepends=True)
    nl = "\r\n" if "\r\n" in text else "\n"
    out = []
    draw_idx = 0
    inserted_const = False
    for line in lines:
        stripped = line.strip()
        if with_slot and stripped.lower() == "[constants]" and not inserted_const:
            out.append(line)
            out.append(f"global persist $oilskin_style_tk{token} = -1{nl}")
            out.append(f"global persist $oilskin_strength_tk{token} = -1{nl}")
            inserted_const = True
            continue
        if stripped.lower().startswith("drawindexed"):
            if draw_idx in hook_draw_indices:
                ind = line[:len(line) - len(line.lstrip(" \t"))]
                if with_slot:
                    out.append(f"{ind}run = CommandListOilSkinSlotTK{token}Begin{nl}")
                out.append(f"{ind}run = CommandListOilSkinMaskTK{token}Begin{nl}")
                out.append(line if line.endswith(("\r", "\n")) else line + nl)
                out.append(f"{ind}run = CommandListOilSkinMaskTK{token}End{nl}")
                if with_slot:
                    out.append(f"{ind}run = CommandListOilSkinSlotTK{token}End{nl}")
            else:
                out.append(line)
            draw_idx += 1
        else:
            out.append(line)
    if not out[-1].endswith(("\r", "\n")):
        out.append(nl)
    out.append(nl)
    out.append(f"; OilSkinMaskToolkit v3 begin {token}{nl}")
    out.append(f"[ResourceOilSkinMaskTK{token}]{nl}filename = {mask_name}{nl}{nl}")
    out.append(f"[CommandListOilSkinMaskTK{token}Begin]{nl}")
    out.append(f"if $\\KatFXMatcap\\oilSkin != 0 && $\\KatFXMatcap\\oilStrength > 0{nl}")
    out.append(f"    ps-t126 = ResourceOilSkinMaskTK{token}{nl}")
    out.append(f"    run = CommandList\\KatFXMatcap\\OilSkinMasked{nl}endif{nl}{nl}")
    out.append(f"[CommandListOilSkinMaskTK{token}End]{nl}")
    out.append(f"if $\\KatFXMatcap\\oilSkin != 0 && $\\KatFXMatcap\\oilStrength > 0{nl}")
    out.append(f"    run = CommandList\\KatFXMatcap\\Clear{nl}endif{nl}")
    out.append(f"; OilSkinMaskToolkit v3 end {token}{nl}")
    if with_slot:
        out.append(nl)
        out.append(f"; OilSkinMaskToolkit slot begin {token}{nl}")
        if not inserted_const:
            out.append(f"[Constants]{nl}global persist $oilskin_style_tk{token} = -1{nl}")
            out.append(f"global persist $oilskin_strength_tk{token} = -1{nl}{nl}")
        out.append(f"[ResourceOilSkinNameTK{token}]{nl}filename = OilSkin_Name_{token[:8]}.dds{nl}{nl}")
        out.append(f"[CommandListOilSkinSlotTK{token}Begin]{nl}")
        out.append(f"$\\KatFXMatcap\\char_id = {char_id}{nl}")
        out.append(f"$\\KatFXMatcap\\char_style = $oilskin_style_tk{token}{nl}")
        out.append(f"$\\KatFXMatcap\\char_strength = $oilskin_strength_tk{token}{nl}")
        out.append(f"Resource\\KatOilUI\\CharName = ref ResourceOilSkinNameTK{token}{nl}")
        out.append(f"run = CommandList\\KatFXMatcap\\Character{nl}")
        out.append(f"$oilskin_style_tk{token} = $\\KatFXMatcap\\char_style{nl}")
        out.append(f"$oilskin_strength_tk{token} = $\\KatFXMatcap\\char_strength{nl}{nl}")
        out.append(f"[CommandListOilSkinSlotTK{token}End]{nl}")
        out.append(f"run = CommandList\\KatFXMatcap\\CharacterEnd{nl}")
        out.append(f"; OilSkinMaskToolkit slot end {token}{nl}")
    return "".join(out).encode("utf-8")


class BC4MaskEncodingTests(unittest.TestCase):
    def test_binary_and_soft_gradient_bc4_roundtrip_without_gamma_distortion(self):
        # 1) Binary mask: 0 and 255 must survive with 0 error
        arr = np.zeros((64, 128), dtype=np.uint8)
        arr[:, 64:] = 255
        bc4 = dds_bytes_bc4(Image.fromarray(arr, "L"))
        self.assertEqual(bc4[:4], b"DDS ")
        fmt = struct.unpack_from("<I", bc4, 128)[0]
        self.assertEqual(fmt, 80)  # DXGI_FORMAT_BC4_UNORM
        bc7 = dds_bytes(Image.fromarray(arr, "L"))
        self.assertLess(len(bc4), len(bc7) * 0.55)
        recovered = np.asarray(read_coverage(bc4))
        np.testing.assert_array_equal(recovered, arr)

        # 2) Soft 183-level gradient (like Phoenix OrcaScarlett): direct BC4 and BC7_SRGB->BC4 migration
        grad = np.tile(np.linspace(0, 255, 128, dtype=np.uint8), (64, 1))
        direct_bc4 = dds_bytes_bc4(Image.fromarray(grad, "L"))
        rec_direct = np.asarray(read_coverage(direct_bc4))
        self.assertLessEqual(int(np.max(np.abs(rec_direct.astype(int) - grad.astype(int)))), 1)

        bc7_soft = dds_bytes(Image.fromarray(grad, "L"))
        rec_bc7 = np.asarray(read_coverage(bc7_soft))
        opt_bc4, meta = optimize_mask_bytes(bc7_soft, max_dim=2048)
        self.assertEqual(meta["new_format"], "BC4_UNORM")
        rec_soft = np.asarray(read_coverage(opt_bc4))
        migration_drift = int(np.max(np.abs(rec_soft.astype(int) - rec_bc7.astype(int))))
        self.assertLessEqual(migration_drift, 1)
        max_diff = int(np.max(np.abs(rec_soft.astype(int) - grad.astype(int))))
        self.assertLessEqual(max_diff, 3)

    def test_non_power_of_two_and_rectangular_downscale_keeps_aspect_and_div4(self):
        # Roxy 8448x8448 & Qingyi/Yuzuha 4096x2048 simulation (scaled down 4x for fast test: 2112x2112 -> max 512, 1024x512 -> max 512)
        non_pow2 = Image.new("L", (2112, 2112), 255)
        raw_bc7 = dds_bytes(non_pow2)
        out_dds, info = optimize_mask_bytes(raw_bc7, max_dim=512)
        self.assertEqual((info["new_width"], info["new_height"]), (512, 512))
        self.assertEqual(info["new_width"] % 4, 0)

        rect = Image.new("L", (1024, 512), 255)
        rect_bc7 = dds_bytes(rect)
        out_rect, rinfo = optimize_mask_bytes(rect_bc7, max_dim=512)
        self.assertEqual((rinfo["new_width"], rinfo["new_height"]), (512, 256))
        rec_rect = read_coverage(out_rect)
        self.assertEqual(rec_rect.size, (512, 256))


class SpanCoalescingAndSafetyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_coalesces_consecutive_skin_branches_and_hoists_slot(self):
        # Like SigridSummer1 / Belle: consecutive if..endif blocks all drawing skin
        mod = self.tmp / "sigrid_like"
        ini = make_mod(mod)
        ini_text = """[Constants]
global $a = 0
global $b = 0

[TextureOverrideBodyA]
hash = abcd1234
ib = ResourceBodyAIB
ps-t0 = ResourceBodyDiffuse
drawindexed = 120, 0, 0
if $a == 1
    drawindexed = 120, 120, 0
endif
if $b == 1
    drawindexed = 120, 240, 0
else
    drawindexed = 120, 360, 0
endif
; Unselected cloth draw at the end
drawindexed = 120, 480, 0

[ResourceBodyAIB]
type = Buffer
format = DXGI_FORMAT_R32_UINT
filename = BodyA.ib
[ResourceBodyDiffuse]
filename = BodyDiffuse.dds
"""
        ini.write_text(ini_text, encoding="utf-8")
        from oilskin_mod_install import selected_draws
        draws = selected_draws(mod, ini, [1, 2, 3, 4])
        patched = plan_ini(ini, ini.read_bytes(), draws, "OilSkin_Body_Mask.dds", mod_root=mod, slot=777)
        ptxt = patched.decode("utf-8")
        # All 4 skin draws should be covered by ONE Mask Begin/End pair and ONE Slot Begin/End pair!
        self.assertEqual(ptxt.count("run = CommandListOilSkinMaskTK"), 2)  # 1 Begin + 1 End
        self.assertEqual(ptxt.count("run = CommandListOilSkinSlotTK"), 2)  # 1 Begin + 1 End
        # Unselected draw 5 (480) MUST be outside MaskEnd!
        end_pos = ptxt.index("End\n") if "End\n" in ptxt else ptxt.index("End\r\n")
        cloth_pos = ptxt.index("drawindexed = 120, 480, 0")
        self.assertLess(end_pos, cloth_pos)
        # hooked_lines and strip_hooks must recognize all 4 draws and round-trip 100%
        self.assertEqual(len(hooked_lines(patched)), 4)
        self.assertEqual(strip_hooks(patched, ini.read_bytes()), ini.read_bytes())

    def test_mixed_if_else_branch_never_leaks_oilskin_to_unselected_arm(self):
        # if $bare == 1 -> skin (selected), else -> stocking (NOT selected)
        mod = self.tmp / "mixed_branch"
        ini = make_mod(mod)
        ini_text = """[Constants]
global $bare = 1
[TextureOverrideBodyA]
hash = abcd1234
ib = ResourceBodyAIB
ps-t0 = ResourceBodyDiffuse
if $bare == 1
    drawindexed = 300, 0, 0
else
    drawindexed = 300, 300, 0
endif
[ResourceBodyAIB]
type = Buffer
format = DXGI_FORMAT_R32_UINT
filename = BodyA.ib
[ResourceBodyDiffuse]
filename = BodyDiffuse.dds
"""
        ini.write_text(ini_text, encoding="utf-8")
        from oilskin_mod_install import selected_draws
        draws = selected_draws(mod, ini, [1])  # only arm 1 selected!
        patched = plan_ini(ini, ini.read_bytes(), draws, "OilSkin_Body_Mask.dds", mod_root=mod, slot=888)
        ptxt = patched.decode("utf-8")
        else_pos = ptxt.index("else")
        mask_end_pos = ptxt.index("MaskTK")
        # MaskEnd MUST appear BEFORE 'else' so the stocking arm never receives OilSkin!
        last_mask_call_before_defs = ptxt[:ptxt.index("; OilSkinMaskToolkit v3 begin")].rindex("CommandListOilSkinMaskTK")
        self.assertLess(last_mask_call_before_defs, else_pos)


class MigrationAndBatchPreviewTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_upgrade_legacy_mod_with_receipt_preserves_undo_and_creates_only_ini_backup(self):
        mod = self.tmp / "char_a"
        ini = make_mod(mod)
        pure_original = ini.read_bytes()
        # Install first, then replace INI with legacy 3-hook per-draw version and update receipt to simulate v3.3 install
        mask_img = Image.new("L", (256, 256), 255)
        legacy_dds = dds_bytes(mask_img)
        (mod / "OilSkin_Body_Mask.dds").write_bytes(legacy_dds)
        from oilskin_slot import name_picture
        pic = name_picture("CharA")
        token = "AABBCCDDEEFF0011"
        (mod / f"OilSkin_Name_{token[:8]}.dds").write_bytes(pic)
        legacy_ini = _legacy_per_draw_patch(pure_original, token=token, char_id=424242)
        ini.write_bytes(legacy_ini)
        (mod / "Body.ini.pre-oilskin-mask.bak").write_bytes(pure_original)
        state = {
            "version": 1,
            "kind": "install",
            "mask": "OilSkin_Body_Mask.dds",
            "mask_hash": hashlib.sha256(legacy_dds).hexdigest(),
            "before": hashlib.sha256(pure_original).hexdigest(),
            "after": hashlib.sha256(legacy_ini).hexdigest(),
            "extra": {f"OilSkin_Name_{token[:8]}.dds": hashlib.sha256(pic).hexdigest()},
        }
        (mod / "Body.ini.oilskin-mask.json").write_text(json.dumps(state), encoding="utf-8")
        refs = {"version": 1, "kind": "mask", "mask_hash": state["mask_hash"], "created": True, "users": ["body.ini"]}
        (mod / "OilSkin_Body_Mask.dds.oilskin-refs.json").write_text(json.dumps(refs), encoding="utf-8")
        pic_refs = {"version": 1, "kind": "mask", "mask_hash": hashlib.sha256(pic).hexdigest(), "created": True, "users": ["body.ini"]}
        (mod / f"OilSkin_Name_{token[:8]}.dds.oilskin-refs.json").write_text(json.dumps(pic_refs), encoding="utf-8")

        # 1) Dry-run scan table check
        items = opt.scan_mods_for_optimization(self.tmp)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertTrue(item.can_optimize)
        self.assertEqual(item.old_mask_hooks, 3)
        self.assertEqual(item.new_mask_hooks, 1)
        self.assertEqual(item.old_slot_hooks, 3)
        self.assertEqual(item.new_slot_hooks, 1)

        # 2) Apply upgrade: INI backup only (no .dds.bak!), BC4 DDS converted, token & char_id kept!
        res = opt.apply_optimization(item, backup_ini_in_mod=True)
        self.assertTrue(res.changed)
        dds_baks = list(mod.glob("*.dds.bak*"))
        self.assertEqual(dds_baks, [])
        ini_baks = [p for p in mod.glob("Body.ini.bak-*")]
        self.assertEqual(len(ini_baks), 1)
        self.assertEqual(ini_baks[0].read_bytes(), legacy_ini)
        new_dds = (mod / "OilSkin_Body_Mask.dds").read_bytes()
        self.assertEqual(struct.unpack_from("<I", new_dds, 128)[0], 80)  # BC4_UNORM
        new_txt = ini.read_text(encoding="utf-8")
        self.assertIn(f"$oilskin_style_tk{token}", new_txt)
        self.assertIn("424242", new_txt)

        # 3) Idempotency: running scan again reports already_optimized
        items2 = opt.scan_mods_for_optimization(self.tmp)
        self.assertFalse(items2[0].can_optimize)
        self.assertEqual(items2[0].status, "already_optimized")

        # 4) Exact --undo must still restore pure_original without UndoBlocked!
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), pure_original)
        self.assertFalse((mod / "OilSkin_Body_Mask.dds").exists())

    def test_upgrade_with_detail_normal_and_missing_begin_marker_safety(self):
        # Case A: Belle/Sigrid style detail-normal inside hooks without .oilskin-mask.json
        mod_n = self.tmp / "belle_like"
        ini_n = make_mod(mod_n)
        (mod_n / "OilSkin_Body_Mask.dds").write_bytes(dds_bytes(Image.new("L", (128, 128), 255)))
        token = "F67B3EAEDFD1D43F"
        (mod_n / f"OilSkin_Name_{token[:8]}.dds").write_bytes(b"DDS " + b"\0" * 124)
        base_patched = _legacy_per_draw_patch(ini_n.read_bytes(), token=token, char_id=5766955)
        # Inject detail-normal lines inside each MaskBegin..MaskEnd
        btxt = base_patched.decode("utf-8").replace(
            f"run = CommandListOilSkinMaskTK{token}Begin\r\n",
            f"run = CommandListOilSkinMaskTK{token}Begin\r\n$skin_detail_visible = 1\r\nif $skin_detail_normal == 1 && @ResourceBodyNormalMap\r\n    ps-t1 = ref ResourceOilSkinDetailNormal1111111111\r\nendif\r\n"
        )
        ini_n.write_bytes(btxt.encode("utf-8"))

        # Case B: Eldreda style broken marker (missing 'v3 begin', only 'v3 end' present, already 1 hook pair)
        mod_e = self.tmp / "eldreda_like"
        ini_e = make_mod(mod_e)
        (mod_e / "OilSkin_Body_Mask.dds").write_bytes(dds_bytes(Image.new("L", (256, 256), 255)))
        etxt = _legacy_per_draw_patch(ini_e.read_bytes(), token="4DAB9ADBECB0A1F0", hook_draw_indices=(0,)).decode("utf-8")
        etxt = etxt.replace("; OilSkinMaskToolkit v3 begin 4DAB9ADBECB0A1F0\r\n", "")
        ini_e.write_bytes(etxt.encode("utf-8"))

        items = {it.ini.parent.name: it for it in opt.scan_mods_for_optimization(self.tmp)}
        self.assertIn("belle_like", items)
        self.assertTrue(items["belle_like"].can_optimize)
        self.assertEqual(items["belle_like"].old_mask_hooks, 3)
        self.assertEqual(items["belle_like"].new_mask_hooks, 1)
        res_b = opt.apply_optimization(items["belle_like"], backup_ini_in_mod=True)
        self.assertTrue(res_b.changed)
        self.assertIn("$skin_detail_normal", ini_n.read_text(encoding="utf-8"))

        # Eldreda-like: INI hooks already 1 pair & missing begin marker -> INI protected, mask DDS still optimizable!
        self.assertIn("eldreda_like", items)
        self.assertTrue(items["eldreda_like"].can_optimize)
        self.assertFalse(items["eldreda_like"].will_change_ini)
        self.assertTrue(items["eldreda_like"].will_change_dds)
        res_e = opt.apply_optimization(items["eldreda_like"], backup_ini_in_mod=True)
        self.assertTrue(res_e.changed)
        self.assertEqual(ini_e.read_bytes(), etxt.encode("utf-8"))  # INI untouched!
        self.assertEqual(struct.unpack_from("<I", (mod_e / "OilSkin_Body_Mask.dds").read_bytes(), 128)[0], 80)  # DDS converted to BC4!

    def test_custom_conditional_wrapper_around_hook_calls_preserves_ini_and_optimizes_dds(self):
        # Case C: Robin-like manual guard where user wrapped Begin and End separately in `if $in_shadow_ps == 0`
        mod_r = self.tmp / "robin_like"
        ini_r = make_mod(mod_r)
        (mod_r / "OilSkin_Body_Mask.dds").write_bytes(dds_bytes(Image.new("L", (256, 256), 255)))
        token = "7C16C923C4F3AEA4"
        rtxt = _legacy_per_draw_patch(ini_r.read_bytes(), token=token, with_slot=False, hook_draw_indices=(0,)).decode("utf-8")
        rtxt = rtxt.replace(
            f"run = CommandListOilSkinMaskTK{token}Begin\r\n",
            f"if $in_shadow_ps == 0\r\n    run = CommandListOilSkinMaskTK{token}Begin\r\nendif\r\n",
        ).replace(
            f"run = CommandListOilSkinMaskTK{token}End\r\n",
            f"if $in_shadow_ps == 0\r\n    run = CommandListOilSkinMaskTK{token}End\r\nendif\r\n",
        )
        raw_robin = rtxt.encode("utf-8")
        ini_r.write_bytes(raw_robin)

        items = opt.scan_mods_for_optimization(mod_r)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.status, "dds_only")
        self.assertFalse(item.will_change_ini)
        self.assertTrue(item.will_change_dds)
        res = opt.apply_optimization(item, backup_ini_in_mod=True)
        self.assertTrue(res.changed)
        self.assertFalse(res.ini_changed)
        self.assertIsNotNone(res.backup_ini)
        self.assertEqual(ini_r.read_bytes(), raw_robin)
        self.assertEqual(struct.unpack_from("<I", (mod_r / "OilSkin_Body_Mask.dds").read_bytes(), 128)[0], 80)

    def test_half_res_bc4_mask_keeps_full_res_detail_normal_and_compressed_name_dds(self):
        mod_h = self.tmp / "half_res_mod"
        ini_h = make_mod(mod_h)
        # Upgrade test mod diffuse & normal to 512x512 so half-res downscales mask to 256x256 while normal stays 512x512
        rng = np.random.default_rng(7)
        Image.fromarray(rng.integers(0, 255, (512, 512, 4), dtype=np.uint8), "RGBA").save(mod_h / "BodyDiffuse.dds")
        Image.fromarray(np.full((512, 512, 4), (128, 128, 255, 255), np.uint8), "RGBA").save(mod_h / "BodyNormalMap.dds")

        code, out = cli(mod_h, "--ini", "Body.ini", "--draws", "1", "--grid", "2x2", "--cells", "1",
                        "--diffuse", "BodyDiffuse.dds", "--effect", "both", "--apply")
        self.assertEqual(code, 0, out)

        # 1) Mask DDS: half resolution (256x256) and BC4_UNORM (80)
        mask_raw = (mod_h / "OilSkin_Body_Mask.dds").read_bytes()
        mh, mw = struct.unpack_from("<II", mask_raw, 12)
        self.assertEqual((mw, mh), (256, 256))
        self.assertEqual(struct.unpack_from("<I", mask_raw, 128)[0], 80)

        # 2) Detail Normal DDS: MUST keep full original resolution (512x512) and BC7_UNORM (98)
        detail_files = list(mod_h.glob("OilSkin_DetailNormal*.dds"))
        self.assertEqual(len(detail_files), 1)
        det_raw = detail_files[0].read_bytes()
        dh, dw = struct.unpack_from("<II", det_raw, 12)
        self.assertEqual((dw, dh), (512, 512))
        self.assertEqual(struct.unpack_from("<I", det_raw, 128)[0], 98)

        # 3) Panel Name DDS: MUST be compressed DX10 BC7_UNORM (98) at 394x52 (not uncompressed BGRA)
        name_files = list(mod_h.glob("OilSkin_Name_*.dds"))
        self.assertEqual(len(name_files), 1)
        n_raw = name_files[0].read_bytes()
        nh, nw = struct.unpack_from("<II", n_raw, 12)
        self.assertEqual((nw, nh), (394, 52))
        self.assertEqual(n_raw[84:88], b"DX10")
        self.assertEqual(struct.unpack_from("<I", n_raw, 128)[0], 98)


if __name__ == "__main__":
    unittest.main()

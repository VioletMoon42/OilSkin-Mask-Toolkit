"""End-to-end checks for the OilSkin toolkit. Run:  python test_oilskin_toolkit.py <toolkit folder>

Builds throwaway mods in a temporary folder; never touches real mods.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLKIT = Path(os.environ.get("OILSKIN_TOOLKIT") or Path(__file__).resolve().parent.parent).resolve()
SOURCE = TOOLKIT / "Source" if (TOOLKIT / "Source").is_dir() else TOOLKIT
sys.path.insert(0, str(SOURCE))

import numpy as np
from PIL import Image

INI = """; test mod
{constants}[TextureOverrideBodyA]
hash = abcd1234
match_first_index = 0
ib = ResourceBodyAIB
ps-t0 = ResourceBodyDiffuse
ps-t1 = ResourceBodyNormalMap
; Body (300)
drawindexed = 300, 0, 0
if $swap == 1
    ; Arms (150)
    drawindexed = 150, 300, 0
else
    ; Legs (150)
    drawindexed = 150, 450, 0
endif

[ResourceBodyAIB]
type = Buffer
format = DXGI_FORMAT_R32_UINT
filename = BodyA.ib

[ResourceBodyDiffuse]
filename = BodyDiffuse.dds

[ResourceBodyNormalMap]
filename = BodyNormalMap.dds{tail}"""


def make_mod(root, *, constants=True, newline="\r\n", tail="\n", encoding="utf-8", bom=b"", comment=None):
    root.mkdir(parents=True, exist_ok=True)
    text = INI.format(constants="[Constants]\nglobal $swap = 0\n\n" if constants else "", tail=tail)
    if comment:
        text = text.replace("; Body (300)", f"; {comment} (300)")
    (root / "Body.ini").write_bytes(bom + text.replace("\n", newline).encode(encoding))
    (root / "BodyA.ib").write_bytes(np.arange(600, dtype="<u4").tobytes())
    rng = np.random.default_rng(1)
    Image.fromarray(rng.integers(0, 255, (64, 64, 4), dtype=np.uint8), "RGBA").save(root / "BodyDiffuse.dds")
    normal = np.full((64, 64, 4), (128, 128, 255, 255), np.uint8)
    Image.fromarray(normal, "RGBA").save(root / "BodyNormalMap.dds")
    return root / "Body.ini"


def cli(mod, *args, script="oilskin_mod_install.py"):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    run = subprocess.run([sys.executable, str(SOURCE / script), str(mod), *args],
                         capture_output=True, text=True, encoding="utf-8", env=env)
    return run.returncode, run.stdout + run.stderr


RECIPE = ("--grid", "2x2", "--cells", "1", "--diffuse", "BodyDiffuse.dds")


class ToolkitCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def install(self, mod, *extra, draws="1", recipe=RECIPE):
        code, out = cli(mod, "--ini", "Body.ini", "--draws", draws, *recipe, *extra, "--apply")
        self.assertEqual(code, 0, out)
        return out

    def leftovers(self, mod):
        return sorted(p.name for p in mod.iterdir() if "oilskin" in p.name.casefold() and not p.name.endswith(".bak"))


class ApplyUndo(ToolkitCase):
    def test_mask_round_trip_is_exact(self):
        for variant in (dict(), dict(newline="\n"), dict(tail=""), dict(constants=False),
                        dict(bom=b"\xef\xbb\xbf"), dict(encoding="utf-16-le", bom=b"\xff\xfe")):
            with self.subTest(variant):
                mod = self.tmp / ("m" + str(abs(hash(str(variant)))))
                ini = make_mod(mod, **variant)
                original = ini.read_bytes()
                self.install(mod)
                self.assertNotEqual(ini.read_bytes(), original)
                code, out = cli(mod, "--ini", "Body.ini", "--undo")
                self.assertEqual(code, 0, out)
                self.assertEqual(ini.read_bytes(), original)
                self.assertEqual(self.leftovers(mod), [])

    def test_effects_round_trip_is_exact(self):
        for effect in ("normal", "both"):
            for constants in (True, False):
                with self.subTest(effect=effect, constants=constants):
                    mod = self.tmp / f"{effect}{constants}"
                    ini = make_mod(mod, constants=constants)
                    original = ini.read_bytes()
                    self.install(mod, "--effect", effect)
                    code, out = cli(mod, "--ini", "Body.ini", "--undo")
                    self.assertEqual(code, 0, out)
                    self.assertEqual(ini.read_bytes(), original)
                    self.assertEqual(self.leftovers(mod), [])


def edit_like_a_user(data, newline=b"\r\n"):
    """A hash change, and a note at the end: edits that have nothing to do with OilSkin."""
    assert b"hash = abcd1234" in data
    return data.replace(b"hash = abcd1234", b"hash = 99999999") + b"; my note" + newline


class KeepEdits(ToolkitCase):
    def check(self, *effect, constants=True, tail="\n"):
        mod = self.tmp / "mod"
        ini = make_mod(mod, constants=constants, tail=tail)
        original = ini.read_bytes()
        self.install(mod, *effect)
        installed = ini.read_bytes()
        ini.write_bytes(edit_like_a_user(installed))
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 2, out)
        self.assertIn("--keep-edits", out)
        self.assertEqual(ini.read_bytes(), edit_like_a_user(installed), "a refused undo must not write")
        code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
        self.assertEqual(code, 0, out)
        expected = edit_like_a_user(original if tail else original + b"\r\n")
        self.assertEqual(ini.read_bytes(), expected)
        self.assertEqual(self.leftovers(mod), [])
        saved = mod / "Body.ini.before-oilskin-undo.bak"
        self.assertEqual(saved.read_bytes(), edit_like_a_user(installed))
        # The mod is usable again.
        self.install(mod, *effect)

    def test_mask(self):
        self.check()

    def test_mask_without_final_newline(self):
        self.check(tail="")

    def test_normal(self):
        self.check("--effect", "normal")

    def test_normal_without_constants(self):
        self.check("--effect", "normal", constants=False)

    def test_both(self):
        self.check("--effect", "both")

    def test_normal_over_mask_two_layers(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod)
        self.install(mod, "--effect", "normal")
        ini.write_bytes(edit_like_a_user(ini.read_bytes()))
        for _ in range(2):
            code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
            self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), edit_like_a_user(original))
        self.assertEqual(self.leftovers(mod), [])

    def test_changed_dds_is_kept(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod)
        mask = mod / "OilSkin_Body_Mask.dds"
        mask.write_bytes(mask.read_bytes()[:-1] + b"\x01")
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 2, out)
        code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original)
        self.assertTrue(mask.is_file(), "a DDS the user changed is never deleted")
        self.assertEqual(self.leftovers(mod), ["OilSkin_Body_Mask.dds"])

    def test_deleted_dds(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod)
        (mod / "OilSkin_Body_Mask.dds").unlink()
        code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original)
        self.assertEqual(self.leftovers(mod), [])

    def test_lines_already_removed_by_hand(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod)
        ini.write_bytes(original + b"; cleaned by hand\r\n")
        code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original + b"; cleaned by hand\r\n")
        self.assertEqual(self.leftovers(mod), [])

    def test_unclear_hooks_are_refused(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        self.install(mod)
        broken = ini.read_bytes().replace(b"; OilSkinMaskToolkit v3 end", b"; removed marker")
        ini.write_bytes(broken)
        code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
        self.assertEqual(code, 2, out)
        self.assertEqual(ini.read_bytes(), broken)


class StripProperty(ToolkitCase):
    def test_strip_returns_the_original_exactly(self):
        from oilskin_unpatch import strip_hooks
        variants = [dict(), dict(newline="\n"), dict(tail=""), dict(constants=False), dict(constants=False, tail=""),
                    dict(bom=b"\xef\xbb\xbf"), dict(encoding="utf-16-le", bom=b"\xff\xfe")]
        for number, variant in enumerate(variants):
            for effect in ("mask", "normal", "both"):
                with self.subTest(variant=variant, effect=effect):
                    mod = self.tmp / f"s{number}{effect}"
                    ini = make_mod(mod, **variant)
                    original = ini.read_bytes()
                    self.install(mod, "--effect", effect)
                    installed = ini.read_bytes()
                    self.assertNotEqual(installed, original)
                    self.assertEqual(strip_hooks(installed, original, normal=effect != "mask"), original)


class AddDraws(ToolkitCase):
    def test_more_draws_join_the_same_installation(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod, draws="1")
        first = ini.read_bytes()
        out = self.install(mod, "--mask", "OilSkin_Body_Mask.dds", draws="2", recipe=())
        self.assertIn("Installed more draws", out)
        second = ini.read_bytes()
        self.assertEqual(second.count(b"Begin\r\n"), 2)
        self.assertEqual(second.count(b"OilSkinMaskToolkit v3 begin"), 1)
        # Selecting a connected draw again changes nothing; a third joins the other arm of the toggle.
        self.install(mod, "--mask", "OilSkin_Body_Mask.dds", draws="1,2,3", recipe=())
        third = ini.read_bytes()
        self.assertEqual(third.count(b"Begin\r\n"), 3)
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original)
        self.assertEqual(self.leftovers(mod), [])
        self.assertNotEqual(first, second)

    def test_matches_selecting_all_at_once(self):
        a, b = self.tmp / "a", self.tmp / "b"
        make_mod(a), make_mod(b)
        self.install(a, draws="1,3")
        self.install(b, draws="3")
        self.install(b, "--mask", "OilSkin_Body_Mask.dds", draws="1", recipe=())
        self.assertEqual((a / "Body.ini").read_bytes(), (b / "Body.ini").read_bytes())

    def test_a_different_mask_is_still_refused(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        self.install(mod, draws="1")
        before = ini.read_bytes()
        code, out = cli(mod, "--ini", "Body.ini", "--draws", "2", "--grid", "2x2", "--cells", "2",
                        "--diffuse", "BodyDiffuse.dds", "--apply")
        self.assertEqual(code, 2, out)
        self.assertEqual(ini.read_bytes(), before)


class LegacyEncodings(ToolkitCase):
    SAMPLES = (("cp949", "바디 피부", "ko"), ("gb18030", "身体皮肤贴图", "zh"), ("gb18030", "身体皮肤卅厖", "zh"),
               ("cp932", "ボディの肌テクスチャ", "ko"), ("cp932", "ボディの肌テクスチャ", "zh"),
               ("cp932", "ボディ表示テクスチャ予", "ko"))

    def test_labels_and_install(self):
        import oilskin_i18n
        for encoding, label, language in self.SAMPLES:
            with self.subTest(encoding=encoding, label=label, language=language):
                mod = self.tmp / f"{encoding}{abs(hash(label + language))}"
                ini = make_mod(mod, encoding=encoding, comment=label)
                original = ini.read_bytes()
                config = self.tmp / ("cfg-" + language)
                (config / "OilSkinMaskToolkit").mkdir(parents=True, exist_ok=True)
                (config / "OilSkinMaskToolkit" / "language.txt").write_text(language + "\n", encoding="ascii")
                env = {"APPDATA" if os.name == "nt" else "XDG_CONFIG_HOME": str(config)}
                with mock.patch.dict(os.environ, env):
                    code, out = cli(mod, "--ini", "Body.ini", "--list")
                    self.assertEqual(code, 0, out)
                    self.assertIn(label, out)
                    self.install(mod)
                    self.assertTrue(ini.read_bytes().startswith(original[:200]))
                    code, out = cli(mod, "--ini", "Body.ini", "--undo")
                    self.assertEqual(code, 0, out)
                self.assertEqual(ini.read_bytes(), original)

    def test_line_numbers_ignore_legacy_control_bytes(self):
        from oilskin_ini_patch import _lines
        self.assertEqual(_lines("a\x85b\x0cc\r\nd\n\re"), ["a\x85b\x0cc\r\n", "d\n", "\r", "e"])
        self.assertEqual(_lines("a\r\n\r\nb", False), ["a", "", "b"])
        self.assertEqual(_lines(""), [])


class Labels(unittest.TestCase):
    # Fragments and inline two-language messages that are not looked up as whole labels.
    NOT_LABELS = ("게임용 BC7 DDS는", "모드에서 이미 사용 중인 키", "피부를 선택한 마스크가 필요", "에서 ", "를 복구했습니다.",
                  "에 보관했습니다.", "INI 또는 복구 파일이 달라졌습니다.", "\n광택 마스크", "툴킷 폴더 전체를 다시 받으세요.",
                  "바디", "피부", "한국어")

    def test_every_korean_label_has_english_and_chinese(self):
        import ast
        import re
        import oilskin_i18n as i18n
        hangul, field = re.compile("[가-힣]"), re.compile(r"\{[^}]*\}")
        inline = set()   # first arguments of _error(ko, en) in oilskin_normal carry their own English
        missing = []
        # The project keeps unrelated build scripts beside the toolkit modules.
        modules = [path for pattern in ("oilskin_*.py", "create_oilskin_body_mask.py", "make_seed_oilskin_mask.py",
                                        "zhuyuan_bikini_mask.py") for path in SOURCE.glob(pattern)]
        for path in sorted(modules):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            skip = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("ENGLISH", "CHINESE"):
                    skip.update(id(key) for key in node.value.keys)
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("_error", "_bad_dds") and node.args:
                    skip.add(id(node.args[0]))
                if isinstance(node, ast.IfExp):
                    skip.update(id(part) for part in (node.body, node.orelse))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Constant) and isinstance(node.value, str) and hangul.search(node.value)
                        and id(node) not in skip and not node.value.startswith(self.NOT_LABELS)
                        and node.value not in i18n.ENGLISH):
                    missing.append(f"{path.name}:{node.lineno} {node.value!r}")
        self.assertEqual(missing, [])
        self.assertEqual(sorted(set(i18n.ENGLISH) - set(i18n.CHINESE)), [])
        for key, english in i18n.ENGLISH.items():
            for other in (english, i18n.CHINESE[key]):
                self.assertEqual(sorted(field.findall(key)), sorted(field.findall(other)), key)

    def test_first_run_follows_the_system_language(self):
        import oilskin_i18n as i18n
        if os.name == "nt":
            self.skipTest("reads the Windows display language")
        for tag, expected in (("ko_KR.UTF-8", "ko"), ("zh_CN.UTF-8", "zh"), ("ja_JP.UTF-8", "en"), ("", "en")):
            with mock.patch.dict(os.environ, {"LANG": tag, "LC_ALL": "", "LC_MESSAGES": ""}):
                self.assertEqual(i18n._system_language(), expected)


CALLED = """; draws live in command lists, textures are assigned by the caller
[TextureOverrideBodyA]
hash = abcd1234
match_first_index = 0
ib = ResourceBodyAIB
Resource\\ZZMI\\NormalMap = ref ResourceBodyNormalMap
run = CommandListSetBodyDiffuse
run = CommandListDrawBody
; Shoes (150)
drawindexed = 150, 300, 0

[TextureOverrideHairA]
hash = 11112222
ib = ResourceBodyAIB
Resource\\ZZMI\\Diffuse = ref ResourceHairDiffuse
run = CommandList\\ZZMI\\SetTextures
; Hair (150)
drawindexed = 150, 450, 0

[CommandListSetBodyDiffuse]
if $tan == 0
    Resource\\ZZMI\\Diffuse = ref ResourceBodyDiffuse
else
    Resource\\ZZMI\\Diffuse = ref ResourceBodyDiffuseTan
endif
run = CommandList\\ZZMI\\SetTextures

[CommandListDrawBody]
if $swap == 1
    ; Arms (150)
    drawindexed = 150, 0, 0
else
    run = CommandListDrawLegs
endif

[CommandListDrawLegs]
; Legs (150)
drawindexed = 150, 150, 0

[ResourceBodyAIB]
type = Buffer
format = DXGI_FORMAT_R32_UINT
filename = BodyA.ib

[ResourceBodyDiffuse]
filename = BodyDiffuse.dds

[ResourceBodyDiffuseTan]
filename = BodyDiffuseTan.dds

[ResourceHairDiffuse]
filename = HairDiffuse.dds

[ResourceBodyNormalMap]
filename = BodyNormalMap.dds
"""


def make_called_mod(root):
    ini = make_mod(root)
    ini.write_bytes(CALLED.replace("\n", "\r\n").encode("utf-8"))
    for name in ("BodyDiffuseTan.dds", "HairDiffuse.dds"):
        (root / name).write_bytes((root / "BodyDiffuse.dds").read_bytes())
    return ini


class CommandLists(ToolkitCase):
    def groups(self, mod):
        from oilskin_flow import analyze, texture_groups
        from oilskin_mod_install import list_draws
        rows = list_draws(mod.resolve(), mod.resolve() / "Body.ini")
        labels = {row.id: row.label for row in rows}
        found = texture_groups(analyze(mod.resolve()), rows)
        return [([file.name for file in files], sorted(labels[i] for i in ids)) for files, ids in found]

    def test_parts_are_grouped_by_the_textures_their_callers_assign(self):
        mod = self.tmp / "mod"
        make_called_mod(mod)
        self.assertEqual(self.groups(mod), [
            (["BodyDiffuse.dds", "BodyDiffuseTan.dds"], ["Arms", "Legs", "Shoes"]),
            (["HairDiffuse.dds"], ["Hair"]),
        ])

    def test_plain_mod_groups_by_its_direct_slot(self):
        mod = self.tmp / "mod"
        make_mod(mod)
        self.assertEqual(self.groups(mod), [(["BodyDiffuse.dds"], ["Arms", "Body", "Legs"])])

    def test_normal_assigned_by_the_caller_is_found_and_undone(self):
        mod = self.tmp / "mod"
        ini = make_called_mod(mod)
        original = ini.read_bytes()
        code, out = cli(mod, "--ini", "Body.ini", "--list")
        self.assertEqual(code, 0, out)
        body = ",".join(line.split()[0] for line in out.splitlines() if any(x in line for x in ("Arms", "Legs", "Shoes")))
        self.install(mod, "--effect", "both", draws=body)
        patched = ini.read_bytes()
        self.assertEqual(patched.count(b"$skin_detail_visible = 1\r\n"), 3)
        self.assertIn(b"if @ps-t1 == @ResourceBodyNormalMap", patched)
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original)
        self.assertEqual(self.leftovers(mod), [])

    def test_part_without_any_normal_is_still_refused(self):
        mod = self.tmp / "mod"
        ini = make_called_mod(mod)
        code, out = cli(mod, "--ini", "Body.ini", "--list")
        hair = next(line.split()[0] for line in out.splitlines() if "Hair" in line)
        before = ini.read_bytes()
        code, out = cli(mod, "--ini", "Body.ini", "--draws", hair, *RECIPE, "--effect", "normal", "--apply")
        self.assertEqual(code, 2, out)
        self.assertEqual(ini.read_bytes(), before)


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        sys.argv.pop(1)
    unittest.main(verbosity=1)

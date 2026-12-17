"""End-to-end checks for the OilSkin toolkit. Run:  python test_oilskin_toolkit.py <toolkit folder>

Builds throwaway mods in a temporary folder; never touches real mods.
"""
import json
import os
import re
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
        hooks = re.compile(rb"run = CommandListOilSkinMaskTK[0-9A-F]{16}Begin\r\n")
        self.assertEqual(len(hooks.findall(second)), 2)
        # Each connected draw is wrapped by the character slot, one slot for the INI.
        self.assertEqual(len(re.findall(rb"run = CommandListOilSkinSlotTK[0-9A-F]{16}Begin\r\n", second)), 2)
        self.assertEqual(second.count(b"OilSkinMaskToolkit slot begin"), 1)
        self.assertEqual(second.count(b"OilSkinMaskToolkit v3 begin"), 1)
        # Selecting a connected draw again changes nothing; a third joins the other arm of the toggle,
        # coalescing all three pure-skin draws into one span hook while keeping all three draws wired.
        from oilskin_ini_patch import hooked_lines
        self.install(mod, "--mask", "OilSkin_Body_Mask.dds", draws="1,2,3", recipe=())
        third = ini.read_bytes()
        self.assertEqual(len(hooked_lines(third)), 3)
        self.assertEqual(len(hooks.findall(third)), 1)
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
        # Two separate mods are two characters; apart from that number the INIs match.
        number = re.compile(rb"char_id = \d+")
        self.assertEqual(number.sub(b"", (a / "Body.ini").read_bytes()), number.sub(b"", (b / "Body.ini").read_bytes()))

    def test_a_connected_part_keeps_its_mask(self):
        # Another mask is for parts without gloss yet (another texture, see TwoMasks). A part that
        # is already connected is not moved to a different mask.
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        self.install(mod, draws="1")
        before = ini.read_bytes()
        code, out = cli(mod, "--ini", "Body.ini", "--draws", "1", "--grid", "2x2", "--cells", "2",
                        "--diffuse", "BodyDiffuse.dds", "--apply")
        self.assertEqual(code, 2, out)
        self.assertEqual(ini.read_bytes(), before)
        self.assertFalse((mod / "OilSkin_Body_Mask_2.dds").exists())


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
                    # Only the toolkit's own lines were added; everything else keeps its bytes.
                    from oilskin_unpatch import strip_hooks
                    self.assertEqual(strip_hooks(ini.read_bytes(), original), original)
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
    NOT_LABELS = ("게임용 BC7 DDS는", "모드에서 이미 사용 중인 키", "피부를 선택한 마스크가 필요",
                  "\n광택 마스크", "툴킷 폴더 전체를 다시 받으세요.",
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
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))   # sources start with a BOM so PowerShell shows Korean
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

    def test_every_warning_prefix_matches_a_raised_message(self):
        """install_warning picks its next step by how an engine message begins. A reworded raise must
        fail here instead of silently losing its hint."""
        import ast
        import oilskin_errors
        texts = []
        for path in SOURCE.glob("*.py"):
            if path.name == "oilskin_errors.py":
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    texts.append(node.value)
                elif isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
                    texts.append(node.values[0].value)
        prefixes = {prefix for group, _ in oilskin_errors._HINTS for prefix in group}
        tree = ast.parse((SOURCE / "oilskin_errors.py").read_text(encoding="utf-8-sig"))
        function = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "install_warning")
        for node in ast.walk(function):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("startswith", "removeprefix"):
                for arg in node.args:
                    parts = arg.elts if isinstance(arg, ast.Tuple) else [arg]
                    prefixes.update(p.value for p in parts if isinstance(p, ast.Constant))
            elif isinstance(node, ast.Compare) and isinstance(node.ops[0], ast.In) and isinstance(node.left, ast.Constant):
                prefixes.add(node.left.value)   # "... in detail"
        self.assertGreater(len(prefixes), 30)
        self.assertEqual(sorted(p for p in prefixes if not any(t.startswith(p) or p in t for t in texts)), [])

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


FILTERED = """; textures bound through texture filters, as XXMI-Tools 1.8+ writes them
[TextureOverrideBodyA]
hash = abcd1234
match_first_index = 0
ib = ResourceBodyAIB
run = CommandListBodyDiffuse
ps-t[FilterBodyANormalMap] = ref ResourceBodyNormalMap
ps-t[FilterBodyALightMap] = ref ResourceLightmapOiled
; Arms (150)
drawindexed = 150, 0, 0
; Body (300)
drawindexed = 300, 150, 0

[CommandListBodyDiffuse]
if $color == 0
    ps-t[FilterBodyADiffuse] = ref ResourceBody.Blue
elif $color == 1
    ps-t[FilterBodyADiffuse] = ref ResourceBody.Red
endif

[ResourceBodyAIB]
type = Buffer
format = DXGI_FORMAT_R32_UINT
filename = BodyA.ib

[ResourceBody.Blue]
filename = Blue.dds

[ResourceBody.Red]
filename = Red.dds

[ResourceLightmapOiled]
filename = Oiled_LightMap.dds

[ResourceBodyNormalMap]
color_space = Linear
filename = BodyNormalMap.dds

[FilterBodyADiffuse]
match_dhash = 9356d26d5d1ebbda
match_format = BC7_UNORM_SRGB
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

    def test_filtered_slots_are_read_and_their_filter_names_the_color_texture(self):
        # XXMI-Tools 1.8+ binds by texture filter; swap files carry no "Diffuse" in their names.
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        ini.write_bytes(FILTERED.replace("\n", "\r\n").encode("utf-8"))
        for name in ("Blue.dds", "Red.dds", "Oiled_LightMap.dds"):
            (mod / name).write_bytes((mod / "BodyDiffuse.dds").read_bytes())
        self.assertEqual(self.groups(mod), [(["Blue.dds", "Red.dds"], ["Arms", "Body"])])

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

    def test_a_color_key_that_picks_the_normal_gets_a_detail_for_each(self):
        """A color swap (if $color == 0 ... else ...) binds one of two normals. Each gets its own detail
        normal and the toggle replaces whichever is bound; undo restores the INI exactly."""
        swap = ("if $color == 0\n    Resource\\ZZMI\\NormalMap = ref ResourceBodyNormalMap\n"
                "else\n    Resource\\ZZMI\\NormalMap = ref ResourceBodyNormalMapSilver\nendif\n")
        direct = INI.format(constants="[Constants]\nglobal $swap = 0\nglobal persist $color = 0\n\n", tail="\n").replace(
            "ps-t0 = ResourceBodyDiffuse\nps-t1 = ResourceBodyNormalMap\n",
            "Resource\\ZZMI\\Diffuse = ref ResourceBodyDiffuse\n" + swap + "run = CommandList\\ZZMI\\SetTextures\n")
        called = CALLED.replace("Resource\\ZZMI\\NormalMap = ref ResourceBodyNormalMap\n", swap)
        for name, text in (("direct", direct), ("called", called)):
            with self.subTest(name):
                mod = self.tmp / name
                ini = make_called_mod(mod) if name == "called" else make_mod(mod)
                text += "\n[ResourceBodyNormalMapSilver]\nfilename = Silver\\BodyNormalMap.dds\n"
                self.assertIn("NormalMapSilver", text.split("[ResourceBodyAIB]")[0])
                ini.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
                (mod / "Silver").mkdir()
                silver = np.full((64, 64, 4), (100, 140, 250, 255), np.uint8)
                Image.fromarray(silver, "RGBA").save(mod / "Silver" / "BodyNormalMap.dds")
                original = ini.read_bytes()
                code, out = cli(mod, "--ini", "Body.ini", "--list")
                body = ",".join(line.split()[0] for line in out.splitlines() if line.split() and line.split()[0].isdigit()
                                and any(x in line for x in ("Body", "Arms", "Legs", "Shoes")))
                self.install(mod, "--effect", "both", draws=body)
                patched = ini.read_bytes()
                self.assertIn(b"if @ps-t1 == @ResourceBodyNormalMap\r\n", patched)
                self.assertIn(b"if @ps-t1 == @ResourceBodyNormalMapSilver\r\n", patched)
                self.assertEqual(len(list(mod.glob("OilSkin_DetailNormal_*.dds"))), 2)
                code, out = cli(mod, "--ini", "Body.ini", "--undo")
                self.assertEqual(code, 0, out)
                self.assertEqual(ini.read_bytes(), original)
                self.assertEqual(self.leftovers(mod), [])

    def test_normal_bound_through_a_texture_filter_gets_a_detail(self):
        """XXMI-Tools 1.8+ binds the normal with ps-t[FilterBodyANormalMap]. The detail is swapped in
        through the numbered slots the filter fills, in the section itself or in a called list."""
        draws = "; Arms (150)\ndrawindexed = 150, 0, 0\n; Body (300)\ndrawindexed = 300, 150, 0\n"
        called = FILTERED.replace(draws, "run = CommandListDrawBody\n") + "\n[CommandListDrawBody]\n" + draws
        for name, text in (("direct", FILTERED), ("called", called)):
            with self.subTest(name):
                mod = self.tmp / name
                ini = make_mod(mod)
                ini.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
                for file in ("Blue.dds", "Red.dds", "Oiled_LightMap.dds"):
                    (mod / file).write_bytes((mod / "BodyDiffuse.dds").read_bytes())
                original = ini.read_bytes()
                self.install(mod, "--effect", "both", draws="1,2")
                patched = ini.read_bytes()
                self.assertEqual(patched.count(b"$skin_detail_visible = 1\r\n"), 2)
                self.assertIn(b"if @ps-t1 == @ResourceBodyNormalMap\r\n", patched)
                self.assertIn(b"ps-t[FilterBodyANormalMap] = ref ResourceBodyNormalMap\r\n", patched)
                self.assertIn(b"color_space = Linear\r\nfilename = OilSkin_DetailNormal_", patched)
                self.assertEqual(len(list(mod.glob("OilSkin_DetailNormal_*.dds"))), 1)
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


class CharacterSlots(ToolkitCase):
    """The OilSkin panel can save a look for one character mod (shared FX with character slots)."""

    def slot(self, ini):
        from oilskin_slot import slot_info
        return slot_info(ini.read_bytes())

    def test_install_wraps_each_hook_and_undo_removes_everything(self):
        for constants in (True, False):
            with self.subTest(constants=constants):
                mod = self.tmp / f"c{constants}"
                ini = make_mod(mod, constants=constants)
                original = ini.read_bytes()
                self.install(mod, "--panel-name", "시그리드 · 체육복", draws="1,2")
                text = ini.read_bytes().decode("utf-8")
                token, number, picture = self.slot(ini)
                self.assertTrue(1 <= number <= 9_999_999)
                lines = [line.strip() for line in text.splitlines()]
                for i, line in enumerate(lines):
                    if line == f"run = CommandListOilSkinMaskTK{token}Begin":
                        self.assertEqual(lines[i - 1], f"run = CommandListOilSkinSlotTK{token}Begin")
                        self.assertTrue(lines[i + 1].startswith("drawindexed"))
                        self.assertEqual(lines[i + 2], f"run = CommandListOilSkinMaskTK{token}End")
                        self.assertEqual(lines[i + 3], f"run = CommandListOilSkinSlotTK{token}End")
                self.assertEqual(text.count(f"run = CommandListOilSkinSlotTK{token}Begin"), 2)
                self.assertEqual(text.count(f"global persist $oilskin_style_tk{token} = -1"), 1)
                self.assertEqual(text.count("[Constants]"), 1)
                # The gloss block itself is unchanged from 3.1.
                self.assertIn("if $\\KatFXMatcap\\oilSkin != 0 && $\\KatFXMatcap\\oilStrength > 0", text)
                with Image.open(mod / picture) as image:
                    self.assertEqual(image.size, (394, 52))
                    self.assertEqual(image.mode, "RGBA")
                    self.assertIsNotNone(image.getchannel("A").getbbox())
                record = json.loads((mod / "Body.ini.oilskin-mask.json").read_text(encoding="utf-8"))
                self.assertEqual(list(record["extra"]), [picture])
                code, out = cli(mod, "--ini", "Body.ini", "--undo")
                self.assertEqual(code, 0, out)
                self.assertEqual(ini.read_bytes(), original)
                self.assertEqual(self.leftovers(mod), [])

    def test_no_slot(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        self.install(mod, "--no-slot")
        self.assertIsNone(self.slot(ini))
        self.assertNotIn(b"OilSkinSlot", ini.read_bytes())
        self.assertEqual(sorted(p.name for p in mod.glob("OilSkin_Name_*")), [])

    def test_slot_for_a_mod_connected_before(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod, "--no-slot", draws="1")
        older = ini.read_bytes()
        code, out = cli(mod, "--ini", "Body.ini", "--add-slot", "--panel-name", "Rina")
        self.assertEqual(code, 0, out)
        self.assertIsNotNone(self.slot(ini))
        code, out = cli(mod, "--ini", "Body.ini", "--add-slot")
        self.assertEqual(code, 0, out)
        self.assertIn("Already", out)
        # Parts added later join the slot as well.
        out = self.install(mod, "--mask", "OilSkin_Body_Mask.dds", draws="2", recipe=())
        self.assertIn("Installed more draws", out)
        token = self.slot(ini)[0]
        self.assertEqual(ini.read_bytes().count(f"run = CommandListOilSkinSlotTK{token}End".encode()), 2)
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original)
        self.assertEqual(self.leftovers(mod), [])
        self.assertNotEqual(older, original)

    def test_slot_for_an_ini_edited_after_install(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod, "--no-slot", draws="1,2")
        edited = edit_like_a_user(ini.read_bytes())
        ini.write_bytes(edited)
        code, out = cli(mod, "--ini", "Body.ini", "--add-slot", "--panel-name", "Rina")
        self.assertEqual(code, 0, out)
        self.assertIn("Body.ini.pre-oilskin-slot.bak", out)
        self.assertEqual((mod / "Body.ini.pre-oilskin-slot.bak").read_bytes(), edited)
        token, _, picture = self.slot(ini)
        text = ini.read_bytes().decode("utf-8")
        self.assertEqual(text.count(f"run = CommandListOilSkinSlotTK{token}Begin"), 2)
        self.assertTrue((mod / picture).is_file())
        code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), edit_like_a_user(original))

    def test_slot_for_hand_written_oilskin_lines(self):
        mod = self.tmp / "hand"
        mod.mkdir()
        ini = mod / "Body.ini"
        source = ManualSlots.INLINE.replace("\n", "\r\n").encode("utf-8")
        ini.write_bytes(source)
        code, out = cli(mod, "--ini", "Body.ini", "--add-slot", "--panel-name", "루시아")
        self.assertEqual(code, 0, out)
        self.assertEqual((mod / "Body.ini.pre-oilskin-slot.bak").read_bytes(), source)
        token, number, picture = self.slot(ini)
        self.assertTrue(1 <= number <= 9_999_999)
        self.assertTrue((mod / picture).is_file())
        lines = [line.strip() for line in ini.read_bytes().decode("utf-8").splitlines()]
        begin = lines.index(f"run = CommandListOilSkinSlotTK{token}Begin")
        self.assertEqual(lines[begin + 1], "run = CommandList\\KatFXMatcap\\OilSkin")
        code, out = cli(mod, "--ini", "Body.ini", "--add-slot")
        self.assertEqual(code, 0, out)
        self.assertIn("Already", out)
        # An INI without OilSkin lines is refused and left alone.
        plain = mod / "Plain.ini"
        plain.write_bytes(b"[TextureOverrideBody]\r\nhash = abcd1234\r\n")
        code, out = cli(mod, "--ini", "Plain.ini", "--add-slot")
        self.assertNotEqual(code, 0, out)
        self.assertEqual(plain.read_bytes(), b"[TextureOverrideBody]\r\nhash = abcd1234\r\n")

    def test_each_mod_of_an_opened_collection_gets_its_own_number(self):
        group = self.tmp / "Sigrid mods"
        for name in ("ModA", "ModB"):
            make_mod(group / name)
            code, out = cli(group, "--ini", f"{name}/Body.ini", "--draws", "1", "--grid", "2x2", "--cells", "1",
                            "--diffuse", f"{name}/BodyDiffuse.dds", "--apply")
            self.assertEqual(code, 0, out)
        a, b = (self.slot(group / name / "Body.ini") for name in ("ModA", "ModB"))
        self.assertNotEqual(a[1], b[1])
        # A second INI in the same folder joins the mod's number.
        from oilskin_slot import character_id
        self.assertEqual(character_id(group, group / "ModA" / "Legs.ini"), a[1])

    def test_slot_over_a_normal_layer(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod, "--no-slot")
        masked = ini.read_bytes()
        self.install(mod, "--effect", "normal")
        code, out = cli(mod, "--ini", "Body.ini", "--add-slot")
        self.assertEqual(code, 0, out)
        picture = self.slot(ini)[2]
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), masked)
        self.assertFalse((mod / picture).exists())
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original)
        self.assertEqual(self.leftovers(mod), [])

    def test_keep_edits_removes_the_slot_lines(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.install(mod)
        ini.write_bytes(edit_like_a_user(ini.read_bytes()))
        code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), edit_like_a_user(original))
        self.assertEqual(self.leftovers(mod), [])

    def test_two_inis_of_one_mod_are_one_character(self):
        mod = self.tmp / "mod"
        make_mod(mod)
        sub = mod / "Face"
        make_mod(sub)
        self.install(mod)
        code, out = cli(mod, "--ini", "Face/Body.ini", "--draws", "1", "--grid", "2x2", "--cells", "1",
                        "--diffuse", "Face/BodyDiffuse.dds", "--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.slot(mod / "Body.ini")[1], self.slot(sub / "Body.ini")[1])


class FailedWrites(ToolkitCase):
    """An install that fails leaves the mod folder as it was (backups aside)."""

    def files(self, mod):
        return {p.name: p.read_bytes() for p in mod.iterdir() if not p.name.endswith(".bak")}

    def test_read_only_ini(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        before = self.files(mod)
        ini.chmod(0o444)
        self.addCleanup(ini.chmod, 0o644)
        for effect in ("mask", "normal", "both"):
            with self.subTest(effect):
                code, out = cli(mod, "--ini", "Body.ini", "--draws", "1", *RECIPE, "--effect", effect, "--apply")
                self.assertEqual(code, 2, out)
                self.assertIn(f"File is read-only: {ini.resolve()}", out)
                self.assertEqual(self.files(mod), before)

    def test_failed_record_write_restores_the_ini(self):
        from unittest.mock import patch
        import oilskin_install_files as files
        from oilskin_mask_dds import dds_bytes
        from oilskin_mod_install import make_plan

        mask = Image.new("L", (64, 64))
        mask.paste(255, (0, 0, 32, 64))
        write = files._write

        def more_parts(mod, ini):
            return make_plan(mod, ini, [2], dds_bytes(mask)).apply

        def slot(mod, ini):
            return lambda: files.add_character_slot(ini, b"picture", 5)

        detail = ("--effect", "normal")
        cases = {
            "more parts": ((), more_parts, files.STATE_SUFFIX),
            "slot": ((), slot, files.STATE_SUFFIX),
            "under detail, gloss record": (detail, more_parts, files.STATE_SUFFIX),
            "under detail, detail record": (detail, more_parts, files.NORMAL_SUFFIX),
            "slot on detail": (detail, slot, files.NORMAL_SUFFIX),
        }
        for name, (layer, action, suffix) in cases.items():
            with self.subTest(name):
                mod = self.tmp / re.sub(r"\W", "_", name)
                ini = make_mod(mod)
                original = ini.read_bytes()
                self.install(mod, "--no-slot")
                if layer:
                    self.install(mod, "--no-slot", *layer)
                before = self.files(mod)
                run = action(mod, ini)
                failed = []

                def flaky(path, data, **options):
                    if path.name.endswith(suffix) and options.get("replace") and not failed:
                        failed.append(path)
                        raise PermissionError("in use")
                    return write(path, data, **options)

                with patch.object(files, "_write", flaky), self.assertRaises(PermissionError):
                    run()
                self.assertTrue(failed)
                self.assertEqual(self.files(mod), before)
                for _ in range(2 if layer else 1):
                    files.undo_install(ini)
                self.assertEqual(ini.read_bytes(), original)
                self.assertEqual(self.leftovers(mod), [])

    def test_failed_dds_write_drops_the_new_masks(self):
        from unittest.mock import patch
        import oilskin_install_files as files
        from oilskin_mod_install import make_plan
        from oilskin_mask_dds import dds_bytes

        write = files._write
        # A full disk, and another program that creates the file first (its file must stay).
        for name, error in (("full", OSError("disk full")), ("raced", FileExistsError("exists"))):
            for layer in ((), ("--effect", "normal")):
                with self.subTest(name, layer=layer):
                    mod = self.tmp / f"{name}{len(layer)}"
                    ini = make_mod(mod)
                    original = ini.read_bytes()
                    self.install(mod, "--no-slot")
                    if layer:
                        self.install(mod, "--no-slot", *layer)
                    before = self.files(mod)
                    masks = []
                    for box in ((32, 0, 64, 32), (0, 32, 32, 64), (32, 32, 64, 64)):
                        mask = Image.new("L", (64, 64))
                        mask.paste(255, box)
                        masks.append(dds_bytes(mask))
                    plan = make_plan(mod, ini, [2], masks[0])
                    plan = make_plan(mod, ini, [3], masks[1], after=plan)
                    last = list(plan.masks())[-1]

                    def flaky(path, data, **options):
                        if path == last:
                            if name == "raced":
                                last.write_bytes(b"theirs")
                            raise error
                        return write(path, data, **options)

                    with patch.object(files, "_write", flaky), self.assertRaises(type(error)):
                        plan.apply()
                    if name == "raced":
                        self.assertEqual(last.read_bytes(), b"theirs")
                        last.unlink()
                    self.assertEqual(self.files(mod), before)
                    # Edited masks under the same names are not blocked by what the failure left.
                    plan = make_plan(mod, ini, [2], masks[2])
                    make_plan(mod, ini, [3], masks[0], after=plan).apply()
                    for _ in range(2 if layer else 1):
                        files.undo_install(ini)
                    self.assertEqual(ini.read_bytes(), original)
                    self.assertEqual(self.leftovers(mod), [])

    def test_unreadable_gate_dds_is_a_plain_error(self):
        from oilskin_bc7 import dds_header

        mod = self.tmp / "mod"
        make_mod(mod)
        header = bytearray(dds_header(64, 64))
        header[128:132] = (24).to_bytes(4, "little")  # R10G10B10A2, which Pillow cannot decode
        (mod / "Gate.dds").write_bytes(bytes(header) + bytes(64 * 64 * 4))
        (mod / "UV.buf").write_bytes(np.random.default_rng(1).random((600, 2), dtype="<f4").tobytes())
        code, out = cli(mod, "--include", "1", "--uv-buffer", str(mod / "UV.buf"), "--uv-stride", "8",
                        "--uv-offset", "0", "--uv-format", "float2", "--size", "64", "-o", str(mod / "Mask.dds"),
                        "--gate-dds", str(mod / "Gate.dds"), "--gate", "R:0:255", script="oilskin_draw_mask.py")
        self.assertEqual(code, 2, out)
        self.assertIn("Error: ", out)
        self.assertIn("DXGI", out)
        self.assertNotIn("Traceback", out)


class TwoMasks(ToolkitCase):
    """One INI whose skin is in two textures (upper and lower body): a mask for each (3.2.1)."""

    def two(self, mod, *first, second=("--draws", "2", "--grid", "2x2", "--cells", "2", "--diffuse", "BodyDiffuse.dds")):
        self.install(mod, *first, draws="1")
        code, out = cli(mod, "--ini", "Body.ini", *second, "--apply")
        self.assertEqual(code, 0, out)
        return out

    def test_second_mask_joins_the_installation_and_one_undo_removes_both(self):
        from oilskin_ini_patch import block_masks, hooked_masks
        for variant in (dict(), dict(newline="\n"), dict(constants=False), dict(encoding="utf-16-le", bom=b"\xff\xfe")):
            with self.subTest(variant):
                mod = self.tmp / f"m{len(list(self.tmp.iterdir()))}"
                ini = make_mod(mod, **variant)
                original = ini.read_bytes()
                out = self.two(mod)
                self.assertIn("OilSkin_Body_Mask_2.dds", out)
                data = ini.read_bytes()
                self.assertEqual(block_masks(data), ["OilSkin_Body_Mask.dds", "OilSkin_Body_Mask_2.dds"])
                self.assertEqual(sorted(hooked_masks(data).values()), ["OilSkin_Body_Mask.dds", "OilSkin_Body_Mask_2.dds"])
                token = self.slot_token(ini)
                self.assertEqual(data.decode(variant.get("encoding", "utf-8")).count(f"run = CommandListOilSkinSlotTK{token}Begin"), 2)
                # More parts of the second texture reuse its mask.
                code, out = cli(mod, "--ini", "Body.ini", "--draws", "3", "--mask", "OilSkin_Body_Mask_2.dds",
                                "--mask-name", "OilSkin_Body_Mask_2.dds", "--apply")
                self.assertEqual(code, 0, out)
                self.assertIn("Installed more draws", out)
                self.assertEqual(len(block_masks(ini.read_bytes())), 2)
                code, out = cli(mod, "--ini", "Body.ini", "--undo")
                self.assertEqual(code, 0, out)
                self.assertEqual(ini.read_bytes(), original)
                self.assertEqual(self.leftovers(mod), [])

    def slot_token(self, ini):
        from oilskin_slot import slot_info
        return slot_info(ini.read_bytes())[0]

    def test_keep_edits_removes_every_mask(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.two(mod)
        ini.write_bytes(edit_like_a_user(ini.read_bytes()))
        code, out = cli(mod, "--ini", "Body.ini", "--undo", "--keep-edits")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), edit_like_a_user(original))
        self.assertEqual(self.leftovers(mod), [])

    def test_slot_added_later_wraps_both_masks(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        self.two(mod, "--no-slot")
        code, out = cli(mod, "--ini", "Body.ini", "--add-slot", "--panel-name", "Rina")
        self.assertEqual(code, 0, out)
        token = self.slot_token(ini)
        self.assertEqual(ini.read_bytes().decode("utf-8").count(f"run = CommandListOilSkinSlotTK{token}End"), 2)
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original)
        self.assertEqual(self.leftovers(mod), [])

    def test_applying_either_mask_again_is_already_installed(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        self.two(mod)
        before = ini.read_bytes()
        for draw in ("1", "2"):
            with self.subTest(draw):
                out = self.install(mod, draws=draw, recipe=("--grid", "2x2", "--cells", draw, "--diffuse", "BodyDiffuse.dds"))
                self.assertIn("Already installed", out)
                self.assertEqual(ini.read_bytes(), before)

    def test_under_a_skin_detail_layer(self):
        """Adding the upper body (a new mask) to an INI whose lower body has shine and skin detail.
        The detail stays; undo peels the layers in order back to the original."""
        from oilskin_ini_patch import block_masks
        lower = ("--draws", "2", "--grid", "2x2", "--cells", "2", "--diffuse", "BodyDiffuse.dds")
        upper = ("--draws", "1", "--grid", "2x2", "--cells", "1", "--diffuse", "BodyDiffuse.dds", "--apply")
        layouts = {
            "layered": [(*lower, "--apply"), ("--draws", "2", "--effect", "normal", "--apply")],
            "together": [(*lower, "--effect", "both", "--apply")],
            "slot later": [(*lower, "--no-slot", "--apply"), ("--draws", "2", "--effect", "normal", "--apply"), ("--add-slot",)],
        }
        for name, steps in layouts.items():
            with self.subTest(name):
                mod = self.tmp / name.replace(" ", "_")
                ini = make_mod(mod)
                original = ini.read_bytes()
                for step in steps:
                    code, out = cli(mod, "--ini", "Body.ini", *step)
                    self.assertEqual(code, 0, out)
                code, out = cli(mod, "--ini", "Body.ini", *upper)
                self.assertEqual(code, 0, out)
                data = ini.read_bytes()
                self.assertEqual(block_masks(data), ["OilSkin_Body_Mask.dds", "OilSkin_Body_Mask_2.dds"])
                self.assertIn(b"$skin_detail_normal", data)
                text = data.decode("utf-8")
                if "OilSkinSlot" in text:
                    token = self.slot_token(ini)
                    self.assertEqual(text.count(f"run = CommandListOilSkinSlotTK{token}Begin"), 2)
                # More parts of the same mask under the detail layer too.
                code, out = cli(mod, "--ini", "Body.ini", "--draws", "3", "--mask", "OilSkin_Body_Mask_2.dds",
                                "--mask-name", "OilSkin_Body_Mask_2.dds", "--apply")
                self.assertEqual(code, 0, out)
                for _ in range(len(steps) + 1):
                    code, out = cli(mod, "--ini", "Body.ini", "--undo")
                    if b"OilSkin" not in ini.read_bytes():
                        break
                    self.assertEqual(code, 0, out)
                    self.assertNotIn(b"$skin_detail_normal", ini.read_bytes())
                self.assertEqual(ini.read_bytes(), original)
                self.assertEqual(self.leftovers(mod), [])

    def test_shine_and_detail_cannot_add_a_new_mask(self):
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        self.install(mod, draws="1")
        before = ini.read_bytes()
        code, out = cli(mod, "--ini", "Body.ini", "--draws", "2", "--grid", "2x2", "--cells", "2",
                        "--diffuse", "BodyDiffuse.dds", "--effect", "both", "--apply")
        self.assertNotEqual(code, 0, out)
        self.assertIn("Shine only", out)
        self.assertEqual(ini.read_bytes(), before)

    def test_one_patch_connects_two_textures(self):
        """3.3: an upper and a lower body chosen together give the same INI as adding them one at a
        time, and one undo removes both masks."""
        from PIL import Image, ImageDraw
        from oilskin_ini_patch import block_masks, hooked_masks
        from oilskin_mask_dds import selection_payload
        from oilskin_mod_install import make_plan

        def mask(box):
            image = Image.new("L", (64, 64))
            ImageDraw.Draw(image).rectangle(box, fill=255)
            return selection_payload(image, "mask")
        upper, lower = mask((0, 0, 31, 31)), mask((32, 0, 63, 31))
        before = {
            "fresh": [],
            "gloss": [("--draws", "3", "--grid", "2x2", "--cells", "3", "--diffuse", "BodyDiffuse.dds", "--apply")],
            "detail": [("--draws", "3", "--grid", "2x2", "--cells", "3", "--diffuse", "BodyDiffuse.dds", "--apply"),
                       ("--draws", "3", "--effect", "normal", "--apply")],
        }
        for name, steps in before.items():
            with self.subTest(name):
                mods = [self.tmp / f"{name}_{n}" for n in (1, 2)]
                for mod in mods:
                    ini = make_mod(mod)
                    for step in steps:
                        code, out = cli(mod, "--ini", "Body.ini", *step)
                        self.assertEqual(code, 0, out)
                original = ini.read_bytes()
                one_by_one = mods[0] / "Body.ini"
                for ids, payload in (([1], upper), ([2], lower)):
                    make_plan(mods[0], one_by_one, ids, payload).apply()
                ini = mods[1] / "Body.ini"
                plan = make_plan(mods[1], ini, [1], upper)
                plan = make_plan(mods[1], ini, [2], lower, after=plan)
                self.assertEqual(ini.read_bytes(), original)
                self.assertEqual(len(plan.masks()), 2)
                plan.apply()
                data = ini.read_bytes()
                # Only the character number differs: it comes from the folder name.
                number = re.compile(rb"char_id = \d+")
                self.assertEqual(number.sub(b"", data), number.sub(b"", one_by_one.read_bytes()))
                masks = block_masks(data)
                self.assertEqual(len(masks), 3 if name != "fresh" else 2)
                self.assertEqual(len(set(hooked_masks(data).values())), len(masks))
                for mask_name in masks:
                    self.assertEqual((mods[1] / mask_name).read_bytes(), (mods[0] / mask_name).read_bytes())
                for _ in range(len(steps) + 1):
                    code, out = cli(mods[1], "--ini", "Body.ini", "--undo")
                    self.assertEqual(code, 0, out)
                    if b"OilSkin" not in ini.read_bytes():
                        break
                self.assertEqual(ini.read_bytes(), original if not steps else make_mod(self.tmp / f"{name}_o").read_bytes())
                self.assertEqual(self.leftovers(mods[1]), [])

    def test_two_textures_with_the_same_mask_share_one_file(self):
        from PIL import Image
        from oilskin_ini_patch import block_masks
        from oilskin_mask_dds import selection_payload
        from oilskin_mod_install import make_plan
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        original = ini.read_bytes()
        payload = selection_payload(Image.new("L", (64, 64), 255), "mask")
        plan = make_plan(mod, ini, [2], payload, after=make_plan(mod, ini, [1], payload))
        self.assertEqual(len(plan.masks()), 1)
        plan.apply()
        self.assertEqual(block_masks(ini.read_bytes()), ["OilSkin_Body_Mask.dds"])
        code, out = cli(mod, "--ini", "Body.ini", "--undo")
        self.assertEqual(code, 0, out)
        self.assertEqual(ini.read_bytes(), original)
        self.assertEqual(self.leftovers(mod), [])

    def test_a_changed_ini_stops_the_combined_patch(self):
        from PIL import Image
        from oilskin_mask_dds import selection_payload
        from oilskin_mod_install import make_plan
        mod = self.tmp / "mod"
        ini = make_mod(mod)
        first = selection_payload(Image.new("L", (64, 64), 255), "mask")
        second = selection_payload(Image.new("L", (64, 64), 128), "mask")
        plan = make_plan(mod, ini, [2], second, after=make_plan(mod, ini, [1], first))
        changed = ini.read_bytes() + b"\r\n; edited\r\n"
        ini.write_bytes(changed)
        with self.assertRaises(ValueError):
            plan.apply()
        self.assertEqual(ini.read_bytes(), changed)
        self.assertEqual(self.leftovers(mod), [])
        with self.assertRaises(ValueError):
            make_plan(mod, ini, [1], second, after=make_plan(mod, ini, [1], first))

    def test_a_single_mask_block_is_unchanged_from_3_1(self):
        from oilskin_ini_patch import _definitions
        lines = _definitions("0123456789ABCDEF", "OilSkin_Body_Mask.dds")
        self.assertEqual(len(lines), 15)
        self.assertEqual(lines[-1], "; OilSkinMaskToolkit v3 end 0123456789ABCDEF")
        self.assertNotIn("Begin2", "\n".join(lines))


class ManualSlots(unittest.TestCase):
    """Hand-written OilSkin lines (direct calls, or guarded lists of the mod's own) get a slot too."""

    INLINE = ("[Constants]\nglobal $cloth = 0\n\n[TextureOverrideBody]\nif $cloth == 0\n"
              "    run = CommandList\\KatFXMatcap\\OilSkin\n    drawindexed = 100, 0, 0\n"
              "    run = CommandList\\KatFXMatcap\\Clear\nendif\ndrawindexed = 50, 100, 0\n")
    GUARDED = ("[TextureOverrideBody]\nrun = CommandListMyBodyOilBegin\ndrawindexed = 100, 0, 0\n"
               "run = CommandListMyOilEnd\ndrawindexed = 50, 100, 0\n\n[CommandListMyBodyOilBegin]\n"
               "if $\\KatFXMatcap\\oilSkin != 0\n    ps-t126 = ResourceMyMask\n"
               "    run = CommandList\\KatFXMatcap\\OilSkinMasked\nendif\n\n[CommandListMyOilEnd]\n"
               "if $\\KatFXMatcap\\oilSkin != 0\n    run = CommandList\\KatFXMatcap\\Clear\nendif\n")

    def test_wraps_each_start_and_undo_restores_the_ini(self):
        from oilskin_slot import add_manual_slot, slot_info
        from oilskin_unpatch import _drop_slot
        from oilskin_ini_patch import _decode, _lines

        token = "0123456789ABCDEF"
        for name, text in (("inline", self.INLINE), ("guarded", self.GUARDED)):
            for newline in ("\n", "\r\n"):
                with self.subTest(name=name, newline=repr(newline)):
                    source = text.replace("\n", newline).encode("utf-8")
                    patched = add_manual_slot(source, 42, token)
                    self.assertEqual(slot_info(patched)[:2], (token, 42))
                    self.assertEqual(add_manual_slot(patched, 42, token), patched)
                    lines = [line.strip() for line in patched.decode("utf-8").splitlines()]
                    begin = lines.index(f"run = CommandListOilSkinSlotTK{token}Begin")
                    end = lines.index(f"run = CommandListOilSkinSlotTK{token}End")
                    self.assertIn("OilSkin" if name == "inline" else "OilBegin", lines[begin + 1])
                    self.assertIn("Clear" if name == "inline" else "OilEnd", lines[end - 1])
                    self.assertEqual(sum(line.startswith("run = CommandListOilSkinSlotTK") for line in lines), 2)
                    if name == "guarded":  # the mod's own lists are untouched
                        own = patched.decode("utf-8").split("[CommandListMyBodyOilBegin]")[1]
                        self.assertNotIn("OilSkinSlot", own.split("; OilSkinMaskToolkit slot begin")[0])
                    _, _, decoded = _decode(patched)
                    restored = "".join(_drop_slot(_lines(decoded)))
                    self.assertEqual(restored.rstrip("\r\n"), source.decode("utf-8").rstrip("\r\n"))

    def test_end_stays_in_the_branch_of_its_begin(self):
        from oilskin_slot import add_manual_slot

        token = "0123456789ABCDEF"
        begin, end = f"run = CommandListOilSkinSlotTK{token}Begin", f"run = CommandListOilSkinSlotTK{token}End"
        # A Clear inside an if that may not run: End follows the direct call.
        direct = ("[Constants]\nglobal $a = 0\n[TextureOverrideBody]\nrun = CommandList\\KatFXMatcap\\OilSkin\n"
                  "drawindexed = 1, 0, 0\nif $a\nrun = CommandList\\KatFXMatcap\\Clear\nendif\n")
        lines = [line.strip() for line in add_manual_slot(direct.encode(), 1, token).decode().splitlines()]
        self.assertEqual(lines[lines.index(begin) + 2], end)
        # The mod's own list: End goes to the end of the branch, after the nested if.
        guarded = self.GUARDED.replace("run = CommandListMyOilEnd\n", "if $a\nrun = CommandListMyOilEnd\nendif\n")
        lines = [line.strip() for line in add_manual_slot(guarded.encode(), 1, token).decode().splitlines()]
        self.assertEqual(lines[lines.index(end) - 1], "drawindexed = 50, 100, 0")
        # Begin inside one branch of an if/else: its End stays in that branch.
        branches = ("[TextureOverrideBody]\nif $a\nrun = CommandListMyBodyOilBegin\ndrawindexed = 1, 0, 0\nelse\n"
                    "drawindexed = 2, 0, 0\nendif\nrun = CommandListMyOilEnd\n" + self.GUARDED.split("\n\n", 1)[1])
        lines = [line.strip() for line in add_manual_slot(branches.encode(), 1, token).decode().splitlines()]
        self.assertEqual(lines[lines.index(end) - 1:lines.index(end) + 2], ["drawindexed = 1, 0, 0", end, "else"])

    def test_refuses_an_ini_without_oilskin(self):
        from oilskin_slot import add_manual_slot

        with self.assertRaises(ValueError):
            add_manual_slot(b"[TextureOverrideBody]\ndrawindexed = 1, 0, 0\n", 1, "0123456789ABCDEF")


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        sys.argv.pop(1)
    unittest.main(verbosity=1)

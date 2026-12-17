"""Drive the real windows without a person. Needs a display (on Linux: xvfb-run)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_oilskin_toolkit import SOURCE, cli, edit_like_a_user, make_called_mod, make_mod

import tkinter as tk
from PIL import Image
from tkinter import messagebox

import oilskin_errors
import oilskin_i18n
import oilskin_install_ui as install_ui
from oilskin_i18n import __version__


class WindowCase(unittest.TestCase):
    """A fresh test mod in a temporary folder and a Tk root, both removed after each test."""
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.mod = self.tmp / "mod"
        self.ini = make_mod(self.mod)
        self.window = tk.Tk()
        self.addCleanup(self.destroy)

    def destroy(self):
        try:
            self.window.destroy()
        except tk.TclError:
            pass


class Gui(WindowCase):
    @classmethod
    def setUpClass(cls):
        # The same Mask.dds for every test: made once by the command line, then copied into each mod.
        with tempfile.TemporaryDirectory() as folder:
            mod = Path(folder) / "mod"
            make_mod(mod)
            code, out = cli(mod / "BodyDiffuse.dds", "--grid", "2x2", "--cells", "1", "-o", str(mod / "Mask.dds"),
                            script="create_oilskin_body_mask.py")
            if code:
                raise AssertionError(out)
            cls.mask = (mod / "Mask.dds").read_bytes()

    def setUp(self):
        super().setUp()
        (self.mod / "Mask.dds").write_bytes(self.mask)
        self.app = install_ui.InstallWindow(self.window, self.mod, self.ini)
        self.window.update()

    def preview_and_apply(self, ids=(1,)):
        app = self.app
        app.mode.set("file")
        app.source.set("Mask.dds")
        app.checked = set(ids)
        with mock.patch.object(messagebox, "showerror") as shown:
            app.preview()
            self.assertFalse(shown.called, shown.call_args)
            self.assertIsNotNone(app.plan)
            app.apply()
            self.assertFalse(shown.called, shown.call_args)
        self.window.update()

    def test_title_shows_version(self):
        self.assertIn(__version__, self.window.title())

    def test_apply_then_undo(self):
        original = self.ini.read_bytes()
        self.preview_and_apply()
        self.assertNotEqual(self.ini.read_bytes(), original)
        with mock.patch.object(messagebox, "askyesno", return_value=True), \
                mock.patch.object(messagebox, "showerror") as shown:
            self.app.undo()
            self.assertFalse(shown.called, shown.call_args)
        self.assertEqual(self.ini.read_bytes(), original)

    def test_undo_after_user_edit_asks_then_keeps_edits(self):
        original = self.ini.read_bytes()
        self.preview_and_apply()
        edited = edit_like_a_user(self.ini.read_bytes())
        self.ini.write_bytes(edited)
        self.app.load_draws()
        # First question: undo? Second: remove only the toolkit's lines?  Answer no to the second.
        with mock.patch.object(messagebox, "askyesno", side_effect=[True, False]) as asked, \
                mock.patch.object(messagebox, "showerror") as shown:
            self.app.undo()
            self.assertEqual(asked.call_count, 2)
            self.assertFalse(shown.called, shown.call_args)
        self.assertEqual(self.ini.read_bytes(), edited)
        with mock.patch.object(messagebox, "askyesno", return_value=True), \
                mock.patch.object(messagebox, "showerror") as shown:
            self.app.undo()
            self.assertFalse(shown.called, shown.call_args)
        self.assertEqual(self.ini.read_bytes(), edit_like_a_user(original))

    def test_unexpected_error_is_reported_and_logged(self):
        log = self.tmp / "error.log"
        button = tk.Button(self.window, command=lambda: Path("x").no_such_method())
        with mock.patch.object(oilskin_errors, "log_path", return_value=log), \
                mock.patch.object(messagebox, "showerror") as shown:
            button.invoke()
        self.assertTrue(shown.called)
        text = shown.call_args.args[1]
        self.assertIn("AttributeError", text)
        self.assertIn(str(log), text)
        report = log.read_text(encoding="utf-8")
        self.assertIn(__version__, report)
        self.assertIn("no_such_method", report)
        self.assertIn("Python " + sys.version.split()[0], report)


    def test_new_connection_gets_a_character_slot_with_the_typed_name(self):
        from oilskin_slot import slot_info
        self.assertEqual(self.app.panel_name.get(), "mod")
        self.app.panel_name.set("시그리드 · 체육복")
        self.preview_and_apply()
        token, _, picture = slot_info(self.ini.read_bytes())
        self.assertTrue((self.mod / picture).is_file())
        self.assertTrue(self.app.slot_button.instate(["disabled"]))

    def test_another_texture_starts_a_new_mask(self):
        self.preview_and_apply()
        self.app.load_draws()
        self.assertEqual(self.app.mode.get(), "file")
        hooked = sorted(self.app.hooked)
        other = [d.id for d in self.app.rows if d.id not in self.app.hooked]
        # Pretend the mod draws its connected part and the rest from two textures.
        self.app.groups = [([Path("Upper.dds")], tuple(hooked)), ([Path("Lower.dds")], tuple(other))]
        self.app.choose_group(1)
        self.assertEqual(self.app.mode.get(), "edit")
        self.assertEqual(self.app.source.get(), "")
        self.assertIn("Lower.dds", self.app.message.get())
        self.app.choose_group(0)
        self.assertEqual(self.app.mode.get(), "file")
        self.assertTrue(self.app.source.get().endswith(".dds"))

    def test_older_connection_gets_its_slot_from_the_button(self):
        from oilskin_slot import slot_info
        original = self.ini.read_bytes()
        code, out = cli(self.mod, "--ini", "Body.ini", "--draws", "1", "--mask", "Mask.dds", "--no-slot", "--apply")
        self.assertEqual(code, 0, out)
        self.app.load_draws()
        self.assertFalse(self.app.slot_button.instate(["disabled"]))
        self.app.panel_name.set("Rina")
        with mock.patch.object(messagebox, "showerror") as shown:
            self.app.add_slot()
            self.assertFalse(shown.called, shown.call_args)
        self.assertIsNotNone(slot_info(self.ini.read_bytes()))
        self.assertTrue(self.app.slot_button.instate(["disabled"]))
        self.assertEqual(self.app.panel_name.get(), "Rina")
        with mock.patch.object(messagebox, "askyesno", return_value=True):
            self.app.undo()
        self.assertEqual(self.ini.read_bytes(), original)

    def test_edited_connection_gets_its_slot_from_the_button_with_a_backup(self):
        from oilskin_slot import slot_info
        code, out = cli(self.mod, "--ini", "Body.ini", "--draws", "1", "--mask", "Mask.dds", "--no-slot", "--apply")
        self.assertEqual(code, 0, out)
        edited = edit_like_a_user(self.ini.read_bytes())
        self.ini.write_bytes(edited)
        self.app.load_draws()
        self.assertFalse(self.app.slot_button.instate(["disabled"]))
        with mock.patch.object(messagebox, "showerror") as shown:
            self.app.add_slot()
            self.assertFalse(shown.called, shown.call_args)
        self.assertIsNotNone(slot_info(self.ini.read_bytes()))
        self.assertEqual((self.mod / "Body.ini.pre-oilskin-slot.bak").read_bytes(), edited)
        self.assertIn("Body.ini.pre-oilskin-slot.bak", self.app.message.get())
        self.assertTrue(self.app.slot_button.instate(["disabled"]))

    def test_connected_parts_stay_marked_under_a_detail_layer(self):
        self.app.effect.set("both")
        self.preview_and_apply(ids=(1, 2))
        self.assertEqual(self.app.hooked, {1, 2})
        self.assertTrue(self.app.table.winfo_ismapped(), "an installed INI shows its marked list")

    def test_connected_parts_are_marked_and_more_can_join(self):
        self.preview_and_apply(ids=(1,))
        app = self.app
        self.assertEqual(app.hooked, {1})
        self.assertIn(oilskin_i18n.tr("광택 연결됨"), app.draws.set("1", "label") if "label" in app.draws["columns"]
                      else " ".join(map(str, app.draws.item("1", "values"))))
        self.assertEqual(app.mode.get(), "file")
        self.assertEqual(Path(app.source.get()), (self.mod / "OilSkin_Body_Mask.dds").resolve())
        app.checked = {2}
        with mock.patch.object(messagebox, "showerror") as shown:
            app.preview()
            self.assertFalse(shown.called, shown.call_args)
            self.assertIsNotNone(app.plan)
            app.apply()
            self.assertFalse(shown.called, shown.call_args)
        self.assertEqual(app.hooked, {1, 2})

    def without_normal(self):
        """A mod whose draws have no normal the toolkit can identify."""
        data = self.ini.read_bytes()
        self.assertIn(b"ps-t1 = ResourceBodyNormalMap\r\n", data)
        self.ini.write_bytes(data.replace(b"ps-t1 = ResourceBodyNormalMap\r\n", b""))
        self.app.load_draws()
        self.app.mode.set("file")
        self.app.source.set("Mask.dds")
        self.app.checked = {1, 2}

    def test_no_usable_normal_keeps_checks_and_says_why(self):
        self.without_normal()
        app = self.app
        app.effect.set("normal")
        with mock.patch.object(messagebox, "showwarning") as warned, mock.patch.object(messagebox, "showerror") as failed:
            app.preview()
            self.assertTrue(warned.called)
            self.assertFalse(failed.called, failed.call_args)
        self.assertIn(oilskin_i18n.tr("원본 노말을 하나로 확인할 수 없습니다."), warned.call_args.args[1])
        self.assertEqual(app.checked, {1, 2})
        self.assertIsNone(app.plan)

    def test_no_usable_normal_offers_shine_only(self):
        self.without_normal()
        app = self.app
        original = self.ini.read_bytes()
        app.effect.set("both")
        with mock.patch.object(messagebox, "askyesno", return_value=False) as asked:
            app.preview()
            self.assertTrue(asked.called)
        self.assertEqual((app.checked, app.effect.get(), app.plan), ({1, 2}, "both", None))
        with mock.patch.object(messagebox, "askyesno", return_value=True), \
                mock.patch.object(messagebox, "showerror") as failed:
            app.preview()
            self.assertFalse(failed.called, failed.call_args)
        self.assertEqual((app.checked, app.effect.get()), ({1, 2}, "mask"))
        self.assertEqual(app.plan.draw_ids, (1, 2))
        self.assertEqual(self.ini.read_bytes(), original)

    def test_partly_usable_normals_still_preview_the_rest(self):
        data = self.ini.read_bytes()
        marker = b"if $swap == 1\r\n"
        self.assertIn(marker, data)
        # From here on the normal slot holds something else, so the two later draws have no usable normal.
        self.ini.write_bytes(data.replace(marker, b"ps-t1 = ResourceBodyDiffuse\r\n" + marker))
        app = self.app
        app.load_draws()
        app.mode.set("file")
        app.source.set("Mask.dds")
        app.checked = {1, 2}
        app.effect.set("normal")
        with mock.patch.object(messagebox, "showwarning") as warned, mock.patch.object(messagebox, "showerror") as failed:
            app.preview()
            self.assertFalse(failed.called, failed.call_args)
            self.assertFalse(warned.called)
        self.assertEqual(app.plan.draw_ids, (1,))
        self.assertEqual(app.checked, {1})

    def test_picking_a_texture_checks_every_part_drawn_with_it(self):
        make_called_mod(self.mod)
        app = self.app
        app.load_draws()
        self.window.update()
        labels = app.group_labels
        self.assertEqual(len(labels), 2)
        self.assertIn("BodyDiffuse.dds", labels[0])
        self.assertIn("HairDiffuse.dds", labels[1])
        self.assertEqual(len(app.group_buttons.winfo_children()), 2)
        # The body texture looks like skin, so it starts checked (3.3); the hair does not.
        self.assertIn("피부 후보", labels[0])
        self.assertNotIn("피부 후보", labels[1])
        self.assertEqual({row.label for row in app.rows if row.id in app.checked}, {"Arms", "Legs", "Shoes"})
        # The texture buttons come first; the list is folded until it is asked for.
        self.assertFalse(app.table.winfo_ismapped())
        app.group_buttons.winfo_children()[0].invoke()
        self.assertEqual(app.checked, set())
        app.group_buttons.winfo_children()[0].invoke()
        self.assertEqual({row.label for row in app.rows if row.id in app.checked}, {"Arms", "Legs", "Shoes"})
        app.show_list.set(True)
        app.update_list()
        self.window.update()
        self.assertTrue(app.table.winfo_ismapped())
        app.choose_group(0)
        names = {row.label for row in app.rows if row.id in app.checked}
        self.assertEqual(names, {"Arms", "Legs", "Shoes"})
        self.assertEqual(app.preferred_atlas.name, "BodyDiffuse.dds")
        app.choose_group(1)
        self.assertEqual({row.label for row in app.rows if row.id in app.checked}, {"Hair"})
        # The choice can still be changed by hand.
        app.toggle_row(str(next(row.id for row in app.rows if row.label == "Arms")))
        self.assertEqual({row.label for row in app.rows if row.id in app.checked}, {"Hair", "Arms"})

    def two_textures(self):
        """Pretend the mod draws part 1 from an upper and parts 2-3 from a lower body texture."""
        app = self.app
        app.groups = [([self.mod / "UpperBodyDiffuse.dds"], [1]), ([self.mod / "LowerBodyDiffuse.dds"], [2, 3])]
        app.checked = set()
        app.show_groups()
        for button in app.group_buttons.winfo_children():
            button.invoke()
        self.window.update()

    def test_two_textures_get_a_mask_each_in_one_apply(self):
        from PIL import Image, ImageDraw
        from oilskin_ini_patch import block_masks, hooked_masks
        from oilskin_mask_editor import MaskSelection
        original = self.ini.read_bytes()
        app = self.app
        self.two_textures()
        self.assertEqual(app.checked, {1, 2, 3})
        self.assertEqual(len(app.texture_jobs()), 2)
        self.assertTrue(app.share_check.winfo_ismapped())
        self.assertEqual(app.mode.get(), "edit")
        self.assertTrue(app.mode_buttons["file"].instate(["disabled"]))
        self.assertTrue(app.effect_buttons["both"].instate(["disabled"]))
        masks = []
        for box in ((0, 0, 31, 31), (32, 32, 63, 63)):
            mask = Image.new("L", (64, 64))
            ImageDraw.Draw(mask).rectangle(box, fill=255)
            masks.append(MaskSelection(self.mod / "BodyDiffuse.dds", None, (), mask))
        with mock.patch.object(install_ui, "select_mask", return_value=masks) as opened, \
                mock.patch.object(messagebox, "showerror") as shown:
            app.preview()
            self.assertFalse(shown.called, shown.call_args)
            self.assertEqual([name for name, _, _ in opened.call_args.kwargs["textures"]],
                             ["UpperBodyDiffuse.dds", "LowerBodyDiffuse.dds"])
            self.assertEqual(len(app.plan.masks()), 2)
            app.apply()
            self.assertFalse(shown.called, shown.call_args)
        data = self.ini.read_bytes()
        self.assertEqual(block_masks(data), ["OilSkin_Body_Mask.dds", "OilSkin_Body_Mask_2.dds"])
        self.assertEqual(len(hooked_masks(data)), 3)
        with mock.patch.object(messagebox, "askyesno", return_value=True):
            app.undo()
        self.assertEqual(self.ini.read_bytes(), original)
        self.assertFalse((self.mod / "OilSkin_Body_Mask_2.dds").exists())

    def selection(self, box):
        from PIL import ImageDraw
        from oilskin_mask_editor import MaskSelection
        mask = Image.new("L", (64, 64))
        ImageDraw.Draw(mask).rectangle(box, fill=255)
        return MaskSelection(self.mod / "BodyDiffuse.dds", None, (), mask)

    def test_an_edited_mask_stays_with_its_texture(self):
        app = self.app
        self.two_textures()
        upper, lower = app.group_buttons.winfo_children()
        masks = {"UpperBodyDiffuse.dds": self.selection((0, 0, 31, 31)), "LowerBodyDiffuse.dds": self.selection((32, 32, 63, 63))}
        with mock.patch.object(install_ui, "select_mask", side_effect=lambda *_, prefer, **__: masks[prefer.name]) as opened, \
                mock.patch.object(messagebox, "showerror") as shown:
            lower.invoke()
            app.preview()
            first = app.plan.payload
            lower.invoke(), upper.invoke()
            self.assertEqual(app.checked, {2, 3})
            app.preview()
            self.assertEqual(opened.call_count, 2)
            self.assertIsNone(opened.call_args.kwargs["previous"])
            self.assertNotEqual(app.plan.payload, first)
            # Both masks are kept: going back, or applying both together, asks for nothing again.
            lower.invoke(), upper.invoke()
            app.preview()
            self.assertEqual((app.plan.draw_ids, app.plan.payload), ((1,), first))
            lower.invoke()
            app.preview()
            self.assertEqual(len(app.plan.masks()), 2)
            self.assertEqual(opened.call_count, 2)
            self.assertFalse(shown.called, shown.call_args)

    def test_list_checks_follow_the_connected_texture(self):
        app = self.app
        self.preview_and_apply(ids=(2,))
        app.groups = [([self.mod / "UpperBodyDiffuse.dds"], [1]), ([self.mod / "LowerBodyDiffuse.dds"], [2, 3])]
        app.checked = set()
        app.show_groups()
        app.selection_changed()
        app.toggle_row("3")   # the connected texture: its own mask
        self.assertEqual((app.mode.get(), Path(app.source.get()).name), ("file", "OilSkin_Body_Mask.dds"))
        app.source.set("Mask.dds")
        app.toggle_row("2")   # same texture: a mask chosen by hand stays
        self.assertEqual(app.source.get(), "Mask.dds")
        app.toggle_row("2"), app.toggle_row("3"), app.toggle_row("1")
        self.assertEqual((app.checked, app.mode.get(), app.source.get()), ({1}, "edit", ""))
        app.toggle_row("3")   # both: only the texture without gloss needs a new mask
        with mock.patch.object(install_ui, "select_mask", return_value=self.selection((32, 0, 63, 31))) as opened, \
                mock.patch.object(messagebox, "showerror") as shown:
            app.preview()
            self.assertFalse(shown.called, shown.call_args)
        self.assertEqual(opened.call_args.kwargs["prefer"].name, "UpperBodyDiffuse.dds")
        self.assertEqual([path.name for path in app.plan.masks()], ["OilSkin_Body_Mask_2.dds", "OilSkin_Body_Mask.dds"])

    def test_conflict_with_several_textures_does_not_offer_detail_only(self):
        self.ini.write_bytes(self.ini.read_bytes().replace(
            b"drawindexed = 300, 0, 0", b"ps-t126 = ResourceBodyDiffuse\r\ndrawindexed = 300, 0, 0"))
        app = self.app
        app.load_draws()
        self.two_textures()
        masks = [self.selection((0, 0, 31, 31)), self.selection((32, 32, 63, 63))]
        with mock.patch.object(install_ui, "select_mask", return_value=masks):
            app.preview()
            self.window.update()
            self.assertTrue(app.conflict_panel.winfo_ismapped())
            self.assertFalse(app.conflict_normal.winfo_ismapped())
            self.assertIn("하나만", app.conflict_help.get())
            app.group_buttons.winfo_children()[1].invoke()
            app.preview()
            self.window.update()
            self.assertTrue(app.conflict_normal.winfo_ismapped())

    def test_language_switch_keeps_the_connected_mark(self):
        import re
        self.ini.write_bytes(re.sub(rb"; (Body|Arms|Legs) \(\d+\)\r\n\s*", b"", self.ini.read_bytes()))
        app = self.app
        app.load_draws()
        self.preview_and_apply()
        with mock.patch.object(oilskin_i18n, "_preference_path", return_value=self.tmp / "language.txt"):
            for _ in range(3):
                app.ui.toggle()
                self.assertEqual(app.draws.set("1", "part"),
                                 oilskin_i18n.tr("주석 없음") + "  ·  " + oilskin_i18n.tr("광택 연결됨"))
                self.assertEqual(app.draws.set("2", "part"), oilskin_i18n.tr("주석 없음"))

    def test_textures_with_the_same_picture_share_a_mask_by_themselves(self):
        """Some mods give one picture two names (AstraTorsoA and AstraLegsA). That is one mask."""
        import shutil
        app = self.app
        shutil.copy(self.mod / "BodyDiffuse.dds", self.mod / "LegsDiffuse.dds")
        app.groups = [([self.mod / "BodyDiffuse.dds"], [1]), ([self.mod / "LegsDiffuse.dds"], [2, 3])]
        app.checked = set()
        app.show_groups()
        for button in app.group_buttons.winfo_children():
            button.invoke()
        self.window.update()
        self.assertEqual(app.texture_jobs(), [(0, [1, 2, 3])])
        self.assertFalse(app.share_check.winfo_ismapped())
        self.assertFalse(app.effect_buttons["both"].instate(["disabled"]))
        self.assertIn("마스크 하나로", app.message.get())

    def test_a_mostly_shared_layout_turns_on_one_mask(self):
        """AstraTorsoA and AstraLegsA differ in one quarter only: one mask for all starts on, and stays a choice."""
        app = self.app
        with Image.open(self.mod / "BodyDiffuse.dds") as image:
            legs = image.convert("RGBA")
        legs.paste((255, 0, 0, 255), (0, 0, 32, 32))
        legs.save(self.mod / "LegsDiffuse.dds")
        app.groups = [([self.mod / "BodyDiffuse.dds"], [1]), ([self.mod / "LegsDiffuse.dds"], [2, 3])]
        app.checked = set()
        app.show_groups()
        for button in app.group_buttons.winfo_children():
            button.invoke()
        self.window.update()
        self.assertTrue(app.share_mask.get())
        self.assertTrue(app.share_check.winfo_ismapped())
        self.assertEqual(len(app.texture_jobs()), 1)
        self.assertIn("대부분 같아서", app.message.get())
        app.share_mask.set(False)
        app.selection_changed()
        self.assertEqual(len(app.texture_jobs()), 2)
        # Unchecking down to one texture forgets the choice.
        app.share_mask.set(True)
        app.group_buttons.winfo_children()[1].invoke()
        self.assertFalse(app.share_mask.get())

    def test_after_one_texture_the_next_skin_texture_is_offered(self):
        """Applying one texture of an INI checks the skin textures still without gloss and says so."""
        make_called_mod(self.mod)
        app = self.app
        with mock.patch.object(app, "skin_groups", return_value=[0, 1]):
            app.load_draws()
            body = sorted(app.groups[0][1])
            self.preview_and_apply(ids=body)
        hair = set(app.groups[1][1])
        self.assertEqual(app.checked, hair)
        self.assertEqual(app.mode.get(), "edit")
        self.assertIn("HairDiffuse.dds", app.message.get())
        self.assertIn("이어서", app.message.get())

    def test_one_mask_for_textures_with_the_same_layout(self):
        app = self.app
        self.two_textures()
        app.share_mask.set(True)
        app.selection_changed()
        self.assertEqual(app.texture_jobs(), [(0, [1, 2, 3])])
        self.assertFalse(app.mode_buttons["file"].instate(["disabled"]))
        self.preview_and_apply(ids=(1, 2, 3))
        from oilskin_ini_patch import block_masks
        self.assertEqual(block_masks(self.ini.read_bytes()), ["OilSkin_Body_Mask.dds"])

    def test_editor_opens_on_the_picked_texture(self):
        import oilskin_mask_editor as editor
        from oilskin_mod_files import dds_resources
        make_called_mod(self.mod)
        top = tk.Toplevel(self.window)
        opened = editor.Editor(top, self.mod.resolve(), dds_resources(self.mod.resolve()), accept_selection=True,
                               prefer=self.mod.resolve() / "HairDiffuse.dds")
        self.assertEqual(opened.paths[opened.atlas.get()].name, "HairDiffuse.dds")
        self.window.update()
        top.destroy()

    def test_language_button_cycles_three_languages(self):
        with mock.patch.object(oilskin_i18n, "_preference_path", return_value=self.tmp / "language.txt"):
            seen = []
            for _ in range(3):
                self.app.ui.toggle()
                self.window.update()
                seen.append((oilskin_i18n.language, self.window.title()))
            self.assertEqual(sorted(code for code, _ in seen), ["en", "ko", "zh"])
            titles = dict(seen)
            self.assertIn("캐릭터 연결", titles["ko"])
            self.assertIn("Connect", titles["en"]) if "Connect" in titles["en"] else self.assertNotIn("캐릭터", titles["en"])
            self.assertIn("连接角色", titles["zh"])


class EditorGui(WindowCase):
    def setUp(self):
        from oilskin_mod_files import dds_resources
        import oilskin_mask_editor as editor
        self.module = editor
        super().setUp()
        self.editor = editor.Editor(self.window, self.mod.resolve(), dds_resources(self.mod.resolve()))
        self.window.update()
        key = next(k for k, path in self.editor.paths.items() if path.name == "BodyDiffuse.dds")
        self.editor.atlas.set(key)
        self.editor.load_maps()
        self.window.update()
        self.assertIsNotNone(self.editor.mask)

    def alive(self):
        try:
            return bool(self.window.winfo_exists())
        except tk.TclError:
            return False

    def test_texture_tabs_keep_their_own_mask(self):
        from oilskin_mod_files import dds_resources
        (self.mod / "LowerBodyDiffuse.dds").write_bytes((self.mod / "BodyDiffuse.dds").read_bytes())
        top = tk.Toplevel(self.window)
        textures = [("Upper", self.mod.resolve() / "BodyDiffuse.dds", None),
                    ("Lower", self.mod.resolve() / "LowerBodyDiffuse.dds", None)]
        with mock.patch("oilskin_suggest.suggest_mask", side_effect=lambda base, ref: (Image.new("L", base.size), "none")):
            editor = self.module.Editor(top, self.mod.resolve(), dds_resources(self.mod.resolve()), textures=textures)
            self.window.update()
            self.assertEqual(editor.paths[editor.atlas.get()].name, "BodyDiffuse.dds")
            editor.commit(self.module.TileEdit(2, 2, (1,), 255))
            upper = editor.mask.copy()
            editor.tab.set(1)
            editor.switch_tab()
            self.window.update()
            self.assertEqual(editor.paths[editor.atlas.get()].name, "LowerBodyDiffuse.dds")
            self.assertIsNone(editor.mask.getbbox())
            # An empty tab stops the accept and is shown.
            editor.tab.set(0)
            editor.switch_tab()
            with mock.patch.object(editor.message, "showerror") as told:
                editor.export()
                self.assertTrue(told.called)
            self.assertEqual(editor.tab.get(), 1)
            editor.commit(self.module.TileEdit(2, 2, (4,), 255))
            editor.tab.set(0)
            editor.switch_tab()
            self.assertEqual(list(editor.mask.getdata()), list(upper.getdata()))
            editor.export()
        self.assertEqual([sel.atlas.name for sel in editor.result], ["BodyDiffuse.dds", "LowerBodyDiffuse.dds"])
        self.assertEqual(list(editor.result[0].mask.getdata()), list(upper.getdata()))
        self.assertNotEqual(editor.result[1].mask.getbbox(), None)

    def test_hidden_tab_follows_a_language_switch(self):
        from oilskin_mod_files import dds_resources
        mod = self.mod.resolve()
        (mod / "LowerBodyDiffuse.dds").write_bytes((mod / "BodyDiffuse.dds").read_bytes())
        with mock.patch.object(oilskin_i18n, "_preference_path", return_value=self.tmp / "language.txt"):
            editor = self.module.Editor(tk.Toplevel(self.window), mod, dds_resources(mod), textures=[
                ("Upper", mod / "BodyDiffuse.dds", None), ("Lower", mod / "LowerBodyDiffuse.dds", None)])
            self.window.update()
            editor.tab.set(1)
            editor.switch_tab()
            self.window.update()
            editor.ui.toggle()
            editor.tab.set(0)
            editor.switch_tab()
            self.assertEqual(editor.source.get(), editor.SAME)
            editor.atlas.set(next(k for k, path in editor.paths.items() if path.name == "BodyNormalMap.dds"))
            with mock.patch.object(editor.message, "showerror") as shown, \
                    mock.patch.object(editor.message, "askyesno", return_value=True):
                editor.load_maps()
                self.assertFalse(shown.called, shown.call_args)
            self.assertEqual(editor.loaded, (editor.atlas.get(), editor.SAME))
            self.window.update()
            editor.ui.toggle(), editor.ui.toggle()

    def test_wrong_cell_numbers_are_explained_in_the_window_language(self):
        for text in ("9", "x", "3-1", ""):
            self.editor.tile_numbers.set(text)
            with mock.patch.object(self.editor.message, "showerror") as shown:
                self.editor.apply_tile_numbers()
            self.assertIn(oilskin_i18n.tr("1~{last} 사이의 칸 번호를 입력하세요. 예: 1, 3-4", last=4), shown.call_args.args)
        self.assertEqual(self.editor.edits, [])

    def test_close_asks_only_when_there_is_unsaved_work(self):
        editor = self.editor
        editor.commit(self.module.TileEdit(2, 2, (1,), 255))
        with mock.patch.object(editor.message, "askyesno", return_value=False) as asked:
            editor.close()
            self.assertTrue(asked.called)
        self.assertTrue(self.alive())
        with mock.patch.object(editor.message, "askyesno", return_value=True):
            editor.close()
        self.assertFalse(self.alive())

    def test_close_without_edits_does_not_ask(self):
        with mock.patch.object(self.editor.message, "askyesno") as asked:
            self.editor.close()
            self.assertFalse(asked.called)
        self.assertFalse(self.alive())

    def test_saved_mask_can_be_loaded_again(self):
        editor = self.editor
        editor.commit(self.module.TileEdit(2, 2, (1, 4), 255))
        expected = editor.mask.copy()
        target = self.mod / "Saved_Mask.dds"
        with mock.patch.object(editor.dialog, "asksaveasfilename", return_value=str(target)), \
                mock.patch.object(editor.message, "showinfo"), mock.patch.object(editor.message, "showerror") as failed:
            editor.export()
            self.assertFalse(failed.called, failed.call_args)
        self.assertFalse(editor.dirty)
        editor.undo()
        self.assertIsNone(editor.mask.getbbox())
        with mock.patch.object(editor.dialog, "askopenfilename", return_value=str(target)), \
                mock.patch.object(editor.message, "askyesno", return_value=True), \
                mock.patch.object(editor.message, "showerror") as failed:
            editor.import_mask()
            self.assertFalse(failed.called, failed.call_args)
        import numpy as np
        difference = np.abs(np.asarray(editor.mask, dtype=int) - np.asarray(expected, dtype=int))
        self.assertLessEqual(int(difference.max()), 3)
        editor.undo()
        self.assertIsNone(editor.mask.getbbox())


class OptimizeGuiTests(WindowCase):
    def _make_legacy_mod(self, folder, token="1122334455667788"):
        from test_oilskin_optimize import _legacy_per_draw_patch
        from oilskin_mask_dds import dds_bytes
        ini = make_mod(folder)
        raw = ini.read_bytes()
        legacy = _legacy_per_draw_patch(raw, token=token, hook_draw_indices=(0, 1, 2), with_slot=True)
        ini.write_bytes(legacy)
        img = Image.new("L", (64, 64), 0)
        img.paste(255, (0, 0, 32, 32))
        (folder / "OilSkin_Body_Mask.dds").write_bytes(dds_bytes(img))
        (folder / f"OilSkin_Name_{token[:8]}.dds").write_bytes(dds_bytes(Image.new("L", (16, 16), 255)))
        return ini

    def test_single_mod_optimize_button_upgrades_legacy_hook_and_dds(self):
        import struct
        self._make_legacy_mod(self.mod)
        app = install_ui.InstallWindow(self.window, self.mod, self.ini)
        self.window.update()
        self.assertFalse(app.optimize_button.instate(["disabled"]))
        with mock.patch.object(messagebox, "askyesno", return_value=True), \
                mock.patch.object(messagebox, "showerror") as failed:
            app.optimize_current()
            self.assertFalse(failed.called, failed.call_args)
        self.window.update()
        self.assertTrue(app.optimize_button.instate(["disabled"]))
        patched = self.ini.read_text(encoding="utf-8")
        self.assertEqual(patched.count("run = CommandListOilSkinMaskTK1122334455667788Begin"), 1)
        fmt = struct.unpack_from("<I", (self.mod / "OilSkin_Body_Mask.dds").read_bytes(), 128)[0]
        self.assertEqual(fmt, 80)
        ini_baks = [p.name for p in self.mod.iterdir() if ".ini.bak" in p.name]
        dds_baks = [p.name for p in self.mod.iterdir() if ".dds.bak" in p.name]
        self.assertEqual(len(ini_baks), 1)
        self.assertEqual(dds_baks, [])

    def test_batch_optimize_window_preview_table_and_selective_apply(self):
        mods = self.tmp / "Mods"
        mod_a = mods / "1.0 CharA"
        mod_b = mods / "1.1 CharB"
        mod_manual = mods / "1.2 CharManual"
        self._make_legacy_mod(mod_a, token="AAAAAAAAAAAAAAAA")
        self._make_legacy_mod(mod_b, token="BBBBBBBBBBBBBBBB")
        manual_ini = make_mod(mod_manual)
        manual_ini.write_text(
            manual_ini.read_text(encoding="utf-8") + "\nrun = CommandList\\KatFXMatcap\\OilSkin\n",
            encoding="utf-8",
        )
        app = install_ui.InstallWindow(self.window, mod_a, mod_a / "Body.ini")
        self.window.update()
        batch = install_ui.BatchOptimizeWindow(self.window, mods, on_done=app.load_draws)
        self.window.update()
        rows = batch.tree.get_children()
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(batch.selected), 2)
        # Keep only the first mod checked and apply
        first_idx = min(batch.selected)
        batch.selected = {first_idx}
        batch.populate_rows()
        with mock.patch.object(messagebox, "askyesno", return_value=True), \
                mock.patch.object(messagebox, "showinfo") as info, \
                mock.patch.object(messagebox, "showerror") as failed:
            batch.apply_selected()
            self.assertFalse(failed.called, failed.call_args)
            self.assertTrue(info.called)
        # Re-scan now leaves only 1 optimizable mod
        self.assertEqual(len(batch.selected), 1)
        batch.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=1)

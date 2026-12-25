"""What was a question of taste until 1.9 (decided() in kodi-polish.sh, others() in forest_settings.py): the watched badge on a poster,
the search without Google's suggestions, Kodi's American spelling, no notice that Trakt is there. On a throw-away Kodi tree; the
files below hold only the skin's own lines that the patch looks for."""
import apart        # first: the settings of this machine stay out of it
import json, shutil, unittest
import xml.etree.ElementTree as E
from pathlib import Path
from unittest import mock

import test_settings
from test_tv_episode_format import Box
from test_settings import f

HERE = "addons/skin.arctic.fuse.2"
NAME = '<include content="Object_Control" condition="![$PARAM[use_label]]">\n<param name="control">textbox</param>\n<font>font_mini</font>\n<label>$INFO[$PARAM[listitem].Label]</label>\n<textcolor>main_fg_70</textcolor>\n</include>\n'
BADGES = '<include %s content="Object_Indicator">\n<param name="affix">a</param></include><include content="Object_SelectBox" condition="$PARAM[selected]"><param name="affix">a</param></include>'
TYPED = "Window.IsVisible(1185) + String.IsEmpty(Control.GetLabel(9099).index(1))"
SKIN = {
    "Includes_Layouts.xml": '<includes><include name="Layout_Labels"><definition><control type="group">' + NAME
    + '</control></definition></include><include name="Layout_Poster"><definition><control type="group">'
                            + BADGES % 'condition="!$PARAM[selected] + $PARAM[indicator]"'
                            + '</control></definition></include><include name="Layout_Card"><definition>' + BADGES % 'condition="!$PARAM[selected]"'
                            + '</definition></include></includes>',
    "Includes_Expressions.xml": '<includes><expression name="Exp_AutoCompletion_IsEnabled">[System.HasAddon(plugin.program.autocompletion)]</expression></includes>',
    "Includes_Search.xml": '<includes><include name="keys"><ondown condition="![%s]">SetFocus(9993,0,absolute)</ondown><ondown condition="%s">SetFocus(5098)</ondown></include></includes>' % ((TYPED,) * 2),
    "Includes_Keyboard.xml": '<includes>\n<include name="k"><onup>3</onup><ondown>3</ondown><content>plugin://plugin.program.autocompletion?info=autocomplete&amp;&amp;id=$INFO[Control.GetLabel(312).index(1)]</content></include></includes>'}


class InTheSkin(Box):
    def run_it(self): self.run_script("kodi-polish.sh")

    def read(self, name): return (self.kodi / HERE / "1080i" / name).read_text(encoding="utf-8")

    def setUp(self):
        super().setUp(); self.write(HERE, {"1080i/" + n: t for n, t in SKIN.items()}); self.run_it()

    def test_a_second_start_changes_nothing(self):
        once = self.tree(HERE); self.run_it(); self.assertEqual(self.tree(HERE), once)
        for name in SKIN: E.fromstring(self.read(name).encode())

    def test_the_badge_is_inside_a_poster_in_focus_or_not(self):
        layouts = E.fromstring(self.read("Includes_Layouts.xml").encode()); at = {}
        for i in layouts.findall("include"):
            at[i.get("name")] = [{p.get("name"): p.text for p in c.findall("param")} for c in i.iter("include") if c.get("content") in ("Object_Indicator", "Object_SelectBox")]
        for badge in at["Layout_Poster"]: self.assertEqual((badge["badge_centerbottom"], badge["badge_right"], badge["badge_size"]), ("32", "-2", "68"))
        self.assertEqual(len(at["Layout_Poster"]), 2); self.assertNotIn("badge_right", at["Layout_Card"][0])

    def test_a_poster_whose_badge_moved_keeps_all_of_it(self):
        self.write(HERE, {"1080i/Includes_Layouts.xml": SKIN["Includes_Layouts.xml"].replace(' + $PARAM[indicator]"', '"')})
        self.assertNotIn("badge_right", self.read("Includes_Layouts.xml"))
        self.run_it()
        self.assertNotIn("badge_right", self.read("Includes_Layouts.xml"))

    def test_a_long_name_on_home_is_fen_lights_short_one(self):
        names = E.fromstring(self.read("Includes_Layouts.xml").encode()).findall("include[@name='Layout_Labels']/definition/control/include")
        self.assertEqual([n.findtext("label") for n in names], ["$INFO[$PARAM[listitem].Label]", "$INFO[$PARAM[listitem].Property(fenlight.short)]"])
        there = "Window.IsVisible(home) + !Window.IsVisible(movieinformation) + !String.IsEmpty($PARAM[listitem].Property(fenlight.short))"
        self.assertEqual([n.findtext("visible") for n in names], ["![%s]" % there, there]); self.assertEqual({n.findtext("font") for n in names}, {"font_mini"})

    def test_nothing_goes_to_google_unless_it_is_asked_for(self):
        asked = lambda: E.fromstring(self.read("Includes_Expressions.xml").encode()).findtext("expression").startswith("[False + ")
        self.assertTrue(asked()); once = self.read("Includes_Expressions.xml")
        keys = E.fromstring(self.read("Includes_Keyboard.xml").encode())
        self.assertEqual(keys.findtext("include/content"), "$VAR[Path_Keyboard_Autocomplete]")
        self.assertEqual([v.get("condition") for v in keys.findall("variable/value")], ["$EXP[Exp_AutoCompletion_IsEnabled]"])
        said = self.tmp / "theme/forest.json"
        said.parent.mkdir(exist_ok=True)
        shutil.copy(Path(f.__file__), said.parent)
        said.write_text(json.dumps({"kodi": {"suggestions": True}}))
        self.run_it()
        self.assertFalse(asked())
        said.unlink(); self.run_it(); self.assertEqual(self.read("Includes_Expressions.xml"), once)


    def test_the_way_past_an_empty_list_of_suggestions(self):
        """Kodi does not go to a list without entries: a press would do nothing"""
        ways = lambda name, where: [(w.tag, w.get("condition"), w.text) for w in E.fromstring(self.read(name).encode()).find(where) if w.tag in ("onup", "ondown")]
        none = "Window.IsVisible(1185) + Integer.IsEqual(Container(9993).NumItems,0)"; some = "Integer.IsGreater(Container(3).NumItems,0)"
        self.assertEqual(ways("Includes_Search.xml", "include"), [("ondown", "![%s]" % none, "SetFocus(9993,0,absolute)"), ("ondown", none, "SetFocus(5098)")])
        self.assertEqual(ways("Includes_Keyboard.xml", "include"), [("onup", some, "3"), ("onup", "!" + some, "312"), ("ondown", some, "3"), ("ondown", "!" + some, "8001")])


US = "resource.language.en_us"
GUI = '<settings version="2">\n    <setting id="locale.language" default="true">resource.language.en_gb</setting>\n    <setting id="locale.country" default="true">%s</setting>\n</settings>\n'
HELPER = '<settings version="2">\n    <setting id="startup_notifications" default="true">true</setting>\n    <setting id="connection_notifications" default="true">true</setting>\n</settings>\n'


class InKodisFiles(test_settings.Base):
    def setUp(self):
        super().setUp()
        self.helper = self.kodi / "userdata/addon_data/plugin.video.themoviedb.helper/settings.xml"
        self.helper.parent.mkdir(parents=True)
        self.helper.write_text(HELPER, newline="\n")
        self.gui.write_text(GUI % "USA (12h)", newline="\n"); (self.kodi / "addons" / US).mkdir(parents=True); (self.kodi / "addons" / US / "addon.xml").write_text("<addon/>")

    def go(self): return f.others(self.kodi.as_posix(), self.t())

    def test_both_go_in_and_back(self):
        self.assertEqual(self.go(), ["english: american", "trakt_notice: off"]); self.assertEqual(self.go(), [])
        self.assertEqual(self.gui.read_text(), (GUI % "USA (12h)").replace(' default="true">resource.language.en_gb', ">" + US))
        self.assertEqual(self.helper.read_text(), HELPER.replace(' default="true">true', ">false", 1))
        self.put("english", "auto"); self.put("trakt_notice", True); self.assertEqual(self.go(), ["english: as it was", "trakt_notice: as it was"])
        self.assertEqual((self.gui.read_text(), self.helper.read_text()), (GUI % "USA (12h)", HELPER)); self.assertFalse((self.theme / "others-was.json").exists())

    def test_the_spelling_only_where_nothing_else_moves(self):
        for why, gui in (("another region", GUI % "UK (24h)"), ("another language", (GUI % "USA (12h)").replace("en_gb", "de_de"))):
            with self.subTest(why): self.gui.write_text(gui, newline="\n"); self.go(); self.assertEqual(self.gui.read_text(), gui)
        self.gui.write_text(GUI % "USA (24h)", newline="\n")
        (self.kodi / "addons" / US / "addon.xml").unlink()
        self.go()
        self.assertEqual(self.gui.read_text(), GUI % "USA (24h)", "without the add-on")

    def test_what_somebody_set_since_stays(self):
        self.go(); mine = self.gui.read_text().replace(US, "resource.language.fr_fr"); self.gui.write_text(mine, newline="\n"); self.put("english", "auto"); self.go()
        self.assertEqual(self.gui.read_text(), mine); self.assertNotIn("english", json.loads((self.theme / "others-was.json").read_text()))

    def test_never_while_kodi_is_open_and_never_a_file_that_is_not_there(self):
        with mock.patch.object(f, "kodi_open", lambda: True): self.assertEqual(self.go(), [])
        self.assertEqual(self.helper.read_text(), HELPER); self.helper.unlink(); self.gui.unlink(); self.assertEqual(self.go(), []); self.assertFalse(self.helper.exists())


if __name__ == "__main__": unittest.main()

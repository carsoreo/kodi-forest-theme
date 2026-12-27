"""kodi-polish.sh's changes that make things easier to read or see, on the TV's own skin files: from the skin's original
files, and from the files the previous version left on the TV."""
import apart        # first: the settings of this machine stay out of it
import re
import shutil
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_tv_scripts import SKIN, UPSTREAM, Base
from test_ui_theme import contrast

SEASON = "![Container.Content(seasons) | [Container.Content(episodes) + String.Contains(Container.FolderPath,build_episode_list)]]"


def include(t, name):
    i = t.index('<include name="%s">' % name)
    j = t.find("<include name=", i + 10)
    return t[i:j if j > 0 else len(t)]


@unittest.skipUnless(UPSTREAM.is_dir(), "tests/upstream/tv (the real add-on files) is not here")
class Clarity(Base):
    layer = "upstream"

    def boxes(self):
        """a box with the skin's original files, and one with the files the previous version left"""
        yield "fresh", self.box()
        box = self.box(); shutil.rmtree(box.addons); shutil.copytree(UPSTREAM, box.addons)
        yield "upgraded", box

    def polished(self, *names):
        """each box after a run that reported nothing, with a second run that changed nothing: its files by name"""
        for kind, box in self.boxes():
            with self.subTest(files=kind):
                self.assertNotIn("(skin changed)", self.ok(box.run("kodi-polish.sh")).stdout)
                first = [box.text(SKIN + n) for n in names]
                for t in first: ET.fromstring(t.encode())
                self.ok(box.run("kodi-polish.sh"))
                self.assertEqual([box.text(SKIN + n) for n in names], first)
                yield first

    def reports(self, name, old, new, words):
        box = self.box(); box.edit(SKIN + name, old, new)
        self.assertIn(words + " not found (skin changed)", box.run("kodi-polish.sh").stdout)

    def test_the_posters_get_their_strip_and_bar(self):
        """beside the Top 10 number, also one an earlier version wrote with another folder for its picture"""
        kinds = "season bar", "rank", "series"
        for (t,) in self.polished("Includes_Layouts.xml"):
            self.assertEqual([t.count("<!-- forest-bloom-polish: %s -->" % kind) for kind in kinds], [1, 1, 1])
            places = [include(t, "Layout_Poster").find("<!-- forest-bloom-polish: %s -->" % kind) for kind in kinds]
            self.assertTrue(0 < places[0] < places[1] < places[2], places)
        box = self.box(); shutil.rmtree(box.addons); shutil.copytree(UPSTREAM, box.addons)
        layouts = box.file(SKIN + "Includes_Layouts.xml")
        without = re.sub(r'<control type="image"><!-- forest-bloom-polish: season bar -->.*?</control>|<control type="group"><!-- forest-bloom-polish: series -->[^\r\n]*',
                         "", layouts.read_bytes().decode())
        layouts.write_bytes(without.encode())                                      # as the version before it left it
        box.edit(SKIN + "Includes_Layouts.xml", '<control type="image"><!-- forest-bloom-polish: rank -->', '<control type="multiimage"><!-- forest-bloom-polish: rank -->')
        said = box.run("kodi-polish.sh").stdout                                    # something else there: reported, and neither is drawn
        self.assertEqual(said.count("the poster's numbers not found (skin changed)"), 2)
        self.assertNotIn("fenlight.series", box.text(SKIN + "Includes_Layouts.xml"))

    def test_homes_row_names_show_that_more_follow(self):
        for (t,) in self.polished("Includes_Hubs.xml"):
            self.assertEqual(t.count('<param name="more">'), 1)                    # not the tabs
            self.assertIn('<param name="slide_id">3002</param><param name="more">true</param>', include(t, "Hub_Submenu_List"))

    def test_the_search_button_says_its_name(self):
        for (t,) in self.polished("Includes_Hubs.xml"):
            self.assertEqual(t.count("forest-bloom-polish: search name"), 1)
            label = re.search(r'<control type="label"><!-- forest-bloom-polish: search name -->.*?</control>', include(t, "Hub_Categories_Search")).group(0)
            self.assertIn("<label>$LOCALIZE[137]</label><visible>Control.HasFocus(309)</visible>", label)
        box = self.box()                                                           # the Games button is copied from this one's neighbours
        for script in ("kodi-polish.sh", "kodi-tabs-five.sh", "kodi-tabs-games.sh"): self.assertEqual(self.ok(box.run(script)).stdout.count("not found"), 0)
        t = box.text(SKIN + "Includes_Hubs.xml")
        self.assertIn('id="316"', t); self.assertEqual(t.count("forest-bloom-polish: search name"), 1)

    def test_the_games_button_says_its_name_too(self):
        """drawn so by kodi-tabs-games.sh, and put on a button that version 1.5.29 drew"""
        box = self.box()
        for script in ("kodi-polish.sh", "kodi-tabs-five.sh", "kodi-tabs-games.sh"): self.ok(box.run(script))
        new = box.text(SKIN + "Includes_Hubs.xml"); name = re.search(r'<control type="label"><!-- forest-bloom-polish: games name -->.*?</control>', new).group(0)
        self.assertIn("<label>Games</label><visible>Control.HasFocus(316)</visible>", name); self.assertEqual(new.count("gamepad.png"), new.count("<bordersize>-16</bordersize>"))
        for a, b in ((name, ""), ("<bordersize>-16</bordersize>", "<bordersize>icon_home_bordersize</bordersize>")): box.edit(SKIN + "Includes_Hubs.xml", a, b)
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(SKIN + "Includes_Hubs.xml"), new)
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(SKIN + "Includes_Hubs.xml"), new)

    def test_the_ring_is_a_lighter_green_and_nothing_else(self):
        for t, colors in self.polished("Includes_Textures_Native.xml", "Includes_Colors.xml"):
            self.assertEqual(t.count("$VAR[ColorRing]"), 1)
            self.assertIn('colordiffuse="$VAR[ColorRing]"', include(t, "Texture_SelectBox_Thin"))
            ring = re.search(r'String\.IsEqual\(Skin\.String\(focuscolor\.name\),ff187542\)">ff([0-9a-f]{6})<', t).group(1)
            for ground in ("0F1110", "171918", "232625"): self.assertGreaterEqual(contrast(ring, ground), 5, ground)
            self.assertNotIn(ring, colors.lower())                                 # the accent itself stays
        self.reports("Includes_Textures_Native.xml", '<include name="Texture_SelectBox_Thin">', '<include name="Texture_Select_Thin">', "the ring round the tile in focus")

    def test_a_seasons_episodes_have_no_count_and_no_page(self):
        for furniture, views, labels in self.polished("Includes_Furniture.xml", "Includes_Views.xml", "Includes_Labels.xml"):
            self.assertEqual(furniture.count("Integer.IsEqual(Container.NumItems,1) + %s</param>" % SEASON), 2)     # "5 items" and "1 item"
            self.assertIn("$EXP[Exp_View_ScrollFilter_HasFocus] + %s</param>" % SEASON, include(views, "View_Scrollbar_Count"))
            self.assertEqual(views.count(SEASON), 1)
            path = labels[labels.index('<variable name="Label_Section_SortMethod">'):]
            first = re.search(r'<value condition="([^"]*)">([^<]*)</value>', path)
            self.assertIn(SEASON[1:], first.group(1)); self.assertIn("!System.Setting(hidewatched)", first.group(1))
            self.assertEqual(first.group(2), "$VAR[Label_Filtered]")               # a filter's name still shows, "All items" does not
        self.reports("Includes_Views.xml", '<include name="View_Scrollbar_Count">', '<include name="View_Scroll_Count">', "the page number under a list")

    def test_home_opens_with_the_facts_under_the_logo(self):
        for info, constants in self.polished("Includes_Info.xml", "Includes_Constants.xml"):
            panel = include(info, "Info_Panel")
            facts, rest = panel.split("<!-- forest-bloom-polish: facts first -->")
            self.assertTrue(rest.lstrip().startswith('<include content="Info_Line">'))
            self.assertEqual(rest.count("<include>$PARAM[details_include]</include>"), 1)       # the ratings still come with the row,
            self.assertEqual(rest.count('<param name="details_include">$PARAM[details_include]</param>'), 1)      # so does the plot
            self.assertIn('<constant name="info_plot_w">900</constant>', constants)             # and it is wider
        self.reports("Includes_Info.xml", '<include content="Info_Line">', '<include content="Info_Lines">', "the facts line's wait")

    def test_a_plot_ends_before_the_picture_on_the_deck(self):
        """its screen is 1728 wide in the skin's numbers, and the picture beside the plot begins 180 sooner than on the TV"""

        for script, width in (("kodi-polish.sh", "900"), ("deck/kodi-deck-skin/deck-kodi-polish.sh", "720")):
            text = (Path(__file__).parent.parent / script).read_text("utf8"); self.assertEqual(re.findall(r"(?m)^PLOT_W=(\d+)$", text), [width])
            line = next(l for l in text.splitlines() if "info_plot_w" in l and "re.sub" in l).split(": ", 1)[1].split("      #")[0]
            for old in ("720", "900"):
                got = {"re": re, "plot_w": width, "t": '<constant name="info_plot_w">%s</constant>' % old}
                exec(line, got)
                self.assertIn(">%s<" % width, got["t"])

    def test_what_opens_and_moves_starts_at_once(self):
        """0.15 to 0.2 s, quick at the start, and nothing waits, grows or blinks"""
        names = ("Includes_Animations", "Includes_Dialogs", "Includes_Furniture", "Includes_Hubs", "DialogPlayerProcessInfo", "VideoOSD")
        for anim, dialogs, furniture, hubs, info, osd in self.polished(*(n + ".xml" for n in names)):
            for zoom in ("Animation_Zoom_In", "Animation_Zoom_Out"):
                kinds = [e.get("type") for e in ET.fromstring(anim.encode()).find("include[@name='%s']" % zoom).iter("effect")]
                self.assertEqual(kinds, ["fade"], zoom)
            self.assertEqual(re.findall(r'<effect [^>]*start="(\d+)"', include(anim, "Animation_FocusBounce")), ["100"])
            for bar in ("Animation_OSD_Seekbar_Slide", "Animation_OSD_MusicArtwork_Slide"):
                for a in re.findall("<animation [^>]*>", include(anim, bar)): self.assertIn('time="200" tween="sine" easing="out"', a)
            self.assertEqual(re.findall(r'<param name="delay">(\d+)<', include(dialogs, "Dialog_Preview_Def")), ["0", "0"])
            notice = include(furniture, "Furniture_Busy_Reposition")
            self.assertEqual(notice.count("<animation"), 1); self.assertIn('time="200" tween="cubic" easing="out"', notice)      # it moves aside, and no more
            self.assertIn('time="150" start="100" end="0" reversible="false" condition="Window.IsVisible(1163)">WindowClose', hubs)
            self.assertIn('<param name="windowopen_delay">0</param>', info)
            for t, fades in ((info, 2), (osd, 3)):
                window = [a.attrib for a in ET.fromstring(t.encode()).findall("animation")]
                self.assertEqual([(a["tween"], a["easing"], a["time"]) for a in window], [("sine", "out", "200")] * (fades - 1) + [("sine", "out", "150")])
        self.reports("Includes_Furniture.xml", 'end="notification_reposition"', 'end="notice_reposition"', "the notice's move")

    def test_the_players_bar_and_info_panel_land_softly(self):
        for kind, box in self.boxes():
            with self.subTest(files=kind):
                self.ok(box.run("kodi-player-theme.sh"))
                files = [box.text(SKIN + n) for n in ("DialogSeekBar.xml", "Custom_1152_OSD_VideoInfoOverlay.xml")]
                for t in files:
                    self.assertEqual(t.count("osd-back v12"), 1); self.assertNotIn("inout", t)
                    for a in ET.fromstring(t.encode()).findall("animation"):
                        if a.get("effect") == "fade": self.assertEqual((a.get("tween"), a.get("easing")), ("sine", "out"))
                self.ok(box.run("kodi-player-theme.sh"))
                self.assertEqual([box.text(SKIN + n) for n in ("DialogSeekBar.xml", "Custom_1152_OSD_VideoInfoOverlay.xml")], files)

    def test_the_lists_of_sound_and_subtitles_open_on_the_line_that_is_on(self):
        lists = (("Custom_1146_OSD_AudioStreams.xml", "6206"), ("Custom_1147_OSD_SubtitleStreams.xml", "6207"))
        for kind, box in self.boxes():
            with self.subTest(files=kind):
                self.ok(box.run("kodi-player-theme.sh"))
                names = [SKIN + n for n, i in lists] + [SKIN + "Includes_OSD.xml"]; once = [box.text(n) for n in names]
                osd = ET.fromstring(once[2].encode())
                for (n, i), text in zip(lists, once):
                    ET.fromstring(text.encode()); self.assertIn('<param name="onup">$VAR[Action_OSD_Stream_%s]</param>' % i, text)
                    self.assertNotIn('<param name="onup">SetFocus', text)
                    values = osd.findall("variable[@name='Action_OSD_Stream_%s']/value" % i)
                    self.assertEqual((values[2].get("condition"), values[2].text),
                                     ("!String.IsEmpty(Container(%s).ListItemAbsolute(2).Property(iscurrent))" % i, "SetFocus(%s,2,absolute)" % i))
                    self.assertEqual((values[-1].get("condition"), values[-1].text), (None, "SetFocus(%s)" % i))       # nothing is on: as the skin has it
                self.ok(box.run("kodi-player-theme.sh")); self.assertEqual([box.text(n) for n in names], once)
        box = self.box(); o = SKIN + "Includes_OSD.xml"; box.file(o + ".pre-player").unlink(missing_ok=True); own = box.text(o)          # no original to go back to: not touched
        if "lists v1" not in own and "$VAR[ColorGradient]" not in own: self.ok(box.run("kodi-player-theme.sh")); self.assertNotIn("lists v1", box.text(o)); self.assertIn("SetFocus(6207)", box.text(names[1]))
        box = self.box(); name = SKIN + lists[1][0]                             # a skin that changed: said, the file left as it is
        box.edit(name, "SetFocus(6207)", "SetFocus(6299)"); own = box.text(name)
        self.assertIn("its list opens where the skin opens it", box.run("kodi-player-theme.sh").stdout); self.assertEqual(box.text(name), own)

    def test_a_titles_menu_has_no_banner_and_room_for_nine(self):
        texts = [t for (t,) in self.polished("Includes_DialogContextMenu.xml")]
        for t in texts:
            self.assertEqual((t.count("base_fanart"), t.count("Image_ContextFanart"), t.count("menu height -->")), (0, 0, 0))
            self.assertEqual((t.count("menu height v2"), t.count('<include name="Forest_MenuRows">'), t.count('<param name="subline">false</param>')), (1, 1, 9))
            self.assertEqual(include(t, "Dialog_ContextMenu_BodyContent").count('<control type="grouplist" id="996">'), 1)
        self.assertEqual(*(re.sub(r"\s+", " ", t) for t in texts))                 # the same menu, whichever version was there before
        old = self.box(); shutil.rmtree(old.addons); shutil.copytree(UPSTREAM, old.addons)
        name = "Includes_DialogContextMenu.xml"
        shutil.copyfile(old.file(SKIN + name + ".pre-episodes"), old.file(SKIN + name))
        old.edit(SKIN + name, '<param name="top">160</param>', '<param name="top">150</param>')
        self.assertIn("the options menu's panel not found (skin changed)", old.run("kodi-polish.sh").stdout)
        # the banner and the panels that fit it, or neither
        t = old.text(SKIN + name); self.assertEqual((t.count("base_fanart"), t.count("menu height")), (2, 0))

    def test_the_genre_menu_starts_with_its_genres(self):
        name = "Custom_1163_Dialog_CustomMenu.xml"
        for (t,) in self.polished(name):
            self.assertNotIn("Object_MenuHeader", t)
            self.assertRegex(t, r"genre head --><control type=\"group\">\s*<top>20</top>\s*<bottom>100</bottom>")
            panels = re.findall(r'dialog_w440_h(\d+)\.png</param>\s*<param name="visible">Integer\.Is(\w+)\(Container\(450\)\.NumItems,(\d)\)</param>\s*<param name="bottom">(\d+)<', t)
            self.assertEqual(panels[0], ("740", "Greater", "8", "60"))
            self.assertEqual(panels[1:], [(str(100 + 80 * n), "Equal", str(n), str(720 - 80 * n)) for n in range(8, 1, -1)] + [("180", "Less", "2", "640")])
        done = []                                                                  # the Games script changes this file too: the same after either order
        for scripts in (("kodi-tabs-five.sh", "kodi-polish.sh", "kodi-tabs-games.sh"), ("kodi-tabs-five.sh", "kodi-tabs-games.sh", "kodi-polish.sh")):
            box = self.box()
            for script in scripts: self.assertNotIn("not found", self.ok(box.run(script)).stdout)
            done.append(box.text(SKIN + name)); self.assertIn("forest-bloom-games", done[-1])
        self.assertEqual(*done)
        self.reports(name, '<param name="font">font_main_bold</param>', '<param name="font">font_main</param>', "the genre menu's title")


if __name__ == "__main__":
    unittest.main()

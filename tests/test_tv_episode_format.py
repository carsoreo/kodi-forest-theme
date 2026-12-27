"""Step 4 of kodi-polish.sh: how the skin writes numbers ("S3 E1 · Title" instead of "3x01", "2h 22m", no "WEB" chip)
on a throw-away Kodi tree. The stand-in files below hold only the lines the patch looks for.
(Fen Light's own text formats are not touched here.)"""
import apart        # first: the settings of this machine stay out of it
import json, os, re, shutil, subprocess, sys, tempfile, unittest
import xml.etree.ElementTree as E
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIN_FILES = {
    "1080i/Includes_Labels.xml": '<includes><variable name="a"><value>$INFO[ListItem.Season,,x]$INFO[ListItem.Episode,,. ]$INFO[ListItem.Title]</value>'
                                 '<value>$INFO[VideoPlayer.Season]$INFO[VideoPlayer.Episode,x0,]</value>'
                                 '<value>$INFO[ListItem.Season,,x]$INFO[ListItem.Episode]</value></variable></includes>',
    "1080i/Includes_Info.xml": '<includes><param name="label_01">$INFO[$PARAM[container]ListItem.Season]$INFO[$PARAM[container]ListItem.Episode,x,]</param>'
                               '<param name="label_01">$INFO[ListItem.Duration(h),, $LOCALIZE[31074] ]$INFO[ListItem.Duration(m),, $LOCALIZE[31073]]</param>'
                               '<param name="label_03">$INFO[ListItem.Duration(h),, $LOCALIZE[31074]]</param>'
                               '<include><param name="visible">$PARAM[visible] + !$PARAM[is_sd] + $PARAM[is_web]</param></include>'
                               '<include><param name="visible">$PARAM[visible] + $PARAM[is_collection]</param>\n            </include></includes>',
    "1080i/script-skinvariables-labels-includes.xml": '<includes><value>$INFO[Container(301).ListItem.Season]$INFO[Container(301).ListItem.Episode,x0,]</value></includes>',
    "shortcuts/skinvariables-labels.xml": '<includes><value>$INFO[{listitem}.Season]$INFO[{listitem}.Episode,x,]</value></includes>',
    "1080i/Includes_Other.xml": "<includes><label>1920x1080</label></includes>",
}


OLD_FADE = '<animation effect="fade" start="0" end="100" time="250" tween="cubic" easing="out" condition="Window.Previous(fullscreenvideo)">WindowOpen</animation>'
INCLUDE = '<includes>\n    <include name="%s">\n        <definition>\n            %s\n        </definition>\n    </include>\n</includes>\n'


def find_bash():
    if os.name != "nt": return shutil.which("bash")
    for d in os.environ["PATH"].split(os.pathsep):       # not System32's bash.exe: that one is WSL and cannot see C:/ paths
        if "system32" not in d.lower() and os.path.isfile(os.path.join(d, "bash.exe")): return os.path.join(d, "bash.exe")


BASH = find_bash()


@unittest.skipUnless(BASH, "bash is needed to run the scripts")
class Box(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="episode-format-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.kodi = self.tmp / "kodi"
        shim = self.tmp / "bin"; shim.mkdir()
        for name in ("python", "python3"):                # the scripts call either; both run this interpreter
            (shim / name).write_text('#!/bin/sh\nexec "%s" "$@"\n' % Path(sys.executable).as_posix(), newline="\n")
            os.chmod(shim / name, 0o755)
        self.env = dict(os.environ, PATH=str(shim) + os.pathsep + os.environ["PATH"], KODI_DIR=self.kodi.as_posix(),
                        KODI_THEME=(self.tmp / "theme").as_posix())

    def write(self, base, files):
        for rel, text in files.items():
            p = self.kodi / base / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8", newline="\n")

    def run_script(self, name):
        r = subprocess.run([BASH, (ROOT / name).as_posix(), "manual"], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def tree(self, base):
        return {p.relative_to(self.kodi).as_posix(): p.read_bytes() for p in sorted((self.kodi / base).rglob("*")) if p.is_file()}


class SkinLabels(Box):
    SKIN = "addons/skin.arctic.fuse.2"

    def test_a_cut_plot_gets_its_fade_once(self):
        """only where the caller asks (Home, the list pages): the player's and a person's boxes are higher than three lines.
        Each caller that asks names its own box: a page holds several, and Kodi answers for the first with an id"""
        box = ('<includes><include name="Info_Panel_Textbox"><param name="adapative">false</param><definition>\n<control type="textbox">\n    <top>17</top>\n'
               '    <left>$PARAM[left]</left>\n    <font>font_main_plot</font>\n</control></definition></include>\n'
               '<include name="Info_Panel"><param name="adapative">false</param><definition><include content="Info_Panel_Textbox">'
               '<param name="adapative">$PARAM[adapative]</param></include></definition></include></includes>')
        hubs = ('<includes><include content="Info_Panel"><param name="plotlabel">$VAR[Label_WidgetContainer_400_Plot]</param></include>'
                '<include content="Info_Panel"><param name="plotlabel">$VAR[Label_Plot]</param><param name="adapative">true</param></include></includes>')
        details = '<param name="details">![Control.IsVisible(553) | Control.IsVisible(554) | Control.IsVisible(557) | Control.IsVisible(558)]</param>'
        hint = '<include content="OSD_CastInfo_HintText"><param name="label">$LOCALIZE[3146%d]</param><param name="centerbottom">-50</param></include>'
        views = ('<includes><include content="Info_Panel"><param name="plotheight">80</param></include>'
                 '<include content="Info_Panel">' + details + '</include>'
                 '<include name="View_Hint_Text"><control type="group">' + hint % 3 + hint % 4 + '</control></include>'
                 '<include name="Other"><param name="centerbottom">-50</param></include></includes>')
        combined = ('<includes><include name="View_Combined_Info"><include content="Info_Panel">'
                    '<param name="visible">Integer.IsEqual(Window.Property(TMDBHelper.WidgetContainer),$PARAM[id]3)</param></include></include></includes>')
        self.write(self.SKIN, {"1080i/Includes_Info.xml": box, "1080i/Includes_Hubs.xml": hubs, "1080i/Includes_Views.xml": views, "1080i/Includes_Views_Combined.xml": combined})
        path = self.kodi / self.SKIN / "1080i/Includes_Info.xml"
        self.run_script("kodi-polish.sh"); self.assertNotIn("plot more", path.read_text(encoding="utf-8"))      # no picture of it in the theme's folder: nothing points at one
        fade = self.tmp / "theme/player/plot-fade.png"; fade.parent.mkdir(parents=True, exist_ok=True); fade.write_bytes(b"")
        self.run_script("kodi-polish.sh")
        text = path.read_text(encoding="utf-8")
        self.assertEqual((1, 1, 1), (text.count('<control type="textbox" id="$PARAM[plotid]">'), text.count("forest-bloom-polish: plot more v5"),
                                     text.count("player/plot-fade.png</texture>")))
        self.assertLess(text.index('id="$PARAM[plotid]"'), text.index("plot-fade.png"))      # after the box, or the text would be drawn over it
        self.assertNotIn("\u2026", text)
        self.assertIn("<visible>$PARAM[plotmore] + Container($PARAM[plotid]).HasNext</visible>", text)
        self.assertEqual((2, 1), (text.count('<param name="plotmore">false</param><param name="plotid">3990</param>'),
                                  text.count('<param name="plotmore">$PARAM[plotmore]</param><param name="plotid">$PARAM[plotid]</param>')))
        self.assertEqual(1, (self.kodi / self.SKIN / "1080i/Includes_Hubs.xml").read_text(encoding="utf-8").count('<param name="plotmore">true</param>'))      # Home's alone
        # the list pages: the row views' box asks under its own id, the two-line box beside it does not; each list of the combined view under its own
        lists = (self.kodi / self.SKIN / "1080i/Includes_Views.xml").read_text(encoding="utf-8")
        self.assertIn(details + '<param name="plotmore">true</param><param name="plotid">3991</param></include>', lists)
        self.assertEqual(lists.count("plotmore"), 1)
        # the two hints under a list stand 16 px further from the screen's edge; nothing else with that number moves
        self.assertEqual((lists.count('<param name="centerbottom">-16</param>'), lists.count('<param name="centerbottom">-50</param>')), (2, 1))
        both = (self.kodi / self.SKIN / "1080i/Includes_Views_Combined.xml").read_text(encoding="utf-8")
        self.assertIn('$PARAM[id]3)</param><param name="plotmore">true</param><param name="plotid">399$PARAM[id]</param></include>', both)
        E.fromstring(lists); E.fromstring(both)
        E.fromstring(text)
        self.run_script("kodi-polish.sh")
        self.assertEqual(text, path.read_text(encoding="utf-8"))
        self.assertEqual((lists, both),
                         ((self.kodi / self.SKIN / "1080i/Includes_Views.xml").read_text(encoding="utf-8"),
                          (self.kodi / self.SKIN / "1080i/Includes_Views_Combined.xml").read_text(encoding="utf-8")))
        self.assertEqual(1, text.count("</control></control><include>$PARAM[details_include]</include></control>"))      # the fade comes and goes with the plot
        # the versions before drew a "\u2026" at the edge, ahead of the box
        ours = re.search(r'<control type="group"><!-- forest-bloom-polish: plot more v5.*?</include></control>', text, re.S).group(0)
        dots = ('<control type="group"><!-- forest-bloom-polish: plot more v4 --><height>0</height><left>$PARAM[left]</left><visible>$PARAM[plotmore] + Container($PARAM[plotid]).HasNext</visible>'
                '<visible>$PARAM[visible]</visible><visible>$PARAM[details]</visible><control type="group"><left>$PARAM[plotwidth]</left><control type="label"><top>95</top><width>60</width><height>39</height>'
                '<aligny>top</aligny><label>\u2026</label><textcolor>$PARAM[colordiffuse]_70</textcolor><font>font_main_plot</font></control></control><include>$PARAM[details_include]</include></control>')
        v4 = text.replace(ours, "").replace('<control type="textbox" id=', dots + '<control type="textbox" id=')
        path.write_text(v4, encoding="utf-8", newline="\n"); self.run_script("kodi-polish.sh")
        self.assertEqual(text, path.read_text(encoding="utf-8"))
        v3 = (v4.replace("plot more v4", "plot more v3").replace('id="$PARAM[plotid]"', 'id="3990"')
              .replace("Container($PARAM[plotid])", "Container(3990)").replace('<param name="plotid">3990</param>', "").replace('<param name="plotid">$PARAM[plotid]</param>', ""))
        path.write_text(v3, encoding="utf-8", newline="\n")
        self.run_script("kodi-polish.sh")                                                       # 1.5.11's, one id for every box
        self.assertEqual(text, path.read_text(encoding="utf-8"))
        path.write_text(v3.replace("plot more v3", "plot more v2")
                        .replace("</control><include>$PARAM[details_include]</include></control>", "</control></control>"), encoding="utf-8", newline="\n")
        self.run_script("kodi-polish.sh")                                                       # 1.5.1's, whose dots stayed when the plot faded
        self.assertEqual(text, path.read_text(encoding="utf-8"))
        path.write_text(v3.replace("plot more v3", "plot more").replace("$PARAM[plotmore] + Container", "$PARAM[adapative] + Container"), encoding="utf-8", newline="\n")
        self.run_script("kodi-polish.sh")                                                       # the first version, as installed on the TV for an hour
        self.assertEqual(text, path.read_text(encoding="utf-8"))

    def test_episode_labels_and_second_run_changes_nothing(self):
        self.write(self.SKIN, SKIN_FILES)
        self.run_script("kodi-polish.sh")
        skin = self.kodi / self.SKIN
        read = lambda rel: (skin / rel).read_text(encoding="utf-8")
        self.assertIn("$INFO[ListItem.Season,S,]$INFO[ListItem.Episode, E, \u00b7 ]$INFO[ListItem.Title]", read("1080i/Includes_Labels.xml"))
        self.assertIn("$INFO[VideoPlayer.Season,S,]$INFO[VideoPlayer.Episode, E,]", read("1080i/Includes_Labels.xml"))
        self.assertIn("<value>$INFO[ListItem.Season,S,]$INFO[ListItem.Episode, E,]</value>", read("1080i/Includes_Labels.xml"))
        self.assertIn("$INFO[$PARAM[container]ListItem.Season,S,]$INFO[$PARAM[container]ListItem.Episode, E,]", read("1080i/Includes_Info.xml"))
        self.assertIn("$INFO[ListItem.Duration(h),,h ]$INFO[ListItem.Duration(m),,m]</param>", read("1080i/Includes_Info.xml"))      # "2h 22m"
        self.assertIn("$INFO[ListItem.Duration(h),,h]</param>", read("1080i/Includes_Info.xml"))
        self.assertNotIn("$LOCALIZE[3107", read("1080i/Includes_Info.xml"))
        self.assertIn("$PARAM[is_web] + False</param>", read("1080i/Includes_Info.xml"))      # no "WEB" chip...
        self.assertEqual(read("1080i/Includes_Info.xml").count("</include><control type=\"group\"><width>-26</width>"), 1)      # ...and no dot left leading the line
        self.assertIn("$INFO[Container(301).ListItem.Season,S,]$INFO[Container(301).ListItem.Episode, E,]", read("1080i/script-skinvariables-labels-includes.xml"))
        self.assertIn("$INFO[{listitem}.Season,S,]$INFO[{listitem}.Episode, E,]", read("shortcuts/skinvariables-labels.xml"))
        for rel, original in SKIN_FILES.items():
            E.parse(skin / rel)
            if rel.endswith("Includes_Other.xml"):
                self.assertEqual(read(rel), original); self.assertFalse((skin / (rel + ".pre-episodes")).exists())
            else:
                self.assertEqual(read(rel + ".pre-episodes"), original, "saved copy of " + rel)
                self.assertNotRegex(read(rel), r"Episode,x|Season,,x")
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)

    def test_a_loading_rows_stand_in_is_not_homes_title(self):
        title = '<variable name="Label_WidgetContainer_%s_Title"><value condition="ControlGroup(%s).HasFocus()">$VAR[Label_Title]</value><value>$VAR[Label_Title_TMDbHelper]</value></variable>'
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            self.write(self.SKIN, {"1080i/Includes_Labels.xml": "<includes>%s%s</includes>" % (title % (400, 400), title % (5000, 5000))})
            self.run_script(script); self.run_script(script)
            home, search = E.parse(self.kodi / self.SKIN / "1080i/Includes_Labels.xml").getroot().findall("variable")[:2]
            first = home.findall("value")[0]
            self.assertEqual(len(home.findall("value")), 3, script)                 # once, also after a second run
            self.assertIn("$LOCALIZE[31046]", first.get("condition")); self.assertTrue(first.text)       # an empty label, not no text: see the script
            self.assertEqual(len(search.findall("value")), 2, script)               # the search page keeps its own words

    def test_the_genre_menus_copy_of_the_tab_fades_in(self):
        copy = '<control type="group"><centerleft>100</centerleft>\n<centertop>100</centertop>\n<width>40</width>\n<height>40</height><include>DialogCustom1163_FakeLabel_FO</include></control>'
        other = '<control type="group"><centerleft>50%</centerleft><width>40</width><height>40</height></control>'
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            self.write(self.SKIN, {"1080i/Custom_1163_Dialog_CustomMenu.xml": "<window><controls>%s%s</controls></window>" % (other, copy)})
            self.run_script(script); self.run_script(script)
            groups = E.parse(self.kodi / self.SKIN / "1080i/Custom_1163_Dialog_CustomMenu.xml").getroot().find("controls").findall("control")
            self.assertEqual(len(groups[0].findall("animation")), 0, script)        # only the copy of the tab
            fades = groups[1].findall("animation")
            self.assertEqual(len(fades), 1, script)                                 # once, also after a second run
            self.assertEqual((fades[0].get("effect"), fades[0].get("start"), fades[0].text), ("fade", "0", "WindowOpen"), script)

    def test_a_titles_menu_lists_no_entries_of_kodis_own(self):
        """Kodi builds the list itself from one button; the patch hides those on a title's menu and lists copies of the entries that are not Kodi's"""
        menu = ('<includes>\n    <include name="Dialog_ContextMenu_BodyContent"><definition><control type="grouplist" id="996">\n<pagecontrol>61</pagecontrol>\n</control>\n'
                # its scrollbar, as the skin has it
                '<control type="group">\n<right>-20</right>\n<top>-20</top>\n<bottom>-20</bottom>\n<include content="Dialog_Scrollbar">\n<param name="id">61</param>\n'
                '<onleft>996</onleft>\n<onright>9898</onright>\n</include>\n</control></definition></include>\n'
                '    <include name="Dialog_ContextMenu"><definition><include content="Settings_Button">\n<param name="id">1000</param>\n<param name="control">button</param>\n'
                '<width>$PARAM[button_width]</width>\n</include></definition></include>\n</includes>')
        window = '<window type="dialog">\n    <onload>AlarmClock(Refocus,SetFocus(1001),00:00,silent)</onload>\n    <controls>\n<include>Dialog_ContextMenu</include>\n    </controls>\n</window>'
        # the panel, fitted to its entries
        side = ('    <include name="Dialog_ContextMenu_Side"><definition><control type="group">\n<include>$PARAM[dialog_size]</include>\n<include>Animation_Right_Delay</include>\n'
                '<include content="Dialog_Foreground_Side">\n<param name="dialog_size">$PARAM[dialog_size]</param>\n</include>\n<control type="group">\n<!-- Header -->\n'
                '<include content="Dialog_Head">\n<param name="label">$PARAM[header]</param>\n</include>\n'
                '<visible>!String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.base_fanart))</visible>\n</control>\n</control></definition></include>\n</includes>')
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            self.write(self.SKIN, {"1080i/Includes_DialogContextMenu.xml": menu.replace("</includes>", side), "1080i/DialogContextMenu.xml": window})
            self.run_script(script); once = self.tree(self.SKIN)
            self.assertNotIn("not found", self.run_script(script))
            self.assertEqual(self.tree(self.SKIN), once, script)                    # a second run changes nothing
            root = E.parse(self.kodi / self.SKIN / "1080i/Includes_DialogContextMenu.xml").getroot()
            title_menu = root.findall("expression")
            self.assertEqual([e.get("name") for e in title_menu], ["Forest_TitleMenu"], script)
            self.assertEqual(title_menu[0].text.count("Options"), 10, script)       # Fen Light's Options or Playback Options among the first ten entries
            self.assertTrue(title_menu[0].text.startswith("String.StartsWith(System.Language,English) + ["), script)       # Kodi's names in another language may not fit a test
            self.assertNotIn("IsEqual", title_menu[0].text)                         # a [B] in a comparison would be read as a bracket
            copies = root.find(".//control[@id='996']").findall("include")
            self.assertEqual(len(copies), 40, script)
            for n, copy in enumerate(copies, 1):
                params = {p.get("name"): p.text for p in copy.findall("param")}
                self.assertEqual((params["id"], params["control"], copy.find("label").text, copy.find("onclick").text),
                                 (str(9960 + n), "button", "$INFO[Control.GetLabel(%d)]" % (1000 + n), "SendClick(10106,%d)" % (1000 + n)), script)
                shown = copy.find("visible").text
                self.assertTrue(shown.startswith("$EXP[Forest_TitleMenu] + !String.IsEmpty(Control.GetLabel(%d)) + ![" % (1000 + n)), shown)
                # Play, Play next, Queue item, Information, the watched marks, favourites...
                for name in (208, 10008, 13347, 19033, 16103, 16104, 14076, 14077, 12021, 38209, 15213, 13412):
                    self.assertIn("String.IsEqual(Control.GetLabel(%d),$LOCALIZE[%d])" % (1000 + n, name), shown)
                self.assertTrue(shown.endswith(" | String.StartsWith(Control.GetLabel(%d),Resume from)]" % (1000 + n)), shown)
                self.assertEqual(shown.count("[") - shown.count("$LOCALIZE[") - shown.count("$EXP["), shown.count("]") - shown.count("$LOCALIZE[") - shown.count("$EXP["))
                stay = copy.find("animation")       # the press on the real entry only counts while the menu is still closing
                self.assertEqual((stay.text, stay.get("start"), stay.get("end"), int(stay.get("time")) >= 100), ("WindowClose", "100", "100", True), script)
                self.assertNotIn("Control.GetLabel(%d)" % (1001 + n), shown)        # only its own entry decides
            real = root.findall(".//include[@content='Settings_Button']")[-1]        # the button Kodi copies: its copies are not shown on a title's menu
            self.assertEqual(([p.text for p in real.findall("param")][0], real.find("visible").text), ("1000", "!$EXP[Forest_TitleMenu]"), script)
            loads = E.parse(self.kodi / self.SKIN / "1080i/DialogContextMenu.xml").getroot().findall("onload")
            self.assertEqual([(l.get("condition"), l.text) for l in loads], [(None, "AlarmClock(Refocus,SetFocus(1001),00:00,silent)"),
                             # one try only: a later one fires after a menu closed quickly
                             ("$EXP[Forest_TitleMenu]", "AlarmClock(RefocusShort,SetFocus(9961),00:00,silent)")], script)
            # a skin whose menu is built another way is left alone, and says so
            other = menu.replace('id="996"', 'id="997"').replace("<onleft>996<", "<onleft>997<")
            self.write(self.SKIN, {"1080i/Includes_DialogContextMenu.xml": other, "1080i/DialogContextMenu.xml": window})
            self.assertIn("the title menu's list not found", self.run_script(script))
            self.assertEqual((self.kodi / self.SKIN / "1080i/Includes_DialogContextMenu.xml").read_text(encoding="utf-8"), other, script)
            self.assertEqual((self.kodi / self.SKIN / "1080i/DialogContextMenu.xml").read_text(encoding="utf-8"), window, script)     # no focus on a list that is not there

    def test_an_episodes_plot_does_not_repeat_its_title_except_on_its_info_screen(self):
        plot = '$VAR[Label_Plot_Episode_Type%s,,: ]$INFO[%s.Title%s]$INFO[%s.Plot%s, ~ ,]'
        files = {"1080i/Includes_Labels.xml": '<includes><variable name="Label_Plot_TMDbHelper"><value>%s</value></variable></includes>'
                                              % (plot % ("_TMDbHelper", "Window(Home).Property(TMDbHelper.ListItem", ")", "Window(Home).Property(TMDbHelper.ListItem", ")")),
                 "shortcuts/skinvariables-labels.xml": "<includes><value>%s</value></includes>" % (plot % ("{cid}{lid}", "{listitem}", "", "{listitem}", "")),
                 "1080i/script-skinvariables-labels-includes.xml": "<includes><value>%s</value></includes>" % (plot % ("_C301",
                     "Container(301).ListItem", "", "Container(301).ListItem", "")),
                 "1080i/Includes_DialogInfo.xml": '<includes><param name="plotlabel">$VAR[Label_Plot]</param></includes>'}
        self.write(self.SKIN, dict(files, **{"language/resource.language.en_gb/strings.po": 'msgctxt "#31000"\nmsgid "Search for movies, tvshows, and more."\nmsgstr "tvshows"\n'}))
        self.run_script("kodi-polish.sh")
        read = lambda rel: (self.kodi / self.SKIN / rel).read_text(encoding="utf-8")
        labels = read("1080i/Includes_Labels.xml")
        self.assertIn("<value>$VAR[Label_Plot_Episode_Type_TMDbHelper,,: ]$INFO[Window(Home).Property(TMDbHelper.ListItem.Plot)]</value>", labels)
        self.assertIn("<value>$VAR[Label_Plot_Episode_Type{cid}{lid},,: ]$INFO[{listitem}.Plot]</value>", read("shortcuts/skinvariables-labels.xml"))
        self.assertIn("<value>$VAR[Label_Plot_Episode_Type_C301,,: ]$INFO[Container(301).ListItem.Plot]</value>", read("1080i/script-skinvariables-labels-includes.xml"))
        self.assertEqual(labels.count('<variable name="Label_Plot_Info">'), 1)
        self.assertIn('>$INFO[ListItem.Title,[B],[/B]]$VAR[Label_Plot,[CR],]</value>', labels)
        self.assertIn('<param name="plotlabel">$VAR[Label_Plot_Info]</param>', read("1080i/Includes_DialogInfo.xml"))
        self.assertIn('msgid "Search for movies, TV shows, and more."\nmsgstr "tvshows"', read("language/resource.language.en_gb/strings.po"))
        for rel in files: E.parse(self.kodi / self.SKIN / rel)
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        older = labels.replace("$INFO[ListItem.Title,[B],[/B]]$VAR[Label_Plot,[CR],]", "$INFO[ListItem.Title]$VAR[Label_Plot, ~ ,]")      # what the version before wrote
        (self.kodi / self.SKIN / "1080i/Includes_Labels.xml").write_bytes(older.encode("utf-8"))
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)

    def test_top_10_numbers_and_the_because_you_watched_heading(self):
        banner = '<include content="Object_ContentBanner" condition="$PARAM[indicator]">'
        layout = lambda name: '    <include name="%s">\r\n        <definition>\r\n%s</include>\r\n        </definition>\r\n    </include>\r\n' % (name, banner)
        rules = "shortcuts/generator/data/setup/widgets_row.xml"
        self.write(self.SKIN, {"1080i/Includes_Layouts.xml": "<includes>\r\n" + layout("Layout_Landscape") + layout("Layout_Poster") + layout("Layout_Square") + "</includes>",
                               rules: '<contents>\n    <rules name="widget_usewidgetlabel">\n        <rule><condition>True</condition><value>False</value></rule>\n    </rules>\n</contents>\n'})
        read = lambda rel: (self.kodi / self.SKIN / rel).read_bytes().decode("utf-8")
        for rel in ("1080i/Includes_Layouts.xml", rules):      # as 1.3.0 left it: that version's end mark is there already
            (self.kodi / self.SKIN / rel).write_bytes((read(rel) + "\n<!-- forest-bloom-polish: numbers -->\n").encode("utf-8"))
        self.run_script("kodi-polish.sh")
        layouts = read("1080i/Includes_Layouts.xml")
        self.assertEqual(layouts.count("forest-bloom-polish: rank"), 1)
        self.assertTrue(layouts.index("Layout_Poster") < layouts.index("forest-bloom-polish: rank") < layouts.index("Layout_Square"))
        self.assertIn("<texture>$INFO[$PARAM[listitem].Property(fenlight.rank),%s/info/rank_,.png]</texture>" % self.env["KODI_THEME"], layouts)
        self.assertEqual(layouts.count("forest-bloom-polish: series"), 1)                # Finish the Series, on the same poster
        self.assertTrue(layouts.index("forest-bloom-polish: rank") < layouts.index("forest-bloom-polish: series") < layouts.index("Layout_Square"))
        self.assertEqual(layouts.count("forest-bloom-polish: season bar"), 1)            # a show's bar, only between nothing and everything
        bar = E.fromstring("<a>%s</a>" % re.search(r'<control type="image"><!-- forest-bloom-polish: season bar.*?</control>', layouts)[0]).find("control")
        self.assertEqual(bar.findtext("texture"), "$INFO[$PARAM[listitem].Property(WatchedProgress),%s/info/season_,.png]" % self.env["KODI_THEME"])
        for part in (",tvshow)", "Integer.IsGreater($PARAM[listitem].Property(WatchedProgress),0)", "!Integer.IsGreater($PARAM[listitem].Property(WatchedProgress),99)"):
            self.assertIn(part, bar.findtext("visible"))
        first = E.fromstring(read(rules).encode("utf-8")).find("rules/rule")             # before the rule that says False to the rest
        self.assertEqual([e.text for e in first], ["{item_path}<<action=because_you_watched_", "True"])
        E.fromstring(layouts.encode("utf-8"))
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)
        self.write(self.SKIN, {"1080i/Includes_Layouts.xml": "<includes/>", rules: "<contents/>"})      # the skin changed: a message, the files as they were
        said = self.run_script("kodi-polish.sh")
        self.assertIn("no numbers on Top 10 This Week", said); self.assertIn("Because You Watched does not name the title", said)
        self.assertNotIn("rank", read("1080i/Includes_Layouts.xml"))

    def test_home_gets_the_start_up_curtain_once_and_on_top(self):
        self.write(self.SKIN, {"1080i/Home.xml": "<window>\n    <controls>\n        <control type=\"group\" id=\"1\"/>\n    </controls>\n</window>\n"})
        self.run_script("kodi-polish.sh")
        home = (self.kodi / self.SKIN / "1080i/Home.xml").read_text(encoding="utf-8")
        self.assertEqual(home.count("forest-bloom-polish: curtain"), 1)
        self.assertLess(home.index('id="1"'), home.index("forest-bloom-polish: curtain"))           # drawn over everything else
        self.assertIn("<visible>!String.IsEmpty(Window(Home).Property(fenlight.starting))</visible>", home)   # Fen Light's flag
        self.assertIn('<include content="Hub_Widget_Splash">', home)       # the start-up splash carries on: nothing changes on screen
        E.fromstring(home)
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)

    def test_now_playing_is_one_label_and_the_library_fades_in_from_the_player(self):
        window = "<window><controls/></window>"
        self.write(self.SKIN, {"1080i/Includes_Furniture.xml": '<includes><control><width max="340">auto</width><label>$PARAM[minilabel]</label></control>'
                                                               '<control><width max="400">auto</width><label>$VAR[Label_NowPlayingSubLabel,, - ]</label></control>'
                                                               '<control><width max="400">auto</width><label>$VAR[Label_NowPlayingTitle]</label></control></includes>',
                               "1080i/Home.xml": window, "1080i/MyVideoNav.xml": OLD_FADE.join(window.split("<controls/>")),     # an earlier version's whole-window fade
                               "1080i/Custom_1170_Dialog_HomeMenu.xml": window,
                               "1080i/Includes_Hubs.xml": INCLUDE % ("Hub_Controls",
                                   "<include>Hidden_Things</include>\n            <include>Background_Transition</include>\n            <control type=\"group\" id=\"320\"/>"),
                               "1080i/Includes_Views.xml": INCLUDE % ("View_Main",
                                   "<include>Background</include>\n\n            <control type=\"group\"><include>View_Row_Items</include></control>"),
                               "1080i/VideoFullScreen.xml": "<window>\n    <controls>\n    </controls>\n</window>"})
        self.run_script("kodi-polish.sh")
        read = lambda rel: (self.kodi / self.SKIN / rel).read_text(encoding="utf-8")
        self.assertNotIn("Label_NowPlayingSubLabel", read("1080i/Includes_Furniture.xml"))
        self.assertIn("<label>$INFO[VideoPlayer.TvShowTitle,, · ]$INFO[MusicPlayer.Artist,, · ]$INFO[Player.Title]</label>", read("1080i/Includes_Furniture.xml"))
        for rel in ("1080i/Home.xml", "1080i/MyVideoNav.xml"):
            self.assertNotIn(OLD_FADE, read(rel))           # the video faded in from black with the window
            self.assertEqual(read(rel).count('<onunload condition="Player.HasVideo">SetProperty(forest.fromMenus,1,Home)</onunload>'), 1, rel)
        self.assertEqual(read("1080i/Home.xml.pre-episodes"), window)
        # the menus' content fades in, in one group from just after the hidden helpers (Home) and the background (lists)
        hubs, views = read("1080i/Includes_Hubs.xml"), read("1080i/Includes_Views.xml")
        self.assertLess(hubs.index("<include>Hidden_Things</include>"), hubs.index("fades in from the player"))
        self.assertLess(hubs.index("fades in from the player"), hubs.index("<include>Background_Transition</include>"))
        self.assertLess(views.index("<include>Background</include>"), views.index("fades in from the player"))
        for xml in (hubs, views):
            self.assertIn('<effect type="fade" start="1" end="100" delay="150"', xml)
            self.assertEqual(xml.count("</control>\n        </definition>"), 1)
        # the player: the ground over the video while the marker is set, and the dialog that clears it and fades
        self.assertIn("Property(forest.fromMenus))</visible></control>", read("1080i/VideoFullScreen.xml"))
        fade_up = read("1080i/Custom_1188_Forest_FadeUp.xml")
        self.assertIn("<onload>ClearProperty(forest.fromMenus,Home)</onload>", fade_up)
        self.assertIn("/forest-bloom-flat.jpg", fade_up)
        self.assertEqual(read("1080i/Custom_1170_Dialog_HomeMenu.xml"), window)       # a dialog, not the library: left alone
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)
        self.run_script("deck/kodi-deck-skin/deck-kodi-polish.sh")        # the Deck's copy: that label is shorter there, and only that label
        self.assertIn('<width max="280">auto</width><label>$INFO[VideoPlayer.TvShowTitle', read("1080i/Includes_Furniture.xml"))
        self.assertIn('<width max="340">auto</width><label>$PARAM[minilabel]', read("1080i/Includes_Furniture.xml"))

    def test_a_folder_lets_go_of_its_python_before_home_starts_three(self):
        """an action of the folder's window as it closes: Kodi runs it before it opens Home. It names a file that is always
        there and that no script language runs, so nothing is started and nothing is written into Kodi's log"""
        window = "<window>\n    <controls/>\n</window>\n"; names = ("1080i/MyVideoNav.xml", "1080i/MyMusicNav.xml")
        self.write(self.SKIN, dict({n: window for n in names}, **{"1080i/Home.xml": window}))
        self.run_script("kodi-polish.sh")
        read = lambda rel: (self.kodi / self.SKIN / rel).read_text(encoding="utf-8")
        for name in names:
            actions = [e.text for e in E.fromstring(read(name)).findall("onunload") if "RunScript" in e.text]
            self.assertEqual(actions, ["RunScript(special://skin/addon.xml)"], name)
            self.assertEqual(read(name + ".pre-episodes"), window)
        self.assertNotIn("RunScript", read("1080i/Home.xml"))          # there it would come after the rows were asked for
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)
        self.write(self.SKIN, {"1080i/MyVideoNav.xml": "<includes/>"})  # the skin changed: a message
        self.assertIn("Kodi can crash on the way back to Home", self.run_script("kodi-polish.sh"))

    BLUR = ("RunScript(script.skinvariables,run_executebuiltin=special://skin/shortcuts/builtins/skinvariables-blurfallback.json,use_rules)", "1080i/Includes_Actions.xml",
            "shortcuts/builtins/skinvariables-blurfallback.json")
    BLUR_SAYS = {"infolabels": {"picture_path": "Container(99972).ListItem.PicturePath", "background_image": "Skin.String(Background.Image)"},
                 "values": {"blur_image": [{"rules": ["{picture_path}!="], "value": "{picture_path}"}, {"rules": ["{background_image}!="], "value": "{background_image}"},
                                           "special://skin/extras/backgrounds/blur/purple_blur.jpg"]},
                 "actions": ["SetProperty(TMDbHelper.Blur.Fallback,{blur_image},Home)"]}

    def test_one_script_as_a_list_or_home_opens(self):
        """the other of the two set one property, which the skin can do: a script that ends while another loads can crash Kodi 21"""
        run, actions, says = self.BLUR
        skin = ('<includes>\r\n    <include name="_Action_Blur_Onload">\r\n        <definition>\r\n            <onload>SetProperty(TMDbHelper.Blur.SourceImage,$PARAM[sourceimage],Home)</onload>\r\n'
                '            <onload>%s</onload>\r\n        </definition>\r\n    </include>\r\n    <include name="_Action_Blur_OnUnload">\r\n        <onunload>%s</onunload>\r\n    </include>\r\n</includes>\r\n' % (run, run))
        read = lambda rel: (self.kodi / self.SKIN / rel).read_bytes().decode()
        self.write(self.SKIN, {actions: skin, says: json.dumps(self.BLUR_SAYS)})
        self.assertNotIn("script of the blur", self.run_script("kodi-polish.sh"))
        one = E.fromstring(read(actions)).find("include"); does = [(e.get("condition"), e.text) for e in one.iter("onload")]
        # exactly one of the three runs, whatever the settings say; the script only with a folder of pictures
        def true(condition, strings):
            def one(m):
                says = strings.get(m[2], "") or ""; return str(not says if m[1] == "IsEmpty" else says.startswith(m[3]))
            c = re.sub(r"String\.(IsEmpty|StartsWith)\(Skin\.String\(Background\.(\w+)\)(?:,([^)]*))?\)", one, condition)
            return eval(c.replace("[", "(").replace("]", ")").replace("!", " not ").replace("|", " or ").replace("+", " and "))
        def runs(**strings): return [text for c, text in does[1:] if true(c, strings)]
        own = "special://skin/extras/backgrounds/blur/"; plain = ["SetProperty(TMDbHelper.Blur.Fallback,%scoal_blur.jpg,Home)" % own]
        self.assertEqual(does[0], (None, "SetProperty(TMDbHelper.Blur.SourceImage,$PARAM[sourceimage],Home)"))
        # the skin's setup chooses one of its coloured pictures by itself: a new Kodi had purple panels
        self.assertEqual(runs(), plain); self.assertEqual(runs(Image=own + "purple_blur.jpg"), plain)
        self.assertEqual(runs(Image="a.jpg"), ["SetProperty(TMDbHelper.Blur.Fallback,$INFO[Skin.String(Background.Image)],Home)"])
        self.assertEqual(runs(MultiImage="pictures/"), [run]); self.assertEqual(runs(MultiImage="pictures/", Image="a.jpg"), [run])
        self.assertEqual(read(actions + ".pre-episodes"), skin)
        self.assertEqual(read(actions).count(run), 2)                 # the one for a window that closes is in no window: left alone
        once = self.tree(self.SKIN); self.run_script("kodi-polish.sh"); self.assertEqual(self.tree(self.SKIN), once)
        # a box that has the purple one from 1.9.1
        line = '<onload condition="String.IsEmpty(Skin.String(Background.MultiImage)) + %sString.IsEmpty(Skin.String(Background.Image))">SetProperty(TMDbHelper.Blur.Fallback,%s,Home)</onload>'
        new = read(actions); at = new.index("one script -->") + len("one script -->"); end = new.index('<onload condition="!String.IsEmpty(Skin.String(Background.MultiImage))"')
        self.write(self.SKIN, {actions: new[:at] + line % ("", own + "purple_blur.jpg") + line % ("!", "$INFO[Skin.String(Background.Image)]") + new[end:]})
        self.run_script("kodi-polish.sh"); self.assertEqual(read(actions), new)

    def test_the_windows_of_the_settings_are_not_purple(self):
        """on a new skin its setup has chosen the purple picture: it lay behind every panel over the settings"""
        rel = "1080i/Includes_Images.xml"; own = "special://skin/extras/backgrounds/blur/"
        skin = ('<includes><variable name="Image_SimpleBackground"><value condition="!String.IsEmpty(Skin.String(Background.Image))">$INFO[Skin.String(Background.Image)]</value>'
                '<value>%spurple_blur.jpg</value></variable></includes>\n' % own)
        self.write(self.SKIN, {rel: skin}); self.run_script("kodi-polish.sh"); text = (self.kodi / self.SKIN / rel).read_text("utf-8")
        first, *others = E.fromstring(text).find("variable").findall("value"); self.assertEqual(first.text, own + "coal_blur.jpg"); self.assertEqual(len(others), 2)
        self.assertEqual(first.get("condition"), "[String.IsEmpty(Skin.String(Background.Image)) | String.StartsWith(Skin.String(Background.Image),%s)]" % own)          # a picture of one's own stays
        self.run_script("kodi-polish.sh"); self.assertEqual((self.kodi / self.SKIN / rel).read_text("utf-8"), text)

    def test_the_blur_keeps_its_script_when_the_skin_changed(self):
        run, actions, says = self.BLUR; skin = "<includes><include name=\"_Action_Blur_Onload\"><onload>%s</onload></include></includes>\n" % run
        other = json.loads(json.dumps(self.BLUR_SAYS)); other["values"]["blur_image"].insert(0, "{another}")
        more = json.loads(json.dumps(self.BLUR_SAYS)); more["actions"].append("SetProperty(More,1,Home)")
        for name, files in (("another rule", {actions: skin, says: json.dumps(other)}), ("another action", {actions: skin, says: json.dumps(more)}),
                            ("cut short", {actions: skin, says: "{"}), ("no such file", {actions: skin}),
                            ("the line is written otherwise", {actions: skin.replace(",use_rules", ",use_rules=True"), says: json.dumps(self.BLUR_SAYS)}),
                            ("the line is there twice", {actions: skin.replace("</include>", "<onload>%s</onload></include>" % run), says: json.dumps(self.BLUR_SAYS)})):
            with self.subTest(name):
                (self.kodi / self.SKIN / says).unlink(missing_ok=True); self.write(self.SKIN, files)
                self.assertIn("the script of the blur not found (skin changed), two scripts start at once", self.run_script("kodi-polish.sh"))
                self.assertEqual((self.kodi / self.SKIN / actions).read_text(encoding="utf-8"), files[actions])

    def test_the_music_screen_starts_one_script_not_five(self):
        """one script takes all five names at once and puts them down as Artist, Artist.1 ...: whoever reads a name must read it where that script puts it"""
        asks = 'RunPlugin("plugin://script.skinvariables/?info=get_encoded_string&amp;window_prop=Encoded.ListItem.%s&amp;&amp;$INFO[ListItem.%s]")'
        names = "Artist", "AlbumArtist", "Album", "Title", "Label"; page, paths, rows = "1080i/DialogMusicInfo.xml", "1080i/Includes_Paths.xml", "1080i/Includes_DialogInfo.xml"
        window = '<window type="dialog">\r\n%s    <controls/>\r\n</window>\r\n'
        old = window % "".join("    <onload>%s</onload>\r\n" % (asks % (n, n)) for n in names)
        reads = lambda which: "<includes>\n%s</includes>\n" % "".join('    <variable name="%s"><value>$INFO[Window.Property(Encoded.ListItem.%s)]</value></variable>\n' % (n, n) for n in which)
        files = {page: old, paths: reads(names), rows: reads(("Artist", "Album"))}
        read = lambda rel: (self.kodi / self.SKIN / rel).read_bytes().decode(); words = "the names of the music info screen"
        self.write(self.SKIN, files); self.assertNotIn(words, self.run_script("kodi-polish.sh"))
        lines = [e.text for e in E.fromstring(read(page)).iter("onload")]; self.assertEqual(len(lines), 1)
        first, *asked = re.fullmatch(r'RunPlugin\("plugin://script\.skinvariables/\?info=get_encoded_string&window_prop=([\w.]+)&&(.*)"\)', lines[0]).group(1, 2)
        put = {first + (".%d" % n if n else ""): name for n, name in enumerate(asked[0].split("&&"))}         # as script.skinvariables does it
        for rel, which in (paths, names), (rows, ("Artist", "Album")):
            for v in E.fromstring(read(rel)).iter("variable"):
                if v.get("name") in which: self.assertEqual(put[re.fullmatch(r"\$INFO\[Window\.Property\((.*)\)\]", v[0].text)[1]], "$INFO[ListItem.%s]" % v.get("name"), rel)
        self.assertEqual(read(page + ".pre-episodes"), old)
        once = [read(r) for r in files]; self.run_script("kodi-polish.sh"); self.assertEqual([read(r) for r in files], once)
        # the skin changed: all of it stays, as a name that nobody puts down leaves a row empty
        line = "    <onload>%s</onload>\r\n" % (asks % ("Title", "Title"))
        for name, change in (("one more", {page: old.replace(line, line + line.replace("Title", "Genre"))}), ("one less", {page: old.replace(line, "")}),
                             ("another item", {page: old.replace("$INFO[ListItem.Title]", "$INFO[ListItem.Label]")}), ("read elsewhere too", {"1080i/Includes_Else.xml": reads(["Title"])})):
            with self.subTest(name):
                now = dict(files, **change); self.write(self.SKIN, now); self.assertIn(words + " not found (skin changed)", self.run_script("kodi-polish.sh"))
                for rel in now: self.assertEqual(re.findall("<onload.*|Encoded[^)]*", read(rel)), re.findall("<onload.*|Encoded[^)]*", now[rel]), rel)

    def test_the_spotlight_has_no_buttons_without_a_film(self):
        """said on the buttons: what the way down from the tabs asks for (Control.IsVisible(311)) is a button's own state, and Kodi does not renew it inside a hidden group"""
        page = "1080i/Includes_Spotlight.xml"; button = '            <include content="DialogInfo_Button_PlayBrowse">\n                <param name="id">%d</param>\n                %s\n            </include>\n'
        old = ('<includes>\n    <include name="Spotlight_Main">\n        <control type="grouplist" id="310">\n            <onup>300</onup>\n'
               + button % (311, "<onclick>$VAR[Action_Spotlight_PlayMedia]</onclick>") + button % (312, '<onclick condition="$EXP[Exp_Hubs_Spotlight_HasItems]">SetFocus(301)</onclick>')
               + '        </control>\n    </include>\n</includes>\n')
        read = lambda: (self.kodi / self.SKIN / page).read_text(encoding="utf-8")
        self.write(self.SKIN, {page: old}); self.assertNotIn("the spotlight's buttons not found", self.run_script("kodi-polish.sh"))
        group = E.fromstring(read()).find("include/control"); self.assertEqual(group.findall("visible"), [])
        # also there: with the weather, and with a folder of the hub's own to show, which they open
        there = "$EXP[Exp_Hubs_Spotlight_HasItems] | Weather.IsFetched | !String.IsEmpty(Skin.String(Hub.$PARAM[window_id].Spotlight.Fallback))"
        self.assertEqual([(b.find("param").text, [v.text for v in b.findall("visible")]) for b in group.findall("include")], [("311", [there]), ("312", [there])])
        once = read(); self.run_script("kodi-polish.sh"); self.assertEqual(read(), once)
        for other in old.replace("PlayMedia]", "Play]"), old.replace("SetFocus(301)", "SetFocus(302)"), old.replace("SetFocus(301)", "SetFocus(302)").replace("<onup>300</onup>", "<onclick>$VAR[Action_Spotlight_PlayMedia]</onclick>"):
            self.write(self.SKIN, {page: other}); self.assertIn("the spotlight's buttons not found (skin changed)", self.run_script("kodi-polish.sh")); self.assertNotIn("<visible>", read())

    def test_no_weather_tile_without_a_weather_add_on(self):
        """one of the two rows is built as the panel opens: "Settings" alone, or beside the weather as the skin has it"""
        page = "1080i/Includes_ButtonMenu.xml"; read = lambda: (self.kodi / self.SKIN / page).read_text(encoding="utf-8")
        asks = [("groupid", "2"), ("a_onup", "7010"), ("b_onup", "7010"), ("a_ondown", "SetFocus(6099,2,absolute)"), ("b_ondown", "SetFocus(6099,2,absolute)")]
        asks += [("button_%s_%s" % (n, k), "$PARAM[button_0%d_%s]" % (i, k)) for n, i in (("one", 2), ("two", 3)) for k in ("include", "label", "icon", "onclick")]
        old = ('<includes>\n    <include name="ButtonMenu_Layout_Three">\n        <include content="ButtonMenu_LayoutGroup_Sub">\n            <include content="ButtonMenu_LayoutGroup_Double">\n'
               + "".join('                <param name="%s">%s</param>\n' % a for a in asks) + '            </include>\n        </include>\n    </include>\n</includes>\n')
        self.write(self.SKIN, {page: old}); self.assertNotIn("the Options panel's weather not found", self.run_script("kodi-polish.sh"))
        alone, two = E.fromstring(read()).findall("include/include/include"); none = "Skin.String(OptionsTiles.03.Include,Weather) + String.IsEmpty(Weather.Plugin)"
        self.assertEqual((alone.get("content"), alone.get("condition"), two.get("content"), two.get("condition")), ("ButtonMenu_LayoutGroup_Single", none, "ButtonMenu_LayoutGroup_Double", "![%s]" % none))
        self.assertEqual({p.get("name"): p.text for p in alone}, dict([("groupid", "2"), ("onup", "7010"), ("ondown", "SetFocus(6099,2,absolute)")]
                                                                     + [("button_one_" + k, "$PARAM[button_02_%s]" % k) for k in ("include", "label", "icon", "onclick")]))
        self.assertEqual([(p.get("name"), p.text) for p in two], asks)
        once = read(); self.run_script("kodi-polish.sh"); self.assertEqual(read(), once)
        self.write(self.SKIN, {page: old.replace("button_03_include", "button_04_include")}); self.assertIn("the Options panel's weather not found (skin changed)", self.run_script("kodi-polish.sh"))
        self.assertNotIn("Weather", read())

    def test_movements_that_hitched(self):
        """found by recording the TV at 60 frames a second: rows popping in, stand-in tiles flashing, the title block
        changing in two steps, the info screen standing blank, the options panel and the player's shade lagging"""
        crlf = lambda s: s.replace("\n", "\r\n")        # the skin's own files have Windows line endings
        hide = '<animation effect="fade" start="100" end="0" time="0" condition="[Container($PARAM[id]).IsUpdating | $PARAM[busy_isupdating]] + $PARAM[busy_visible]">Conditional</animation>'
        self.write(self.SKIN, {
            "1080i/Includes_Widgets.xml": crlf('<includes>\n    <include name="Widget_Busy">\n                <animation type="Visible" reversible="false">\n'
                                               '                    <effect type="fade" start="0" end="100" time="200" delay="200" />\n                </animation>\n'
                                               '    </include>\n    <include name="Widget_Content"><control>' + hide + '</control></include>\n</includes>\n'),
            "1080i/Includes_Info.xml": crlf('<includes>\n    <include name="Info_Panel">\n        <param name="align">top</param>\n        <definition>\n            <control type="group">\n'
                                            '                <include content="Animation_ConditionalFade">\n                    <param name="condition">![$PARAM[visible]]</param>\n'
                                            '                </include>\n            </control>\n        </definition>\n    </include>\n</includes>\n'),
            "1080i/Includes_DialogInfo.xml": crlf('<includes>\n<include content="Animation_Slide_In">\n    <param name="type">WindowOpen</param>\n    <param name="posy">160</param>\n'
                                                  '    <param name="delay">400</param>\n</include>\n<include content="Animation_Slide_In">\n    <param name="type">Visible</param>\n'
                                                  '    <param name="posx">320</param>\n    <param name="delay">400</param>\n</include>\n'
                                                  '<include content="Object_InfoCircle_Detail">\n    <visible>!String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.Language)) | !String.IsEmpty(ListItem.Property(Language))</visible>\n</include>\n'
                                                  '  <!-- Budget / Revenue -->\n  <b/>\n\n  <!-- Awards -->\n  <a/>\n\n  <!-- Country -->\n  <c/>\n\n  <!-- Tagline -->\n</includes>\n'),
            "1080i/Custom_1170_Dialog_HomeMenu.xml": "<window><include>Animation_Right_Delay</include></window>",
            "1080i/DialogSeekBar.xml": "<window><controls><!-- forest-bloom-player osd-back v12 --></controls></window>",      # the shade is there, so the skin's can go
            "1080i/Includes_OSD.xml": crlf('<includes>\n    <include name="OSD_Background_Dim">\n        <control type="image">\n'
                                           '            <texture colordiffuse="panel_bg_70">background/combined_flixart.png</texture>\n        </control>\n    </include>\n</includes>\n'),
            "1080i/VideoOSD.xml": crlf('<window>\n    <animation effect="fade" start="0" end="100" time="300" delay="200" condition="Window.IsActive(DialogSeekBar.xml) | Window.IsVisible(1152)">WindowOpen</animation>\n'
                                       '    <controls>\n        <control type="image"><!-- forest-bloom-polish: shade --><texture colordiffuse="panel_bg_70">background/combined_flixart.png</texture></control>\n'
                                       '    </controls>\n</window>\n'),
            "1080i/Includes_Labels.xml": crlf('<includes>\n    <variable name="Label_OSD_Status">\n'
                                              '        <value condition="Player.Caching">$LOCALIZE[439] $INFO[Player.CacheLevel,,%]</value>\n    </variable>\n</includes>\n')})
        self.run_script("kodi-polish.sh")
        read = lambda rel: (self.kodi / self.SKIN / rel).read_bytes().decode("utf-8")       # as written: line endings untouched
        widgets = read("1080i/Includes_Widgets.xml")
        self.assertIn('easing="out" condition="![[Container($PARAM[id]).IsUpdating', widgets)                  # the posters fade in when loaded
        self.assertIn("<visible>false</visible><!-- forest-bloom-polish: no stand-in tiles -->", widgets)
        self.assertNotIn('end="60"', read("1080i/Includes_Info.xml"))      # no dip: the words and the logo change together instead (test_tv_scripts, motion)
        panel = read("1080i/Includes_Info.xml")
        # on Browse the panel goes at once: it showed the last tab's title
        self.assertIn('end="0" time="0" condition="[Window.IsVisible(home) + String.IsEqual(Container(300).ListItem.Label,Browse)]" reversible="false">', panel)
        # and on a new tab as soon as its title is being fetched
        self.assertIn("!ControlGroup(400).HasFocus() + !String.IsEmpty(Window(Home).Property(TMDbHelper.IsUpdating))", panel)
        info = read("1080i/Includes_DialogInfo.xml")
        self.assertIn('<param name="posy">160</param>\r\n    <param name="delay">0</param>', info)                   # opening: no wait
        self.assertIn('<param name="posx">320</param>\r\n    <param name="delay">0</param>', info)                   # and for a panel slid in later
        self.assertIn("!String.IsEmpty(ListItem.Property(Language)) | !String.IsEmpty(ListItem.UniqueID(tmdb))</visible>", info)      # Language holds its place
        # and the late lines come last
        self.assertIn("\n  <!-- Country -->\r\n  <c/>\r\n\r\n  <!-- Budget / Revenue -->\r\n  <b/>\r\n\r\n  <!-- Awards -->\r\n  <a/>\r\n\r\n  <!-- Tagline -->", info)
        self.assertIn("<include>Animation_Right</include>", read("1080i/Custom_1170_Dialog_HomeMenu.xml"))
        self.assertIn("<visible>!Window.IsActive(videoosd)</visible>", read("1080i/Includes_OSD.xml"))
        self.assertIn('condition="Player.Caching + Integer.IsGreater(Player.CacheLevel,0)">', read("1080i/Includes_Labels.xml"))     # no "Cache 0%" flash after a jump
        osd = read("1080i/VideoOSD.xml")
        self.assertIn("<controls>\r\n    </controls>", osd)          # before 1.4.0 the shade was here, over the seek bar
        self.assertNotIn('delay="200"', osd)
        for rel in ("1080i/Includes_Widgets.xml", "1080i/Includes_Info.xml", "1080i/Includes_OSD.xml"):
            body = read(rel).split("<!-- forest-bloom-polish: numbers -->")[0].rstrip("\r\n")     # the step's own end mark is added with "\n"
            self.assertEqual(body.count("\n"), body.count("\r\n"), rel)          # line endings kept
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)
        # a skin that still has the dip loses it
        info_path = self.kodi / self.SKIN / "1080i/Includes_Info.xml"
        dip = '<animation effect="fade" start="100" end="60" time="150" tween="sine" easing="out" condition="Window.IsVisible(home) + !String.IsEmpty(Window(Home).Property(TMDbHelper.IsUpdating))">Conditional</animation>'
        info_path.write_bytes(read("1080i/Includes_Info.xml").replace("<control type=\"group\">", "<control type=\"group\">" + dip, 1).encode("utf-8"))
        self.run_script("kodi-polish.sh")
        self.assertNotIn('end="60"', read("1080i/Includes_Info.xml"))
        # and one with the Browse pair's older timing gets the new pair, once
        browse = "Window.IsVisible(home) + String.IsEqual(Container(300).ListItem.Label,Browse)"
        start = panel.index('<animation effect="fade" start="100" end="0" time="0" condition="[' + browse)
        end = panel.index("Conditional</animation>", panel.index("Conditional</animation>", start) + 1) + len("Conditional</animation>")
        older = ('<animation effect="fade" start="100" end="0" time="0" condition="%s" reversible="false">Conditional</animation>'
                 '<animation effect="fade" start="0" end="100" delay="450" time="200" tween="sine" easing="out" condition="![%s]" reversible="false">Conditional</animation>') % (browse, browse)
        info_path.write_bytes((panel[:start] + older + panel[end:]).encode("utf-8"))
        self.run_script("kodi-polish.sh")
        self.assertEqual(read("1080i/Includes_Info.xml"), panel)

    def test_an_episodes_plot_has_no_label_from_the_title_before(self):
        own = '<value condition="String.IsEqual(ListItem.Property(episode_type),season_premiere)">Season Premiere: </value>'
        late = "$VAR[Label_Plot_Episode_Type_TMDBHelper]</value>"
        self.write(self.SKIN, {"shortcuts/skinvariables-labels.xml": "<includes>\n%s\n    <value>%s\n</includes>" % (own, late),
                               "1080i/script-skinvariables-labels-includes.xml": '<includes>\n%s\n    <value condition="True">%s\n</includes>' % (own, late)})
        self.run_script("kodi-polish.sh")
        for rel in ("shortcuts/skinvariables-labels.xml", "1080i/script-skinvariables-labels-includes.xml"):
            body = (self.kodi / self.SKIN / rel).read_text(encoding="utf-8")
            self.assertNotIn("Label_Plot_Episode_Type_TMDBHelper", body, rel)
            self.assertIn(own, body, rel)

    def test_narrow_one_font_goes_in_only_with_its_files(self):
        font = ('<includes><include name="Font_Default"><definition><font>\n  <name>font_main</name>\n  <filename>$PARAM[font_regular]</filename>\n'
                '  <size>$PARAM[size_light_main]</size>\n</font></definition></include><include name="Font_Default_Inter">'
                '<param name="font_bold">Inter-Bold.ttf</param><param name="font_regular">Inter-Regular.ttf</param>'
                '<param name="font_light">Inter-Light.ttf</param></include></includes>')
        osd = "".join('<control type="label"><label>$VAR[Label_OSD_%s]</label>\n  <textcolor>panel_fg_100</textcolor>\n  <font>font_main</font></control>' % n
                      for n in ("Time", "Duration"))
        files = {"1080i/Includes_Font.xml": font, "1080i/Includes_OSD.xml": "<includes>%s<label>other</label><font>font_main</font></includes>" % osd}
        self.write(self.SKIN, files)
        skin = self.kodi / self.SKIN
        read = lambda rel: (skin / rel).read_text(encoding="utf-8")
        self.run_script("kodi-polish.sh")                 # the font files are not in the theme folder: nothing may point at them
        self.assertEqual({rel: read(rel) for rel in files}, files)
        (skin / "fonts").mkdir()
        for w in ("Bold", "Regular", "Light"):
            f = self.tmp / "theme/fonts" / ("ForestInter-%s.ttf" % w)
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(w.encode())
        self.run_script("kodi-polish.sh")
        self.assertEqual(sorted(p.name for p in (skin / "fonts").iterdir()), ["ForestInter-Bold.ttf", "ForestInter-Light.ttf", "ForestInter-Regular.ttf"])
        for w in ("bold", "regular", "light"):
            self.assertIn('<param name="font_%s">ForestInter-%s.ttf</param>' % (w, w.capitalize()), read("1080i/Includes_Font.xml"))
        self.assertEqual(read("1080i/Includes_Font.xml").count("<name>font_main_time</name><filename>Inter-Regular.ttf</filename>"), 1)      # even digits
        self.assertEqual(read("1080i/Includes_OSD.xml").count("<font>font_main_time</font>"), 2)      # the two running times...
        self.assertEqual(read("1080i/Includes_OSD.xml").count("<font>font_main</font>"), 1)           # ...and nothing else
        for rel in files: E.parse(skin / rel)
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)


    def test_review_fixes(self):
        files = {
            "1080i/Includes_Info.xml": '<includes><param name="label_02">$INFO[Window(Home).Property(TMDbHelper.ListItem.base_season)]'
                                       '$INFO[Window(Home).Property(TMDbHelper.ListItem.base_episode),x0,]</param>'
                                       '<param name="label_03">$INFO[Window(Home).Property(TMDbHelper.ListItem.Monitor.Season)]'
                                       '$INFO[Window(Home).Property(TMDbHelper.ListItem.Monitor.Episode),x,]</param>'
                                       '<param name="label">$INFO[Window(Home).Property(TMDbHelper.ListItem.Oscar_Wins),x,]</param>'
                                       '<!-- InfoLine --><control type="group"><height>50</height></control></includes>',
            "1080i/Includes_Labels.xml": '<includes><variable name="a"><value condition="!String.IsEmpty(ListItem.Label2)">$INFO[ListItem.Label2]</value>'
                                         '<value>$INFO[Window.Property(season)]$INFO[Window.Property(episode),x0,]</value></variable></includes>',
            "1080i/Includes_Layouts.xml": "<includes><label>$INFO[ListItem.Label2]</label></includes>",
            "1080i/Custom_1163_Dialog_CustomMenu.xml": '<includes><param name="icon">$INFO[Window.Property(icon)]</param></includes>',
        }
        self.write(self.SKIN, files)
        self.run_script("kodi-polish.sh")
        skin = self.kodi / self.SKIN
        read = lambda rel: (skin / rel).read_text(encoding="utf-8")
        info, labels = read("1080i/Includes_Info.xml"), read("1080i/Includes_Labels.xml")
        self.assertIn("base_season),S,]$INFO[Window(Home).Property(TMDbHelper.ListItem.base_episode), E,]", info)
        self.assertIn("Monitor.Season),S,]$INFO[Window(Home).Property(TMDbHelper.ListItem.Monitor.Episode), E,]", info)
        self.assertIn("$INFO[Window(Home).Property(TMDbHelper.ListItem.Oscar_Wins)]", info)          # "3", not "x3"
        self.assertEqual(info.count("forest-bloom-polish: logo gap"), 1)
        self.assertIn("$INFO[Window.Property(season),S,]$INFO[Window.Property(episode), E,]", labels)
        self.assertEqual(labels.count('<variable name="Label_Plain_Label2">'), 1)
        self.assertIn(')">$VAR[Label_Plain_Label2]</value>', labels)                                  # the skin's rule goes through ours...
        self.assertEqual(labels.count("<value>$INFO[ListItem.Label2]</value>"), 1)                    # ...and ours ends on the label itself
        self.assertEqual(read("1080i/Includes_Layouts.xml").count("$VAR[Label_Plain_Label2]"), 1)
        self.assertIn('<param name="icon"></param>', read("1080i/Custom_1163_Dialog_CustomMenu.xml"))
        for rel in files: E.parse(skin / rel)
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)

    def test_names_on_cards_one_title_page_and_a_tidy_music_tab(self):
        line = '<include content="View_Furniture_Bottom_ViewLine" condition="Window.IsMedia"> <param name="visible">true</param> <param name="label">%s</param> </include>'
        files = {
            "1080i/Includes_Layouts.xml": '<includes><include name="Layout_Labels">\n                    <include content="Object_Control">\n                        <param name="control">textbox</param>\n'
                                          '                        <top>$PARAM[textbox_offset_y]</top>\n                    </include></include></includes>',
            "1080i/Includes_Categories.xml": '<includes><include name="Categories_Selector_Fake_Label"><control type="label"><textcolor>$PARAM[color_nf]</textcolor>\n'
                                             '            <include content="Categories_Selector_Fake_Item_Visible">\n                <param name="id">$PARAM[id]</param>\n'
                                             '                <param name="pos">$PARAM[pos]</param>\n                <param name="mod">!</param>\n            </include></control></include></includes>',
            "1080i/DialogVideoInfo.xml": '<window><include>DialogInfo_Onload</include><onload condition="Skin.HasSetting(Trailers.EnableAutoPlayback.Info) + !Player.HasMedia">ActivateWindow(1123)</onload></window>',
            "1080i/Includes_Info.xml": '<includes><!-- Album --> <include content="Info_Line_Items"> <include content="Info_Line_Visible_03"> <param name="container">$PARAM[container]</param> '
                                       '<param name="dbtype_01">album</param></include></include>'
                                       '<param name="visible">!Integer.IsEqual(Window(Home).Property(TMDbHelper.ListItem.base_totaldiscs),0)</param></includes>',
            "1080i/Includes_Labels.xml": '<includes><variable name="Other"><value>\u2014\u2014</value></variable><variable name="Label_MediaList_Rating"><value condition="a">b</value> <value>\u2014\u2014</value></variable></includes>',
            "1080i/Includes_Images.xml": '<includes><variable name="Image_Overlay_List"><value condition="!String.IsEmpty(ListItem.Property(Item.Info)) + !String.IsEmpty(ListItem.DBID)'
                                         ' + !Skin.HasSetting(Indicator.DisableLibrary)">indicator/library.png</value></variable></includes>',
            "1080i/Includes_Furniture.xml": "<includes>" + line % "$INFO[Container.NumItems,, $LOCALIZE[31022]]" + line % "$VAR[Label_ProfileName]" + "</includes>",
            "1080i/Includes_Views.xml": '<includes><animation effect="fade" start="100" end="30" condition="$PARAM[fade_condition]">Conditional</animation></includes>',
            "1080i/Includes_Defaults.xml": '<includes><default type="button"><textcolor>main_fg_70</textcolor><disabledcolor>main_fg_30</disabledcolor></default>'
                                           '<default type="edit"><disabledcolor>dialog_fg_30</disabledcolor></default></includes>',
            "1080i/Includes_Objects.xml": '<includes><control type="image"><colordiffuse>main_fg_30</colordiffuse>\n <texture flipx="true" flipy="true">progress/circle/p100.png</texture></control>'
                                          '<texture colordiffuse="main_fg_30">common/circle.png</texture><label><textcolor>main_fg_30</textcolor></label></includes>',
            "1080i/Includes_Views_List.xml": '<includes><control type="group"> <height>585</height> <width>1040</width> <include>Texture_Shadow_40</include><texture>$VAR[Image_Landscape]</texture></control>'
                                             '<include content="Object_BigPoster"> <param name="icon">$VAR[Image_Poster]</param> <param name="diffuse">diffuse/poster_w560_h820.png</param> </include></includes>',
        }
        self.write(self.SKIN, files)
        self.run_script("kodi-polish.sh")
        read = lambda name: (self.kodi / self.SKIN / "1080i" / name).read_text(encoding="utf-8")
        cards = read("Includes_Layouts.xml")
        self.assertIn("<label>$INFO[$PARAM[listitem].TVShowTitle]</label>", cards)
        self.assertIn("</top><visible>![Window.IsVisible(home)", cards)                              # the old text steps aside for the two lines
        self.assertEqual(read("Includes_Categories.xml").count("<textcolor>main_fg_100</textcolor>"), 1)
        page = read("DialogVideoInfo.xml")
        self.assertIn("RunPlugin($INFO[ListItem.Property(fenlight.extras_params)])", page)
        self.assertIn("DBType,tvshow)]] + Skin.HasSetting(Trailers.EnableAutoPlayback.Info)", page)     # no trailer over Fen Light's page
        self.assertNotIn("DBType,episode", page)                                                     # an episode keeps its own page
        self.assertIn('<param name="dbtype_01">song</param>', read("Includes_Info.xml"))
        self.assertIn("Integer.IsGreater(Window(Home).Property(TMDbHelper.ListItem.base_totaldiscs),1)", read("Includes_Info.xml"))
        self.assertEqual(read("Includes_Labels.xml").count("\u2014\u2014"), 1)                       # only the rating's dash goes
        self.assertIn('<value condition="String.IsEqual(ListItem.DBType,song)" /><value', read("Includes_Images.xml"))
        self.assertRegex(read("Includes_Furniture.xml"), r'<param name="visible">Integer\.IsEqual\(Container\.NumItems,1\)[^<]*</param> <param name="label">1 item</param>')
        self.assertIn('<param name="visible">true</param> <param name="label">$VAR[Label_ProfileName]</param>', read("Includes_Furniture.xml"))
        self.assertIn('end="70" condition="$PARAM[fade_condition]"', read("Includes_Views.xml"))               # the count is readable
        # what is not words keeps the 52% the quiet step had: disabled entries, the ring's track, the page dots. Words follow the step
        self.assertEqual(read("Includes_Defaults.xml").count("<disabledcolor>85ededed</disabledcolor>"), 2)
        self.assertIn("<textcolor>main_fg_70</textcolor>", read("Includes_Defaults.xml"))
        things = read("Includes_Objects.xml")
        self.assertEqual((things.count("85ededed"), things.count("main_fg_30")), (2, 1))
        self.assertIn("<textcolor>main_fg_30</textcolor>", things)
        # a box that has the 52% of 1.5.10 and earlier moves up to 70 too, and a second run leaves it
        views = self.kodi / self.SKIN / "1080i" / "Includes_Views.xml"
        views.write_text(views.read_text(encoding="utf-8").replace('end="70"', 'end="52"'), encoding="utf-8")
        for _ in range(2):
            self.run_script("kodi-polish.sh")
            self.assertEqual((read("Includes_Views.xml").count('end="70" condition="$PARAM[fade_condition]"'), read("Includes_Views.xml").count('end="52"')), (1, 0))
        self.assertIn("<width>1040</width><visible>![String.StartsWith(ListItem.Icon,Default)", read("Includes_Views_List.xml"))
        poster = E.fromstring(read("Includes_Views_List.xml")).find("include")                                  # a menu icon stands whole, a poster fills the panel
        whole = poster.find("control")
        self.assertEqual(poster.find("param[@name='icon_visible']").text, "!" + whole.find("visible").text)
        self.assertEqual((whole.find("aspectratio").text, whole.find("width").text, whole.find("height").text), ("keep", "240", "240"))
        for rel in files: E.parse(self.kodi / self.SKIN / rel)
        once = self.tree(self.SKIN)
        self.run_script("kodi-polish.sh")
        self.assertEqual(self.tree(self.SKIN), once)


if __name__ == "__main__":
    unittest.main()

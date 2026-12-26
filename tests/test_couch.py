"""Small faults seen from across the room (couch() in kodi-polish.sh, the grounds in kodi-player-theme.sh), on a throw-away
Kodi tree. The files below hold only the skin's own lines that the patch looks for."""
import apart        # first: the settings of this machine stay out of it
import json, re, unittest
import xml.etree.ElementTree as E
from pathlib import Path

from test_tv_episode_format import Box

ROOT = Path(__file__).resolve().parents[1]
LINE = '<texture colordiffuse="$VAR[Color_DialogBorder]">common/white.png</texture>'
FACTS = ("$VAR[Label_PlayerStream_IsForced,  ,]$VAR[Label_PlayerStream_IsDefault,  ,]$VAR[Label_PlayerStream_IsOriginal,  ,]",
         "$INFO[ListItem.Property(codec),  ,]$INFO[ListItem.Property(channels),  , $LOCALIZE[10127]]$INFO[ListItem.Property(bitrate),  , bps]")
IMAGES = "".join('<variable name="Image_%s%s"><value condition="!String.IsEmpty(%s.Icon)">$INFO[%s.Icon]</value>\n    </variable>' % (kind, tail, item, item)
                 for kind in ("Square", "Poster", "Landscape") for tail, item in (("_C52", "Container(52).ListItem"), ("", "ListItem"), ("_LIA_0", "ListItemAbsolute(0)")))
SKIN = {
    "Includes_Dialogs.xml": '<includes><include name="Dialog_Background_Resizer"><control type="group"><include condition="true">Dialog_Background_Glass</include>\n<control type="image">\n<centerbottom>20</centerbottom>\n<height>1</height>'
                            + LINE + '\n</control></control></include><include name="Other"><control type="image">\n<centerbottom>20</centerbottom>\n<height>1</height>'
                            + LINE + '</control></include>'
                            '<include content="Dialog_Foreground_Side"><param name="topline">true</param><param name="subline">true</param><param name="dialog_size">Dimension_DialogMiniMenu</param></include></includes>',
    "Includes_DialogConfirm.xml": '<includes><include content="Dialog_Foreground_Side"><param name="dialog_size">Dimension_DialogSideMenu</param><param name="lines_right">0</param><param name="topline">true</param><param name="subline">true</param></include></includes>',
    "Includes_Hubs.xml": '<includes><include name="Hub_Categories_Options"><control type="group"><height>80</height><width>80</width><centertop>100</centertop><centerright>100</centerright></control></include></includes>',
    "Includes_Dimensions.xml": '<includes><include name="Dimension_DialogNotification"><height>80</height><centertop>100</centertop><right>60</right><width>520</width></include></includes>',
    "Includes_Furniture.xml": '<includes><control><control type="label">\n<width max="340">auto</width>\n<font>font_tiny</font>\n<label>$PARAM[minilabel]</label>\n</control></control></includes>',
    "Includes_Labels.xml": '<includes><variable name="Label_Search_NoResults"><value condition="a">$LOCALIZE[31500] "x".</value><value>$LOCALIZE[31291]</value></variable></includes>',
    "Includes_OSD.xml": '<includes><include name="OSD_CastInfo_HintText_DirectionLabel"><font>font_tiny_bold</font></include><include name="OSD_CastInfo_HintText"><param name="centerbottom">20</param><font>font_tiny</font></include><include name="OSD_Stream_Selector_Layout"><control type="group"><control type="label"><label>$INFO[ListItem.Label2]</label></control>'
                        '<control type="label">\n<right>240</right>\n<align>right</align>\n<label>' + "".join(FACTS)
                        + '</label><font>font_tiny_bold</font></control></control></include></includes>',
    "Includes_Views.xml": '<includes><include name="View_Row_Info"><control type="group"><visible>!Integer.IsEqual(Container.NumItems,0)</visible></control></include></includes>',
    "script-skinvariables-images-includes.xml": "<includes>" + IMAGES + "</includes>"}
TEMPLATE = ('<includes><variable name="Image_Poster" containers="52,450" null_id="true"><value condition="!String.IsEmpty({listitem}.Icon)">$INFO[{listitem}.Icon]</value></variable></includes>')


class Couch(Box):
    HERE = "addons/skin.arctic.fuse.2"

    def done(self):
        self.write(self.HERE, dict({"1080i/" + n: t for n, t in SKIN.items()}, **{"shortcuts/skinvariables-images.xml": TEMPLATE}))
        (self.tmp / "theme/empty").mkdir(parents=True, exist_ok=True); (self.tmp / "theme/empty/landscape.png").write_bytes(b"x")
        # a second start changes nothing
        self.run_script("kodi-polish.sh"); once = self.tree(self.HERE); self.run_script("kodi-polish.sh"); self.assertEqual(self.tree(self.HERE), once)
        read = lambda n: (self.kodi / self.HERE / n).read_text(encoding="utf-8")
        for name in SKIN: E.fromstring(read("1080i/" + name).encode())
        return lambda n: read("1080i/" + n) if "/" not in n else read(n)

    def test_no_line_under_the_last_entry_of_a_panel(self):
        read = self.done()
        dialogs = E.fromstring(read("Includes_Dialogs.xml").encode())
        self.assertEqual([len(i.findall(".//centerbottom")) for i in dialogs.findall("include")][:2], [0, 1])            # the genre menu's, and no other's
        self.assertNotIn('<param name="subline">true', read("Includes_Dialogs.xml") + read("Includes_DialogConfirm.xml"))

    def test_the_menu_button_stands_inside_the_pictures_corner(self):
        spot = E.fromstring(self.done()("Includes_Hubs.xml").encode()).find("include/control")
        middle, right = int(spot.findtext("centertop")), 1920 - int(spot.findtext("centerright"))
        self.assertEqual((middle - 40, right + 40), (60 + 20, 1840 - 20))                                                # the picture: 60 from the top, up to 1840

    def test_the_players_hint_can_be_read(self):
        self.assertEqual([i.findtext("font") for i in E.fromstring(self.done()("Includes_OSD.xml").encode()).findall("include")[:2]], ["font_mini_bold", "font_mini"])

    def test_notices_end_where_the_page_ends_and_use_their_room(self):
        read = self.done(); box = E.fromstring(read("Includes_Dimensions.xml").encode()).find("include")
        self.assertEqual(1920 - int(box.findtext("right")), 1840)
        lines = E.fromstring(read("Includes_Furniture.xml").encode()).findall("control/control")                          # the one that counts keeps room for its percentage
        self.assertEqual([(l.find("width").get("max"), l.findtext("visible"), l.findtext("label"), l.findtext("font")) for l in lines],
                         [("340", "[$PARAM[percentage_visible]]", "$PARAM[minilabel]", "font_tiny"), ("410", "![$PARAM[percentage_visible]]", "$PARAM[minilabel]", "font_tiny")])

    def test_the_search_page_does_not_explain_itself(self):
        words = E.fromstring(self.done()("Includes_Labels.xml").encode()).find("variable[@name='Label_Search_NoResults']")
        self.assertEqual([v.text for v in words], [None])

    def test_the_last_tile_of_a_long_row_has_no_logo(self):
        """the skin puts one there that opens all of the row, with Kodi's logo on it. The arrow is whole in every tile, so it has one size in all of them"""
        tile = '<includes><control type="image">\n<texture background="true" diffuse="$PARAM[diffuse]">fallback/more-items-wide.png</texture>\n<aspectratio scalediffuse="false">scale</aspectratio>\n</control></includes>'
        (self.tmp / "theme/info").mkdir(parents=True); (self.tmp / "theme/info/more.png").write_bytes(b"x"); self.write(self.HERE, {"1080i/Includes_Objects.xml": tile})
        tile = E.fromstring(self.done()("Includes_Objects.xml").encode()).find("control"); self.assertEqual([c.text.rpartition("/theme")[2] for c in tile], ["/info/more.png", "keep"]); self.assertTrue((ROOT / "info-graphics/out/more.png").is_file())
        self.write(self.HERE, {"1080i/Includes_Objects.xml": "<includes/>"}); self.assertIn("the tile at the end of a row not found (skin changed)", self.run_script("kodi-polish.sh"))

    def test_up_opens_nothing_on_a_tab_without_a_genre_menu(self):
        """it was a menu with only Back. The skin's builder counts the entries of the tab's menu; Up asks for a tab that says there are none"""
        up = "[Skin.String(Home.LeftMenu.Action,Menu) | String.IsEmpty(Skin.String(Home.LeftMenu.Action))] + !Control.HasFocus(308) + !Control.HasFocus(309) + Window.IsVisible(Home)"
        hubs = '<includes><onup condition="%s">SetProperty(Path,x,1163)</onup><onup condition="%s">ActivateWindow(1163)</onup><onup condition="[Skin.String(Home.LeftMenu.Action,Options)]">ActivateWindow(1170)</onup></includes>' % (up, up)
        items = """<contents>
    <value name="includes_part">
        <items menu="{item}">
            <item>
                <value name="parts_additional">
                    <template>
                        <![CDATA[
                        <property name="widget_style">{item_widget_style}</property>
                        ]]>
                    </template>
                    <datafile>generator/data/setup/category_sublabel.xml</datafile>
                </value>
            </item>
        </items>
    </value>
</contents>"""
        built = '{\n    "folder": "1080i",\n    "buildv": "2.12.19",\n    "skinid": "skin.arctic.fuse.2"\n}'
        tabs, build = "shortcuts/generator/data/base/category_items.xml", "shortcuts/skinvariables-generator.json"
        self.write(self.HERE, {"1080i/Includes_Hubs.xml": hubs, tabs: items, build: built}); self.assertNotIn("genre menu", self.run_script("kodi-polish.sh"))
        read = lambda n: (self.kodi / self.HERE / n).read_text(encoding="utf-8"); once = self.tree(self.HERE); self.run_script("kodi-polish.sh"); self.assertEqual(self.tree(self.HERE), once)
        ways = {o.text: o.get("condition") for o in E.fromstring(read("1080i/Includes_Hubs.xml").encode()).findall("onup")}
        for does in ("SetProperty(Path,x,1163)", "ActivateWindow(1163)"): self.assertEqual(ways[does], up + " + String.IsEmpty(Container(300).ListItem.Property(forest_no_up))")
        self.assertEqual(ways["ActivateWindow(1170)"], "[Skin.String(Home.LeftMenu.Action,Options)]")
        tab = E.fromstring(read(tabs).encode()).find("value/items/item/value"); self.assertIn('<property name="forest_no_up">{nothing_up}</property>', tab.findtext("template"))
        entries, says = tab.find("value[@name='up_entries']/items"), tab.find("rules[@name='nothing_up']/rule")
        self.assertEqual(entries.get("menu"), "{item_menu}-customnode-{item_guid}")                                      # where the genre menu's own entries come from (category_custom.xml)
        self.assertEqual([entries.findtext("item/" + n) for n in ("template", "condition")], ["1", "{item_disabled}!=True"])
        self.assertEqual([c.text for c in says], ["{up_entries}==", "True"]); self.assertLess(list(tab).index(tab.find("value")), list(tab).index(tab.find("rules")))
        # the skin builds its menus anew when this file is another, once, and again after an update of the skin
        self.assertEqual(json.loads(read(build)), dict(json.loads(built), buildv="2.12.19-forest1")); self.assertEqual(read(build + ".pre-episodes"), built)
        self.write(self.HERE, {tabs: items, build: built.replace("19", "20")}); self.run_script("kodi-polish.sh"); self.assertEqual(json.loads(read(build))["buildv"], "2.12.20-forest1"); self.assertIn("2.12.20", read(build + ".pre-episodes"))
        self.assertIn("forest_no_up", read(tabs))
        self.write(self.HERE, {tabs: "<contents/>", build: built, "1080i/Includes_Hubs.xml": "<includes/>"}); said = self.run_script("kodi-polish.sh")          # the skin changed: a message, the menus as they were
        self.assertIn("the tabs' own words not found (skin changed)", said); self.assertIn("what Up on a tab does not found (skin changed)", said); self.assertEqual(read(build), built)

    def test_an_empty_list_has_a_tile_a_name_and_a_word(self):
        read = self.done(); images = E.fromstring(read("script-skinvariables-images-includes.xml").encode())
        for v in images.findall("variable"):
            last = v.findall("value")[-1]
            if "_LIA_" in v.get("name"): self.assertNotIn("IsParentFolder", last.get("condition")); continue
            item = "Container(52).ListItem" if v.get("name").endswith("_C52") else "ListItem"
            self.assertEqual(last.get("condition"), item + ".IsParentFolder")                                             # after everything the entry brings itself
            self.assertRegex(last.text, "/empty/%s.png$" % v.get("name").split("_")[1].lower())
        self.assertIn('<value condition="{listitem}.IsParentFolder">', read("shortcuts/skinvariables-images.xml"))          # and where the skin builds them from
        page = E.fromstring(read("Includes_Views.xml").encode()).find("include")
        self.assertEqual([c.findtext("visible") for c in page][0],
                         "Integer.IsEqual(Container.NumItems,0) + ListItem.IsParentFolder + !Container.IsUpdating + [Control.IsVisible(51) | Control.IsVisible(52) | Control.IsVisible(53)]")
        self.assertEqual([c.findtext("label") for c in page[0].findall("control")], ["$LOCALIZE[31046]", "$INFO[Container.PluginCategory]"])

    def test_the_player_says_the_codec_once_and_keeps_off_the_edge(self):
        layout = E.fromstring(self.done()("Includes_OSD.xml").encode())
        self.assertEqual(layout.find("include/param").text, "36")
        full, short = layout.findall("include")[2].findall("control/control")[1:]
        self.assertEqual((full.findtext("label"), full.findtext("visible")), ("".join(FACTS), "String.IsEmpty(ListItem.Label2)"))
        self.assertEqual((short.findtext("label"), short.findtext("visible")), (FACTS[0], "!String.IsEmpty(ListItem.Label2)"))

    def test_a_skin_that_moved_these_is_said_so(self):
        self.write(self.HERE, {"1080i/" + n: "<includes/>" for n in SKIN})
        said = self.run_script("kodi-polish.sh")

        self.assertIn("the menu button not found (skin changed)", said)


class Grounds(unittest.TestCase):
    """the pictures under the words over a film, over the worst there is: white"""
    def alpha(self, name, x, y):
        from PIL import Image
        with Image.open(ROOT / "player-art" / name) as i: r, g, b, a = i.convert("RGBA").getpixel((x // 4, y // 4))
        return (r, g, b), a / 255

    def contrast(self, name, x, y, ink=.7):
        paper, a = self.alpha(name, x, y); lin = lambda v: v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
        under = [(p * a + 255 * (1 - a)) for p in paper]; over = [0xED * ink + u * (1 - ink) for u in under]
        light = [sum(k * lin(v / 255) for k, v in zip((.2126, .7152, .0722), c)) + .05 for c in (over, under)]
        return light[0] / light[1]

    def setUp(self):
        try: import PIL
        except ImportError: self.skipTest("needs Pillow")

    def test_the_plot_can_be_read_on_white(self):
        for x, y in ((80, 400), (1100, 400), (600, 620), (1100, 700)): self.assertGreaterEqual(self.contrast("osd-text.png", x, y), 4.5, (x, y))
        for x, y in ((80, 400), (1000, 480), (1800, 700)): self.assertGreaterEqual(self.contrast("osd-rows.png", x, y), 4.5, (x, y))

    def test_the_film_stays_to_be_seen(self):
        self.assertLess(self.alpha("osd-text.png", 1900, 600)[1], .05)
        self.assertLess(self.alpha("osd-text.png", 80, 8)[1], .05)
        self.assertLess(self.alpha("osd-rows.png", 960, 60)[1], .05)

    def test_they_show_only_with_the_words(self):
        script = (ROOT / "kodi-player-theme.sh").read_text("utf-8")
        for picture, windows in (("osd-text.png", "Window.IsVisible(1145) | Window.IsVisible(1152)"),
                                 ("osd-rows.png", "Window.IsVisible(videobookmarks) | Window.IsVisible(1140) | Window.IsVisible(1141)")):
            self.assertRegex(script, re.escape(picture) + r"</texture>\$FADE<visible>" + re.escape(windows) + "</visible>")


if __name__ == "__main__":
    unittest.main()

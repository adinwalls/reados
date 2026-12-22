#!/usr/bin/env python3
"""Generate the es-theme-paper XML files for one palette.
Usage: build_theme.py <theme_dir> [palette]      palettes: paper (default), ink, teal, midnight, plum, sage
Colours are written out as plain hex, so nothing depends on theme variables."""
import sys, os

PALETTES = {  # bg, fg, mute, accent, selection band, hairline
 "paper":    ("ECE9E1", "111111", "6E6E6E", "111111", "DEDAD0", "C5C1B7"),
 "ink":      ("0B0B0C", "F5F5F2", "8C8C88", "F5F5F2", "1D1D1F", "3A3A3C"),
 "teal":     ("0A3A3D", "F6F1DC", "7FB7B1", "F4C430", "0F4B4F", "1D6065"),
 "midnight": ("0E1630", "EEF1FA", "8D97B8", "FF6B5B", "18234A", "2A3868"),
 "plum":     ("2A1230", "FFE9DC", "B792B0", "FFA987", "3A1D42", "553060"),
 "sage":     ("E4EADF", "1F2A22", "6B7A6E", "2F7A4F", "D3DCCC", "BFC9B8"),
}
name = sys.argv[2] if len(sys.argv) > 2 else "paper"
BG, FG, MUTE, ACC, SEL, LINE = PALETTES[name]
out = sys.argv[1]
R, B, I = "./assets/FolioLowercase-Regular.ttf", "./assets/FolioLowercase-Bold.ttf", "./assets/FolioLowercase-Italic.ttf"
HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<!-- es-theme-paper. Palette: %s. Fonts derived from Lora (SIL OFL 1.1), see assets/OFL.txt -->\n<theme>\n  <formatVersion>7</formatVersion>\n' % name

def help_line(words):
    """The line of button hints at the bottom of a list. EmulationStation's own hint bar cannot be edited: it would
    still say that Start opens the menu and Select opens options, which readOS has switched off. So that bar is made
    invisible and the hints are written out here, in words, at a readable size."""
    return '''    <helpsystem name="help">
      <pos>0.08 0.94</pos>
      <textColor>00000000</textColor>
      <iconColor>00000000</iconColor>
      <fontPath>%s</fontPath>
      <fontSize>0.03</fontSize>
    </helpsystem>
    <text name="reados_hints" extra="true">
      <text>%s</text>
      <pos>0.08 0.915</pos><size>0.84 0.06</size><origin>0 0</origin>
      <fontPath>%s</fontPath><fontSize>0.042</fontSize>
      <color>%sFF</color><backgroundColor>00000000</backgroundColor>
      <alignment>left</alignment><zIndex>60</zIndex>
    </text>
''' % (I, words, I, MUTE)

HIDE = '''    <text name="md_lbl_rating, md_lbl_releasedate, md_lbl_developer, md_lbl_publisher, md_lbl_genre, md_lbl_players, md_lbl_lastplayed, md_lbl_playcount, md_developer, md_publisher, md_genre, md_players, md_playcount, md_description">
      <visible>false</visible>
    </text>
    <datetime name="md_releasedate, md_lastplayed"><visible>false</visible></datetime>
    <rating name="md_rating"><visible>false</visible></rating>
    <image name="md_thumbnail, md_marquee"><visible>false</visible></image>
    <video name="md_video"><visible>false</visible></video>
'''

BACKGROUND = '''    <image name="background" extra="true">
      <path>./assets/white.png</path>
      <pos>0 0</pos><size>1 1</size><origin>0 0</origin>
      <color>%sFF</color>
      <zIndex>0</zIndex>
    </image>
''' % BG

GAMES = '''
  <view name="basic, detailed">
    <image name="md_image">
      <origin>0.5 0.5</origin><pos>0.5 0.5</pos><minSize>1 1</minSize>
      <color>FFFFFF24</color><zIndex>1</zIndex>
    </image>
    <text name="md_name"><pos>2 2</pos><color>00000000</color><visible>false</visible></text>
    <text name="system_name" extra="true">
      <text>${system.fullName}</text>
      <pos>0.08 0.07</pos><size>0.84 0.08</size><origin>0 0</origin>
      <alignment>left</alignment>
      <fontPath>%(I)s</fontPath><fontSize>0.048</fontSize>
      <color>%(MUTE)sFF</color><zIndex>3</zIndex>
    </text>
    <textlist name="gamelist">
      <pos>0.08 0.18</pos><size>0.84 0.7</size><origin>0 0</origin>
      <alignment>left</alignment><horizontalMargin>0</horizontalMargin>
      <fontPath>%(B)s</fontPath><fontSize>0.066</fontSize><lineSpacing>1.5</lineSpacing>
      <primaryColor>%(MUTE)sFF</primaryColor><secondaryColor>%(MUTE)sFF</secondaryColor>
      <selectedColor>%(FG)sFF</selectedColor>
      <selectorColor>00000000</selectorColor><selectorColorEnd>00000000</selectorColorEnd>
      <zIndex>3</zIndex>
    </textlist>
  </view>
''' % dict(B=B, I=I, FG=FG, MUTE=MUTE)

THEME = HEAD + '''
  <view name="menu">
    <menuText name="menutitle">
      <fontPath>%(B)s</fontPath><fontSize>0.07</fontSize><color>%(FG)s</color>
    </menuText>
    <menuText name="menufooter">
      <fontPath>%(I)s</fontPath><fontSize>0.034</fontSize>
    </menuText>
    <menuText name="menutext">
      <fontPath>%(R)s</fontPath><fontSize>0.062</fontSize>
      <color>%(MUTE)s</color><selectedColor>%(FG)s</selectedColor>
      <selectorColor>%(SEL)s</selectorColor><selectorColorEnd>%(SEL)s</selectorColorEnd>
      <separatorColor>%(LINE)s</separatorColor>
    </menuText>
    <menuTextSmall name="menutextsmall">
      <fontPath>%(I)s</fontPath><fontSize>0.04</fontSize>
    </menuTextSmall>
    <menuBackground name="menubg">
      <path>./assets/frame.png</path>
      <cornerSize>40 40</cornerSize>
      <color>%(BG)sFF</color>
    </menuBackground>
  </view>

  <view name="system">
    <image name="staticBackground">
      <path>./assets/white.png</path>
      <pos>0 0</pos><size>1 1</size><origin>0 0</origin>
      <color>%(BG)sFF</color><zIndex>0</zIndex>
    </image>
    <carousel name="systemcarousel">
      <type>vertical</type>
      <pos>0.08 0.14</pos><size>0.84 0.66</size><origin>0 0</origin>
      <color>00000000</color>
      <logoScale>1.0</logoScale>
      <logoSize>0.84 0.13</logoSize>
      <logoAlignment>left</logoAlignment>
      <maxLogoCount>5</maxLogoCount>
    </carousel>
    <!-- only systems with a picture here use it ("last played" is drawn as "recent"); the rest fall back to text -->
    <image name="logo">
      <path>./logos/${system.theme}.png</path>
    </image>
    <text name="logoText">
      <fontPath>%(B)s</fontPath>
      <fontSize>0.08</fontSize>
      <color>%(FG)sFF</color>
      <alignment>left</alignment>
    </text>
    <text name="systemInfo">
      <pos>0.08 0.84</pos><size>0.84 0.06</size>
      <fontPath>%(I)s</fontPath><fontSize>0.036</fontSize>
      <color>%(MUTE)sFF</color><backgroundColor>00000000</backgroundColor>
      <alignment>left</alignment>
    </text>
''' % dict(B=B, R=R, I=I, FG=FG, MUTE=MUTE, SEL=SEL, LINE=LINE, BG=BG) + help_line("a  open   ·   fn  menu") + '''  </view>

  <view name="basic, detailed, grid">
''' + BACKGROUND + HIDE + '''    <text name="logoText">
      <pos>2 2</pos><size>0.01 0.01</size><color>00000000</color><visible>false</visible>
    </text>
    <image name="logo"><pos>2 2</pos><visible>false</visible></image>
  </view>
''' + '''
  <view name="basic, detailed, grid">
''' + help_line("a  play   ·   b  back   ·   y  favs   ·   fn  menu") + '''  </view>

''' + GAMES + '''
  <!-- battery and Wi-Fi indicators at the top of the screen, in the same colour as the menu text -->
  <view name="screen">
    <batteryIndicator name="batteryIndicator">
      <color>''' + FG + '''FF</color>
    </batteryIndicator>
  </view>

</theme>
'''

os.makedirs(out, exist_ok=True)
for fn, body in (("theme.xml", THEME),):
    open(os.path.join(out, fn), "w", encoding="utf-8").write(body)
    print("wrote", fn)

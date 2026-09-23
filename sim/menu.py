"""The configured home-screen menu.

The menu order/labels/tile-art are set at runtime by libzkgui from the modder's
config (the phone "EasyUI" editor) — they are *not* in main.ftu, whose button
captions (dashMenuButton, ...) don't match what the device shows. This mirrors the
user's editor screenshot: two pages of four tiles, some opening a sub-menu.
"""

# (label, HomePage tile-art basename without _n/_s, submenu-key or None)
PAGE1 = [
    ("My BMW", "home_icon_carinfo", None),
    ("Navigation", "home_icon_zlink", "navigation"),
    ("Connected Drive", "home_icon_carlife", "connecteddrive"),
    ("Dash Board", "home_icon_dashboard", None),
]
PAGE2 = [
    ("Media", "carlife", "media"),
    ("EQ", "home_sound", None),
    ("Style", "home_bg", None),
    ("Settings", "home_icon_dvr", None),
]
SUBMENUS = {
    "navigation": [("Android Auto", "home_icon_androidauto"),
                   ("Carplay", "home_icon_wiredcarplay"),
                   ("Back", "home_icon_hicar")],
    "connecteddrive": [("Bluetooth", "home_icon_bluetooth"),
                       ("Miracast", "home_icon_miracast"),
                       ("Airplay", "home_icon_airplay"),
                       ("Back", "home_icon_hicar")],
    "media": [("Music", "za_home_icon_music"),
              ("Video", "home_icon_hidvideo"),
              ("Back", "home_icon_hicar")],
}

# tile geometry on the 1920x720 stage (matches the .ftu scrollwindow: x0=177, 430 pitch)
TILE_X0, TILE_PITCH, TILE_Y = 177, 430, 120
TILE_W, TILE_H = 425, 580


def page(name: str):
    return {"1": PAGE1, "2": PAGE2}.get(name, PAGE1)

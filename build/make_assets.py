"""Generate placeholder brand assets (icons) so the build is self-contained.

Run once: python build/make_assets.py
Produces assets/icon.ico, tray_*.png, logo.png. Replace with real brand art
anytime; filenames are what the app loads.
"""

import os

from PIL import Image, ImageDraw

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "assets")
os.makedirs(ASSETS, exist_ok=True)

STATE_COLORS = {
    "idle": "#5c9cff",
    "recording": "#ff5c5c",
    "transcribing": "#ffd24d",
    "paused": "#9aa0a6",
}


def mic_glyph(size, color, bg=None):
    img = Image.new("RGBA", (size, size), bg or (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 64.0
    d.rounded_rectangle([26 * s, 12 * s, 38 * s, 38 * s], radius=6 * s, fill=color)
    d.arc([20 * s, 24 * s, 44 * s, 48 * s], start=0, end=180, fill=color,
          width=max(2, int(3 * s)))
    d.line([32 * s, 48 * s, 32 * s, 54 * s], fill=color, width=max(2, int(3 * s)))
    d.line([24 * s, 54 * s, 40 * s, 54 * s], fill=color, width=max(2, int(3 * s)))
    return img


def main():
    # Tray PNGs per state.
    for state, color in STATE_COLORS.items():
        mic_glyph(64, color).save(os.path.join(ASSETS, f"tray_{state}.png"))

    # Multi-size ICO from the idle glyph.
    base = mic_glyph(256, STATE_COLORS["idle"])
    base.save(os.path.join(ASSETS, "icon.ico"),
              sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    # Logo for onboarding/about.
    logo = Image.new("RGBA", (320, 120), (0, 0, 0, 0))
    logo.paste(mic_glyph(96, STATE_COLORS["idle"]), (12, 12))
    d = ImageDraw.Draw(logo)
    d.text((120, 48), "LocalFlow", fill=STATE_COLORS["idle"])
    logo.save(os.path.join(ASSETS, "logo.png"))

    print("Assets written to", ASSETS)


if __name__ == "__main__":
    main()

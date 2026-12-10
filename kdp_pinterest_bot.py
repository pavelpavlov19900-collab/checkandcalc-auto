import os
import json
import base64
import textwrap
import requests
from PIL import Image, ImageDraw, ImageFont

BOARD_ID = "1101904302519172134"
BOOKS_FILE = "kdp_books.json"
HISTORY_FILE = "kdp_pinterest_history.txt"
SITE_URL = "https://checkandcalc.com"

THEMES = {
    "v1": {"bg": (15, 23, 42), "accent": (34, 197, 94), "badge": "FREE PRINTABLE PDF + CALCULATOR"},
    "v2": {"bg": (30, 41, 59), "accent": (245, 158, 11), "badge": "AUDIT-READY LOG SHEET (FREE PDF)"},
    "v3": {"bg": (17, 24, 39), "accent": (56, 189, 248), "badge": "INSTANT CUSTOM PDF GENERATOR"}
}

def get_fresh_token():
    app_id = os.getenv("PINTEREST_APP_ID")
    app_secret = os.getenv("PINTEREST_APP_SECRET")
    refresh_token = os.getenv("PINTEREST_REFRESH_TOKEN")
    if not all([app_id, app_secret, refresh_token]):
        raise ValueError("Missing Pinterest API credentials.")
    encoded = base64.b64encode(f"{app_id}:{app_secret}".encode()).decode()
    res = requests.post(
        "https://api.pinterest.com/v5/oauth/token",
        headers={"Authorization": f"Basic {encoded}", "Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "refresh_token", "refresh_token": refresh_token},
        timeout=20,
    )
    res.raise_for_status()
    return res.json()["access_token"]

def draw_kdp_pin(book, version):
    theme = THEMES[version]
    img = Image.new("RGB", (1000, 1500), color=theme["bg"])
    draw = ImageDraw.Draw(img)

    font_path = "Roboto-Bold.ttf"
    if os.path.exists(font_path):
        f_badge = ImageFont.truetype(font_path, 34)
        f_title = ImageFont.truetype(font_path, 54)
        f_sheet_h = ImageFont.truetype(font_path, 26)
        f_sheet_b = ImageFont.truetype(font_path, 22)
        f_footer = ImageFont.truetype(font_path, 36)
    else:
        f_badge = f_title = f_sheet_h = f_sheet_b = f_footer = ImageFont.load_default()

    # Top Accent Badge
    draw.rounded_rectangle([(80, 60), (920, 130)], radius=20, fill=theme["accent"])
    bw = draw.textbbox((0, 0), theme["badge"], font=f_badge)[2]
    draw.text(((1000 - bw) / 2, 76), theme["badge"], fill=(10, 15, 25), font=f_badge)

    # Main Title (safe wrap, zero overflow)
    lines = textwrap.wrap(book["short_name"].upper(), width=22)[:3]
    y = 165
    for line in lines:
        lw = draw.textbbox((0, 0), line, font=f_title)[2]
        draw.text(((1000 - lw) / 2, y), line, fill=(255, 255, 255), font=f_title)
        y += 68

    # White Printable Sheet Mockup in Center
    sx1, sy1, sx2, sy2 = 90, 420, 910, 1290
    draw.rounded_rectangle([(sx1, sy1), (sx2, sy2)], radius=18, fill=(255, 255, 255))
    draw.rectangle([(sx1, sy1), (sx2, sy1 + 85)], fill=(15, 23, 42))
    sheet_title = book["pdf_title"][:44]
    draw.text((sx1 + 28, sy1 + 26), sheet_title, fill=(255, 255, 255), font=f_sheet_h)

    # Draw Table Preview inside the White Sheet
    row_y = sy1 + 115
    for idx, row in enumerate(book["pdf_rows"][:7]):
        bg_row = (241, 245, 249) if idx % 2 == 0 else (255, 255, 255)
        draw.rectangle([(sx1 + 25, row_y), (sx2 - 25, row_y + 92)], fill=bg_row, outline=(203, 213, 225), width=2)
        draw.text((sx1 + 42, row_y + 28), str(row[0])[:30], fill=(15, 23, 42), font=f_sheet_h)
        draw.text((sx1 + 440, row_y + 30), str(row[1])[:24], fill=(71, 85, 105), font=f_sheet_b)
        draw.rectangle([(sx2 - 110, row_y + 26), (sx2 - 60, row_y + 68)], outline=(15, 23, 42), width=3)
        row_y += 102

    # Bottom CTA Footer
    footer = "FREE AT CHECKANDCALC.COM"
    fw = draw.textbbox((0, 0), footer, font=f_footer)[2]
    draw.text(((1000 - fw) / 2, 1365), footer, fill=theme["accent"], font=f_footer)

    temp_path = "kdp_pin_temp.jpg"
    img.save(temp_path, quality=92)
    return temp_path

def run():
    with open(BOOKS_FILE, "r", encoding="utf-8") as f:
        books = json.load(f)

    posted = []
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            posted = f.read().splitlines()

    chosen_book, chosen_ver, hist_key = None, None, None
    for ver in ["v1", "v2", "v3"]:
        for b in books:
            key = f"{b['asin']}_{ver}"
            if key not in posted:
                chosen_book, chosen_ver, hist_key = b, ver, key
                break
        if chosen_book:
            break

    if not chosen_book:
        print("✅ All KDP pin versions published. Add more books to kdp_books.json!")
        return

    pin_path = draw_kdp_pin(chosen_book, chosen_ver)
    try:
        token = get_fresh_token()
        with open(pin_path, "rb") as f:
            b64_img = base64.b64encode(f.read()).decode("utf-8")

        target_link = f"{SITE_URL}/tools/{chosen_book['slug']}.html"
        payload = {
            "board_id": BOARD_ID,
            "title": chosen_book["pinterest_hook"][:98],
            "description": f"{chosen_book['meta_desc']} {chosen_book['pinterest_tags']}",
            "link": target_link,
            "media_source": {"source_type": "image_base64", "content_type": "image/jpeg", "data": b64_img},
        }
        res = requests.post(
            "https://api.pinterest.com/v5/pins",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
        if res.status_code == 201:
            print(f"✅ KDP Pin live: {target_link} ({hist_key})")
            with open(HISTORY_FILE, "a", encoding="utf-8") as f:
                f.write(f"{hist_key}\n")
        else:
            print(f"❌ Pinterest API Error {res.status_code}: {res.text}")
    finally:
        if os.path.exists(pin_path):
            os.remove(pin_path)

if __name__ == "__main__":
    run()

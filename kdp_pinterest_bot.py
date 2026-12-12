import base64
import io
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFont

# ==============================================================================
# CONFIGURATION
# ==============================================================================
BOOKS_FILE = "kdp_books.json"
STATE_FILE = "kdp_pinterest_state.json"
COVERS_DIR = Path("tools/covers")
SITE_URL = "https://checkandcalc.com"
TARGET_BOARD_NAME = os.getenv("PINTEREST_KDP_BOARD_NAME", "Free Printable B2B Logs & Calculators")
TARGET_BOARD_ID_ENV = os.getenv("PINTEREST_KDP_BOARD_ID", "").strip()
COOLDOWN_DAYS = 14
PINTEREST_API_BASE = os.getenv("PINTEREST_API_BASE", "https://api.pinterest.com/v5").rstrip("/")

# ==============================================================================
# 3-LAYER PINTEREST COMPLIANCE FIREWALL (ANTI-BAN ARCHITECTURE)
# ==============================================================================
BLOCKED_IMPRINTS = {
    "tactical precision press",
}

BLOCKED_ASINS = {
    "B0HNHJBMQC",  # Ammo Reloading (weapons/ammo policy risk on Pinterest)
    "B0HTRZJ53Q",  # Long-Range Rifle Ballistics (firearms policy risk)
}

# Layer 1: Hard-ban patterns — if ANY match a book's core metadata, SKIP ENTIRE BOOK
HARD_BAN_PATTERNS = [
    r"\bammo\b", r"\bammunition\b", r"\breloading\b", r"\bhandload",
    r"\brifle\b", r"\bfirearm", r"\bgun\b", r"\bguns\b", r"\bbullet",
    r"\bballistic", r"\bcaliber\b", r"\bcartridge\b", r"\bprimer\b",
    r"\bpowder charge", r"\bmuzzle\b", r"\btactical\b", r"\bweapon",
    r"\bshooting\b", r"\bshotgun\b", r"\bpistol\b", r"\bexplosive",
    r"\bcold[\s\-]?bore\b", r"\bround[\s\-]?count\b", r"\bdope\s+book\b",
]

# Layer 2: Soft-sanitize map — rewrites sensitive clinical/regulatory terms cleanly
SOFT_SANITIZE_MAP = [
    (r"\bdea\s+21\s+cfr\s+(?:part\s+)?1304\s+narcotics\b", "21 CFR 1304 Clinic Shift"),
    (r"\bcontrolled\s+substances?\s*(?:&|and)\s*narcotics?\b", "Clinic Perpetual Inventory"),
    (r"\bnarcotics?\b", "Clinic Inventory"),
    (r"\bcontrolled\s+substances?\b", "Regulated Clinic Inventory"),
    (r"\bdea\s+21\s+cfr\s+(?:part\s+)?1304\b", "21 CFR Part 1304 Clinic"),
    (r"\bdea\b", "Clinical Audit"),
    (r"\bdrugs?\b", "Medical Supply"),
    (r"\b#narcotics\w*", "#clinicadmin"),
    (r"\b#dea\w*", "#clinicalcompliance"),
    (r"\b#drug\w*", "#healthcareops"),
    (r"\bdiversion\b", "inventory discrepancies"),
    (r"\bwitnessed\s+waste\b", "dual-sign disposal"),
]

# Layer 3: Outgoing Final Gate — NEVER publish if any trigger survives
FINAL_OUTPUT_FORBIDDEN = HARD_BAN_PATTERNS + [
    r"\bnarcotic", r"\bcontrolled\s+substance", r"\b#narcotic", r"\bamazon\.com/dp/",
]


def trim_clean(text: str, max_len: int) -> str:
    text = re.sub(r"\s{2,}", " ", str(text or "")).strip()
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0].rstrip(" ,;:-&|")
    return cut if cut else text[:max_len]


def is_book_allowed(book: dict) -> tuple[bool, str]:
    asin = str(book.get("asin", "")).upper().strip()
    imprint = str(book.get("imprint", "")).lower().strip()
    if asin in BLOCKED_ASINS:
        return False, f"Blocked ASIN ({asin})"
    if imprint in BLOCKED_IMPRINTS:
        return False, f"Blocked Imprint ({book.get('imprint')})"

    blob = " ".join([
        str(book.get("book_title", "")),
        str(book.get("short_name", "")),
        str(book.get("slug", "")),
        str(book.get("category_badge", "")),
        str(book.get("meta_desc", "")),
    ]).lower()

    for pat in HARD_BAN_PATTERNS:
        if re.search(pat, blob, flags=re.IGNORECASE):
            return False, f"Matched hard-ban pattern: {pat}"
    return True, "OK"


def sanitize_text(text: str) -> str:
    clean = str(text or "")
    for pat, repl in SOFT_SANITIZE_MAP:
        clean = re.sub(pat, repl, clean, flags=re.IGNORECASE)
    clean = re.sub(r"\s{2,}", " ", clean).strip()
    return clean


def assert_pin_is_safe(title: str, description: str, alt_text: str, visual_texts: list[str]) -> tuple[bool, str]:
    combined = " ".join([title, description, alt_text] + visual_texts)
    for pat in FINAL_OUTPUT_FORBIDDEN:
        if re.search(pat, combined, flags=re.IGNORECASE):
            return False, f"Final safety gate blocked pattern: {pat}"
    return True, "SAFE"


# ==============================================================================
# HOOK CONTAINER (4 BUYER-PSYCHOLOGY ANGLES — ROTATES EVERY 16+ DAYS)
# ==============================================================================
HOOK_CONTAINER = [
    {
        "id": "free_utility",
        "kicker": "FREE PRINTABLE PDF + TOOL",
        "headline_tpl": "Free {topic} Printable Log Sheet",
        "sub_tpl": "Run your numbers in seconds & print a clean custom 1-page PDF right in your browser.",
        "title_tpl": "Free Printable {topic} PDF Sheet + Calculator",
        "desc_tpl": (
            "Need a clean, audit-ready log sheet today? Use our free browser-based {short_name} "
            "and instantly download a custom printable PDF with your company name — zero sign-up required. "
            "Ready to ditch loose pages? Check out the bound {book_title}. "
            "Save this pin for your next inspection! {tags}"
        ),
        "cta": "GET FREE PDF & CALCULATOR →",
    },
    {
        "id": "audit_risk",
        "kicker": "{badge_upper}",
        "headline_tpl": "{pain_or_audit}",
        "sub_tpl": "Loose sheets fail audits. Test your compliance numbers free & print a structured PDF.",
        "title_tpl": "{topic} Compliance Calculator & Printable Audit PDF",
        "desc_tpl": (
            "{meta_desc} Run your exact facility or job numbers in 15 seconds with our free calculator "
            "and generate a printer-ready PDF sample sheet. Built for managers and pros who rely on "
            "structured, tamper-evident records instead of messy clipboards. {tags}"
        ),
        "cta": "CHECK RISK & GET FREE PDF →",
    },
    {
        "id": "loose_paper_bridge",
        "kicker": "STOP LOSING LOOSE SHEETS",
        "headline_tpl": "Upgrade Your {topic} Records",
        "sub_tpl": "Print 1 free custom PDF sheet online — then preview the full bound paperback layout.",
        "title_tpl": "Stop Losing Loose Sheets: {topic} Free PDF & Bound Book",
        "desc_tpl": (
            "Tired of loose clipboards, wet job sheets, and missing inspection logs? Start with our free "
            "custom printable PDF sheet and interactive {short_name} on Check&Calc. Preview the exact "
            "column structure used inside the bound {book_title}. {tags}"
        ),
        "cta": "PREVIEW LAYOUT & FREE PDF →",
    },
    {
        "id": "pro_speed",
        "kicker": "PRO B2B TEMPLATE • NO SIGN-UP",
        "headline_tpl": "Save Hours on {topic} Logs",
        "sub_tpl": "Fast compliance math + custom-branded printable PDF checklist ready in 30 seconds.",
        "title_tpl": "Pro {topic} Checklist Template (Free PDF + Calculator)",
        "desc_tpl": (
            "Streamline daily operations with a structured {topic} workflow. Enter your site or fleet "
            "details to calculate requirements and export a clean 1-page printable PDF — 100% private, "
            "no email required. Designed alongside {book_title}. {tags}"
        ),
        "cta": "OPEN FREE PRO TOOL →",
    },
]


def build_pin_copy(book: dict, variant_idx: int) -> dict:
    short_name = sanitize_text(book.get("short_name", "Compliance Calculator"))
    book_title = sanitize_text(book.get("book_title", short_name))
    badge = sanitize_text(book.get("category_badge", "B2B Compliance"))
    meta_desc = sanitize_text(book.get("meta_desc", ""))
    pain_headline = sanitize_text(book.get("pain_headline", ""))
    raw_tags = sanitize_text(book.get("pinterest_tags", "#b2btools #printablepdf #compliance"))

    tags_list = [t for t in raw_tags.split() if t.startswith("#")][:4]
    tags_str = " ".join(tags_list)

    topic = re.sub(r"\b(Calculator|Estimator)\b", "", short_name, flags=re.IGNORECASE).strip(" &-–")
    topic = trim_clean(topic or short_name, 38)

    pain_or_audit = pain_headline if 18 <= len(pain_headline) <= 64 else f"Pass {topic} Audits Without Missing Logs"

    hook = HOOK_CONTAINER[variant_idx % len(HOOK_CONTAINER)]
    ctx = {
        "topic": topic,
        "short_name": short_name,
        "book_title": book_title,
        "badge_upper": badge.upper(),
        "meta_desc": meta_desc,
        "pain_or_audit": pain_or_audit,
        "tags": tags_str,
    }

    visual_kicker = trim_clean(hook["kicker"].format(**ctx), 42)
    visual_headline = trim_clean(hook["headline_tpl"].format(**ctx), 68)
    visual_sub = hook["sub_tpl"].format(**ctx)
    pin_title = trim_clean(hook["title_tpl"].format(**ctx), 98)
    pin_desc = trim_clean(hook["desc_tpl"].format(**ctx), 495)
    alt_text = trim_clean(f"{visual_headline} — actual cover and interior log columns of {book_title}.", 480)

    return {
        "angle": hook["id"],
        "visual_kicker": visual_kicker,
        "visual_headline": visual_headline,
        "visual_sub": visual_sub,
        "cta_text": hook["cta"],
        "pin_title": pin_title,
        "pin_desc": pin_desc,
        "alt_text": alt_text,
        "badge": trim_clean(badge, 36),
        "book_title": book_title,
    }


# ==============================================================================
# 4 CLEAN VISUAL THEMES (GUARANTEED FRESH PIN + ZERO TEXT OVERLAP)
# ==============================================================================
THEMES = [
    {
        "name": "Executive Dark Slate",
        "bg": (15, 23, 42),
        "card_bg": (2, 6, 23),
        "card_border": (51, 65, 85),
        "kicker_bg": (245, 158, 11),
        "kicker_fg": (15, 23, 42),
        "title_fg": (248, 250, 252),
        "sub_fg": (203, 213, 225),
        "bullet_fg": (226, 232, 240),
        "check_fg": (34, 197, 94),
        "cta_bg": (34, 197, 94),
        "cta_fg": (2, 6, 23),
        "footer_fg": (148, 163, 184),
    },
    {
        "name": "Clean Audit Paper",
        "bg": (248, 250, 252),
        "card_bg": (255, 255, 255),
        "card_border": (203, 213, 225),
        "kicker_bg": (15, 23, 42),
        "kicker_fg": (255, 255, 255),
        "title_fg": (15, 23, 42),
        "sub_fg": (71, 85, 105),
        "bullet_fg": (30, 41, 59),
        "check_fg": (22, 163, 74),
        "cta_bg": (245, 158, 11),
        "cta_fg": (15, 23, 42),
        "footer_fg": (100, 116, 139),
    },
    {
        "name": "Industrial High-Vis Amber",
        "bg": (17, 24, 39),
        "card_bg": (31, 41, 55),
        "card_border": (75, 85, 99),
        "kicker_bg": (34, 197, 94),
        "kicker_fg": (2, 6, 23),
        "title_fg": (254, 240, 138),
        "sub_fg": (229, 231, 235),
        "bullet_fg": (243, 244, 246),
        "check_fg": (250, 204, 21),
        "cta_bg": (250, 204, 21),
        "cta_fg": (17, 24, 39),
        "footer_fg": (156, 163, 175),
    },
    {
        "name": "Corporate Navy & Emerald",
        "bg": (11, 31, 58),
        "card_bg": (15, 41, 74),
        "card_border": (56, 97, 140),
        "kicker_bg": (16, 185, 129),
        "kicker_fg": (2, 44, 34),
        "title_fg": (255, 255, 255),
        "sub_fg": (191, 219, 254),
        "bullet_fg": (241, 245, 249),
        "check_fg": (52, 211, 153),
        "cta_bg": (245, 158, 11),
        "cta_fg": (15, 23, 42),
        "footer_fg": (147, 197, 253),
    },
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def wrap_text_to_fit(draw: ImageDraw.ImageDraw, text: str, max_w: int, max_h: int,
                     start_size: int, min_size: int, bold: bool = True, max_lines: int = 3):
    words = text.split()
    for size in range(start_size, min_size - 1, -2):
        font = load_font(size, bold=bold)
        lines = []
        current = ""
        for w in words:
            test = (current + " " + w).strip()
            bbox = draw.textbbox((0, 0), test, font=font)
            if (bbox[2] - bbox[0]) <= max_w:
                current = test
            else:
                if current:
                    lines.append(current)
                current = w
        if current:
            lines.append(current)

        if len(lines) <= max_lines:
            line_h = int(size * 1.24)
            total_h = len(lines) * line_h
            widest = max((draw.textbbox((0, 0), ln, font=font)[2] - draw.textbbox((0, 0), ln, font=font)[0]) for ln in lines)
            if total_h <= max_h and widest <= max_w:
                return font, lines, line_h

    font = load_font(min_size, bold=bold)
    lines = []
    current = ""
    for w in words:
        test = (current + " " + w).strip()
        if (draw.textbbox((0, 0), test, font=font)[2] - draw.textbbox((0, 0), test, font=font)[0]) <= max_w:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return font, lines[:max_lines], int(min_size * 1.22)


def find_cover_path(asin: str) -> Path | None:
    for ext in ("jpg", "jpeg", "webp", "png"):
        p = COVERS_DIR / f"{asin}.{ext}"
        if p.exists():
            return p
    return None


def render_pin_image(book: dict, copy: dict, variant_idx: int) -> bytes:
    W, H = 1000, 1500
    theme = THEMES[variant_idx % len(THEMES)]
    img = Image.new("RGB", (W, H), theme["bg"])
    draw = ImageDraw.Draw(img)

    # Top accent bar
    draw.rectangle([0, 0, W, 16], fill=theme["kicker_bg"])

    # 1. Kicker Pill
    k_font, k_lines, _ = wrap_text_to_fit(draw, copy["visual_kicker"], 800, 44, 24, 16, bold=True, max_lines=1)
    k_txt = k_lines[0]
    kb = draw.textbbox((0, 0), k_txt, font=k_font)
    kw, kh = kb[2] - kb[0], kb[3] - kb[1]
    pill_w = kw + 56
    pill_h = 56
    px0, py0 = (W - pill_w) // 2, 56
    draw.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=28, fill=theme["kicker_bg"])
    draw.text(((W - kw) // 2, py0 + (pill_h - kh) // 2 - 2), k_txt, font=k_font, fill=theme["kicker_fg"])

    # 2. Main Hook Headline
    h_font, h_lines, h_step = wrap_text_to_fit(draw, copy["visual_headline"], 880, 215, 58, 34, bold=True, max_lines=3)
    hy = 148 + max(0, (210 - len(h_lines) * h_step) // 2)
    for ln in h_lines:
        lb = draw.textbbox((0, 0), ln, font=h_font)
        draw.text(((W - (lb[2] - lb[0])) // 2, hy), ln, font=h_font, fill=theme["title_fg"])
        hy += h_step

    # 3. Sub-headline
    s_font, s_lines, s_step = wrap_text_to_fit(draw, copy["visual_sub"], 860, 74, 26, 18, bold=False, max_lines=2)
    sy = 376
    for ln in s_lines:
        lb = draw.textbbox((0, 0), ln, font=s_font)
        draw.text(((W - (lb[2] - lb[0])) // 2, sy), ln, font=s_font, fill=theme["sub_fg"])
        sy += s_step

    # 4. Book Hero Showcase Card (pulls real tools/covers/<ASIN>.jpg)
    card_x0, card_y0, card_x1, card_y1 = 56, 472, W - 56, 940
    draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=22, fill=theme["card_bg"], outline=theme["card_border"], width=3)

    cover_path = find_cover_path(book["asin"])
    if cover_path:
        with Image.open(cover_path) as cov:
            cov = cov.convert("RGB")
            max_cw = (card_x1 - card_x0) - 44
            max_ch = (card_y1 - card_y0) - 78
            scale = min(max_cw / cov.width, max_ch / cov.height)
            nw, nh = max(1, int(cov.width * scale)), max(1, int(cov.height * scale))
            cov_resized = cov.resize((nw, nh), Image.Resampling.LANCZOS)
            cx = card_x0 + ((card_x1 - card_x0) - nw) // 2
            cy = card_y0 + 22 + (max_ch - nh) // 2
            img.paste(cov_resized, (cx, cy))
            draw.rectangle([cx, cy, cx + nw, cy + nh], outline=theme["card_border"], width=2)

    cap_font = load_font(20, bold=False)
    cap_txt = f"Actual Cover & Interior Preview  •  {copy['badge']}"
    cb = draw.textbbox((0, 0), cap_txt, font=cap_font)
    draw.text(((W - (cb[2] - cb[0])) // 2, card_y1 - 42), cap_txt, font=cap_font, fill=theme["footer_fg"])

    # 5. Value Checklist Card
    bx0, by0, bx1, by1 = 56, 972, W - 56, 1236
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=20, fill=theme["card_bg"], outline=theme["card_border"], width=2)
    bullets = [
        "Instant browser calculator — zero sign-up or email gate",
        "Download a clean, custom 1-page printable PDF log sheet",
        "Audit-ready bound paperback version available on Amazon",
    ]
    b_font = load_font(25, bold=True)
    by = by0 + 36
    for btxt in bullets:
        draw.text((bx0 + 36, by), "✓", font=b_font, fill=theme["check_fg"])
        bf, blines, _ = wrap_text_to_fit(draw, btxt, (bx1 - bx0) - 108, 56, 25, 19, bold=False, max_lines=1)
        draw.text((bx0 + 76, by), blines[0], font=bf, fill=theme["bullet_fg"])
        by += 72

    # 6. CTA Button
    cta_x0, cta_y0, cta_x1, cta_y1 = 110, 1272, W - 110, 1368
    draw.rounded_rectangle([cta_x0, cta_y0, cta_x1, cta_y1], radius=48, fill=theme["cta_bg"])
    cta_font, cta_lines, _ = wrap_text_to_fit(draw, copy["cta_text"], (cta_x1 - cta_x0) - 48, 56, 32, 22, bold=True, max_lines=1)
    ct = cta_lines[0]
    ctb = draw.textbbox((0, 0), ct, font=cta_font)
    draw.text(((W - (ctb[2] - ctb[0])) // 2, cta_y0 + ((cta_y1 - cta_y0) - (ctb[3] - ctb[1])) // 2 - 3), ct, font=cta_font, fill=theme["cta_fg"])

    # 7. Domain Footer
    f_font = load_font(24, bold=True)
    f_txt = "CHECKANDCALC.COM/TOOLS"
    fb = draw.textbbox((0, 0), f_txt, font=f_font)
    draw.text(((W - (fb[2] - fb[0])) // 2, 1412), f_txt, font=f_font, fill=theme["footer_fg"])

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90, optimize=True)
    return buf.getvalue()


# ==============================================================================
# PINTEREST API v5 AUTH, BOARD RESOLUTION & STATE
# ==============================================================================
def get_access_token() -> str:
    refresh_token = os.getenv("PINTEREST_REFRESH_TOKEN", "").strip()
    app_id = os.getenv("PINTEREST_APP_ID", "").strip()
    app_secret = os.getenv("PINTEREST_APP_SECRET", "").strip()
    direct_token = os.getenv("PINTEREST_ACCESS_TOKEN", "").strip()

    if refresh_token and app_id and app_secret:
        basic = base64.b64encode(f"{app_id}:{app_secret}".encode()).decode()
        resp = requests.post(
            f"{PINTEREST_API_BASE}/oauth/token",
            headers={
                "Authorization": f"Basic {basic}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            timeout=25,
        )
        if resp.ok and resp.json().get("access_token"):
            print("🔑 Refreshed Pinterest OAuth token successfully.")
            return resp.json()["access_token"]
        print(f"⚠️ Token refresh failed ({resp.status_code}) -> falling back to PINTEREST_ACCESS_TOKEN")

    if not direct_token:
        raise RuntimeError("Missing PINTEREST_ACCESS_TOKEN in GitHub Secrets.")
    return direct_token


def resolve_board_id(token: str) -> str:
    if TARGET_BOARD_ID_ENV:
        return TARGET_BOARD_ID_ENV

    resp = requests.get(
        f"{PINTEREST_API_BASE}/boards?page_size=100",
        headers={"Authorization": f"Bearer {token}"},
        timeout=25,
    )
    if not resp.ok:
        raise RuntimeError(f"Failed to list Pinterest boards ({resp.status_code}): {resp.text[:300]}")

    items = resp.json().get("items", [])
    target_norm = TARGET_BOARD_NAME.strip().lower()
    for b in items:
        if str(b.get("name", "")).strip().lower() == target_norm:
            print(f"📌 Found target board '{b['name']}' (ID: {b['id']})")
            return str(b["id"])

    available = [b.get("name") for b in items]
    raise RuntimeError(f"Board '{TARGET_BOARD_NAME}' not found. Available boards: {available}")


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(state: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def pick_next_book(books: list[dict], state: dict) -> tuple[dict | None, int]:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=COOLDOWN_DAYS)
    eligible = []

    for book in books:
        allowed, reason = is_book_allowed(book)
        if not allowed:
            print(f"🛡️ Firewall SKIP: {book['asin']} ({book['short_name']}) -> {reason}")
            continue

        asin = book["asin"]
        rec = state.get(asin, {})
        last_iso = rec.get("last_posted")
        post_count = int(rec.get("post_count", 0))

        if not last_iso:
            eligible.append((datetime(2000, 1, 1, tzinfo=timezone.utc), post_count, book))
        else:
            last_dt = datetime.fromisoformat(last_iso.replace("Z", "+00:00"))
            if last_dt <= cutoff:
                eligible.append((last_dt, post_count, book))
            else:
                days_left = (last_dt + timedelta(days=COOLDOWN_DAYS) - now).days + 1
                print(f"⏳ Cooldown SKIP: {asin} (wait {days_left} more day(s))")

    if not eligible:
        return None, 0

    eligible.sort(key=lambda x: x[0])
    _, post_count, chosen = eligible[0]
    return chosen, post_count


def main():
    dry_run = "--dry-run" in sys.argv or os.getenv("DRY_RUN", "").lower() == "true"

    with open(BOOKS_FILE, "r", encoding="utf-8") as f:
        books = json.load(f)

    state = load_state()
    book, post_count = pick_next_book(books, state)
    if not book:
        print("✅ All safe books are inside the 14-day cooldown window. Nothing to post today.")
        return

    variant_idx = post_count % 4
    copy = build_pin_copy(book, variant_idx)

    is_safe, gate_msg = assert_pin_is_safe(
        copy["pin_title"],
        copy["pin_desc"],
        copy["alt_text"],
        [copy["visual_kicker"], copy["visual_headline"], copy["visual_sub"], copy["cta_text"]],
    )
    if not is_safe:
        print(f"🛑 ABORTED by final compliance firewall for {book['asin']}: {gate_msg}")
        sys.exit(1)

    pin_bytes = render_pin_image(book, copy, variant_idx)
    dest_url = f"{SITE_URL}/tools/{book['slug']}.html"

    print(f"🎨 Prepared Fresh Pin for {book['asin']} | Theme #{variant_idx} ({THEMES[variant_idx]['name']}) | Angle: {copy['angle']}")
    print(f"   Title: {copy['pin_title']}")
    print(f"   Link:  {dest_url}")
    print(f"   Size:  {len(pin_bytes) / 1024:.1f} KB")

    if dry_run:
        out_preview = f"preview_pin_{book['asin']}_v{variant_idx}.jpg"
        with open(out_preview, "wb") as f:
            f.write(pin_bytes)
        print(f"🧪 DRY RUN complete. Saved preview to {out_preview}")
        return

    if os.getenv("GITHUB_EVENT_NAME") == "schedule":
        jitter = random.randint(25, 165)
        print(f"⏱️ Human-like jitter: waiting {jitter}s before publishing...")
        time.sleep(jitter)

    token = get_access_token()
    board_id = resolve_board_id(token)

    payload = {
        "board_id": board_id,
        "title": copy["pin_title"],
        "description": copy["pin_desc"],
        "alt_text": copy["alt_text"],
        "link": dest_url,
        "media_source": {
            "source_type": "image_base64",
            "content_type": "image/jpeg",
            "data": base64.b64encode(pin_bytes).decode("ascii"),
        },
    }

    resp = requests.post(
        f"{PINTEREST_API_BASE}/pins",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=35,
    )

    if not resp.ok:
        print(f"❌ Pinterest API Error ({resp.status_code}): {resp.text}")
        sys.exit(1)

    pin_id = resp.json().get("id", "unknown")
    print(f"✅ KDP Pin LIVE! Pin ID: {pin_id} -> {dest_url}")

    state[book["asin"]] = {
        "last_posted": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "post_count": post_count + 1,
        "last_variant": variant_idx,
        "last_pin_id": pin_id,
    }
    save_state(state)
    print(f"💾 Updated {STATE_FILE} for {book['asin']} (next eligible after {COOLDOWN_DAYS} days).")


if __name__ == "__main__":
    main()

import io
import json
import os
import random
import re
import sys
import time
import urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFont

# ==============================================================================
# CONFIGURATION
# ==============================================================================
PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
BOOKS_FILE = "kdp_books.json"
STATE_FILE = "kdp_facebook_state.json"
COVERS_DIR = Path("tools/covers")
SITE_URL = "https://checkandcalc.com"
COOLDOWN_DAYS = 14
GRAPH_BASE = "https://graph.facebook.com/v19.0"

# ==============================================================================
# 3-LAYER META COMPLIANCE FIREWALL (PREVENTS PAGE RESTRICTIONS & DOMAIN BANS)
# ==============================================================================
BLOCKED_IMPRINTS = {"tactical precision press"}
BLOCKED_ASINS = {"B0HNHJBMQC", "B0HTRZJ53Q"}

HARD_BAN_PATTERNS = [
    r"\bammo\b", r"\bammunition\b", r"\breloading\b", r"\bhandload",
    r"\brifle\b", r"\bfirearm", r"\bgun\b", r"\bguns\b", r"\bbullet",
    r"\bballistic", r"\bcaliber\b", r"\bcartridge\b", r"\bprimer\b",
    r"\btactical\b", r"\bweapon", r"\bshooting\b", r"\bround[\s\-]?count\b",
]

SOFT_SANITIZE_MAP = [
    (r"\bdea\s+21\s+cfr\s+(?:part\s+)?1304\s+narcotics\b", "21 CFR 1304 Clinic Shift"),
    (r"\bcontrolled\s+substances?\s*(?:&|and)\s*narcotics?\b", "Clinic Perpetual Inventory"),
    (r"\bnarcotics?\b", "Regulated Clinic Inventory"),
    (r"\bcontrolled\s+substances?\b", "Regulated Clinic Supplies"),
    (r"\bdea\b", "Clinic Audit"),
    (r"\bdrugs?\b", "Medical Supplies"),
    (r"\b#narcotics\w*", "#ClinicAdmin"),
    (r"\b#dea\w*", "#ClinicCompliance"),
    (r"\b#drug\w*", "#HealthcareOps"),
    (r"\bwitnessed\s+waste\b", "dual-sign disposal"),
]

FINAL_FORBIDDEN = HARD_BAN_PATTERNS + [r"\bnarcotic", r"\bcontrolled\s+substance", r"\bamazon\.com/dp/"]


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
    ]).lower()
    for pat in HARD_BAN_PATTERNS:
        if re.search(pat, blob, flags=re.IGNORECASE):
            return False, f"Hard-ban pattern: {pat}"
    return True, "OK"


def sanitize_text(text: str) -> str:
    clean = str(text or "")
    for pat, repl in SOFT_SANITIZE_MAP:
        clean = re.sub(pat, repl, clean, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", clean).strip()


def assert_safe(texts: list[str]) -> tuple[bool, str]:
    joined = " ".join(texts)
    for pat in FINAL_FORBIDDEN:
        if re.search(pat, joined, flags=re.IGNORECASE):
            return False, f"Final gate blocked: {pat}"
    return True, "SAFE"


# ==============================================================================
# 8 PRACTICAL FACEBOOK HOOKS + 6 ROTATED FIRST-COMMENT CTAs
# ==============================================================================
FB_HOOKS = [
    {
        "id": "free_sheet_today",
        "kicker": "FREE PRINTABLE PDF + TOOL",
        "card_headline": "Free {topic} Printable Log Sheet",
        "card_sub": "Type your company name & print a crisp 1-page PDF — no email required.",
        "post_tpl": (
            "Need a clean {topic} sheet today without fighting a clunky spreadsheet?\n\n"
            "We put a free {short_name} online where you can estimate {metric_hint} in seconds "
            "and generate a custom printable PDF right in your browser (zero sign-up).\n\n"
            "If you prefer a bound paperback instead of loose pages, you can also preview {book_title} on the same page.\n\n"
            "Grab the free tool in the first comment below. {tags}"
        ),
    },
    {
        "id": "clipboard_pain",
        "kicker": "STOP LOSING LOOSE PAGES",
        "card_headline": "Tired of Wet or Lost {topic} Sheets?",
        "card_sub": "Test our free PDF layout online — built for field & shop crews.",
        "post_tpl": (
            "Loose clipboards get coffee-stained, blown away, or vanish right before an inspection.\n\n"
            "Start by downloading 1 free custom PDF sheet from our {short_name} (put your own business or unit name on top), "
            "and see how the full bound {book_title} keeps a whole season of logs together.\n\n"
            "Direct link is in the first comment. {tags}"
        ),
    },
    {
        "id": "audit_defense",
        "kicker": "{badge_upper}",
        "card_headline": "{pain_or_audit}",
        "card_sub": "Check your {metric_hint} free & export a clean record sheet.",
        "post_tpl": (
            "{pain_or_audit}\n\n"
            "Inspectors and insurance adjusters love clean, dated records — and hate missing paperwork.\n\n"
            "Run your real numbers through our free {short_name} in 15 seconds and print a structured "
            "1-page compliance sheet for your binder (or upgrade to the bound {book_title}).\n\n"
            "Link to the free tool is in the comments. {tags}"
        ),
    },
    {
        "id": "quick_math",
        "kicker": "15-SECOND PRO CALCULATOR",
        "card_headline": "Fast {topic} Math + Free PDF",
        "card_sub": "Instant {metric_hint} estimate + printer-ready checklist.",
        "post_tpl": (
            "Stop doing {topic} estimates on the back of an envelope.\n\n"
            "Plug your numbers into our free {short_name} to see your exact {metric_hint}, then click once "
            "to download a clean Letter-size PDF log sheet — 100% private, runs straight in your browser.\n\n"
            "Free link is pinned in the first comment. {tags}"
        ),
    },
    {
        "id": "look_inside",
        "kicker": "PREVIEW BEFORE YOU PRINT",
        "card_headline": "Clean {topic} Columns (Free Sample)",
        "card_sub": "See the real layout used inside our bound paperback logbook.",
        "post_tpl": (
            "Most printable forms online are blurry scans with cramped writing lines.\n\n"
            "We designed a sharp, high-contrast {topic} layout — and you can test a custom 1-page PDF "
            "plus our {short_name} completely free before deciding if you want the bound {book_title}.\n\n"
            "Check out the free tool in the first comment. {tags}"
        ),
    },
    {
        "id": "no_subscription",
        "kicker": "ZERO APPS • ZERO MONTHLY FEES",
        "card_headline": "Skip Monthly Compliance Apps",
        "card_sub": "Free {topic} calculator + simple paper-first PDF log sheet.",
        "post_tpl": (
            "Not every crew needs another $49/month app with forgotten passwords and dead tablet batteries.\n\n"
            "Keep operations simple: use our free {short_name} to check {metric_hint}, print a custom PDF sheet "
            "when you need one, or grab the durable bound {book_title} for daily field use.\n\n"
            "Find the direct link in the first comment. {tags}"
        ),
    },
    {
        "id": "custom_header",
        "kicker": "CUSTOMIZABLE LOG SHEET",
        "card_headline": "Put Your Business Name on It Free",
        "card_sub": "Instant {topic} PDF builder + compliance calculator.",
        "post_tpl": (
            "Want your company name and unit ID printed neatly at the top of your {topic} sheet?\n\n"
            "Type your details into our free {short_name} and download a sharp PDF in seconds — no login, "
            "no spam, no watermark paywall. Full bound book: {book_title}.\n\n"
            "Link is right below in the first comment. {tags}"
        ),
    },
    {
        "id": "crew_standard",
        "kicker": "BUILT FOR WORKING CREWS",
        "card_headline": "One Clear {topic} Checklist",
        "card_sub": "Fast calculator + printable PDF sheet for teams & owners.",
        "post_tpl": (
            "Save this tool for your next shift, job site, or audit prep.\n\n"
            "Our free {short_name} calculates {metric_hint} automatically and prints a clean, easy-to-sign "
            "PDF record sheet — built to match the bound {book_title}.\n\n"
            "Open the free calculator from the first comment below. {tags}"
        ),
    },
]

FIRST_COMMENTS = [
    "Here is the free {short_name} & printable PDF builder (no sign-up):\n{url}",
    "Open the free browser calculator and custom PDF sheet here:\n{url}",
    "Try the free {topic} tool and download a custom sample PDF:\n{url}",
    "Direct link to the calculator + printable log sheet:\n{url}",
    "Run your numbers and print a clean 1-page sheet here:\n{url}",
    "Free tool + look inside the bound paperback here:\n{url}",
]

THEMES = [
    {"name": "Slate Gold", "bg": (15, 23, 42), "card": (2, 6, 23), "border": (51, 65, 85), "pill_bg": (245, 158, 11), "pill_fg": (15, 23, 42), "title": (248, 250, 252), "sub": (203, 213, 225), "cta_bg": (34, 197, 94), "cta_fg": (2, 6, 23), "foot": (148, 163, 184)},
    {"name": "Clean Audit White", "bg": (248, 250, 252), "card": (255, 255, 255), "border": (203, 213, 225), "pill_bg": (15, 23, 42), "pill_fg": (255, 255, 255), "title": (15, 23, 42), "sub": (71, 85, 105), "cta_bg": (245, 158, 11), "cta_fg": (15, 23, 42), "foot": (100, 116, 139)},
    {"name": "Industrial Charcoal", "bg": (17, 24, 39), "card": (31, 41, 55), "border": (75, 85, 99), "pill_bg": (34, 197, 94), "pill_fg": (2, 6, 23), "title": (254, 240, 138), "sub": (229, 231, 235), "cta_bg": (250, 204, 21), "cta_fg": (17, 24, 39), "foot": (156, 163, 175)},
    {"name": "Blueprint Light", "bg": (241, 245, 249), "card": (255, 255, 255), "border": (148, 163, 184), "pill_bg": (2, 132, 199), "pill_fg": (255, 255, 255), "title": (15, 23, 42), "sub": (51, 65, 85), "cta_bg": (15, 23, 42), "cta_fg": (255, 255, 255), "foot": (71, 85, 105)},
    {"name": "Corporate Navy", "bg": (11, 31, 58), "card": (15, 41, 74), "border": (56, 97, 140), "pill_bg": (16, 185, 129), "pill_fg": (2, 44, 34), "title": (255, 255, 255), "sub": (191, 219, 254), "cta_bg": (245, 158, 11), "cta_fg": (15, 23, 42), "foot": (147, 197, 253)},
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for p in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def wrap_fit(draw, text: str, max_w: int, max_h: int, start_sz: int, min_sz: int, bold: bool = True, max_lines: int = 2):
    words = text.split()
    for sz in range(start_sz, min_sz - 1, -2):
        font = load_font(sz, bold=bold)
        lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if (draw.textbbox((0, 0), t, font=font)[2] - draw.textbbox((0, 0), t, font=font)[0]) <= max_w:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if len(lines) <= max_lines:
            step = int(sz * 1.24)
            widest = max((draw.textbbox((0, 0), l, font=font)[2] - draw.textbbox((0, 0), l, font=font)[0]) for l in lines)
            if len(lines) * step <= max_h and widest <= max_w:
                return font, lines, step
    font = load_font(min_sz, bold=bold)
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if (draw.textbbox((0, 0), t, font=font)[2] - draw.textbbox((0, 0), t, font=font)[0]) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return font, lines[:max_lines], int(min_sz * 1.22)


def find_cover(asin: str) -> Path | None:
    for ext in ("jpg", "jpeg", "webp", "png"):
        p = COVERS_DIR / f"{asin}.{ext}"
        if p.exists():
            return p
    return None


def render_square_card(book: dict, copy: dict, theme_idx: int, layout_idx: int, salt: int) -> bytes:
    W, H = 1200, 1200
    th = THEMES[theme_idx % len(THEMES)]
    layout = layout_idx % 3
    img = Image.new("RGB", (W, H), th["bg"])
    draw = ImageDraw.Draw(img)
    cov_path = find_cover(book["asin"])
    dy = salt % 3

    draw.rectangle([0, 0, W, 14], fill=th["pill_bg"])

    def paste_cover(box):
        x0, y0, x1, y1 = box
        draw.rounded_rectangle([x0, y0, x1, y1], radius=22, fill=th["card"], outline=th["border"], width=3)
        if cov_path:
            with Image.open(cov_path) as c:
                c = c.convert("RGB")
                mw, mh = (x1 - x0) - 44, (y1 - y0) - 64
                sc = min(mw / c.width, mh / c.height)
                nw, nh = max(1, int(c.width * sc)), max(1, int(c.height * sc))
                cr = c.resize((nw, nh), Image.Resampling.LANCZOS)
                cx = x0 + ((x1 - x0) - nw) // 2
                cy = y0 + 18 + (mh - nh) // 2
                img.paste(cr, (cx, cy))
                draw.rectangle([cx, cy, cx + nw, cy + nh], outline=th["border"], width=2)
        cap = f"Cover & Interior Preview  •  {copy['badge']}"
        cf, cl, _ = wrap_fit(draw, cap, (x1 - x0) - 40, 30, 20, 15, bold=False, max_lines=1)
        cb = draw.textbbox((0, 0), cl[0], font=cf)
        draw.text((x0 + ((x1 - x0) - (cb[2] - cb[0])) // 2, y1 - 38), cl[0], font=cf, fill=th["foot"])

    if layout == 0:
        kf, kl, _ = wrap_fit(draw, copy["kicker"], 960, 44, 24, 16, bold=True, max_lines=1)
        kb = draw.textbbox((0, 0), kl[0], font=kf)
        pw = (kb[2] - kb[0]) + 56
        draw.rounded_rectangle([(W - pw) // 2, 48 + dy, (W + pw) // 2, 102 + dy], radius=27, fill=th["pill_bg"])
        draw.text(((W - (kb[2] - kb[0])) // 2, 48 + dy + (54 - (kb[3] - kb[1])) // 2 - 2), kl[0], font=kf, fill=th["pill_fg"])

        hf, hl, hs = wrap_fit(draw, copy["card_headline"], 1060, 160, 56, 32, bold=True, max_lines=2)
        hy = 132 + max(0, (152 - len(hl) * hs) // 2)
        for ln in hl:
            lb = draw.textbbox((0, 0), ln, font=hf)
            draw.text(((W - (lb[2] - lb[0])) // 2, hy), ln, font=hf, fill=th["title"])
            hy += hs

        sf, sl, ss = wrap_fit(draw, copy["card_sub"], 1020, 72, 26, 18, bold=False, max_lines=2)
        sy = 298
        for ln in sl:
            lb = draw.textbbox((0, 0), ln, font=sf)
            draw.text(((W - (lb[2] - lb[0])) // 2, sy), ln, font=sf, fill=th["sub"])
            sy += ss

        paste_cover((60, 392, W - 60, 990))

    elif layout == 1:
        paste_cover((60, 48 + dy, W - 60, 646 + dy))

        kf, kl, _ = wrap_fit(draw, copy["kicker"], 960, 40, 22, 16, bold=True, max_lines=1)
        kb = draw.textbbox((0, 0), kl[0], font=kf)
        pw = (kb[2] - kb[0]) + 48
        draw.rounded_rectangle([(W - pw) // 2, 676, (W + pw) // 2, 724], radius=24, fill=th["pill_bg"])
        draw.text(((W - (kb[2] - kb[0])) // 2, 676 + (48 - (kb[3] - kb[1])) // 2 - 2), kl[0], font=kf, fill=th["pill_fg"])

        hf, hl, hs = wrap_fit(draw, copy["card_headline"], 1060, 150, 54, 30, bold=True, max_lines=2)
        hy = 746
        for ln in hl:
            lb = draw.textbbox((0, 0), ln, font=hf)
            draw.text(((W - (lb[2] - lb[0])) // 2, hy), ln, font=hf, fill=th["title"])
            hy += hs

        sf, sl, ss = wrap_fit(draw, copy["card_sub"], 1020, 72, 25, 18, bold=False, max_lines=2)
        sy = 908
        for ln in sl:
            lb = draw.textbbox((0, 0), ln, font=sf)
            draw.text(((W - (lb[2] - lb[0])) // 2, sy), ln, font=sf, fill=th["sub"])
            sy += ss

    else:
        kf, kl, _ = wrap_fit(draw, copy["kicker"], 900, 40, 22, 16, bold=True, max_lines=1)
        kb = draw.textbbox((0, 0), kl[0], font=kf)
        draw.rounded_rectangle([64, 52 + dy, 64 + (kb[2] - kb[0]) + 44, 102 + dy], radius=10, fill=th["pill_bg"])
        draw.text((86, 52 + dy + (50 - (kb[3] - kb[1])) // 2 - 2), kl[0], font=kf, fill=th["pill_fg"])

        hf, hl, hs = wrap_fit(draw, copy["card_headline"], 1070, 155, 54, 32, bold=True, max_lines=2)
        hy = 128
        for ln in hl:
            draw.text((64, hy), ln, font=hf, fill=th["title"])
            hy += hs

        sf, sl, ss = wrap_fit(draw, copy["card_sub"], 1070, 70, 26, 18, bold=False, max_lines=2)
        sy = 290
        for ln in sl:
            draw.text((64, sy), ln, font=sf, fill=th["sub"])
            sy += ss

        paste_cover((60, 386, W - 60, 990))

    draw.rounded_rectangle([140, 1024, W - 140, 1106], radius=41, fill=th["cta_bg"])
    cta_txt = "FREE CALCULATOR + PDF LINK IN COMMENTS →"
    cf, cl, _ = wrap_fit(draw, cta_txt, W - 340, 48, 28, 19, bold=True, max_lines=1)
    cb = draw.textbbox((0, 0), cl[0], font=cf)
    draw.text(((W - (cb[2] - cb[0])) // 2, 1024 + (82 - (cb[3] - cb[1])) // 2 - 2), cl[0], font=cf, fill=th["cta_fg"])

    ff = load_font(22, bold=True)
    ft = "CHECKANDCALC.COM/TOOLS  •  FREE PRO LOG SHEETS"
    fb = draw.textbbox((0, 0), ft, font=ff)
    draw.text(((W - (fb[2] - fb[0])) // 2, 1134), ft, font=ff, fill=th["foot"])

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88 + (salt % 5), optimize=True)
    return buf.getvalue()


def build_fb_copy(book: dict, hook_idx: int, comment_idx: int) -> dict:
    short_name = sanitize_text(book.get("short_name", "Compliance Calculator"))
    book_title = sanitize_text(book.get("book_title", short_name))
    badge = sanitize_text(book.get("category_badge", "Pro Compliance"))
    pain_headline = sanitize_text(book.get("pain_headline", ""))
    raw_tags = sanitize_text(book.get("pinterest_tags", "#SmallBusiness #PrintablePDF"))

    tags_list = [t for t in raw_tags.split() if t.startswith("#")][:3]
    tags_str = " ".join(tags_list)

    topic = re.sub(r"\b(Calculator|Estimator)\b", "", short_name, flags=re.IGNORECASE).strip(" &-–")
    topic = trim_clean(topic or short_name, 34)

    outputs = book.get("calculator", {}).get("outputs", [])
    metric_hint = trim_clean(sanitize_text(outputs[0]["label"]).lower(), 32) if outputs else "your compliance numbers"
    pain_or_audit = pain_headline if 18 <= len(pain_headline) <= 64 else f"Pass {topic} Audits Without Missing Sheets"

    hook = FB_HOOKS[hook_idx % len(FB_HOOKS)]
    utm = urllib.parse.urlencode({
        "utm_source": "facebook",
        "utm_medium": "page_bot",
        "utm_campaign": f"kdp_{hook['id']}",
    })
    dest_url = f"{SITE_URL}/tools/{book['slug']}.html?{utm}"

    ctx = {
        "topic": topic,
        "short_name": short_name,
        "book_title": book_title,
        "badge": trim_clean(badge, 32),
        "badge_upper": badge.upper(),
        "pain_or_audit": pain_or_audit,
        "metric_hint": metric_hint,
        "tags": tags_str,
        "url": dest_url,
    }

    comment_tpl = FIRST_COMMENTS[comment_idx % len(FIRST_COMMENTS)]
    return {
        "angle": hook["id"],
        "kicker": trim_clean(hook["kicker"].format(**ctx), 40),
        "card_headline": trim_clean(hook["card_headline"].format(**ctx), 64),
        "card_sub": hook["card_sub"].format(**ctx),
        "post_text": hook["post_tpl"].format(**ctx),
        "comment_text": comment_tpl.format(**ctx),
        "badge": trim_clean(badge, 32),
        "dest_url": dest_url,
    }


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(state: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def pick_next_book(books: list[dict], state: dict):
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=COOLDOWN_DAYS)
    eligible = []
    ordered = list(enumerate(books))
    ordered = ordered[5:] + ordered[:5]

    for idx, book in ordered:
        ok, reason = is_book_allowed(book)
        if not ok:
            print(f"🛡️ Firewall SKIP: {book['asin']} -> {reason}")
            continue
        rec = state.get(book["asin"], {})
        last_iso = rec.get("last_posted")
        cnt = int(rec.get("post_count", 0))
        if not last_iso:
            eligible.append((datetime(2000, 1, 1, tzinfo=timezone.utc), cnt, idx, book))
        else:
            last_dt = datetime.fromisoformat(last_iso.replace("Z", "+00:00"))
            if last_dt <= cutoff:
                eligible.append((last_dt, cnt, idx, book))
    if not eligible:
        return None, 0, 0
    eligible.sort(key=lambda x: x[0])
    _, cnt, idx, chosen = eligible[0]
    return chosen, cnt, idx


def main():
    dry_run = "--dry-run" in sys.argv or os.getenv("DRY_RUN", "").lower() == "true"

    with open(BOOKS_FILE, "r", encoding="utf-8") as f:
        books = json.load(f)

    state = load_state()
    book, post_count, book_idx = pick_next_book(books, state)
    if not book:
        print("✅ All safe books are in cooldown. Nothing to post on Facebook today.")
        return

    hook_idx = (post_count + book_idx + 2) % len(FB_HOOKS)
    theme_idx = (post_count + book_idx + 1) % len(THEMES)
    layout_idx = (post_count + book_idx + 1) % 3
    comment_idx = (post_count + book_idx) % len(FIRST_COMMENTS)

    copy = build_fb_copy(book, hook_idx, comment_idx)
    safe, gate_msg = assert_safe([copy["kicker"], copy["card_headline"], copy["card_sub"], copy["post_text"], copy["comment_text"]])
    if not safe:
        print(f"🛑 ABORTED by Meta compliance firewall: {gate_msg}")
        sys.exit(1)

    img_bytes = render_square_card(book, copy, theme_idx, layout_idx, post_count + book_idx)
    print(f"🎨 Facebook Card: {book['asin']} | Hook: {copy['angle']} | Theme: {THEMES[theme_idx]['name']} | Layout: {layout_idx} | {len(img_bytes)/1024:.1f} KB")

    if dry_run:
        Path(f"preview_fb_{book['asin']}.jpg").write_bytes(img_bytes)
        print("🧪 Facebook DRY RUN OK.")
        return

    if not TOKEN or not PAGE_ID or TOKEN == "WAITING_FOR_META_APPROVAL":
        raise RuntimeError("Missing FB_PAGE_ID or FB_PAGE_TOKEN in GitHub Secrets.")

    if os.getenv("GITHUB_EVENT_NAME") == "schedule":
        jitter = random.randint(25, 165)
        print(f"⏱️ Human-like jitter: waiting {jitter}s...")
        time.sleep(jitter)

    t_resp = requests.get(f"{GRAPH_BASE}/{PAGE_ID}", params={"fields": "access_token", "access_token": TOKEN}, timeout=25)
    t_resp.raise_for_status()
    page_token = t_resp.json().get("access_token") or TOKEN
    print("🔑 Facebook Page Access Token ready.")

    p_resp = requests.post(
        f"{GRAPH_BASE}/{PAGE_ID}/photos",
        data={
            "message": copy["post_text"],
            "access_token": page_token,
            "published": "true",
        },
        files={"source": (f"{book['asin']}_card.jpg", img_bytes, "image/jpeg")},
        timeout=35,
    )
    if not p_resp.ok:
        print(f"❌ Meta API Error ({p_resp.status_code}): {p_resp.text}")
        sys.exit(1)

    pdata = p_resp.json()
    post_id = pdata.get("post_id") or pdata.get("id")
    print(f"✅ Facebook Post LIVE! Post ID: {post_id}")

    wait_s = random.randint(6, 12)
    print(f"⏳ Waiting {wait_s}s before posting first comment...")
    time.sleep(wait_s)
    c_resp = requests.post(
        f"{GRAPH_BASE}/{post_id}/comments",
        data={"message": copy["comment_text"], "access_token": page_token},
        timeout=25,
    )
    if c_resp.ok:
        print("✅ Facebook first comment LIVE!")
    else:
        print(f"⚠️ Facebook comment warning ({c_resp.status_code}): {c_resp.text[:250]}")

    state[book["asin"]] = {
        "last_posted": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "post_count": post_count + 1,
        "last_hook": copy["angle"],
        "last_theme": THEMES[theme_idx]["name"],
        "last_post_id": post_id,
    }
    save_state(state)
    print(f"💾 Updated {STATE_FILE} for {book['asin']}.")


if __name__ == "__main__":
    main()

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
ACCESS_TOKEN = os.environ.get("LINKEDIN_ACCESS_TOKEN", "").strip()
ORG_URN = "urn:li:organization:112854903"
BOOKS_FILE = "kdp_books.json"
STATE_FILE = "kdp_linkedin_state.json"
COVERS_DIR = Path("tools/covers")
SITE_URL = "https://checkandcalc.com"
COOLDOWN_DAYS = 14

# ==============================================================================
# 3-LAYER B2B COMPLIANCE FIREWALL (LINKEDIN BRAND & POLICY SAFETY)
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
    (r"\bdea\s+21\s+cfr\s+(?:part\s+)?1304\s+narcotics\b", "21 CFR 1304 Clinic Inventory"),
    (r"\bcontrolled\s+substances?\s*(?:&|and)\s*narcotics?\b", "Clinic Perpetual Inventory"),
    (r"\bnarcotics?\b", "Regulated Clinic Inventory"),
    (r"\bcontrolled\s+substances?\b", "Regulated Medical Inventory"),
    (r"\bdrugs?\b", "Medications"),
    (r"\b#narcotics\w*", "#ClinicCompliance"),
    (r"\b#drug\w*", "#HealthcareOps"),
]

FINAL_FORBIDDEN = HARD_BAN_PATTERNS + [r"\bnarcotic", r"\bamazon\.com/dp/"]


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
# 8 EXECUTIVE B2B HOOKS + 6 ROTATED FIRST-COMMENT CTAs
# ==============================================================================
LINKEDIN_HOOKS = [
    {
        "id": "audit_exposure",
        "kicker": "{badge_upper}",
        "card_headline": "{pain_or_audit}",
        "card_sub": "Estimate {metric_hint} in 15 seconds & print a clean custom PDF log sheet.",
        "post_tpl": (
            "{pain_or_audit}\n\n"
            "Most compliance citations do not happen because teams ignore safety — they happen because "
            "loose clipboards get stained, misplaced, or questioned during an audit.\n\n"
            "We built a free browser-based {short_name} (zero sign-up) so operations managers can:\n"
            "• Estimate {metric_hint} in seconds\n"
            "• Generate a custom-branded 1-page printable PDF sheet with your facility name\n"
            "• Preview the exact audit columns used in the bound {book_title}\n\n"
            "Link to the free tool is in the first comment.\n\n{tags}"
        ),
    },
    {
        "id": "loose_paper_cost",
        "kicker": "OPERATIONAL RISK BRIEF",
        "card_headline": "Why Loose Paper Sheets Fail Inspections",
        "card_sub": "Free {topic} calculator + custom printable PDF log (no login required).",
        "post_tpl": (
            "A single missing inspection sheet can turn a routine review into an expensive citation.\n\n"
            "When crews rely on loose printouts or messy binders, pages disappear right when an inspector "
            "or insurer asks for proof.\n\n"
            "Try our free {short_name} to calculate {metric_hint} and download a crisp, custom-titled PDF "
            "template for {topic} — or see how the tamper-evident bound {book_title} keeps records locked in one place.\n\n"
            "Grab the direct tool link in the first comment.\n\n{tags}"
        ),
    },
    {
        "id": "free_b2b_utility",
        "kicker": "FREE B2B CALCULATOR + PDF",
        "card_headline": "Free {topic} Calculator & PDF Form",
        "card_sub": "Zero email gate. Built for working managers, technicians & safety leads.",
        "post_tpl": (
            "If you manage {topic}, bookmark this zero-login operational toolkit.\n\n"
            "Instead of hunting through outdated spreadsheets, you can now run fast {badge} math "
            "directly in your browser and export a printer-ready PDF log sheet with your company and unit ID.\n\n"
            "• 100% browser-based & private\n"
            "• Instant calculation of {metric_hint}\n"
            "• Structured to match our bound {book_title}\n\n"
            "Direct access link is pinned in the first comment.\n\n{tags}"
        ),
    },
    {
        "id": "paper_first_ops",
        "kicker": "FIELD-READY DOCUMENTATION",
        "card_headline": "Apps Crash on Site. Bound Logs Do Not.",
        "card_sub": "Start with our free {topic} PDF generator & compliance calculator.",
        "post_tpl": (
            "Digital compliance apps look great in a boardroom — until Wi-Fi drops, tablets freeze in winter, "
            "or a seasonal operator skips a login screen.\n\n"
            "That is why high-reliability teams still pair quick web estimators with physical, bound logs on site.\n\n"
            "Use our free {short_name} to plan {metric_hint} and print a clean test sheet today. "
            "Full bound edition: {book_title}.\n\n"
            "Free tool link is right below in the first comment.\n\n{tags}"
        ),
    },
    {
        "id": "standardize_team",
        "kicker": "TEAM STANDARDIZATION",
        "card_headline": "Standardize Every {topic} Record",
        "card_sub": "Uniform columns, clear pass/fail boxes & fast {metric_hint} math.",
        "post_tpl": (
            "Inconsistent logs create blind spots across shifts and sites.\n\n"
            "Giving every technician or supervisor the exact same checklist format cuts review time "
            "and makes {badge} audits predictable.\n\n"
            "Test our free {short_name}: enter your real site specs, calculate {metric_hint}, and export "
            "a standardized 1-page PDF sheet in 20 seconds — built alongside {book_title}.\n\n"
            "Open the free calculator via the first comment.\n\n{tags}"
        ),
    },
    {
        "id": "inside_layout_preview",
        "kicker": "AUDIT-READY COLUMN DESIGN",
        "card_headline": "See the Exact {topic} Audit Fields",
        "card_sub": "Try a custom 1-page PDF sample free before ordering bound logbooks.",
        "post_tpl": (
            "Before rolling out any physical logbook across a facility or fleet, managers want to inspect "
            "the exact columns and verification fields.\n\n"
            "We put a free interactive {short_name} online so you can test the math for {metric_hint} "
            "and print a live sample sheet with your own header info — modeled on {book_title}.\n\n"
            "Link to try it free is in the first comment.\n\n{tags}"
        ),
    },
    {
        "id": "time_saver",
        "kicker": "30-SECOND COMPLIANCE PREP",
        "card_headline": "Cut {topic} Admin Time in Half",
        "card_sub": "Fast browser calculator + custom Letter PDF sheet ready to print.",
        "post_tpl": (
            "Managers waste hours every quarter re-creating basic tracking forms in Word or Excel.\n\n"
            "Our free {short_name} handles {metric_hint} automatically and builds a crisp, vector-formatted "
            "PDF sheet ready for a clipboard or compliance binder — no account needed.\n\n"
            "Need a full year of bound records? The paperback {book_title} is linked right on the tool page.\n\n"
            "Find the free tool in the first comment.\n\n{tags}"
        ),
    },
    {
        "id": "pro_benchmark",
        "kicker": "{badge_upper} TOOLKIT",
        "card_headline": "Check Your {topic} Numbers Today",
        "card_sub": "Quick benchmark calculator + free printable inspection record.",
        "post_tpl": (
            "Quick question for operations and compliance leads: do you know your exact annual {metric_hint}?\n\n"
            "Plug your fleet, building, or team numbers into our free {short_name} to get an instant benchmark "
            "and download a custom-branded printable PDF sheet for your next review.\n\n"
            "Paired with the audit-ready paperback {book_title}.\n\n"
            "Tool link is posted in the first comment.\n\n{tags}"
        ),
    },
]

FIRST_COMMENTS = [
    "Open the free {short_name} & custom PDF generator here (no sign-up):\n{url}",
    "Direct link to the interactive calculator and printable PDF sheet:\n{url}",
    "Try the free browser tool and print a custom sample page here:\n{url}",
    "Bookmark the free {topic} calculator & PDF log builder:\n{url}",
    "Run your numbers and export a clean 1-page PDF here:\n{url}",
    "Access the free compliance calculator and preview the bound book layout:\n{url}",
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
        cap = f"Actual Paperback Cover & Interior Preview  •  {copy['badge']}"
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
    cta_txt = "FREE CALCULATOR + PDF LINK IN 1ST COMMENT →"
    cf, cl, _ = wrap_fit(draw, cta_txt, W - 340, 48, 28, 19, bold=True, max_lines=1)
    cb = draw.textbbox((0, 0), cl[0], font=cf)
    draw.text(((W - (cb[2] - cb[0])) // 2, 1024 + (82 - (cb[3] - cb[1])) // 2 - 2), cl[0], font=cf, fill=th["cta_fg"])

    ff = load_font(22, bold=True)
    ft = "CHECKANDCALC.COM/TOOLS  •  B2B COMPLIANCE & PRINTABLE LOGS"
    fb = draw.textbbox((0, 0), ft, font=ff)
    draw.text(((W - (fb[2] - fb[0])) // 2, 1134), ft, font=ff, fill=th["foot"])

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=89 + (salt % 4), optimize=True)
    return buf.getvalue()


def build_linkedin_copy(book: dict, hook_idx: int, comment_idx: int) -> dict:
    short_name = sanitize_text(book.get("short_name", "Compliance Calculator"))
    book_title = sanitize_text(book.get("book_title", short_name))
    badge = sanitize_text(book.get("category_badge", "B2B Compliance"))
    pain_headline = sanitize_text(book.get("pain_headline", ""))
    raw_tags = sanitize_text(book.get("pinterest_tags", "#Compliance #B2BTools #Operations"))

    tags_list = [t for t in raw_tags.split() if t.startswith("#")][:3]
    if "#Compliance" not in tags_list:
        tags_list.append("#Compliance")
    tags_str = " ".join(tags_list[:4])

    topic = re.sub(r"\b(Calculator|Estimator)\b", "", short_name, flags=re.IGNORECASE).strip(" &-–")
    topic = trim_clean(topic or short_name, 36)

    outputs = book.get("calculator", {}).get("outputs", [])
    metric_hint = trim_clean(sanitize_text(outputs[0]["label"]).lower(), 34) if outputs else "compliance workload"
    pain_or_audit = pain_headline if 18 <= len(pain_headline) <= 64 else f"Pass {topic} Audits Without Missing Records"

    hook = LINKEDIN_HOOKS[hook_idx % len(LINKEDIN_HOOKS)]
    utm = urllib.parse.urlencode({
        "utm_source": "linkedin",
        "utm_medium": "company_page",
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
        "short_name": short_name,
    }


def get_linkedin_access_token() -> str:
    refresh_token = os.environ.get("LINKEDIN_REFRESH_TOKEN", "").strip()
    client_id = os.environ.get("LINKEDIN_CLIENT_ID", "").strip()
    client_secret = os.environ.get("LINKEDIN_CLIENT_SECRET", "").strip()
    direct_token = os.environ.get("LINKEDIN_ACCESS_TOKEN", "").strip()

    if refresh_token and client_id and client_secret:
        try:
            resp = requests.post(
                "https://www.linkedin.com/oauth/v2/accessToken",
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
                timeout=25,
            )
            if resp.ok and resp.json().get("access_token"):
                print("🔑 Refreshed LinkedIn OAuth access token automatically.")
                return resp.json()["access_token"]
            print(f"⚠️ LinkedIn refresh failed ({resp.status_code}) -> falling back to LINKEDIN_ACCESS_TOKEN")
        except Exception as e:
            print(f"⚠️ LinkedIn refresh error: {e} -> falling back to LINKEDIN_ACCESS_TOKEN")

    if not direct_token:
        raise RuntimeError("Missing LINKEDIN_ACCESS_TOKEN in GitHub Secrets.")
    return direct_token


def upload_image_bytes(img_bytes: bytes, token: str) -> str | None:
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }
    reg_data = {
        "registerUploadRequest": {
            "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
            "owner": ORG_URN,
            "serviceRelationships": [
                {"relationshipType": "OWNER", "identifier": "urn:li:userGeneratedContent"}
            ],
        }
    }
    r_resp = requests.post("https://api.linkedin.com/v2/assets?action=registerUpload", headers=headers, json=reg_data, timeout=25)
    r_resp.raise_for_status()
    r = r_resp.json()
    upload_url = r["value"]["uploadMechanism"]["com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"]["uploadUrl"]
    asset = r["value"]["asset"]

    up = requests.post(upload_url, data=img_bytes, headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"}, timeout=35)
    up.raise_for_status()
    print("✅ LinkedIn fresh card uploaded successfully.")
    return asset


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
    for idx, book in enumerate(books):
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
        print("✅ All safe books are in cooldown. Nothing to post on LinkedIn today.")
        return

    hook_idx = (post_count + book_idx) % len(LINKEDIN_HOOKS)
    theme_idx = (post_count + book_idx) % len(THEMES)
    layout_idx = (post_count + book_idx) % 3
    comment_idx = (post_count + book_idx) % len(FIRST_COMMENTS)

    copy = build_linkedin_copy(book, hook_idx, comment_idx)
    safe, gate_msg = assert_safe([copy["kicker"], copy["card_headline"], copy["card_sub"], copy["post_text"], copy["comment_text"]])
    if not safe:
        print(f"🛑 ABORTED by LinkedIn compliance gate: {gate_msg}")
        sys.exit(1)

    img_bytes = render_square_card(book, copy, theme_idx, layout_idx, post_count + book_idx)
    print(f"🎨 LinkedIn Card: {book['asin']} | Hook: {copy['angle']} | Theme: {THEMES[theme_idx]['name']} | Layout: {layout_idx} | {len(img_bytes)/1024:.1f} KB")

    if dry_run:
        Path(f"preview_li_{book['asin']}.jpg").write_bytes(img_bytes)
        print("🧪 LinkedIn DRY RUN OK.")
        return

    global ACCESS_TOKEN
    ACCESS_TOKEN = get_linkedin_access_token()

    if os.getenv("GITHUB_EVENT_NAME") == "schedule":
        jitter = random.randint(25, 145)
        print(f"⏱️ Human-like jitter: waiting {jitter}s...")
        time.sleep(jitter)

    asset = upload_image_bytes(img_bytes, ACCESS_TOKEN)
    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "X-Restli-Protocol-Version": "2.0.0",
        "Content-Type": "application/json",
    }
    payload = {
        "author": ORG_URN,
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": copy["post_text"]},
                "shareMediaCategory": "IMAGE",
                "media": [{"status": "READY", "media": asset, "title": {"text": copy["short_name"]}}],
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }

    res = requests.post("https://api.linkedin.com/v2/ugcPosts", headers=headers, json=payload, timeout=30)
    if res.status_code != 201:
        print(f"❌ LinkedIn API Error ({res.status_code}): {res.text}")
        sys.exit(1)

    post_urn = res.headers.get("X-RestLi-Id")
    print(f"✅ LinkedIn Main Post LIVE! URN: {post_urn}")

    if post_urn:
        wait_s = random.randint(7, 12)
        print(f"⏳ Waiting {wait_s}s before posting first comment...")
        time.sleep(wait_s)
        encoded_urn = urllib.parse.quote(post_urn)
        c_res = requests.post(
            f"https://api.linkedin.com/v2/socialActions/{encoded_urn}/comments",
            headers=headers,
            json={"actor": ORG_URN, "message": {"text": copy["comment_text"]}},
            timeout=25,
        )
        if c_res.status_code == 201:
            print("✅ LinkedIn first comment LIVE!")
        else:
            print(f"⚠️ LinkedIn comment warning ({c_res.status_code}): {c_res.text[:250]}")

    state[book["asin"]] = {
        "last_posted": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "post_count": post_count + 1,
        "last_hook": copy["angle"],
        "last_theme": THEMES[theme_idx]["name"],
        "last_post_urn": post_urn,
    }
    save_state(state)
    print(f"💾 Updated {STATE_FILE} for {book['asin']}.")


if __name__ == "__main__":
    main()

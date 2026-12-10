import json
import os
from datetime import date

SITE_URL = "https://checkandcalc.com"
GA_ID = "G-LXJ2T5DJZH"
BOOKS_FILE = "kdp_books.json"

CALC_HTML_MAP = {
    "forklift": """
      <div class="calc-grid">
        <div>
          <label for="f_trucks">Number of Forklifts in Fleet</label>
          <input id="f_trucks" type="number" value="4" min="1">
        </div>
        <div>
          <label for="f_shifts">Shifts per Day</label>
          <input id="f_shifts" type="number" value="2" min="1" max="3">
        </div>
        <div>
          <label for="f_days">Operating Days per Year</label>
          <input id="f_days" type="number" value="260" min="1" max="365">
        </div>
        <div>
          <label for="f_fine">OSHA Serious Citation Baseline ($)</label>
          <input id="f_fine" type="number" value="16131" min="1000">
        </div>
      </div>
      <button class="primary" onclick="runCalc()">Calculate OSHA Compliance & Risk</button>
      <div id="calcOutput" class="result-box"></div>
    """,
    "lighting": """
      <div class="calc-grid">
        <div>
          <label for="l_feet">Total Linear Footage (ft)</label>
          <input id="l_feet" type="number" value="350" min="10">
        </div>
        <div>
          <label for="l_spacing">Bulb Spacing (inches)</label>
          <select id="l_spacing">
            <option value="6">6 inches (Commercial Dense)</option>
            <option value="12" selected>12 inches (Standard C9)</option>
            <option value="15">15 inches (Wide Commercial)</option>
            <option value="18">18 inches (Large Perimeter)</option>
          </select>
        </div>
        <div>
          <label for="l_watts">Watts per Bulb (LED C9 = 0.8W, Incand = 7W)</label>
          <input id="l_watts" type="number" value="0.8" step="0.1" min="0.1">
        </div>
        <div>
          <label for="l_rate">Your Install Rate ($ per Linear Foot)</label>
          <input id="l_rate" type="number" value="7.5" step="0.5" min="1">
        </div>
      </div>
      <button class="primary" onclick="runCalc()">Calculate Electrical Load & Estimate</button>
      <div id="calcOutput" class="result-box"></div>
    """,
    "reloading": """
      <div class="calc-grid">
        <div>
          <label for="r_powder_cost">Powder Cost per 1 lb ($)</label>
          <input id="r_powder_cost" type="number" value="48" step="0.5" min="1">
        </div>
        <div>
          <label for="r_grains">Powder Charge Weight (Grains / Round)</label>
          <input id="r_grains" type="number" value="42.5" step="0.1" min="1">
        </div>
        <div>
          <label for="r_bullet_100">Bullets Cost per 100 ($)</label>
          <input id="r_bullet_100" type="number" value="44" step="0.5" min="1">
        </div>
        <div>
          <label for="r_primer_1000">Primers Cost per 1,000 ($)</label>
          <input id="r_primer_1000" type="number" value="85" step="1" min="1">
        </div>
        <div>
          <label for="r_brass_100">Brass Cost per 100 ($)</label>
          <input id="r_brass_100" type="number" value="90" step="1" min="0">
        </div>
        <div>
          <label for="r_brass_uses">Reload Cycles per Brass Case</label>
          <input id="r_brass_uses" type="number" value="6" min="1">
        </div>
        <div>
          <label for="r_factory_20">Factory Match Ammo Cost (per 20-rd Box $)</label>
          <input id="r_factory_20" type="number" value="38" step="0.5" min="1">
        </div>
      </div>
      <button class="primary" onclick="runCalc()">Calculate Cost Per Round & Savings</button>
      <div id="calcOutput" class="result-box"></div>
    """
}

CALC_JS_MAP = {
    "forklift": """
      function runCalc() {
        const trucks = Math.max(1, parseInt(document.getElementById('f_trucks').value) || 1);
        const shifts = Math.max(1, parseInt(document.getElementById('f_shifts').value) || 1);
        const days = Math.max(1, parseInt(document.getElementById('f_days').value) || 260);
        const fine = Math.max(0, parseFloat(document.getElementById('f_fine').value) || 16131);

        const totalInspections = trucks * shifts * days;
        const booksPerYear = Math.ceil(totalInspections / 120);
        const exposure = trucks * fine;

        document.getElementById('calcOutput').innerHTML = `
          <div class="stat-grid">
            <div class="stat"><span>Mandatory Inspections / Yr</span><strong>${totalInspections.toLocaleString()}</strong></div>
            <div class="stat"><span>Bound Logbooks Needed (120-pg)</span><strong>${booksPerYear} books/yr</strong></div>
            <div class="stat danger"><span>Max OSHA Citation Exposure</span><strong>$${exposure.toLocaleString()}</strong></div>
          </div>
          <p class="calc-note">Under <strong>OSHA 29 CFR 1910.178(q)(7)</strong>, each truck must be inspected before every shift. Equipping each lift with a dedicated bound logbook costs a fraction of a single citation.</p>
        `;
      }
      window.addEventListener('DOMContentLoaded', runCalc);
    """,
    "lighting": """
      function runCalc() {
        const feet = Math.max(1, parseFloat(document.getElementById('l_feet').value) || 350);
        const spacing = parseFloat(document.getElementById('l_spacing').value) || 12;
        const watts = Math.max(0.1, parseFloat(document.getElementById('l_watts').value) || 0.8);
        const rate = Math.max(0, parseFloat(document.getElementById('l_rate').value) || 7.5);

        const bulbs = Math.ceil((feet * 12) / spacing);
        const totalWatts = bulbs * watts;
        const totalAmps = totalWatts / 120;
        const circuits15A = Math.max(1, Math.ceil(totalAmps / 12)); // 80% NEC safe continuous limit = 12A
        const revenue = feet * rate;

        document.getElementById('calcOutput').innerHTML = `
          <div class="stat-grid">
            <div class="stat"><span>Total Bulbs Required</span><strong>${bulbs.toLocaleString()}</strong></div>
            <div class="stat"><span>Total Load (120V)</span><strong>${totalWatts.toFixed(1)} W / ${totalAmps.toFixed(2)} A</strong></div>
            <div class="stat"><span>Dedicated 15A Circuits (80% Rule)</span><strong>${circuits15A} circuit(s)</strong></div>
            <div class="stat"><span>Est. Gross Job Revenue</span><strong>$${revenue.toLocaleString(undefined, {maximumFractionDigits: 0})}</strong></div>
          </div>
          <p class="calc-note">NEC continuous-load safety caps a 15A circuit at <strong>12 Amps (1,440W)</strong>. Log every circuit and GFCI test in your physical job book before leaving the site.</p>
        `;
      }
      window.addEventListener('DOMContentLoaded', runCalc);
    """,
    "reloading": """
      function runCalc() {
        const powderLb = Math.max(0, parseFloat(document.getElementById('r_powder_cost').value) || 48);
        const grains = Math.max(0.1, parseFloat(document.getElementById('r_grains').value) || 42.5);
        const bullet100 = Math.max(0, parseFloat(document.getElementById('r_bullet_100').value) || 44);
        const primer1000 = Math.max(0, parseFloat(document.getElementById('r_primer_1000').value) || 85);
        const brass100 = Math.max(0, parseFloat(document.getElementById('r_brass_100').value) || 90);
        const brassUses = Math.max(1, parseInt(document.getElementById('r_brass_uses').value) || 6);
        const factory20 = Math.max(0, parseFloat(document.getElementById('r_factory_20').value) || 38);

        const roundsPerLb = 7000 / grains;
        const costPowder = powderLb / roundsPerLb;
        const costBullet = bullet100 / 100;
        const costPrimer = primer1000 / 1000;
        const costBrass = (brass100 / 100) / brassUses;
        const cpr = costPowder + costBullet + costPrimer + costBrass;
        const box20 = cpr * 20;
        const savings1000 = ((factory20 / 20) - cpr) * 1000;

        document.getElementById('calcOutput').innerHTML = `
          <div class="stat-grid">
            <div class="stat"><span>Rounds per 1 lb Powder</span><strong>${Math.floor(roundsPerLb)} rds</strong></div>
            <div class="stat"><span>Your Cost per Round</span><strong>$${cpr.toFixed(3)}</strong></div>
            <div class="stat"><span>Your Cost per 20-rd Box</span><strong>$${box20.toFixed(2)}</strong></div>
            <div class="stat"><span>Savings per 1,000 Rounds</span><strong>$${savings1000.toFixed(0)}</strong></div>
          </div>
          <p class="calc-note">Formula uses exact <strong>7,000 grains per pound</strong>. Always cross-verify charge weights against published manuals and track brass firing counts in your bench logbook.</p>
        `;
      }
      window.addEventListener('DOMContentLoaded', runCalc);
    """
}

TOOL_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>__SHORT_NAME__ + Free Printable PDF | Check&amp;Calc</title>
  <meta name="description" content="__META_DESC__">
  <link rel="icon" type="image/png" href="https://checkandcalc.com/favicon.png" />
  <link rel="canonical" href="https://checkandcalc.com/tools/__SLUG__.html" />
  <script async src="https://www.googletagmanager.com/gtag/js?id=__GA_ID__"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());
    gtag('config', '__GA_ID__');
  </script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e5e7eb; line-height: 1.6; }
    .container { max-width: 920px; margin: 0 auto; padding: 0 16px; }
    header { background: radial-gradient(circle at top left, #1d283a, #020617); border-bottom: 1px solid #1f2937; padding: 20px 0; }
    nav { font-size: 0.88rem; margin-bottom: 10px; }
    nav a { color: #93c5fd; text-decoration: none; margin-right: 12px; }
    nav a:hover { text-decoration: underline; }
    .badge { display: inline-block; padding: 4px 10px; border-radius: 999px; background: rgba(34,197,94,0.15); border: 1px solid #22c55e; color: #86efac; font-size: 0.78rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; }
    h1 { margin: 10px 0 6px; font-size: 1.85rem; color: #f8fafc; }
    .lead { margin: 0; color: #94a3b8; font-size: 1rem; }
    main { padding: 26px 0 50px; }
    .card { background: #020617; border: 1px solid #1f2937; border-radius: 16px; padding: 24px; margin-bottom: 24px; box-shadow: 0 14px 35px rgba(0,0,0,0.45); }
    .card h2 { margin: 0 0 8px; color: #93c5fd; font-size: 1.35rem; }
    .calc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-top: 14px; }
    label { display: block; font-size: 0.85rem; color: #cbd5e1; margin-bottom: 4px; font-weight: 600; }
    input, select { width: 100%; padding: 10px 12px; border-radius: 10px; border: 1px solid #334155; background: #0f172a; color: #f8fafc; font-size: 0.95rem; }
    input:focus, select:focus { outline: 1px solid #22c55e; border-color: #22c55e; }
    button.primary { margin-top: 16px; padding: 12px 22px; border-radius: 999px; border: none; background: #22c55e; color: #020617; font-weight: 800; font-size: 0.95rem; cursor: pointer; transition: 0.2s; }
    button.primary:hover { background: #16a34a; transform: translateY(-1px); }
    .result-box { margin-top: 18px; }
    .stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
    .stat { background: #0f172a; border: 1px solid #1e293b; border-radius: 12px; padding: 14px; }
    .stat span { display: block; font-size: 0.78rem; color: #94a3b8; }
    .stat strong { display: block; margin-top: 4px; font-size: 1.35rem; color: #4ade80; }
    .stat.danger strong { color: #f87171; }
    .calc-note { margin-top: 12px; font-size: 0.88rem; color: #94a3b8; }
    .kdp-cta { background: linear-gradient(135deg, #1e293b, #0f172a); border: 2px solid #f59e0b; border-radius: 16px; padding: 26px; margin: 26px 0; }
    .kdp-cta .tag { font-size: 0.75rem; font-weight: 800; color: #fbbf24; letter-spacing: 1.4px; text-transform: uppercase; }
    .kdp-cta h2 { margin: 8px 0 10px; color: #ffffff; font-size: 1.45rem; }
    .kdp-cta p { color: #cbd5e1; margin: 0 0 18px; }
    .amazon-btn { display: inline-block; background: #f59e0b; color: #020617 !important; padding: 14px 26px; border-radius: 10px; font-weight: 900; text-decoration: none; font-size: 1rem; transition: 0.2s; }
    .amazon-btn:hover { background: #fbbf24; transform: translateY(-2px); }
    footer { border-top: 1px solid #1f2937; background: #020617; padding: 20px 0; font-size: 0.85rem; color: #64748b; text-align: center; }
    footer a { color: #94a3b8; text-decoration: none; }
    #qrHidden { display: none; }
  </style>
</head>
<body>
  <header>
    <div class="container">
      <nav>
        <a href="../index.html">← Check&amp;Calc Home</a>
        <a href="index.html">All Pro B2B Tools &amp; Printable Logs</a>
      </nav>
      <span class="badge">__CATEGORY_BADGE__</span>
      <h1>__SHORT_NAME__</h1>
      <p class="lead">__META_DESC__</p>
    </div>
  </header>

  <main>
    <div class="container">
      <section class="card">
        <h2>1. Interactive Calculator</h2>
        __CALC_HTML__
      </section>

      <section class="card">
        <h2>2. Generate Your Free Custom Printable PDF Sheet</h2>
        <p style="color:#94a3b8; margin-top:0;">Enter your details below to instantly generate a clean, printer-ready 1-page PDF log sheet right in your browser (no sign-up, 100% private).</p>
        <div class="calc-grid">
          __PDF_INPUTS__
        </div>
        <button class="primary" onclick="downloadCustomPDF()">📄 Download Custom Printable PDF</button>
        <div id="qrHidden"></div>
      </section>

      <section class="kdp-cta">
        <div class="tag">__IMPRINT__ · AUDIT-READY PAPERBACK</div>
        <h2>__PAIN_HEADLINE__</h2>
        <p>__PAIN_TEXT__</p>
        <a class="amazon-btn" href="../go/__ASIN__/index.html" target="_blank" rel="noopener">📘 View __BOOK_TITLE__ on Amazon →</a>
      </section>
    </div>
  </main>

  <footer>
    <div class="container">
      <a href="../index.html">Home</a> · <a href="index.html">All Printable B2B Logs</a> · <a href="../privacy.html">Privacy</a>
    </div>
  </footer>

  <script>
    const BOOK_CONFIG = __BOOK_JSON__;
    const GO_URL = "https://checkandcalc.com/go/" + BOOK_CONFIG.asin + "/";

    __CALC_JS__

    function downloadCustomPDF() {
      const { jsPDF } = window.jspdf;
      const doc = new jsPDF({ orientation: "portrait", unit: "mm", format: "letter" });

      // Generate QR code off-screen pointing to our /go/<ASIN>/ redirect
      const qrDiv = document.getElementById("qrHidden");
      qrDiv.innerHTML = "";
      new QRCode(qrDiv, { text: GO_URL, width: 128, height: 128, correctLevel: QRCode.CorrectLevel.M });

      setTimeout(() => {
        const canvas = qrDiv.querySelector("canvas");
        const qrDataUrl = canvas ? canvas.toDataURL("image/png") : null;

        const val1 = (document.getElementById("pdf_company").value || "______________________").substring(0, 42);
        const val2 = (document.getElementById("pdf_asset_id").value || "______________________").substring(0, 42);
        const val3 = (document.getElementById("pdf_extra").value || "______________________").substring(0, 42);

        // Header Bar
        doc.setFillColor(15, 23, 42);
        doc.rect(12, 12, 192, 18, "F");
        doc.setTextColor(255, 255, 255);
        doc.setFont("helvetica", "bold");
        doc.setFontSize(12);
        doc.text(BOOK_CONFIG.pdf_title, 16, 20);
        doc.setFont("helvetica", "normal");
        doc.setFontSize(8.5);
        doc.text(BOOK_CONFIG.pdf_subtitle, 16, 26);

        // Metadata Box
        doc.setTextColor(20, 20, 20);
        doc.setDrawColor(180, 180, 180);
        doc.rect(12, 34, 192, 22);
        doc.setFont("helvetica", "bold");
        doc.setFontSize(9);
        doc.text(BOOK_CONFIG.pdf_fields[0].label + ":", 15, 41);
        doc.text(BOOK_CONFIG.pdf_fields[1].label + ":", 15, 48);
        doc.text(BOOK_CONFIG.pdf_fields[2].label + ":", 110, 41);
        doc.text("Date / Technician Sign:", 110, 48);

        doc.setFont("helvetica", "normal");
        doc.text(val1, 68, 41);
        doc.text(val2, 68, 48);
        doc.text(val3, 160, 41);
        doc.text("___________________", 150, 48);

        // Table Header
        const colWidths = [42, 62, 24, 24, 40];
        let y = 62;
        doc.setFillColor(226, 232, 240);
        doc.rect(12, y, 192, 9, "F");
        doc.rect(12, y, 192, 9);
        doc.setFont("helvetica", "bold");
        doc.setFontSize(8.5);

        let x = 12;
        BOOK_CONFIG.pdf_columns.forEach((col, i) => {
          doc.text(col.substring(0, 24), x + 2, y + 6);
          x += colWidths[i];
        });

        // Table Rows (generous spacing, zero overflow)
        y += 9;
        doc.setFont("helvetica", "normal");
        doc.setFontSize(8.5);
        BOOK_CONFIG.pdf_rows.forEach((row) => {
          doc.rect(12, y, 192, 16);
          let rx = 12;
          row.forEach((cell, i) => {
            doc.line(rx, y, rx, y + 16);
            doc.text(String(cell).substring(0, 34), rx + 2, y + 9);
            rx += colWidths[i];
          });
          y += 16;
        });

        // Extra Notes Box
        y += 5;
        doc.setFont("helvetica", "bold");
        doc.text("DEFECTS / CORRECTIVE ACTIONS / SUPERVISOR NOTES:", 12, y);
        doc.rect(12, y + 3, 192, 24);

        // Footer + QR Trojan Horse
        const fy = 244;
        doc.setDrawColor(15, 23, 42);
        doc.setLineWidth(0.5);
        doc.line(12, fy, 204, fy);

        if (qrDataUrl) {
          doc.addImage(qrDataUrl, "PNG", 180, fy + 2, 24, 24);
        }
        doc.setFont("helvetica", "bold");
        doc.setFontSize(9.5);
        doc.setTextColor(15, 23, 42);
        doc.text("TIRED OF LOOSE SHEETS GETTING LOST OR REJECTED IN AUDITS?", 12, fy + 8);
        doc.setFont("helvetica", "normal");
        doc.setFontSize(8.5);
        doc.setTextColor(60, 60, 60);
        doc.text("Get the bound, 120-page " + BOOK_CONFIG.book_title + " on Amazon.", 12, fy + 14);
        doc.text("Scan the QR code or visit: " + GO_URL, 12, fy + 20);
        doc.setFontSize(7.5);
        doc.text("Generated free at checkandcalc.com | " + BOOK_CONFIG.imprint, 12, fy + 25);

        if (typeof gtag === "function") {
          gtag("event", "kdp_pdf_download", { book_asin: BOOK_CONFIG.asin, slug: BOOK_CONFIG.slug });
        }

        doc.save(BOOK_CONFIG.slug + "-free-sheet.pdf");
      }, 120);
    }
  </script>
</body>
</html>
"""

REDIRECT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="robots" content="noindex, nofollow">
  <title>Redirecting to Amazon — __BOOK_TITLE__</title>
  <meta http-equiv="refresh" content="1;url=__AMAZON_URL__">
  <script async src="https://www.googletagmanager.com/gtag/js?id=__GA_ID__"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());
    gtag('config', '__GA_ID__');
    gtag('event', 'kdp_outbound_click', {
      'book_asin': '__ASIN__',
      'book_title': '__BOOK_TITLE__'
    });
    setTimeout(function() {
      window.location.replace("__AMAZON_URL__");
    }, 350);
  </script>
</head>
<body style="background:#0f172a;color:#e5e7eb;font-family:system-ui,sans-serif;text-align:center;padding-top:15vh;">
  <p>Opening <strong>__BOOK_TITLE__</strong> on Amazon...</p>
  <p><a href="__AMAZON_URL__" style="color:#fbbf24;">Click here if you are not redirected automatically</a></p>
</body>
</html>
"""

HUB_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Free B2B Compliance Calculators & Printable PDF Log Sheets | Check&amp;Calc</title>
  <meta name="description" content="Free interactive calculators and custom printable PDF log sheets for OSHA forklift inspections, commercial holiday lighting, and ammo reloading.">
  <link rel="icon" type="image/png" href="https://checkandcalc.com/favicon.png" />
  <link rel="canonical" href="https://checkandcalc.com/tools/index.html" />
  <script async src="https://www.googletagmanager.com/gtag/js?id=__GA_ID__"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());
    gtag('config', '__GA_ID__');
  </script>
  <style>
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e5e7eb; }
    .container { max-width: 960px; margin: 0 auto; padding: 32px 16px; }
    h1 { color: #f8fafc; margin-bottom: 8px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 18px; margin-top: 26px; }
    .card { background: #020617; border: 1px solid #1f2937; border-radius: 16px; padding: 22px; display: flex; flex-direction: column; justify-content: space-between; }
    .card h2 { margin: 8px 0; color: #93c5fd; font-size: 1.2rem; }
    .card p { color: #94a3b8; font-size: 0.92rem; }
    .badge { display: inline-block; font-size: 0.72rem; color: #86efac; border: 1px solid #22c55e; padding: 3px 8px; border-radius: 999px; width: fit-content; }
    .btn { display: inline-block; margin-top: 14px; background: #22c55e; color: #020617; font-weight: 800; padding: 10px 16px; border-radius: 999px; text-decoration: none; text-align: center; }
    .back { color: #93c5fd; text-decoration: none; font-size: 0.9rem; }
  </style>
</head>
<body>
  <div class="container">
    <a class="back" href="../index.html">← Back to Check&amp;Calc Home</a>
    <h1>🧰 Free Pro Calculators &amp; Printable PDF Log Sheets</h1>
    <p style="color:#94a3b8;">Zero sign-up. Calculate specs in seconds and generate custom printable PDF compliance sheets directly in your browser.</p>
    <div class="grid">
      __CARDS__
    </div>
  </div>
</body>
</html>
"""

def build_all():
    with open(BOOKS_FILE, "r", encoding="utf-8") as f:
        books = json.load(f)

    os.makedirs("tools", exist_ok=True)
    os.makedirs("go", exist_ok=True)

    cards_html = ""
    for book in books:
        # 1. Build Tool Page
        inputs_html = ""
        for fld in book["pdf_fields"]:
            inputs_html += f"""
            <div>
              <label for="pdf_{fld['id']}">{fld['label']}</label>
              <input id="pdf_{fld['id']}" type="text" placeholder="{fld['placeholder']}">
            </div>"""

        page = (
            TOOL_TEMPLATE
            .replace("__SHORT_NAME__", book["short_name"])
            .replace("__META_DESC__", book["meta_desc"])
            .replace("__SLUG__", book["slug"])
            .replace("__GA_ID__", GA_ID)
            .replace("__CATEGORY_BADGE__", book["category_badge"])
            .replace("__CALC_HTML__", CALC_HTML_MAP[book["calc_type"]])
            .replace("__PDF_INPUTS__", inputs_html)
            .replace("__IMPRINT__", book["imprint"])
            .replace("__PAIN_HEADLINE__", book["pain_headline"])
            .replace("__PAIN_TEXT__", book["pain_text"])
            .replace("__BOOK_TITLE__", book["book_title"])
            .replace("__ASIN__", book["asin"])
            .replace("__BOOK_JSON__", json.dumps(book, ensure_ascii=False))
            .replace("__CALC_JS__", CALC_JS_MAP[book["calc_type"]])
        )
        tool_path = os.path.join("tools", f"{book['slug']}.html")
        with open(tool_path, "w", encoding="utf-8") as f:
            f.write(page)

        # 2. Build GitHub Pages Redirect (/go/<ASIN>/index.html)
        go_dir = os.path.join("go", book["asin"])
        os.makedirs(go_dir, exist_ok=True)
        redir = (
            REDIRECT_TEMPLATE
            .replace("__BOOK_TITLE__", book["book_title"])
            .replace("__AMAZON_URL__", book["amazon_url"])
            .replace("__GA_ID__", GA_ID)
            .replace("__ASIN__", book["asin"])
        )
        with open(os.path.join(go_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(redir)

        # 3. Hub Card
        cards_html += f"""
        <div class="card">
          <div>
            <span class="badge">{book['category_badge']}</span>
            <h2>{book['short_name']}</h2>
            <p>{book['meta_desc']}</p>
          </div>
          <a class="btn" href="{book['slug']}.html">Open Tool &amp; Free PDF →</a>
        </div>"""

        print(f"✅ Built: {tool_path} + go/{book['asin']}/index.html")

    # 4. Build Hub Page (tools/index.html)
    hub_page = HUB_TEMPLATE.replace("__GA_ID__", GA_ID).replace("__CARDS__", cards_html)
    with open(os.path.join("tools", "index.html"), "w", encoding="utf-8") as f:
        f.write(hub_page)
    print(f"🚀 Hub ready: tools/index.html ({len(books)} KDP funnels built)")

if __name__ == "__main__":
    build_all()

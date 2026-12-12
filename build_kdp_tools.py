import json
import os

SITE_URL = "https://checkandcalc.com"
GA_ID = "G-LXJ2T5DJZH"
BOOKS_FILE = "kdp_books.json"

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
    .kdp-cta-inner { display: flex; flex-direction: column; gap: 20px; }
    .kdp-cover { width: 100%; height: auto; border-radius: 12px; border: 1px solid #475569; box-shadow: 0 14px 30px rgba(0,0,0,0.6); display: block; }
    .kdp-cta-body { flex: 1; min-width: 240px; }
    .kdp-cta .tag { font-size: 0.75rem; font-weight: 800; color: #fbbf24; letter-spacing: 1.4px; text-transform: uppercase; }
    .kdp-cta h2 { margin: 8px 0 10px; color: #ffffff; font-size: 1.45rem; }
    .kdp-cta p { color: #cbd5e1; margin: 0 0 12px; }
    .cta-bullets { list-style: none; padding: 0; margin: 0 0 18px; }
    .cta-bullets li { font-size: 0.92rem; color: #e2e8f0; margin-bottom: 5px; }
    .cta-bullets li::before { content: "✔ "; color: #22c55e; font-weight: 900; }
    .amazon-btn { display: inline-block; background: #f59e0b; color: #020617 !important; padding: 14px 26px; border-radius: 10px; font-weight: 900; text-decoration: none; font-size: 1rem; transition: 0.2s; }
    .amazon-btn:hover { background: #fbbf24; transform: translateY(-2px); }
    footer { border-top: 1px solid #1f2937; background: #020617; padding: 20px 0; font-size: 0.85rem; color: #64748b; text-align: center; }
    footer a { color: #94a3b8; text-decoration: none; }
    #qrHidden { display: none; }
    .modal-backdrop { display: none; position: fixed; inset: 0; background: rgba(2, 6, 23, 0.82); backdrop-filter: blur(4px); z-index: 9999; align-items: center; justify-content: center; padding: 16px; }
    .modal-backdrop.open { display: flex; }
    .modal-box { background: #0f172a; border: 2px solid #f59e0b; border-radius: 18px; max-width: 600px; width: 100%; max-height: 92vh; overflow-y: auto; padding: 24px; position: relative; box-shadow: 0 24px 60px rgba(0,0,0,0.7); }
    .modal-close { position: absolute; top: 12px; right: 14px; background: transparent; border: none; color: #94a3b8; font-size: 1.6rem; cursor: pointer; line-height: 1; }
    .modal-close:hover { color: #ffffff; }
    .modal-ok { display: inline-block; background: rgba(34,197,94,0.15); color: #4ade80; border: 1px solid #22c55e; padding: 4px 12px; border-radius: 999px; font-size: 0.8rem; font-weight: 800; margin-bottom: 12px; }
    .modal-row { display: flex; flex-direction: column; gap: 14px; }
    .modal-cover { width: 100%; height: auto; border-radius: 10px; border: 1px solid #334155; display: block; }
    .modal-content { flex: 1; min-width: 220px; }
    .modal-content h3 { margin: 0 0 8px; color: #ffffff; font-size: 1.25rem; }
    .modal-content p { margin: 0 0 16px; color: #cbd5e1; font-size: 0.93rem; }
  </style>
</head>
<body>
  <header>
    <div class="container">
      <nav>
        <a href="../index.html">← Check&amp;Calc Home</a>
        <a href="index.html">All Pro Tools &amp; Printable Logs</a>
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
        <div class="calc-grid">__CALC_INPUTS__</div>
        <button class="primary" onclick="runCalc()">__CALC_BTN__</button>
        <div id="calcOutput" class="result-box"></div>
      </section>

      <section class="card">
        <h2>2. Generate Your Free Custom Printable PDF Sheet</h2>
        <p style="color:#94a3b8; margin-top:0;">Enter your details below to instantly generate a clean, printer-ready 1-page PDF log sheet right in your browser (no sign-up, 100% private).</p>
        <div class="calc-grid">__PDF_INPUTS__</div>
        <button class="primary" onclick="downloadCustomPDF()">📄 Download Custom Printable PDF</button>
        <div id="qrHidden"></div>
      </section>

      <section class="kdp-cta">
        <div class="kdp-cta-inner">
          __COVER_HTML__
          <div class="kdp-cta-body">
            <div class="tag">__IMPRINT__ · AUDIT-READY PAPERBACK</div>
            <h2>__PAIN_HEADLINE__</h2>
            <p>__PAIN_TEXT__</p>
            <ul class="cta-bullets">__BULLETS_HTML__</ul>
            <a class="amazon-btn" href="../go/__ASIN__/index.html" target="_blank" rel="noopener">📘 View __BOOK_TITLE__ on Amazon →</a>
          </div>
        </div>
      </section>
    </div>
  </main>

  <div id="pdfModal" class="modal-backdrop" onclick="if(event.target===this) closeModal()">
    <div class="modal-box">
      <button class="modal-close" onclick="closeModal()" aria-label="Close">&times;</button>
      <span class="modal-ok">✅ Your Custom PDF Sheet is Downloading!</span>
      <div class="modal-row">
        __MODAL_COVER_HTML__
        <div class="modal-content">
          <h3>Need a Full Bound Logbook Instead of Loose Pages?</h3>
          <p>Skip printing single sheets every week. Order the bound <strong>__BOOK_TITLE__</strong> on Amazon — structured, durable, and ready for daily field or audit use.</p>
          <a class="amazon-btn" href="../go/__ASIN__/index.html" target="_blank" rel="noopener" onclick="if(typeof gtag==='function'){gtag('event','kdp_modal_amazon_click',{book_asin:'__ASIN__'});}">📘 Order Bound Paperback on Amazon →</a>
        </div>
      </div>
    </div>
  </div>

  <footer>
    <div class="container">
      <a href="../index.html">Home</a> · <a href="index.html">All Printable Logs</a> · <a href="../privacy.html">Privacy</a>
    </div>
  </footer>

  <script>
    const BOOK_CONFIG = __BOOK_JSON__;
    const GO_URL = "https://checkandcalc.com/go/" + BOOK_CONFIG.asin + "/";

    function fmtVal(val, fmt, suffix) {
      const s = suffix || "";
      if (fmt === "yesno") return val ? "YES (Required)" : "No";
      const n = Number(val);
      if (!isFinite(n)) return "—";
      if (fmt === "usd") return "$" + Math.round(n).toLocaleString() + s;
      if (fmt === "usd2") return "$" + n.toFixed(2) + s;
      if (fmt === "usd3") return "$" + n.toFixed(3) + s;
      if (fmt === "dec1") return n.toFixed(1) + s;
      if (fmt === "dec2") return n.toFixed(2) + s;
      if (fmt === "pct") return Math.round(n) + "%" + s;
      return Math.round(n).toLocaleString() + s;
    }

    function runCalc() {
      const cfg = BOOK_CONFIG.calculator;
      const keys = [];
      const vals = [];
      cfg.inputs.forEach((inp) => {
        const el = document.getElementById("c_" + inp.id);
        let v = parseFloat(el ? el.value : inp.default);
        if (isNaN(v)) v = Number(inp.default) || 0;
        if (inp.min !== undefined && v < inp.min) v = inp.min;
        keys.push(inp.id);
        vals.push(v);
      });

      let html = '<div class="stat-grid">';
      cfg.outputs.forEach((out) => {
        let res = 0;
        try {
          const fn = new Function(...keys, "return (" + out.formula + ");");
          res = fn(...vals);
        } catch (e) { res = 0; }
        const cls = out.danger ? "stat danger" : "stat";
        html += `<div class="${cls}"><span>${out.label}</span><strong>${fmtVal(res, out.format, out.suffix)}</strong></div>`;
      });
      html += "</div>";
      if (cfg.note) html += `<p class="calc-note">${cfg.note}</p>`;
      document.getElementById("calcOutput").innerHTML = html;
    }
    window.addEventListener("DOMContentLoaded", runCalc);

    function openModal() { const m = document.getElementById("pdfModal"); if (m) m.classList.add("open"); }
    function closeModal() { const m = document.getElementById("pdfModal"); if (m) m.classList.remove("open"); }

    function downloadCustomPDF() {
      const { jsPDF } = window.jspdf;
      const doc = new jsPDF({ orientation: "portrait", unit: "mm", format: "letter" });
      const qrDiv = document.getElementById("qrHidden");
      qrDiv.innerHTML = "";
      new QRCode(qrDiv, { text: GO_URL, width: 128, height: 128, correctLevel: QRCode.CorrectLevel.M });

      setTimeout(() => {
        const canvas = qrDiv.querySelector("canvas");
        const qrDataUrl = canvas ? canvas.toDataURL("image/png") : null;
        const val1 = (document.getElementById("pdf_company").value || "").trim();
        const val2 = (document.getElementById("pdf_asset_id").value || "").trim();
        const val3 = (document.getElementById("pdf_extra").value || "").trim();

        doc.setFillColor(15, 23, 42);
        doc.rect(12, 12, 192, 18, "F");
        doc.setTextColor(255, 255, 255);
        doc.setFont("helvetica", "bold");
        doc.setFontSize(10.5);
        doc.text(doc.splitTextToSize(BOOK_CONFIG.pdf_title, 184)[0] || "", 16, 19.5);
        doc.setFont("helvetica", "normal");
        doc.setFontSize(8);
        doc.text(doc.splitTextToSize(BOOK_CONFIG.pdf_subtitle, 184)[0] || "", 16, 26);

        function drawMetaBox(bx, by, bw, bh, label, value) {
          doc.setDrawColor(180, 180, 180);
          doc.rect(bx, by, bw, bh);
          doc.setFont("helvetica", "bold");
          doc.setFontSize(7);
          doc.setTextColor(100, 116, 139);
          doc.text(doc.splitTextToSize(String(label).toUpperCase(), bw - 6)[0] || "", bx + 3, by + 4.8);
          doc.setFont("helvetica", "normal");
          doc.setFontSize(9.2);
          doc.setTextColor(15, 23, 42);
          doc.text(doc.splitTextToSize(value || "____________________________", bw - 6)[0] || "", bx + 3, by + 10.8);
        }

        drawMetaBox(12, 34, 96, 14, BOOK_CONFIG.pdf_fields[0].label, val1);
        drawMetaBox(108, 34, 96, 14, BOOK_CONFIG.pdf_fields[2].label, val3);
        drawMetaBox(12, 48, 96, 14, BOOK_CONFIG.pdf_fields[1].label, val2);
        drawMetaBox(108, 48, 96, 14, BOOK_CONFIG.pdf_sign_label || "Date / Signature", "____ / ____ / 20____   ____________________");

        const colWidths = BOOK_CONFIG.pdf_col_widths || [42, 62, 24, 24, 40];
        let y = 66;
        const hdrH = 11;
        doc.setFillColor(226, 232, 240);
        doc.rect(12, y, 192, hdrH, "F");
        doc.setDrawColor(148, 163, 184);
        doc.rect(12, y, 192, hdrH);
        doc.setFont("helvetica", "bold");
        doc.setFontSize(8.2);
        doc.setTextColor(15, 23, 42);

        let x = 12;
        BOOK_CONFIG.pdf_columns.forEach((col, i) => {
          if (i > 0) doc.line(x, y, x, y + hdrH);
          const hLines = doc.splitTextToSize(String(col), colWidths[i] - 4).slice(0, 2);
          if (hLines.length === 1) doc.text(hLines[0], x + 2, y + 6.8);
          else if (hLines.length === 2) { doc.text(hLines[0], x + 2, y + 4.6); doc.text(hLines[1], x + 2, y + 8.6); }
          x += colWidths[i];
        });

        y += hdrH;
        const rows = BOOK_CONFIG.pdf_rows.slice(0, 10);
        const rowH = Math.min(15.5, Math.floor(124 / Math.max(1, rows.length)));
        doc.setFont("helvetica", "normal");
        doc.setFontSize(8.2);

        rows.forEach((row) => {
          doc.setDrawColor(180, 180, 180);
          doc.rect(12, y, 192, rowH);
          let rx = 12;
          row.forEach((cell, i) => {
            if (i > 0) doc.line(rx, y, rx, y + rowH);
            const cellStr = String(cell).trim();
            if (cellStr === "[  ]" || cellStr === "[ ]" || cellStr === "[]") {
              doc.setDrawColor(51, 65, 85);
              doc.rect(rx + (colWidths[i] - 4.6) / 2, y + (rowH - 4.6) / 2, 4.6, 4.6);
              doc.setDrawColor(180, 180, 180);
            } else if (cellStr.endsWith("[  ]") || cellStr.endsWith("[ ]")) {
              const prefix = cellStr.replace(/\[\s*\]$/, "").trim();
              doc.text(prefix, rx + 2, y + rowH / 2 + 1.4);
              doc.setDrawColor(51, 65, 85);
              doc.rect(rx + colWidths[i] - 8, y + (rowH - 4.6) / 2, 4.6, 4.6);
              doc.setDrawColor(180, 180, 180);
            } else {
              const lines = doc.splitTextToSize(cellStr, colWidths[i] - 4).slice(0, 2);
              if (lines.length === 1) doc.text(lines[0], rx + 2, y + rowH / 2 + 1.4);
              else if (lines.length === 2) { doc.text(lines[0], rx + 2, y + rowH / 2 - 1); doc.text(lines[1], rx + 2, y + rowH / 2 + 3.2); }
            }
            rx += colWidths[i];
          });
          y += rowH;
        });

        const ny = 207;
        doc.setFont("helvetica", "bold");
        doc.setFontSize(8.2);
        doc.setTextColor(15, 23, 42);
        doc.text(BOOK_CONFIG.pdf_notes_label || "NOTES / CORRECTIVE ACTIONS:", 12, ny);
        doc.setDrawColor(180, 180, 180);
        doc.rect(12, ny + 2.5, 192, 24.5);

        const fy = 240;
        doc.setDrawColor(15, 23, 42);
        doc.setLineWidth(0.5);
        doc.line(12, fy, 204, fy);
        if (qrDataUrl) doc.addImage(qrDataUrl, "PNG", 180, fy + 2, 24, 24);
        doc.setFont("helvetica", "bold");
        doc.setFontSize(8.8);
        doc.setTextColor(15, 23, 42);
        doc.text(doc.splitTextToSize(BOOK_CONFIG.pdf_cta_headline || "UPGRADE TO THE BOUND LOGBOOK ON AMAZON", 162)[0] || "", 12, fy + 6.5);
        doc.setFont("helvetica", "normal");
        doc.setFontSize(8.2);
        doc.setTextColor(55, 65, 81);
        doc.splitTextToSize("Get the bound " + BOOK_CONFIG.book_title + " on Amazon.", 162).slice(0, 2).forEach((line, idx) => {
          doc.text(line, 12, fy + 11.5 + idx * 4);
        });
        doc.text("Scan the QR code or visit: " + GO_URL, 12, fy + 20.5);
        doc.setFontSize(7.2);
        doc.setTextColor(100, 116, 139);
        doc.text("Generated free at checkandcalc.com  |  " + BOOK_CONFIG.imprint, 12, fy + 25);

        if (typeof gtag === "function") gtag("event", "kdp_pdf_download", { book_asin: BOOK_CONFIG.asin, slug: BOOK_CONFIG.slug });
        doc.save(BOOK_CONFIG.slug + "-free-sheet.pdf");
        setTimeout(openModal, 450);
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
    gtag('event', 'kdp_outbound_click', { 'book_asin': '__ASIN__', 'book_title': '__BOOK_TITLE__' });
    setTimeout(function() { window.location.replace("__AMAZON_URL__"); }, 350);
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
  <title>Free B2B Compliance Calculators &amp; Printable PDF Log Sheets | Check&amp;Calc</title>
  <meta name="description" content="Free interactive B2B compliance calculators and custom printable PDF log sheets for OSHA, NFPA 80, FMCSA, DEA, USDA NOP, and tactical ballistics.">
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
    .container { max-width: 1040px; margin: 0 auto; padding: 32px 16px; }
    h1 { color: #f8fafc; margin-bottom: 8px; }
    .filters { display: flex; gap: 8px; flex-wrap: wrap; margin: 18px 0 6px; }
    .fbtn { background: #020617; color: #cbd5e1; border: 1px solid #334155; padding: 8px 14px; border-radius: 999px; cursor: pointer; font-weight: 700; font-size: 0.85rem; }
    .fbtn.active { background: #22c55e; color: #020617; border-color: #22c55e; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 18px; margin-top: 20px; }
    .card { background: #020617; border: 1px solid #1f2937; border-radius: 16px; padding: 22px; display: flex; flex-direction: column; justify-content: space-between; }
    .card-top { display: flex; flex-direction: column; gap: 10px; margin-bottom: 10px; }
    .hub-cover { width: 100%; height: auto; border-radius: 10px; border: 1px solid #334155; display: block; }
    .card h2 { margin: 6px 0; color: #93c5fd; font-size: 1.12rem; }
    .card p { color: #94a3b8; font-size: 0.88rem; margin: 0; }
    .badge { display: inline-block; font-size: 0.7rem; color: #86efac; border: 1px solid #22c55e; padding: 2px 8px; border-radius: 999px; width: fit-content; }
    .btn { display: inline-block; margin-top: 16px; background: #22c55e; color: #020617; font-weight: 800; padding: 10px 16px; border-radius: 999px; text-decoration: none; text-align: center; }
    .back { color: #93c5fd; text-decoration: none; font-size: 0.9rem; }
  </style>
</head>
<body>
  <div class="container">
    <a class="back" href="../index.html">← Back to Check&amp;Calc Home</a>
    <h1>🧰 Free Pro Calculators &amp; Printable PDF Log Sheets</h1>
    <p style="color:#94a3b8;">Zero sign-up. Calculate specs in seconds and generate custom printable PDF compliance sheets directly in your browser.</p>
    <div class="filters">
      <button class="fbtn active" onclick="filterCards('all', this)">All Tools (__TOTAL__)</button>
      <button class="fbtn" onclick="filterCards('Industrial Safety Press', this)">Industrial &amp; B2B</button>
      <button class="fbtn" onclick="filterCards('Clinical Compliance Press', this)">Clinical &amp; DEA</button>
      <button class="fbtn" onclick="filterCards('Tactical Precision Press', this)">Tactical &amp; Ballistics</button>
    </div>
    <div class="grid" id="toolGrid">__CARDS__</div>
  </div>
  <script>
    function filterCards(imprint, btn) {
      document.querySelectorAll('.fbtn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.querySelectorAll('#toolGrid .card').forEach(c => {
        c.style.display = (imprint === 'all' || c.dataset.imprint === imprint) ? 'flex' : 'none';
      });
    }
  </script>
</body>
</html>
"""

def find_cover_relpath(asin):
    for ext in ("webp", "jpg", "jpeg", "png"):
        if os.path.exists(os.path.join("tools", "covers", f"{asin}.{ext}")):
            return f"covers/{asin}.{ext}"
    return None

def render_calc_inputs(inputs):
    html = ""
    for inp in inputs:
        iid = f"c_{inp['id']}"
        if inp.get("type") == "select":
            opts = "".join(
                f'<option value="{o["value"]}"{" selected" if str(o["value"]) == str(inp.get("default")) else ""}>{o["label"]}</option>'
                for o in inp["options"]
            )
            html += f'<div><label for="{iid}">{inp["label"]}</label><select id="{iid}">{opts}</select></div>'
        else:
            step = f' step="{inp["step"]}"' if "step" in inp else ""
            mn = f' min="{inp["min"]}"' if "min" in inp else ""
            html += f'<div><label for="{iid}">{inp["label"]}</label><input id="{iid}" type="number" value="{inp["default"]}"{mn}{step}></div>'
    return html

def build_all():
    with open(BOOKS_FILE, "r", encoding="utf-8") as f:
        books = json.load(f)

    os.makedirs(os.path.join("tools", "covers"), exist_ok=True)
    os.makedirs("go", exist_ok=True)

    cards_html = ""
    for book in books:
        calc_inputs_html = render_calc_inputs(book["calculator"]["inputs"])
        pdf_inputs_html = "".join(
            f'<div><label for="pdf_{fld["id"]}">{fld["label"]}</label><input id="pdf_{fld["id"]}" type="text" placeholder="{fld["placeholder"]}"></div>'
            for fld in book["pdf_fields"]
        )

        cover_rel = find_cover_relpath(book["asin"])
        cover_html = f'<img src="{cover_rel}" alt="{book["book_title"]}" class="kdp-cover" loading="lazy">' if cover_rel else ""
        modal_cover_html = f'<img src="{cover_rel}" alt="{book["book_title"]}" class="modal-cover">' if cover_rel else ""
        hub_cover_html = f'<img src="{cover_rel}" alt="{book["book_title"]}" class="hub-cover" loading="lazy">' if cover_rel else ""

        bullets = book.get("cta_bullets") or [
            "Audit-ready structured layout with crisp high-contrast print",
            "Tamper-evident bound paperback — no lost or wet loose sheets",
            "Fast, reliable shipping with Amazon Prime"
        ]
        bullets_html = "".join(f"<li>{b}</li>" for b in bullets)

        page = (
            TOOL_TEMPLATE
            .replace("__SHORT_NAME__", book["short_name"])
            .replace("__META_DESC__", book["meta_desc"])
            .replace("__SLUG__", book["slug"])
            .replace("__GA_ID__", GA_ID)
            .replace("__CATEGORY_BADGE__", book["category_badge"])
            .replace("__CALC_INPUTS__", calc_inputs_html)
            .replace("__CALC_BTN__", book["calculator"].get("button_text", "Calculate"))
            .replace("__PDF_INPUTS__", pdf_inputs_html)
            .replace("__COVER_HTML__", cover_html)
            .replace("__MODAL_COVER_HTML__", modal_cover_html)
            .replace("__BULLETS_HTML__", bullets_html)
            .replace("__IMPRINT__", book["imprint"])
            .replace("__PAIN_HEADLINE__", book["pain_headline"])
            .replace("__PAIN_TEXT__", book["pain_text"])
            .replace("__BOOK_TITLE__", book["book_title"])
            .replace("__ASIN__", book["asin"])
            .replace("__BOOK_JSON__", json.dumps(book, ensure_ascii=False))
        )
        tool_path = os.path.join("tools", f"{book['slug']}.html")
        with open(tool_path, "w", encoding="utf-8") as f:
            f.write(page)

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

        cards_html += f"""
        <div class="card" data-imprint="{book['imprint']}">
          <div>
            <div class="card-top">
              {hub_cover_html}
              <div>
                <span class="badge">{book['category_badge']}</span>
                <h2>{book['short_name']}</h2>
              </div>
            </div>
            <p>{book['meta_desc']}</p>
          </div>
          <a class="btn" href="{book['slug']}.html">Open Tool &amp; Free PDF →</a>
        </div>"""

        print(f"✅ Built: {tool_path} (cover: {cover_rel or 'none'})")

    hub_page = HUB_TEMPLATE.replace("__GA_ID__", GA_ID).replace("__CARDS__", cards_html).replace("__TOTAL__", str(len(books)))
    with open(os.path.join("tools", "index.html"), "w", encoding="utf-8") as f:
        f.write(hub_page)
    print(f"🚀 Hub ready: tools/index.html ({len(books)} KDP funnels built)")

if __name__ == "__main__":
    build_all()

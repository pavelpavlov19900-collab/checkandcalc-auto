import glob
import os
import re
from datetime import datetime

# Конфигурация
WEBSITE_URL = "https://checkandcalc.com"
SITEMAP_FILE = "sitemap.xml"

def build_sitemap():
    print("🛰️ Стартиране на интелигентна SEO ревизия...")

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'

    today_str = datetime.today().strftime('%Y-%m-%d')

    # 1. СТАТИЧНИ АКТИВИ И SEO СИЛОЗИ (VIP Страници)
    main_pages = [
        {"path": "/", "freq": "daily", "prio": "1.0"},
        {"path": "/scam-checker.html", "freq": "weekly", "prio": "0.9"},
        {"path": "/ai-detector.html", "freq": "weekly", "prio": "0.9"},
        {"path": "/youtube-money-calculator.html", "freq": "weekly", "prio": "0.9"},
        {"path": "/category-ai.html", "freq": "daily", "prio": "0.9"},
        {"path": "/category-youtube.html", "freq": "daily", "prio": "0.9"},
        {"path": "/category-security.html", "freq": "daily", "prio": "0.9"}
    ]

    for page in main_pages:
        xml += '  <url>\n'
        xml += f'    <loc>{WEBSITE_URL}{page["path"]}</loc>\n'
        xml += f'    <lastmod>{today_str}</lastmod>\n'
        xml += f'    <changefreq>{page["freq"]}</changefreq>\n'
        xml += f'    <priority>{page["prio"]}</priority>\n'
        xml += '  </url>\n'

    # 1.5 KDP PRO TOOLS SILO (Новите калкулатори и PDF генератори)
    tool_files = sorted(glob.glob('tools/*.html'))
    for tool_file in tool_files:
        clean_path = tool_file.replace('\\', '/')
        xml += '  <url>\n'
        xml += f'    <loc>{WEBSITE_URL}/{clean_path}</loc>\n'
        xml += f'    <lastmod>{today_str}</lastmod>\n'
        xml += '    <changefreq>weekly</changefreq>\n'
        xml += '    <priority>0.95</priority>\n'
        xml += '  </url>\n'

    # 2. ДИНАМИЧНИ АКТИВИ (Всички статии)
    html_files = glob.glob('*.html')
    file_data = []

    ignored_files = [
        'index.html', '404.html', 'google-verification.html', 'about.html',
        'disclosure.html', 'privacy.html', 'scam-checker.html',
        'ai-detector.html', 'youtube-money-calculator.html'
    ]

    for file in html_files:
        if file in ignored_files or file.startswith('category-'):
            continue

        date_str = None
        try:
            with open(file, 'r', encoding='utf-8') as f:
                content = f.read()
                match = re.search(r'"dateModified":\s*"(\d{4}-\d{2}-\d{2})"', content)
                if match:
                    date_str = match.group(1)
        except Exception as e:
            print(f"Грешка при четене на {file}: {e}")

        if not date_str:
            mod_time = os.path.getmtime(file)
            date_str = datetime.fromtimestamp(mod_time).strftime('%Y-%m-%d')

        file_data.append({'file': file, 'date': date_str})

    file_data.sort(key=lambda x: x['date'], reverse=True)

    count = 0
    for item in file_data:
        xml += '  <url>\n'
        xml += f'    <loc>{WEBSITE_URL}/{item["file"]}</loc>\n'
        xml += f'    <lastmod>{item["date"]}</lastmod>\n'
        xml += '    <priority>0.80</priority>\n'
        xml += '  </url>\n'
        count += 1

    xml += '</urlset>'

    with open(SITEMAP_FILE, 'w', encoding='utf-8') as f:
        f.write(xml)

    total = count + len(main_pages) + len(tool_files)
    print(f"✅ Готово! Sitemap е обновен перфектно. Общо {total} адреса (вкл. {len(tool_files)} KDP инструмента).")

if __name__ == "__main__":
    build_sitemap()

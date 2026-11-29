# -*- coding: utf-8 -*-
"""
build_dashboard.py — сборка HTML-дашборда из vacancies.csv.
График средних зарплат по городам, карточки городов, фильтр по городу,
таблица вакансий со ссылками. При пустых/отсутствующих данных старый
дашборд не перезаписывается.
"""
import csv
import html
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "vacancies.csv")
OUT_PATH = os.path.join(BASE_DIR, "dashboard.html")

# --- чтение CSV (устойчиво к разным названиям колонок и кодировкам) ---

def _norm(s):
    return (s or "").strip().lower().replace(" ", "_").replace("-", "_")

COL_ALIASES = {
    "title":    {"название", "вакансия", "должность", "title", "name", "vacancy"},
    "employer": {"работодатель", "компания", "employer", "company"},
    "city":     {"город", "регион", "region", "city", "town"},
    "smin":     {"зарплата_от", "зп_от", "salary_min", "salary_from", "min_salary", "salary_min_rub"},
    "smax":     {"зарплата_до", "зп_до", "salary_max", "salary_to", "max_salary", "salary_max_rub"},
    "salary":   {"зарплата", "зп", "salary", "salary_rub"},
    "url":      {"ссылка", "url", "link", "источник", "source"},
}

def _pick(row):
    out = {}
    for k, v in row.items():
        nk = _norm(k)
        for key, aliases in COL_ALIASES.items():
            if nk in aliases and key not in out:
                out[key] = (v or "").strip()
    return out

def _num(s):
    s = (s or "").replace("\u00a0", "").replace(" ", "")
    if not s:
        return None
    try:
        return int(float(s.replace(",", ".")))
    except ValueError:
        return None

def load_vacancies():
    if not os.path.exists(CSV_PATH):
        return []
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            with open(CSV_PATH, encoding=enc, newline="") as f:
                rows = [_pick(r) for r in csv.DictReader(f)]
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
    else:
        return []
    out = []
    for r in rows:
        if not r.get("title"):
            continue
        smin = _num(r.get("smin"))
        smax = _num(r.get("smax"))
        if smin is None and smax is None:
            s = _num(r.get("salary"))
            smin, smax = (s, s) if s else (None, None)
        if smin and smax and smin > smax:
            smin, smax = smax, smin
        out.append({
            "title": r["title"],
            "employer": r.get("employer") or "—",
            "city": r.get("city") or "—",
            "smin": smin,
            "smax": smax,
            "url": r.get("url") or "",
        })
    return out

def fmt_rub(n):
    if n is None:
        return "—"
    return f"{n:,}".replace(",", " ") + " ₽"

def salary_label(v):
    if v["smin"] and v["smax"] and v["smin"] != v["smax"]:
        return fmt_rub(v["smin"]) + " — " + fmt_rub(v["smax"])
    if v["smin"]:
        return fmt_rub(v["smin"])
    return "не указана"

# --- статистика ---

def mid(v):
    if v["smin"] and v["smax"]:
        return (v["smin"] + v["smax"]) / 2
    return v["smin"] or v["smax"] or None

def stats(vacancies, city=None):
    sub = [v for v in vacancies if city in (None, "all", v["city"])]
    cities = {}
    for v in sub:
        c = cities.setdefault(v["city"], {"n": 0, "sums": [], "total": 0.0, "cnt": 0})
        c["n"] += 1
        m = mid(v)
        if m:
            c["sums"].append(m)
            c["total"] += m
            c["cnt"] += 1
    return sub, cities

# --- HTML ---

CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; padding: 32px; background: #16181d; color: #e8eaed;
       font-family: 'Segoe UI', Arial, sans-serif; }
h1 { font-size: 28px; margin: 0 0 4px; }
.meta { color: #9aa0a6; font-size: 13px; margin-bottom: 24px; }
.cards { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 28px; }
.card { background: #1e2128; border: 1px solid #2b2f3a; border-radius: 12px;
        padding: 18px 22px; min-width: 220px; }
.card .city { color: #9aa0a6; font-size: 13px; }
.card .num { font-size: 26px; font-weight: 700; margin: 6px 0 2px; }
.card .avg { color: #9aa0a6; font-size: 13px; }
.chart { background: #1e2128; border: 1px solid #2b2f3a; border-radius: 12px;
         padding: 20px 24px; margin-bottom: 28px; }
.chart h2 { font-size: 16px; margin: 0 0 16px; font-weight: 600; }
.bar-row { display: grid; grid-template-columns: 160px 1fr 150px;
           align-items: center; gap: 12px; margin-bottom: 10px; }
.bar-name { font-size: 13px; color: #c9cdd4; text-align: right; }
.bar-track { background: #262a33; border-radius: 6px; height: 22px; overflow: hidden; }
.bar-fill { background: linear-gradient(90deg, #4f8cff, #7aa8ff);
            height: 100%; border-radius: 6px; }
.bar-val { font-size: 13px; color: #9aa0a6; }
.toolbar { margin-bottom: 12px; }
.toolbar select { background: #1e2128; color: #e8eaed; border: 1px solid #2b2f3a;
                  border-radius: 8px; padding: 8px 12px; font-size: 14px; }
table { width: 100%; border-collapse: collapse; background: #1e2128;
        border-radius: 12px; overflow: hidden; }
th { text-align: left; padding: 12px 16px; font-size: 12px; color: #9aa0a6;
     text-transform: uppercase; letter-spacing: .04em; border-bottom: 1px solid #2b2f3a; }
td { padding: 12px 16px; border-bottom: 1px solid #262a33; font-size: 14px; }
tr:last-child td { border-bottom: none; }
a { color: #7aa8ff; text-decoration: none; }
a:hover { text-decoration: underline; }
"""

JS = """
function filterCity() {
  var v = document.getElementById('city-select').value;
  document.querySelectorAll('tr[data-city]').forEach(function (tr) {
    tr.style.display = (v === 'all' || tr.getAttribute('data-city') === v) ? '' : 'none';
  });
  document.querySelectorAll('.card[data-city]').forEach(function (c) {
    c.style.display = (v === 'all' || c.getAttribute('data-city') === v) ? '' : 'none';
  });
  document.querySelectorAll('.bar-row[data-city]').forEach(function (b) {
    b.style.display = (v === 'all' || b.getAttribute('data-city') === v) ? '' : 'none';
  });
}
"""

def build_html(vacancies, generated_at):
    _, cities_all = stats(vacancies)
    city_names = sorted(cities_all.keys(), key=lambda c: -cities_all[c]["n"])
    max_avg = max((c["total"] / c["cnt"] for c in cities_all.values() if c["cnt"]), default=0)

    cards, bars, options = [], [], ['<option value="all">Все города</option>']
    for c in city_names:
        st = cities_all[c]
        avg = st["total"] / st["cnt"] if st["cnt"] else 0
        w = round(avg / max_avg * 100, 1) if max_avg else 0
        cards.append(
            f'<div class="card" data-city="{html.escape(c)}">'
            f'<div class="city">{html.escape(c)}</div>'
            f'<div class="num">{st["n"]} вакансий</div>'
            f'<div class="avg">средняя: {fmt_rub(round(avg)) if st["cnt"] else "—"}</div></div>')
        bars.append(
            f'<div class="bar-row" data-city="{html.escape(c)}">'
            f'<div class="bar-name">{html.escape(c)}</div>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{w}%"></div></div>'
            f'<div class="bar-val">{fmt_rub(round(avg)) if st["cnt"] else "—"} · {st["n"]} вакансий</div></div>')
        options.append(f'<option value="{html.escape(c)}">{html.escape(c)}</option>')

    rows = []
    for v in vacancies:
        link = (f'<a href="{html.escape(v["url"], True)}" target="_blank">Работа России ↗</a>'
                if v["url"] else "—")
        rows.append(
            f'<tr data-city="{html.escape(v["city"])}">'
            f'<td>{html.escape(v["title"])}</td>'
            f'<td>{html.escape(v["employer"])}</td>'
            f'<td>{html.escape(v["city"])}</td>'
            f'<td>{salary_label(v)}</td>'
            f'<td>{link}</td></tr>')

    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Вакансии «аналитик» — дашборд</title>
<style>{CSS}</style>
</head>
<body>
<h1>Вакансии «аналитик»</h1>
<div class="meta">Источник: портал «Работа России» · обновлено: {generated_at}</div>
<div class="cards">{''.join(cards)}</div>
<div class="chart"><h2>Средняя зарплата по городам</h2>{''.join(bars) or '<div class="meta">Нет данных для графика</div>'}</div>
<div class="toolbar">
  <select id="city-select" onchange="filterCity()">{''.join(options)}</select>
</div>
<table>
<tr><th>Вакансия</th><th>Работодатель</th><th>Город</th><th>Зарплата</th><th>Источник</th></tr>
{''.join(rows) or '<tr><td colspan="5">Нет данных — запустите сбор: run.bat</td></tr>'}
</table>
<script>{JS}</script>
</body>
</html>"""

def main():
    vacancies = load_vacancies()
    if not vacancies:
        print("vacancies.csv пуст или отсутствует — старый дашборд сохранён.")
        return 1
    from datetime import datetime
    generated_at = datetime.now().strftime("%d.%m.%Y %H:%M")
    html_text = build_html(vacancies, generated_at)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(html_text)
    print(f"Дашборд собран: {OUT_PATH} ({len(vacancies)} вакансий)")
    return 0

if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""
build_dashboard.py — сборка dashboard.html из vacancies.csv.

Дашборд вакансий «аналитик» по данным портала «Работа России»
(trudvsem.ru). Тёмная тема, карточки статистики по городам,
таблица вакансий со ссылками на первоисточник.

Защита от пустого CSV: если данных нет или файл не читается,
старый дашборд НЕ перезаписывается — выводится подсказка.
"""

import csv
import html
import os
import statistics
import sys

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(_SCRIPT_DIR, "vacancies.csv")
HTML_FILE = os.path.join(_SCRIPT_DIR, "dashboard.html")

CITIES = ["Москва", "Санкт-Петербург", "Самара", "Самара (область)"]


def read_rows():
    if not os.path.exists(CSV_FILE):
        return []
    rows = []
    try:
        with open(CSV_FILE, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for r in reader:
                rows.append(r)
    except Exception as e:
        print("Не удалось прочитать vacancies.csv: {}".format(str(e).split("\n")[0]))
        return []
    return rows


def to_int(x):
    try:
        return int(float(str(x).strip()))
    except (ValueError, TypeError):
        return None


def mid_salary(row):
    lo = to_int(row.get("salary_from"))
    hi = to_int(row.get("salary_to"))
    if lo and hi:
        return (lo + hi) // 2
    return lo or hi


def fmt_money(x):
    if x is None:
        return "—"
    return "{:,}".format(x).replace(",", " ") + " ₽"


def esc(s):
    return html.escape(str(s or ""))


def build_city_cards(rows):
    cards = []
    for city in CITIES:
        city_rows = [r for r in rows if r.get("city") == city]
        if not city_rows:
            continue
        mids = [m for m in (mid_salary(r) for r in city_rows) if m]
        avg = int(statistics.mean(mids)) if mids else None
        cards.append((city, len(city_rows), avg))
    if not cards:
        return ""
    items = []
    for city, n, avg in cards:
        items.append(
            '<div class="card">'
            '<div class="card-city">{}</div>'
            '<div class="card-count">{} вакансий</div>'
            '<div class="card-avg">средняя: {}</div>'
            "</div>".format(esc(city), n, fmt_money(avg))
        )
    return '<div class="cards">{}</div>'.format("".join(items))


def build_table(rows):
    if not rows:
        return '<p class="empty">Вакансий нет.</p>'
    trs = []
    for r in rows:
        title = esc(r.get("title"))
        employer = esc(r.get("employer")) or "—"
        city = esc(r.get("city"))
        lo = to_int(r.get("salary_from"))
        hi = to_int(r.get("salary_to"))
        url = esc(r.get("url"))
        if lo and hi:
            salary = ('<span class="from">{} ₽</span> '
                      '<span class="to">{} ₽</span>'.format(
                          "{:,}".format(lo).replace(",", " "),
                          "{:,}".format(hi).replace(",", " ")))
        elif lo or hi:
            v = "{:,}".format(lo or hi).replace(",", " ")
            salary = '<span class="from">{} ₽</span>'.format(v)
        else:
            salary = "—"
        link = ('<a href="{}" target="_blank">Работа России ↗</a>'
                .format(url) if url else "—")
        trs.append(
            "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>"
            .format(title, employer, city, salary, link)
        )
    return (
        "<table>"
        "<thead><tr><th>Вакансия</th><th>Работодатель</th><th>Город</th>"
        "<th>Зарплата</th><th>Источник</th></tr></thead>"
        "<tbody>{}</tbody></table>".format("".join(trs))
    )


TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Вакансии «аналитик» — Работа России</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ margin: 0; padding: 24px; background: #14161a; color: #e8eaf0;
         font: 15px/1.5 "Segoe UI", Arial, sans-serif; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  .subtitle {{ color: #9aa3b2; margin: 0 0 20px; font-size: 13px; }}
  .cards {{ display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 24px; }}
  .card {{ background: #1d2129; border: 1px solid #2b303c; border-radius: 10px;
           padding: 12px 18px; min-width: 160px; }}
  .card-city {{ font-size: 13px; color: #9aa3b2; }}
  .card-count {{ font-size: 20px; font-weight: 600; margin: 2px 0; }}
  .card-avg {{ font-size: 13px; color: #9aa3b2; }}
  table {{ border-collapse: collapse; width: 100%; background: #181b21;
           border-radius: 10px; overflow: hidden; }}
  th, td {{ text-align: left; padding: 10px 14px; border-bottom: 1px solid #262b36; }}
  th {{ color: #9aa3b2; font-weight: 600; font-size: 13px; }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: #1f242e; }}
  .from {{ color: #6fe0a0; font-variant-numeric: tabular-nums; }}
  .to {{ color: #ff8fa3; font-variant-numeric: tabular-nums; }}
  a {{ color: #6aa6ff; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .empty {{ color: #9aa3b2; }}
</style>
</head>
<body>
<h1>Вакансии «аналитик»</h1>
<p class="subtitle">Источник: портал «Работа России» · обновлено: {updated}</p>
{cards}
{table}
</body>
</html>
"""


def main():
    rows = read_rows()
    if not rows:
        print("vacancies.csv пуст или отсутствует — дашборд НЕ пересобран,")
        print("старый файл сохранён. Сначала запусти parser_trudvsem.py")
        print("(двойной клик по run.bat делает всё по порядку).")
        raise SystemExit(1)

    from datetime import datetime
    updated = datetime.now().strftime("%d.%m.%Y %H:%M")

    html_text = TEMPLATE.format(
        updated=esc(updated),
        cards=build_city_cards(rows),
        table=build_table(rows),
    )
    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(html_text)

    mids = [m for m in (mid_salary(r) for r in rows) if m]
    print("Дашборд собран: {}".format(HTML_FILE))
    print("Вакансий: {}".format(len(rows)))
    if mids:
        print("Средняя зарплата по выборке: {}".format(fmt_money(int(statistics.mean(mids)))))


if __name__ == "__main__":
    main()

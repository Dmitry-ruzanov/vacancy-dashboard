import json
import os
import sys
import time
import webbrowser
from datetime import datetime

import requests

# --- НАСТРОЙКИ ---
API_URL = "https://api.hh.ru/vacancies"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/120.0.0.0 Safari/537.36"),
    "Accept": "application/json",
}

AREA = 1              # 1 — Москва. ID других городов: https://api.hh.ru/areas
AREA_NAMES = {1: "Москва", 2: "Санкт-Петербург"}
AREA_NAME = AREA_NAMES.get(AREA, f"регион {AREA}")

TEXT_QUERY = "аналитик"
PER_PAGE = 100
MAX_PAGES = 5
PAUSE = 1.0           # пауза между страницами, бережём лимиты API

EXCLUDE_KEYWORDS = (
    "системный", "бизнес", "hr", "финансовый", "аудит", "кредитный", "ревизор",
)

# Специализации: (название, ключевые слова из названия вакансии)
# Порядок важен — проверяется сверху вниз, первое совпадение выигрывает.
SPECIALIZATIONS = (
    ("Аналитик данных / Data Analyst", (
        "аналитик данных", "data analyst", "data-аналитик",
        "data аналитик", "дата аналитик",
    )),
    ("BI-аналитик", ("bi-аналитик", "bi аналитик")),
    ("Продуктовый аналитик", ("продуктовый аналитик", "product analyst")),
    ("Веб-аналитик / маркетинг", (
        "веб-аналитик", "веб аналитик", "web-аналитик", "web аналитик",
        "маркетинговый аналитик", "аналитик маркетинга",
        "аналитик интернет-маркетинга", "маркетолог-аналитик", "маркетолог аналитик",
    )),
    ("Товарный аналитик", ("товарный аналитик",)),
    ("Аналитик продаж", ("аналитик продаж",)),
)


def classify(title):
    """Возвращает специализацию по названию вакансии или None."""
    t = title.lower()
    if any(k in t for k in EXCLUDE_KEYWORDS):
        return None
    for name, keys in SPECIALIZATIONS:
        if any(k in t for k in keys):
            return name
    if "аналитик" in t:
        return "Другие аналитики"
    return None


def salary_mid(s):
    # В статистике учитываем только рубли, чтобы USD/EUR не ломали среднюю
    if not s or s.get("currency") != "RUR":
        return None
    lo, hi = s.get("from"), s.get("to")
    if lo and hi:
        return (lo + hi) / 2
    if lo:
        return float(lo)
    if hi:
        return float(hi)
    return None


def salary_text(s):
    if not s:
        return ""
    lo, hi = s.get("from"), s.get("to")
    cur = "₽" if s.get("currency", "RUR") == "RUR" else s.get("currency", "RUR")
    if lo and hi:
        return f"от {int(lo):,} до {int(hi):,} {cur}".replace(",", " ")
    if lo:
        return f"от {int(lo):,} {cur}".replace(",", " ")
    if hi:
        return f"до {int(hi):,} {cur}".replace(",", " ")
    return ""


def fetch_page(page):
    params = {"text": TEXT_QUERY, "area": AREA,
              "per_page": PER_PAGE, "page": page, "search_field": "name"}
    try:
        r = requests.get(API_URL, params=params, headers=HEADERS, timeout=30)
        if r.status_code == 403:
            return "forbidden", None
        if r.status_code != 200:
            print(f"API вернул статус {r.status_code} на странице {page + 1}.")
            return "error", None
        return "ok", r.json()
    except requests.RequestException as e:
        print(f"Ошибка сети на странице {page + 1}: {e}")
        return "error", None


# ---------- 1. Сбор через API ----------
print("Собираю вакансии через API hh.ru...")
vacancies = []
blocked = False

for page in range(MAX_PAGES):
    status, data = fetch_page(page)
    if status == "forbidden":
        blocked = True
        break
    if status == "error" or not data:
        break
    items = data.get("items", [])
    if not items:
        break
    for it in items:
        spec = classify(it.get("name", ""))
        if not spec:
            continue
        vacancies.append({
            "title": it.get("name", ""),
            "spec": spec,
            "url": it.get("alternate_url", ""),
            "salary_text": salary_text(it.get("salary")),
            "salary": salary_mid(it.get("salary")),
        })
    print(f"Страница {page + 1}: целевых аналитиков всего {len(vacancies)}.")
    time.sleep(PAUSE)

if blocked:
    print("\nhh.ru вернул 403 — доступ временно ограничен.")
    print("Подожди 30–60 минут, ничего не запуская, и попробуй снова.")
    sys.exit(0)

print(f"Итого целевых аналитиков: {len(vacancies)}")
if not vacancies:
    print("Вакансий не найдено — дашборд не строим.")
    sys.exit(0)

# ---------- 2. Статистика ----------
with_sal = [v["salary"] for v in vacancies if v["salary"]]
avg_salary = int(sum(with_sal) / len(with_sal)) if with_sal else 0
median_salary = int(sorted(with_sal)[len(with_sal) // 2]) if with_sal else 0

spec_names = [name for name, _ in SPECIALIZATIONS] + ["Другие аналитики"]
spec_rows = ""
for name in spec_names:
    group = [v for v in vacancies if v["spec"] == name]
    sal = [v["salary"] for v in group if v["salary"]]
    if not group:
        continue
    if sal:
        avg = int(sum(sal) / len(sal))
        med = int(sorted(sal)[len(sal) // 2])
        mn, mx = int(min(sal)), int(max(sal))
        sal_str = f"{int(avg):,} ₽".replace(",", " ")
        med_str = f"{int(med):,} ₽".replace(",", " ")
        range_str = f"{mn // 1000}–{mx // 1000} тыс. ₽"
    else:
        sal_str, med_str, range_str = "—", "—", "—"
    spec_rows += (f"<tr><td>{name}</td><td><b>{len(group)}</b></td>"
                  f"<td>{sal_str}</td><td>{med_str}</td><td>{range_str}</td></tr>")

bins = [(0, 100), (100, 150), (150, 200), (200, 250), (250, 300), (300, 10**9)]
bin_labels = ["<100", "100–150", "150–200", "200–250", "250–300", "300+"]
bin_counts = [sum(1 for s in with_sal if lo <= s < hi) for lo, hi in bins]

now = datetime.now().strftime("%d.%m.%Y %H:%M")

# ---------- 3. Дашборд ----------
def bar_chart(pairs, color):
    mx = max((c for _, c in pairs), default=0)
    if not pairs or mx == 0:
        return "<p class='note'>Пока нет данных.</p>"
    out = ""
    for name, cnt in pairs:
        w = round(cnt / mx * 100)
        out += (f"<div class='bar-row'><div class='bar-name'>{name}</div>"
                f"<div class='bar-track'><div class='bar-fill' "
                f"style='width:{w}%;background:{color}'></div></div>"
                f"<div class='bar-val'>{cnt}</div></div>")
    return out

sal_chart = bar_chart(list(zip(bin_labels, bin_counts)), "#27ae60")

rows = ""
for v in vacancies[:30]:
    sal = v["salary_text"] if v["salary_text"] else "Не указана"
    rows += (f'<tr><td><a href="{v["url"]}" target="_blank">{v["title"][:70]}</a></td>'
             f'<td>{v["spec"]}</td><td class="salary">{sal}</td></tr>')

html = f"""
<!DOCTYPE html>
<html lang="ru"><head><meta charset="UTF-8">
<title>Аналитики — специализации, количество, зарплаты</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; padding: 20px; background: #f4f6f8; color: #333; }}
  h1 {{ color: #2c3e50; border-bottom: 3px solid #3498db; display: inline-block; padding-bottom: 5px; }}
  h3 {{ color: #2c3e50; }}
  .stats {{ display: flex; gap: 20px; margin: 20px 0; flex-wrap: wrap; }}
  .card {{ background: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); flex: 1; min-width: 200px; text-align: center; }}
  .value {{ font-size: 32px; font-weight: bold; color: #2980b9; margin: 10px 0; }}
  .label {{ color: #7f8c8d; font-size: 14px; text-transform: uppercase; letter-spacing: 1px; }}
  .block {{ background: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin-bottom: 20px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
  th, td {{ text-align: left; padding: 10px; border-bottom: 1px solid #eee; }}
  th {{ background-color: #ecf0f1; color: #2c3e50; }}
  a {{ color: #2980b9; text-decoration: none; }}
  .salary {{ font-weight: bold; color: #27ae60; white-space: nowrap; }}
  .note {{ color: #7f8c8d; font-size: 12px; }}
  .bar-row {{ display: flex; align-items: center; margin: 6px 0; }}
  .bar-name {{ width: 120px; font-size: 14px; padding-right: 10px; }}
  .bar-track {{ flex: 1; background: #ecf0f1; border-radius: 4px; height: 22px; }}
  .bar-fill {{ height: 22px; border-radius: 4px; }}
  .bar-val {{ width: 50px; text-align: right; font-size: 13px; font-weight: bold; }}
</style></head><body>
  <h1>Аналитики — специализации, количество, зарплаты ({AREA_NAME})</h1>
  <p class="note">API hh.ru · обновлено {now}</p>
  <div class="stats">
    <div class="card"><div class="label">Всего вакансий</div><div class="value">{len(vacancies)}</div></div>
    <div class="card"><div class="label">С указанной зарплатой</div><div class="value">{len(with_sal)}</div></div>
    <div class="card"><div class="label">Средняя зарплата</div><div class="value salary">{avg_salary:,} ₽</div></div>
    <div class="card"><div class="label">Медиана зарплаты</div><div class="value salary">{median_salary:,} ₽</div></div>
  </div>
  <div class="block"><h3>Разбивка по специализациям</h3>
    <table>
      <tr><th>Специализация</th><th>Вакансий</th><th>Средняя ЗП</th><th>Медиана</th><th>Диапазон</th></tr>
      {spec_rows}
    </table>
  </div>
  <div class="block"><h3>Распределение зарплат, тыс. ₽</h3>{sal_chart}</div>
  <div class="block"><h3>Вакансии (первые 30)</h3>
    <table><tr><th>Вакансия</th><th>Специализация</th><th>Зарплата</th></tr>{rows}</table></div>
</body></html>"""

with open("hh_dashboard.html", "w", encoding="utf-8") as f:
    f.write(html)

with open("vacancies.json", "w", encoding="utf-8") as f:
    json.dump(vacancies, f, ensure_ascii=False, indent=2)

print("Готово! Открываю дашборд в браузере...")
webbrowser.open("file://" + os.path.abspath("hh_dashboard.html"))
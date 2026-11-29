# -*- coding: utf-8 -*-
"""
parser_trudvsem.py — сбор вакансий с портала «Работа России»
(trudvsem.ru), открытый API opendata.trudvsem.ru.

Версия 4 — жёсткая фильтрация по НАЗВАНИЮ вакансии:
- вакансия обязана содержать слово «аналитик» в названии
  (описания больше не участвуют — уходит мусор вроде бухгалтеров);
- исключения: системный/финансовый аналитик, 1С (все варианты написания);
- бережный режим сохранён: 3 запроса в типичном прогоне, потолок 12;
- ошибка страницы = «данные кончились», собранное сохраняется.
"""

import csv
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://opendata.trudvsem.ru/api/v1"
USER_AGENT = "VacancyDashboard/1.0 (personal analytics; ruzanovd434@gmail.com)"

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(_SCRIPT_DIR, "vacancies.csv")

QUERY = "аналитик"

# Вакансия проходит, только если это слово есть В НАЗВАНИИ
KEYWORD = "аналитик"

# И исключения по названию: всё это нам не подходит
EXCLUDES = [
    "системный аналитик",
    "финансовый аналитик",
    "1c", "1с", "1-с", "1-c",   # 1С: слитно, через дефис, латиницей и кириллицей
]

CITIES = [
    ("Москва", "77", True),
    ("Санкт-Петербург", "78", True),
    ("Самара", "63", False),
]

LIMIT = 100
MAX_PAGES = 1          # одна страница на город: 100 вакансий достаточно
PAUSE = 3.0            # вежливая пауза между запросами
TIMEOUT = 60
REQUEST_BUDGET = 12    # жёсткий потолок запросов за весь прогон

_requests_made = 0


class BudgetExhausted(Exception):
    pass


def budget_left():
    return REQUEST_BUDGET - _requests_made


def http_get(url):
    """GET с экономным бюджетом. Возвращает (данные, причина_ошибки).
    Повторы — только при сбоях сети; 403/404/500 не повторяются."""
    global _requests_made
    err = None
    for attempt in range(3):
        if _requests_made >= REQUEST_BUDGET:
            raise BudgetExhausted(
                "Бюджет запросов исчерпан ({} из {}).".format(_requests_made, REQUEST_BUDGET))
        _requests_made += 1
        print("  запрос {} из максимума {}: отправляю...".format(_requests_made, REQUEST_BUDGET))
        req = urllib.request.Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            time.sleep(PAUSE)
            return data, None
        except urllib.error.HTTPError as e:
            err = "HTTP {}: {}".format(e.code, e.reason)
            if e.code in (403, 404, 500):
                return None, err  # повтор не спасёт — не долбим
            time.sleep(5 + attempt * 5)
        except Exception as e:
            err = str(e)
            time.sleep(5 + attempt * 5)
    return None, err


def vacancies_from(data):
    results = (data or {}).get("results") or {}
    return results.get("vacancies") or []


def extract_vacancy(rec):
    return rec.get("vacancy") or rec or {}


def to_num(x):
    if x is None:
        return None
    s = str(x).replace(" ", "").replace("\xa0", "").strip()
    if not s:
        return None
    try:
        return int(round(float(s)))
    except ValueError:
        return None


def extract_salary(vac):
    sf = to_num(vac.get("salary_min"))
    st = to_num(vac.get("salary_max"))
    if sf is None and st is None:
        sal = vac.get("salary")
        if isinstance(sal, dict):
            sf = to_num(sal.get("min"))
            st = to_num(sal.get("max"))
        elif isinstance(sal, str) and sal.strip():
            nums = [int(re.sub(r"[\s\xa0]", "", n)) for n in re.findall(r"\d[\d\s\xa0]*", sal)]
            if len(nums) == 1:
                sf = nums[0]
            elif len(nums) >= 2:
                sf, st = nums[0], nums[1]
    return sf, st


def region_name(vac):
    r = vac.get("region") or {}
    if isinstance(r, dict):
        return r.get("name") or ""
    return str(r or "")


def row_from(vac, city):
    sf, st = extract_salary(vac)
    emp = (vac.get("company") or {}).get("name") or ""
    return {
        "title": (vac.get("job-name") or vac.get("name") or "").strip(),
        "employer": emp,
        "city": city,
        "salary_from": sf if sf is not None else "",
        "salary_to": st if st is not None else "",
        "url": vac.get("vac_url") or "",
    }


def acceptable(name):
    """Только название решает: должно быть слово «аналитик» —
    и ничего из списка исключений."""
    low = (name or "").lower()
    if KEYWORD not in low:
        return False
    return not any(ex in low for ex in EXCLUDES)


def process_records(recs, city, federal):
    """Фильтрует позиции. Возвращает (строки, счётчик области,
    без зарплаты, без слова «аналитик» в названии, исключённые)."""
    rows, scope_rows, no_salary, no_keyword, excluded = [], 0, 0, 0, 0
    for rec in recs:
        vac = extract_vacancy(rec)
        name = (vac.get("job-name") or vac.get("name") or "").strip()
        if not name:
            no_keyword += 1
            continue
        low = name.lower()
        if KEYWORD not in low:
            no_keyword += 1
            continue
        if any(ex in low for ex in EXCLUDES):
            excluded += 1
            continue
        sf, st = extract_salary(vac)
        if sf is None and st is None:
            no_salary += 1
            continue
        label = city
        if not federal:
            rn = region_name(vac).lower()
            if "самара" in rn:
                label = city
            else:
                label = city + " (область)"
                scope_rows += 1
        rows.append(row_from(vac, label))
    return rows, scope_rows, no_salary, no_keyword, excluded


def collect_region(city, code, federal):
    rows = []
    for page in range(MAX_PAGES):
        url = BASE + "/vacancies/region/" + code + "?" + urllib.parse.urlencode({
            "text": QUERY, "limit": LIMIT, "offset": page * LIMIT,
        })
        data, err = http_get(url)
        if data is None:
            if rows:
                print("  запрос не удался ({}), но собранное сохраняю.".format(err))
            else:
                print("  запрос не удался: {}.".format(err))
            break
        recs = vacancies_from(data)
        if not recs:
            print("  портал вернул пустой список.")
            break
        page_rows, sc, no_sal, no_kw, excl = process_records(recs, city, federal)
        rows.extend(page_rows)
        print("  получено позиций: {}".format(len(recs)))
        print("  отобрано с зарплатой: {}".format(len(page_rows)))
        print("  отсечено: без слова «аналитик» в названии — {},"
              " по списку исключений — {}, без зарплаты — {}".format(no_kw, excl, no_sal))
        if len(recs) < LIMIT:
            break
    return rows


def collect_global():
    buckets = {}
    for city, _, _ in CITIES:
        buckets[city] = []
        buckets[city + " (область)"] = []
    for page in range(MAX_PAGES):
        url = BASE + "/vacancies?" + urllib.parse.urlencode({
            "text": QUERY, "limit": LIMIT, "offset": page * LIMIT,
        })
        data, err = http_get(url)
        if data is None:
            print("  общий поиск: {} — останавливаюсь.".format(err))
            break
        recs = vacancies_from(data)
        if not recs:
            break
        for rec in recs:
            vac = extract_vacancy(rec)
            name = (vac.get("job-name") or vac.get("name") or "").strip()
            if not acceptable(name):
                continue
            sf, st = extract_salary(vac)
            if sf is None and st is None:
                continue
            rn = region_name(vac).lower()
            if "москва" in rn:
                buckets["Москва"].append(row_from(vac, "Москва"))
            elif "санкт-петербург" in rn:
                buckets["Санкт-Петербург"].append(row_from(vac, "Санкт-Петербург"))
            elif "самара" in rn and "самарская" not in rn:
                buckets["Самара"].append(row_from(vac, "Самара"))
            elif "самарская" in rn:
                buckets["Самара (область)"].append(row_from(vac, "Самара (область)"))
        if len(recs) < LIMIT:
            break
    return buckets


def save(rows):
    fields = ["title", "employer", "city", "salary_from", "salary_to", "url"]
    with open(CSV_FILE, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def wait_for_network(max_wait=90):
    """Ждём, пока сеть поднимется. Полезно при автозапуске после
    перезагрузки: интернет может включиться позже, чем стартует скрипт,
    и тогда первый город (Москва) не успевает собраться."""
    test_url = BASE + "/vacancies?" + urllib.parse.urlencode({"text": QUERY, "limit": 1})
    waited = 0
    while True:
        req = urllib.request.Request(test_url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=10):
                if waited:
                    print("  сеть поднялась (прошло {} с), продолжаю.".format(waited))
                else:
                    print("  сеть уже работает, продолжаю.")
                return
        except urllib.error.HTTPError:
            # сервер доступен и отвечает — значит, сеть есть
            print("  сеть поднялась (сервер отвечает), продолжаю.")
            return
        except Exception as e:
            if waited >= max_wait:
                print("  сеть так и не поднялась за {} с — работаю как есть.".format(max_wait))
                return
            print("  сеть ещё не готова ({}), жду 5 секунд...".format(str(e).split("\n")[0]))
            time.sleep(5)
            waited += 5



def main():
    print("== Парсер вакансий «Работа России» (trudvsem, открытый API) ==")
    print("Фильтр: слово «аналитик» обязательно в НАЗВАНИИ вакансии.")
    print("Бережный режим: до 4 запросов за прогон, потолок — {}.".format(REQUEST_BUDGET))
    wait_for_network()
    rows = []
    for city, code, federal in CITIES:
        print("Парсим: {}".format(city))
        try:
            region_rows = collect_region(city, code, federal)
        except BudgetExhausted as e:
            print("  {}".format(e))
            break
        except Exception as e:
            print("  сбой на регионе: {}".format(str(e).split("\n")[0]))
            region_rows = []
        rows.extend(region_rows)
        print("  итог: {} вакансий".format(len(region_rows)))
        if rows:
            save(rows)
            print("  промежуточно сохранено в vacancies.csv: {}".format(len(rows)))

    if not rows:
        print()
        print("Региональный поиск пуст — пробую один общий поиск по России...")
        try:
            buckets = collect_global()
        except BudgetExhausted as e:
            print("  {}".format(e))
            buckets = {}
        except Exception as e:
            print("  сбой общего поиска: {}".format(str(e).split("\n")[0]))
            buckets = {}
        for k in sorted(buckets):
            if buckets[k]:
                print("  {}: {} вакансий".format(k, len(buckets[k])))
                rows.extend(buckets[k])

    if not rows:
        print()
        print("Вакансии не найдены. Присылай вывод консоли целиком —")
        print("посмотрю структуру данных портала.")
        return
    save(rows)
    with_salary = sum(1 for r in rows if r["salary_from"] or r["salary_to"])
    print()
    print("Готово: vacancies.csv, всего вакансий — {} (с зарплатой: {})".format(len(rows), with_salary))
    print("Израсходовано запросов: {} из бюджета {}.".format(_requests_made, REQUEST_BUDGET))
    print("Теперь запусти: py build_dashboard.py")
    print("и открой dashboard.html")


if __name__ == "__main__":
    main()

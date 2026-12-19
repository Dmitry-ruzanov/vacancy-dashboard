
"""
Парсер вакансий HH.ru через официальный API (без токенов и регистрации).
Города: Москва + Санкт-Петербург. Выход: vacancies.csv.

Запуск:  pip install requests pandas && python hh_parser.py
"""
import re
import time

import pandas as pd
import requests

API_URL = "https://api.hh.ru/vacancies"
DETAIL_URL = "https://api.hh.ru/vacancies/{}"
HEADERS = {"User-Agent": "hh-data-analyst-research/1.0 (python-requests)"}

SEARCH_TEXT = "Аналитик данных"
AREAS = {1: "Москва", 2: "Санкт-Петербург"}
PERIOD = 30          # глубина выборки, дней
MAX_DETAILS = 300    # сколько карточек запросить ради точных key_skills
PAUSE = 0.35         # пауза между запросами, сек

# Резервный подсчёт навыков по тексту требования (для вакансий без карточки)
SKILL_PATTERNS = {
    "SQL": r"\bsql\b",
    "Python": r"python|питон",
    "Excel": r"excel",
    "Power BI": r"power\s?bi",
    "Tableau": r"tableau",
    "A/B-тесты": r"a/?b\s?(тест|test)",
    "Pandas": r"pandas",
    "DataLens": r"datalens",
    "ClickHouse": r"clickhouse",
    "Git": r"\bgit\b",
    "ETL": r"\betl\b",
    "Статистика": r"статистик",
    "Дашборды": r"дашборд|dashboard",
}


def salary_net(sal: dict | None):
    """Приводит вилку к netto: середина вилки или единственная граница,
    с поправкой на НДФЛ, если указана сумма 'до вычета налога'."""
    if not sal:
        return None
    k = 0.87 if sal.get("gross") else 1.0
    lo, hi = sal.get("from"), sal.get("to")
    if lo and hi:
        return round((lo + hi) / 2 * k)
    if lo:
        return round(lo * k)
    if hi:
        return round(hi * k)
    return None


def clean_html(text: str | None) -> str:
    return re.sub(r"<[^>]+>", " ", text or "").replace("&quot;", '"').strip()


def fetch_area(area_id: int, area_name: str) -> list[dict]:
    """Постранично выкачивает выдачу одного города (макс. 20 страниц по 100)."""
    rows, page = [], 0
    while True:
        params = {"text": SEARCH_TEXT, "area": area_id, "period": PERIOD,
                  "per_page": 100, "page": page}
        try:
            r = requests.get(API_URL, params=params, headers=HEADERS, timeout=15)
        except requests.RequestException:
            print("  сеть недоступна, повтор через 5 сек...")
            time.sleep(5)
            continue
        if r.status_code == 403:          # мягкий антифлуд
            print("  403: притормаживаю на 3 сек...")
            time.sleep(3)
            continue
        r.raise_for_status()
        data = r.json()
        for it in data.get("items", []):
            sal = it.get("salary") or {}
            rows.append({
                "id": it["id"],
                "name": it["name"],
                "employer_name": (it.get("employer") or {}).get("name", ""),
                "area_name": area_name,
                "published_at": (it.get("published_at") or "")[:10],
                "experience": (it.get("experience") or {}).get("name", ""),
                "salary_from": sal.get("from"),
                "salary_to": sal.get("to"),
                "gross": sal.get("gross"),
                "salary_net": salary_net(sal),
                "snippet_requirement": clean_html(
                    (it.get("snippet") or {}).get("requirement")),
                "alternate_url": it.get("alternate_url", ""),
            })
        pages = min(data.get("pages", 0), 20)
        if page >= pages - 1:
            break
        page += 1
        time.sleep(PAUSE)
    return rows


def fetch_skills(ids: list[str]) -> dict:
    """Точные key_skills из карточек вакансий (второй проход)."""
    out = {}
    for i, vid in enumerate(ids, 1):
        try:
            r = requests.get(DETAIL_URL.format(vid), headers=HEADERS, timeout=15)
            if r.status_code == 200:
                out[vid] = [s["name"] for s in r.json().get("key_skills", [])]
        except requests.RequestException:
            pass
        time.sleep(PAUSE)
        if i % 25 == 0:
            print(f"  карточки навыков: {i}/{len(ids)}")
    return out


def fallback_skills(text: str) -> list[str]:
    found = []
    for name, pat in SKILL_PATTERNS.items():
        if re.search(pat, text or "", re.I):
            found.append(name)
    return found


def main():
    all_rows = []
    for aid, aname in AREAS.items():
        print(f"Загружаю: {aname} ...")
        rows = fetch_area(aid, aname)
        print(f"  найдено вакансий: {len(rows)}")
        all_rows.extend(rows)

    df = pd.DataFrame(all_rows).drop_duplicates(subset="id")

    skills = fetch_skills(df["id"].head(MAX_DETAILS).tolist())

    def row_skills(row) -> str:
        if row.id in skills and skills[row.id]:
            return ";".join(skills[row.id])
        return ";".join(fallback_skills(row.snippet_requirement))

    df["key_skills"] = [row_skills(r) for r in df.itertuples()]

    df.to_csv("vacancies.csv", index=False)
    print(f"\nСохранено: vacancies.csv, {len(df)} строк")
    print(df.groupby("area_name")["salary_net"].agg(["count", "median"]).round(0))


if __name__ == "__main__":
    main()

import requests
import csv
from mock_data import MOCK_VACANCIES

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/120.0.0.0 Safari/537.36"),
    "Accept": "application/json",
}

USE_MOCK = True  # Поставь False, когда получишь токен от HH

# ---------- НАСТРОЙКИ ФИЛЬТРА ----------
# Ключевое слово для поиска по названию вакансии.
# Примеры: "Python", "аналитик", "тестирование". Пустая строка "" — показать все.
KEYWORD = ""

# Сортировка по зарплате: "desc" — от высокой к низкой,
# "asc" — от низкой к высокой, "" — не сортировать.
# Вакансии без зарплаты всегда оказываются в конце списка.
# Внимание: именно "desc", а не "desk"!
SORT_BY_SALARY = "desc"

# Фильтр по городу. Примеры: "Москва", "Самара".
# Пустая строка "" — показать все города.
CITY_FILTER = ""


def salary_str(salary):
    """
    Превращает словарь зарплаты в читаемую строку.
    Примеры:
      от 80000 до 120000 RUR
      до 60000 RUR
      не указана
    """
    if not salary:
        return "не указана"

    s_from = salary.get("from")
    s_to = salary.get("to")
    currency = salary.get("currency", "RUR")

    if s_from and s_to:
        return f"от {s_from} до {s_to} {currency}"
    elif s_from:
        return f"от {s_from} {currency}"
    elif s_to:
        return f"до {s_to} {currency}"
    else:
        return "не указана"


def salary_from(item):
    """Возвращает нижнюю границу зарплаты или None, если её нет."""
    sal = item.get("salary")
    if sal and sal.get("from") is not None:
        return sal["from"]
    return None


# ---------- Тест 1: справочник регионов ----------
print("=== Тест 1: справочник регионов ===")
try:
    r = requests.get("https://api.hh.ru/areas/1", headers=HEADERS, timeout=30)
    print("Статус:", r.status_code)
    print("Текст:", r.text[:300])
except requests.RequestException as e:
    print("Ошибка сети:", e)

print()

# ---------- Тест 2: поиск вакансий ----------
print("=== Тест 2: поиск вакансий ===")

if USE_MOCK:
    print(">>> ТЕСТОВЫЙ РЕЖИМ: беру фейковые данные из mock_data.py")
    data = MOCK_VACANCIES
else:
    params = {"text": KEYWORD or "аналитик", "area": 1, "per_page": 20}
    try:
        r = requests.get("https://api.hh.ru/vacancies",
                         params=params, headers=HEADERS, timeout=30)
        print("Статус:", r.status_code)
        print("Заголовки:", dict(r.headers))
        data = r.json()
    except requests.RequestException as e:
        print("Ошибка сети:", e)
        data = {"items": [], "found": 0}

# ---------- Фильтр по ключевому слову ----------
items = list(data.get("items", []))

if KEYWORD:
    before = len(items)
    items = [i for i in items if KEYWORD.lower() in i["name"].lower()]
    print(f'Фильтр по слову "{KEYWORD}": осталось {len(items)} из {before} вакансий')

# ---------- Фильтр по городу ----------
if CITY_FILTER:
    before = len(items)
    items = [i for i in items if CITY_FILTER.lower() in i["area"]["name"].lower()]
    print(f'Фильтр по городу "{CITY_FILTER}": осталось {len(items)} из {before} вакансий')

# ---------- Сортировка по зарплате ----------
if SORT_BY_SALARY in ("asc", "desc"):
    with_sal = [i for i in items if salary_from(i) is not None]
    without_sal = [i for i in items if salary_from(i) is None]
    with_sal.sort(key=salary_from, reverse=(SORT_BY_SALARY == "desc"))
    items = with_sal + without_sal

print("Найдено вакансий:", data.get("found", 0))

# ---------- Общий список вакансий ----------
print()
print("=== Список вакансий ===")
for item in items:
    sal_text = salary_str(item.get("salary"))
    print(f'- {item["name"]} | {item["employer"]["name"]} | '
          f'{item["area"]["name"]} | {sal_text}')

# ---------- Фильтр: только зарплата от 100 000 ----------
print()
print("=== Вакансии с зарплатой от 100 000 ===")

found_hot = False
for item in items:
    sal = item.get("salary")
    if sal and sal.get("from") and sal["from"] >= 100000:
        sal_text = salary_str(sal)
        print(f"🔥 {item['name']} — {sal_text} "
              f"({item['employer']['name']}, {item['area']['name']})")
        found_hot = True
if not found_hot:
    print("(нет вакансий с такой зарплатой)")

# ---------- Подсчёт средней зарплаты (по нижней границе) ----------
print()
print("=== Подсчёт средней зарплаты ===")

total_salary = 0
count = 0

for item in items:
    frm = salary_from(item)
    if frm is not None:
        total_salary += frm
        count += 1

if count > 0:
    avg_salary = total_salary / count
    print(f"Средняя зарплата (по нижней границе): {avg_salary:,.2f} RUR")
else:
    print("Нет вакансий с указанной зарплатой.")

# ---------- Группировка по городам ----------
print()
print("=== Вакансии по городам ===")

city_stats = {}

for item in items:
    city = item["area"]["name"]
    sal_text = salary_str(item.get("salary"))

    if city not in city_stats:
        city_stats[city] = {
            "count_all": 0,
            "count_with_salary": 0,
            "total_salary": 0,
            "vacancies": []  # кортежи (название, компания, строка_зарплаты)
        }

    city_stats[city]["count_all"] += 1
    city_stats[city]["vacancies"].append(
        (item["name"], item["employer"]["name"], sal_text)
    )

    frm = salary_from(item)
    if frm is not None:
        city_stats[city]["count_with_salary"] += 1
        city_stats[city]["total_salary"] += frm

for city, stats in city_stats.items():
    if stats["count_with_salary"] > 0:
        avg = stats["total_salary"] / stats["count_with_salary"]
        print(f"{city}: {stats['count_all']} вакансий, средняя зарплата: {avg:,.2f} RUR")
    else:
        print(f"{city}: {stats['count_all']} вакансий, зарплата не указана ни в одной")

    for name, company, sal_text in stats["vacancies"]:
        print(f"   - {name} | {company} | {sal_text}")
    print()  # Пустая строка между городами

# ---------- Сохранение вакансий в CSV ----------
print()
print("=== Сохранение в CSV ===")

with open("vacancies.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f, delimiter=";")
    writer.writerow(["Название", "Компания", "Город",
                     "Зарплата от", "Зарплата до", "Валюта"])
    for item in items:
        sal = item.get("salary") or {}
        writer.writerow([
            item["name"],
            item["employer"]["name"],
            item["area"]["name"],
            sal.get("from", ""),
            sal.get("to", ""),
            sal.get("currency", ""),
        ])

print("Сохранено в vacancies.csv")

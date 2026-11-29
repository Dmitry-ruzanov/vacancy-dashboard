# -*- coding: utf-8 -*-
"""
parser_hh.py — сбор вакансий с hh.ru (официальный API).
Результат: vacancies.csv рядом со скриптом (сохраняется после каждого города).
При 403 ждёт и повторяет, не падает. Анонимный доступ с апреля 2026 закрыт.
"""

import csv
import getpass
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

BASE = "https://api.hh.ru"
AUTH_URL = "https://hh.ru/oauth/authorize"
TOKEN_URL = "https://hh.ru/oauth/token"
REDIRECT_URI = "https://localhost"
USER_AGENT = "Vacancy Dashboard for personal analytics; ruzanov@mail.ru"

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(_SCRIPT_DIR, "hh_token.txt")
CSV_FILE = os.path.join(_SCRIPT_DIR, "vacancies.csv")

CITIES = ["Москва", "Санкт-Петербург", "Самара"]
FALLBACK_AREA_IDS = {"Москва": "1", "Санкт-Петербург": "2"}

QUERY = "аналитик"
EXCLUDES = ["системный аналитик", "финансовый аналитик", "1c", "1с"]

PER_PAGE = 50
MAX_PAGES = 1  # по одной странице на город, чтобы не упираться в лимиты

PAGE_PAUSE = 5.0
CITY_PAUSE = 5.0
WAIT_403 = [60, 180, 300]


class AuthError(Exception):
    pass


def http_post_token(data):
    req = urllib.request.Request(
        TOKEN_URL,
        data=urllib.parse.urlencode(data).encode("utf-8"),
        headers={"User-Agent": USER_AGENT,
                 "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")[:200]
        except Exception:
            pass
        raise AuthError("HTTP {} {} {}".format(e.code, e.reason, body))
    except Exception as e:
        raise AuthError(str(e))


def _error_body(e):
    try:
        data = json.loads(e.read().decode("utf-8", "replace"))
        errs = data.get("errors") or []
        if errs:
            return errs[0].get("type", "")
    except Exception:
        pass
    return ""


def http_get(path, token=None):
    url = path if path.startswith("http") else BASE + path
    last_err = None
    tries_403 = 0
    for attempt in range(5):
        req = urllib.request.Request(url, headers={
            "User-Agent": USER_AGENT,
            "HH-User-Agent": USER_AGENT,
            "Accept": "application/json",
        })
        if token:
            req.add_header("Authorization", "Bearer " + token)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise RuntimeError("401 Unauthorized: токен не принят.")
            if e.code == 403:
                if tries_403 < len(WAIT_403):
                    wait = WAIT_403[tries_403]
                    tries_403 += 1
                    print("  403 от hh.ru. Жду {} сек и повторяю (попытка {}/3)...".format(wait, tries_403))
                    time.sleep(wait)
                    continue
                raise RuntimeError("403 Forbidden от hh.ru: не проходит даже после пауз.")
            last_err = "HTTP Error {}: {}".format(e.code, e.reason)
            time.sleep(2 + attempt * 2)
        except Exception as e:
            last_err = str(e)
            time.sleep(2 + attempt * 2)
    raise RuntimeError("Запрос не удался после 5 попыток: " + str(last_err))


def extract_code(text):
    text = (text or "").strip()
    if not text:
        return None
    if "error=" in text and "code=" not in text:
        return None
    if "code=" in text:
        try:
            q = urllib.parse.urlparse(text)
            params = urllib.parse.parse_qs(q.query)
            vals = params.get("code")
            if vals:
                return vals[0].strip()
        except Exception:
            pass
        idx = text.find("code=")
        tail = text[idx + 5:]
        return tail.split("&")[0].strip()
    if "://" in text or " " in text:
        return None
    return text


def read_credentials():
    cid = input("Client ID: ").strip()
    secret = getpass.getpass("Client Secret (ввод скрыт): ").strip()
    if not cid or not secret:
        raise AuthError("Пустые данные — авторизоваться нечем.")
    return cid, secret


def app_token(cid, secret):
    resp = http_post_token({
        "grant_type": "client_credentials",
        "client_id": cid,
        "client_secret": secret,
    })
    token = resp.get("access_token")
    if not token:
        raise AuthError("hh.ru не выдал токен: {}".format(resp))
    return token


def browser_token(cid, secret):
    params = urllib.parse.urlencode({
        "response_type": "code",
        "client_id": cid,
        "redirect_uri": REDIRECT_URI,
    })
    url = AUTH_URL + "?" + params
    print()
    print("Сейчас открою страницу авторизации hh.ru в браузере.")
    print("Если браузер не открылся сам, скопируй эту ссылку вручную:")
    print()
    print(url)
    print()
    try:
        webbrowser.open(url)
    except Exception:
        pass
    print("На странице нажми «Продолжить» под своим логином hh.ru.")
    print("Браузер перебросит на адрес вида https://localhost/?code=...")
    print("Страница может не открыться — это нормально, важен сам адрес.")
    pasted = input("Вставь сюда весь адрес после редиректа (или только код): ").strip()
    code = extract_code(pasted)
    if not code:
        raise AuthError("Код не распознан — вставь адрес целиком или только код.")
    resp = http_post_token({
        "grant_type": "authorization_code",
        "client_id": cid,
        "client_secret": secret,
        "code": code,
        "redirect_uri": REDIRECT_URI,
    })
    token = resp.get("access_token")
    if not token:
        raise AuthError("hh.ru не выдал токен: {}".format(resp))
    return token


def save_token(token):
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(token)


def load_token():
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, encoding="utf-8") as f:
            t = f.read().strip()
            if t:
                print("Найден сохранённый токен (hh_token.txt).")
                return t
    print("Нужна авторизация в API hh.ru.")
    try:
        cid, secret = read_credentials()
        try:
            token = app_token(cid, secret)
            print("Токен приложения получен без браузера.")
        except AuthError as e:
            print("Прямой обмен не сработал ({}).".format(str(e).split("\n")[0]))
            print("Переходим к авторизации через браузер.")
            token = browser_token(cid, secret)
            print("Токен получен через браузерную авторизацию.")
        save_token(token)
        print("Токен сохранён в hh_token.txt — больше вводить не придётся.")
        return token
    except AuthError as e:
        print("Авторизация не удалась: {}".format(str(e).split("\n")[0]))
        sys.exit(1)


def probe_salaries(token):
    try:
        params = urllib.parse.urlencode({
            "text": QUERY,
            "area": FALLBACK_AREA_IDS["Москва"],
            "per_page": 5,
        })
        data = http_get("/vacancies?" + params, token)
    except RuntimeError as e:
        print("Не удалось проверить доступность зарплат ({}).".format(str(e).split("\n")[0]))
        return None
    items = data.get("items") or []
    if not items:
        return None
    return any(it.get("salary") for it in items)


def check_token(token):
    try:
        me = http_get(BASE + "/me", token)
        name = me.get("first_name") or me.get("email") or "пользователь"
        print("Токен принят. Привет, {}!".format(name))
        return
    except RuntimeError as e:
        msg = str(e)
        if msg.startswith("401"):
            print("Токен не принят ({}). Удаляю и предлагаю авторизоваться заново.".format(msg.split("\n")[0]))
            try:
                os.remove(TOKEN_FILE)
            except OSError:
                pass
            sys.exit(1)
        print("Доступ к профилю не разрешён — это нормально для токена приложения.")
        print("Продолжаем: главное, что работает поиск вакансий.")


def find_area_ids(token):
    ids = {}
    try:
        tree = http_get(BASE + "/areas", token=token)

        def walk(nodes):
            for n in nodes:
                name = n.get("name")
                if name in CITIES and name not in ids:
                    ids[name] = n.get("id")
                walk(n.get("areas", []))

        walk(tree)
    except Exception as e:
        print("Справочник городов недоступен ({}), использую резервные id.".format(e))
    for c in CITIES:
        if c not in ids and c in FALLBACK_AREA_IDS:
            ids[c] = FALLBACK_AREA_IDS[c]
    return ids


def save(rows):
    fields = ["title", "employer", "city", "salary_from", "salary_to", "url"]
    with open(CSV_FILE, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def collect(token, area_ids, salaries_ok):
    rows = []
    for city in CITIES:
        aid = area_ids.get(city)
        if not aid:
            print("Город «{}»: id не найден — пропущен.".format(city))
            continue
        mode = "с зарплатами" if salaries_ok else "без зарплат"
        print("Парсим: {} ({})".format(city, mode))
        got = 0
        for page in range(MAX_PAGES):
            params = {
                "text": QUERY,
                "area": aid,
                "per_page": PER_PAGE,
                "page": page,
                "search_field": "name",
            }
            if salaries_ok:
                params["only_with_salary"] = "true"
            data = http_get("/vacancies?" + urllib.parse.urlencode(params), token)
            items = data.get("items", [])
            for it in items:
                name = (it.get("name") or "").strip()
                low = name.lower()
                if any(ex in low for ex in EXCLUDES):
                    continue
                if salaries_ok:
                    sal = it.get("salary")
                    if not sal or sal.get("currency") != "RUR":
                        continue
                    sf = sal.get("from") if sal.get("from") is not None else ""
                    st = sal.get("to") if sal.get("to") is not None else ""
                else:
                    sf = st = ""
                emp = it.get("employer") or {}
                rows.append({
                    "title": name,
                    "employer": emp.get("name") or "",
                    "city": city,
                    "salary_from": sf,
                    "salary_to": st,
                    "url": it.get("alternate_url") or "",
                })
                got += 1
            print("  страница {}: получено позиций: {}".format(page + 1, len(items)))
            if len(items) < PER_PAGE:
                break
            time.sleep(PAGE_PAUSE)
        print("  итог по городу: {} вакансий".format(got))
        if rows:
            save(rows)
            print("  промежуточно сохранено в vacancies.csv: {} вакансий".format(len(rows)))
        time.sleep(CITY_PAUSE)
    return rows


def main():
    print("== Парсер вакансий hh.ru (официальный API) ==")
    token = load_token()
    check_token(token)

    salaries_ok = probe_salaries(token)
    if salaries_ok is False:
        print()
        print("Внимание: hh.ru скрывает зарплаты для этого токена.")
        print("Зарплаты отдаёт только пользовательский токен (авторизация в браузере).")
        ans = input("Пройти авторизацию в браузере сейчас? [Y/n]: ").strip().lower()
        if ans in ("", "y", "д", "yes", "да", "1"):
            try:
                cid, secret = read_credentials()
                token = browser_token(cid, secret)
                save_token(token)
                print("Новый токен сохранён в hh_token.txt.")
                salaries_ok = probe_salaries(token)
            except AuthError as e:
                print("Браузерная авторизация не удалась: {}".format(str(e).split("\n")[0]))
        if salaries_ok is False:
            print("Продолжаю без зарплат: в дашборде зарплаты будут пустыми («—»).")
    elif salaries_ok is None:
        salaries_ok = False

    ids = find_area_ids(token)
    if not ids:
        print("Не удалось определить ни одного города.")
        sys.exit(1)

    try:
        rows = collect(token, ids, salaries_ok)
    except RuntimeError as e:
        print()
        print("Сбор прерван: {}".format(e))
        print("Что уже успели собрать — лежит в vacancies.csv.")
        print("Подожди 1-2 часа (или до утра) и запусти ещё раз: py parser_hh.py")
        print("Если не поможет — попробуй с другой сети (например, раздача с телефона).")
        sys.exit(1)
    with_salary = sum(1 for r in rows if r["salary_from"] or r["salary_to"])
    if not rows:
        print("Вакансии не найдены — vacancies.csv не обновлён.")
        return
    save(rows)
    print("Готово: vacancies.csv, всего вакансий — {} (с зарплатой: {})".format(len(rows), with_salary))


if __name__ == "__main__":
    main()
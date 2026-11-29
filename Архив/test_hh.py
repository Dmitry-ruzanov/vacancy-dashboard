import requests

URL = "https://api.hh.ru/vacancies"
PARAMS = {"text": "аналитик данных", "area": 1, "per_page": 10}

candidates = [
    "JobSearch/1.0 (ruzanovd@mail.ru)",
    "ParserStudy/1.0 (ruzanovd@mail.ru)",
    "api-test-agent",
    "MyApp/1.0 (myapp-feedback@example.com)",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]

for ua in candidates:
    try:
        r = requests.get(URL, params=PARAMS, headers={"User-Agent": ua}, timeout=15)
        print(f"{r.status_code}  <-  {ua}")
        if r.status_code == 200:
            print("ПОБЕДА! Этот User-Agent работает:")
            print(ua)
            break
    except Exception as e:
        print(f"Ошибка сети: {e}")







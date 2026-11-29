import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from collections import Counter

# ---------- Читаем данные из CSV ----------
vacancies = []
with open("vacancies.csv", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f, delimiter=";")
    for row in reader:
        def to_num(x):
            try:
                return float(x) if x else None
            except ValueError:
                return None
        vacancies.append({
            "name": row["Название"],
            "city": row["Город"],
            "employer": row["Компания"],
            "from": to_num(row["Зарплата от"]),
            "to": to_num(row["Зарплата до"]),
        })

# ---------- Агрегации ----------
cities = sorted({v["city"] for v in vacancies})
counts_by_city = [sum(1 for v in vacancies if v["city"] == c) for c in cities]

avgs_by_city = []
for c in cities:
    frms = [v["from"] for v in vacancies if v["city"] == c and v["from"] is not None]
    avgs_by_city.append(np.mean(frms) if frms else 0)

# Топ работодателей
employer_counts = Counter(v["employer"] for v in vacancies if v["employer"])
top_employers = employer_counts.most_common(5)
top_emp_names = [e[0] for e in top_employers]
top_emp_counts = [e[1] for e in top_employers]

# Диапазоны по вакансиям (для горизонтальных полос)
names = [v["name"] for v in vacancies][::-1]
lo = [v["from"] or 0 for v in vacancies][::-1]
hi = [v["to"] or (v["from"] or 0) for v in vacancies][::-1]

# ---------- Рисуем ----------
fig = plt.figure(figsize=(14, 9), facecolor="#f7f7fb")
fig.suptitle("Дашборд по вакансиям", fontsize=16, fontweight="bold", y=0.98)

# 1. Вакансии по городам
ax1 = fig.add_subplot(2, 2, 1)
bars = ax1.bar(cities, counts_by_city, color="#4C6FFF")
ax1.set_title("Вакансии по городам", fontsize=12, fontweight="bold")
for b, c in zip(bars, counts_by_city):
    ax1.text(b.get_x() + b.get_width()/2, c, str(c), ha="center", fontsize=11, fontweight="bold")
ax1.tick_params(axis="x", labelsize=10)

# 2. Средняя зарплата по городам
ax2 = fig.add_subplot(2, 2, 2)
ax2.bar(cities, [a/1000 for a in avgs_by_city], color="#37C2A0")
ax2.set_title("Средняя нижняя граница зарплаты", fontsize=12, fontweight="bold")
ax2.set_ylabel("тыс. RUR", fontsize=11)
ax2.tick_params(axis="x", labelsize=10)

# 3. Топ работодателей
ax3 = fig.add_subplot(2, 2, 3)
if top_emp_names:
    bars_emp = ax3.bar(top_emp_names, top_emp_counts, color="#FF8C42")
    ax3.set_title("Топ работодателей по числу вакансий", fontsize=12, fontweight="bold")
    for b, c in zip(bars_emp, top_emp_counts):
        ax3.text(b.get_x() + b.get_width()/2, c, str(c), ha="center", fontsize=11, fontweight="bold")
    ax3.tick_params(axis="x", labelrotation=15, labelsize=10)
else:
    ax3.text(0.5, 0.5, "Нет данных по работодателям", ha="center", va="center", fontsize=12)

# 4. Диапазоны зарплат по вакансиям
ax4 = fig.add_subplot(2, 1, 2)
y = np.arange(len(names))
ax4.barh(y, [h/1000 for h in hi], color="#4C6FFF", alpha=0.35, label="до")
ax4.barh(y, [l/1000 for l in lo], color="#4C6FFF", label="от")
ax4.set_yticks(y)
ax4.set_yticklabels(names, fontsize=10)
ax4.set_title("Диапазоны зарплат (тыс. RUR)", fontsize=12, fontweight="bold")
ax4.legend(loc="lower right", fontsize=11)

fig.tight_layout(rect=[0, 0, 1, 0.95])
fig.savefig("dashboard.png", dpi=150)
print("Готово: dashboard.png")

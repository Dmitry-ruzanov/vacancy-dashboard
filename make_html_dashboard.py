# -*- coding: utf-8 -*-
import csv
import json
import os

CSV_NAME = "vacancies.csv"
OUT_NAME = "dashboard.html"


def to_num(x):
    x = (x or "").strip().replace("\u00a0", "").replace(" ", "")
    if not x:
        return None
    try:
        return float(x)
    except ValueError:
        return None


def read_vacancies():
    if not os.path.exists(CSV_NAME):
        print("Ошибка: файл %s не найден в текущей папке." % CSV_NAME)
        print("Сначала запусти test_api.py, чтобы он его создал.")
        return None
    vacancies = []
    with open(CSV_NAME, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            vacancies.append({
                "name": (row.get("Название") or "").strip(),
                "company": (row.get("Компания") or "").strip(),
                "city": (row.get("Город") or "").strip(),
                "from": to_num(row.get("Зарплата от")),
                "to": to_num(row.get("Зарплата до")),
            })
    return vacancies


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Дашборд по вакансиям</title>
<style>
  body { font-family: 'Segoe UI', Arial, sans-serif; background:#f4f6f8; margin:0; padding:20px; }
  h1 { text-align:center; color:#333; }
  .controls { text-align:center; margin-bottom:20px; background:#fff; padding:14px;
              border-radius:8px; box-shadow:0 2px 5px rgba(0,0,0,.06); }
  .controls label { font-weight:600; color:#555; margin-right:8px; }
  select, input { padding:7px 10px; border:1px solid #ccc; border-radius:6px; font-size:14px; margin:0 12px 0 0; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:18px; max-width:1200px; margin:0 auto; }
  .card { background:#fff; border-radius:10px; padding:16px; box-shadow:0 2px 8px rgba(0,0,0,.08); }
  .card.wide { grid-column:1 / span 2; }
  .card h2 { margin:0 0 12px; font-size:15px; color:#333; text-align:center; }
  #status { text-align:center; color:#777; margin-top:12px; }

  /* --- Вертикальные столбцы (CSS-график) --- */
  .vchart { display:flex; align-items:flex-end; gap:14px; height:220px; padding:0 6px;
            border-bottom:1px solid #ddd; }
  .vcol { flex:1; display:flex; flex-direction:column; justify-content:flex-end; align-items:center; }
  .vbar { width:70%; max-width:70px; border-radius:5px 5px 0 0; min-height:2px;
          background:#4C6FFF; transition:height .3s; }
  .vbar.teal { background:#37C2A0; }
  .vlabel { margin-top:6px; font-size:12px; color:#555; text-align:center; word-break:break-word; }
  .vvalue { font-size:12px; color:#333; font-weight:600; margin-bottom:3px; }

  /* --- Горизонтальные полосы --- */
  .hrow { display:flex; align-items:center; margin:7px 0; }
  .hname { width:180px; font-size:12px; color:#555; text-align:right; padding-right:10px;
           white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .htrack { flex:1; background:#eef1f6; border-radius:5px; height:20px; position:relative; }
  .hbar { height:100%; border-radius:5px; min-width:2px; background:#4C6FFF; }
  .hbar.light { background:#b9c8ff; position:absolute; top:0; left:0; z-index:0; }
  .hbar.solid { position:absolute; top:0; left:0; z-index:1; }
  .hbar.orange { background:#FF8C42; }
  .hval { margin-left:8px; font-size:12px; color:#444; min-width:70px; }
  .empty { color:#999; text-align:center; padding:30px 0; }
</style>
</head>
<body>
<h1>Дашборд по вакансиям</h1>

<div class="controls">
  <label for="cityFilter">Город:</label>
  <select id="cityFilter" onchange="render()"></select>
  <label for="wordFilter">Слово в названии:</label>
  <input type="text" id="wordFilter" placeholder="например, аналитик" oninput="render()">
</div>

<div class="grid">
  <div class="card">
    <h2>Вакансии по городам</h2>
    <div id="panelCity"></div>
  </div>
  <div class="card">
    <h2>Средняя нижняя граница зарплаты (тыс. RUR)</h2>
    <div id="panelSalary"></div>
  </div>
  <div class="card">
    <h2>Топ работодателей по числу вакансий</h2>
    <div id="panelEmployers"></div>
  </div>
  <div class="card wide">
    <h2>Диапазоны зарплат (тыс. RUR)</h2>
    <div id="panelRanges"></div>
  </div>
</div>

<div id="status"></div>

<script>
const ALL = __DATA__;

function fillCities() {
  const sel = document.getElementById('cityFilter');
  const cities = [...new Set(ALL.map(v => v.city).filter(Boolean))].sort();
  sel.innerHTML = '<option value="">Все города</option>' +
    cities.map(c => '<option>' + c + '</option>').join('');
}

function filtered() {
  const city = document.getElementById('cityFilter').value;
  const word = document.getElementById('wordFilter').value.trim().toLowerCase();
  return ALL.filter(v =>
    (!city || v.city === city) &&
    (!word || v.name.toLowerCase().includes(word))
  );
}

function fmt(n) {
  return (Math.round(n * 10) / 10).toLocaleString('ru-RU');
}

/* Вертикальная диаграмма: bars = [{label, value, hint, color}] */
function vchart(container, bars) {
  if (!bars.length) { container.innerHTML = '<div class="empty">Нет данных</div>'; return; }
  const max = Math.max(...bars.map(b => b.value), 1);
  let html = '<div class="vchart">';
  for (const b of bars) {
    const h = Math.round(b.value / max * 170);
    html += '<div class="vcol" title="' + (b.hint || b.label) + '">'
         +  '<div class="vvalue">' + (b.valueText !== undefined ? b.valueText : b.value) + '</div>'
         +  '<div class="vbar' + (b.color ? ' ' + b.color : '') + '" style="height:' + h + 'px"></div>'
         +  '</div>';
  }
  html += '</div><div class="vchart" style="height:auto; align-items:flex-start; border:none; padding-top:2px">';
  for (const b of bars) {
    html += '<div class="vcol"><div class="vlabel">' + b.label + '</div></div>';
  }
  html += '</div>';
  container.innerHTML = html;
}

/* Горизонтальные полосы: rows = [{label, value, max, text, light}] */
function hchart(container, rows) {
  if (!rows.length) { container.innerHTML = '<div class="empty">Нет данных</div>'; return; }
  const max = Math.max(...rows.map(r => r.max !== undefined ? r.max : r.value), 1);
  let html = '';
  for (const r of rows) {
    const w = Math.max(2, Math.round(r.value / max * 100));
    let bar;
    if (r.light !== undefined) {
      const wl = Math.max(2, Math.round(r.light / max * 100));
      bar = '<div class="hbar light" style="width:' + wl + '%"></div>'
          + '<div class="hbar solid" style="width:' + w + '%"></div>';
    } else {
      bar = '<div class="hbar' + (r.color ? ' ' + r.color : '') + '" style="width:' + w + '%"></div>';
    }
    html += '<div class="hrow" title="' + (r.hint || r.label) + '">'
         +  '<div class="hname">' + r.label + '</div>'
         +  '<div class="htrack">' + bar + '</div>'
         +  '<div class="hval">' + r.text + '</div>'
         +  '</div>';
  }
  container.innerHTML = html;
}

function render() {
  const V = filtered();
  document.getElementById('status').textContent =
    'Показано вакансий: ' + V.length + ' из ' + ALL.length;

  // 1. Вакансии по городам
  const cities = [...new Set(V.map(v => v.city).filter(Boolean))];
  vchart(document.getElementById('panelCity'),
    cities.map(c => ({
      label: c,
      value: V.filter(v => v.city === c).length,
      hint: c + ': ' + V.filter(v => v.city === c).length + ' вакансий'
    })));

  // 2. Средняя нижняя граница зарплаты по городам
  vchart(document.getElementById('panelSalary'),
    cities.map(c => {
      const fr = V.filter(v => v.city === c && v.from !== null).map(v => v.from);
      const avg = fr.length ? fr.reduce((a, b) => a + b, 0) / fr.length : 0;
      return {
        label: c,
        value: avg / 1000,
        valueText: fr.length ? fmt(avg / 1000) : '—',
        color: 'teal',
        hint: fr.length ? c + ': средняя ' + fmt(avg) + ' RUR' : c + ': зарплата не указана'
      };
    }));

  // 3. Топ работодателей
  const emp = {};
  V.forEach(v => { if (v.company) emp[v.company] = (emp[v.company] || 0) + 1; });
  const top = Object.entries(emp).sort((a, b) => b[1] - a[1]).slice(0, 5);
  hchart(document.getElementById('panelEmployers'),
    top.map(e => ({
      label: e[0],
      value: e[1],
      text: e[1] + ' шт.',
      color: 'orange',
      hint: e[0] + ': ' + e[1] + ' вакансий'
    })));

  // 4. Диапазоны зарплат (от — сплошная, до — светлый хвост)
  const withSal = V.filter(v => v.from !== null);
  const maxRange = Math.max(...withSal.map(v => v.to || v.from), 1);
  hchart(document.getElementById('panelRanges'),
    withSal.map(v => ({
      label: v.name || '(без названия)',
      value: v.from / 1000,
      light: (v.to || v.from) / 1000,
      max: maxRange / 1000,
      text: fmt(v.from / 1000) + ' — ' + (v.to ? fmt(v.to / 1000) : '?'),
      hint: v.name + ' | ' + v.company + ' | ' + v.city + ' | от ' + fmt(v.from) + ' до ' + (v.to ? fmt(v.to) : '?') + ' RUR'
    })));
}

fillCities();
render();
</script>
</body>
</html>"""


def main():
    vacancies = read_vacancies()
    if vacancies is None:
        return
    print("Загружено вакансий: %d" % len(vacancies))
    if not vacancies:
        print("В CSV нет ни одной строки — дашборд будет пустым.")

    html = HTML_TEMPLATE.replace("__DATA__", json.dumps(vacancies, ensure_ascii=False))
    with open(OUT_NAME, "w", encoding="utf-8") as f:
        f.write(html)
    print("Готово: %s — открой этот файл в браузере (двойной клик)." % OUT_NAME)


if __name__ == "__main__":
    main()

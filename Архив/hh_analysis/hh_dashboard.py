
"""
Дашборд по вакансиям аналитиков данных: Москва vs Санкт-Петербург.

Запуск:  pip install dash plotly pandas && python hh_dashboard.py
Открыть: http://127.0.0.1:8050
"""
import pandas as pd
from dash import Dash, Input, Output, dcc, html

import hh_charts as hc

KPI_STYLE = {"flex": "1", "background": "#f6f7fb", "borderRadius": "10px",
             "padding": "16px 20px", "textAlign": "center"}

app = Dash(__name__)
app.title = "Вакансии аналитиков данных — HH.ru"

df = pd.read_csv("vacancies.csv")
EXP_OPTIONS = [{"label": "Любой опыт", "value": "all"}] + [
    {"label": v, "value": v} for v in hc.EXP_ORDER]
AREA_OPTIONS = [{"label": "Все города", "value": "all"}] + [
    {"label": c, "value": c} for c in sorted(df["area_name"].unique())]


def kpi_cards(d: pd.DataFrame) -> html.Div:
    m = hc.kpi(d)
    def card(title, value):
        return html.Div([
            html.Div(title, style={"fontSize": "13px", "color": "#666"}),
            html.Div(value, style={"fontSize": "26px", "fontWeight": "700",
                                   "marginTop": "4px"})], style=KPI_STYLE)
    cards = [card("Вакансий в выборке", f"{m['count']:,}".replace(",", " ")),
             card("С указанной зарплатой", f"{m['share_salary']:.0%}")]
    if m["median"]:
        cards.append(card("Медиана (netto)", f"{m['median']:,.0f} ₽".replace(",", " ")))
        cards.append(card("25–75 перцентили",
                          f"{m['p25']:,.0f} – {m['p75']:,.0f} ₽".replace(",", " ")))
    return html.Div(cards, style={"display": "flex", "gap": "12px",
                                  "marginBottom": "16px"})


def apply_filters(exp: str, area: str) -> pd.DataFrame:
    d = df
    if exp != "all":
        d = d[d["experience"].map(hc.EXP_LABELS) == exp]
    if area != "all":
        d = d[d["area_name"] == area]
    return d


@app.callback(
    Output("content", "children"),
    Input("tabs", "value"), Input("exp", "value"), Input("area", "value"))
def render(tab, exp, area):
    d = apply_filters(exp, area)
    graph = lambda fig: dcc.Graph(figure=fig)

    if tab == "overview":
        return [kpi_cards(d),
                html.H3("Распределение зарплат"), graph(hc.fig_salary_hist(d)),
                html.H3("Топ-20 навыков"), graph(hc.fig_top_skills(d)),
                html.H3("Зарплаты по грейдам"), graph(hc.fig_experience(d))]

    if tab == "dynamics":
        return [kpi_cards(d),
                html.H3("Публикации по неделям"),
                graph(hc.fig_publications(d)),
                html.P("Один пик в неделю обычно связан с понедельником — "
                       "рекрутеры выкладывают вакансии после выходных.")]

    if tab == "compare":
        return [kpi_cards(d),
                html.H3("Объём и медианы: Москва vs СПб"),
                graph(hc.fig_area_compare(d)),
                html.H3("Разброс зарплат по городам"), graph(hc.fig_salary_box(d))]

    return [kpi_cards(d),
            html.H3("Топ-20 работодателей по числу вакансий"),
            graph(hc.fig_top_companies(d)),
            html.H3("Медианная зарплата в топ-компаниях"),
            graph(hc.fig_company_salary(d))]


app.layout = html.Div([
    html.H2("Аналитик данных: спрос на рынке, HH.ru"),
    html.Div([
        dcc.Dropdown(id="exp", options=EXP_OPTIONS, value="all",
                     clearable=False, style={"width": "220px"}),
        dcc.Dropdown(id="area", options=AREA_OPTIONS, value="all",
                     clearable=False, style={"width": "220px"}),
    ], style={"display": "flex", "gap": "12px", "marginBottom": "8px"}),
    dcc.Tabs(id="tabs", value="overview", parent_className="custom-tabs",
             children=[
                 dcc.Tab(label="Обзор", value="overview"),
                 dcc.Tab(label="Динамика", value="dynamics"),
                 dcc.Tab(label="Москва vs СПб", value="compare"),
                 dcc.Tab(label="Компании", value="companies"),
             ]),
    html.Div(id="content", style={"padding": "12px 4px"}),
], style={"maxWidth": "1100px", "margin": "0 auto", "fontFamily": "Inter, sans-serif"})

if __name__ == "__main__":
    app.run(debug=False)   # http://127.0.0.1:8050

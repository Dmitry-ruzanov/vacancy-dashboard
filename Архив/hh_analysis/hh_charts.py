
"""
Фигуры для дашборда (только pandas + plotly — без зависимостей от Dash).
Используется и дашбордом, и сборщиком демо-версии.
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

TEMPLATE = "plotly_white"
COLORS = {"Москва": "#4f8ef7", "Санкт-Петербург": "#f78d4f"}

EXP_LABELS = {
    "noExperience": "Нет опыта",
    "between1And3": "1–3 года",
    "between3And6": "3–6 лет",
    "moreThan6": "Более 6 лет",
}
EXP_ORDER = list(EXP_LABELS.values())


def _styled(fig, height=420):
    fig.update_layout(template=TEMPLATE, height=height,
                      margin=dict(l=50, r=30, t=50, b=40))
    return fig


def kpi(df: pd.DataFrame) -> dict:
    """Базовые метрики по отфильтрованному срезу."""
    sal = df["salary_net"].dropna()
    return {
        "count": len(df),
        "share_salary": (df["salary_net"].notna().mean() if len(df) else 0),
        "median": sal.median() if len(sal) else None,
        "p25": sal.quantile(0.25) if len(sal) else None,
        "p75": sal.quantile(0.75) if len(sal) else None,
    }


def fig_publications(df: pd.DataFrame):
    """Динамика публикаций по неделям, с разбивкой по городам."""
    d = df.copy()
    d["week"] = pd.to_datetime(d["published_at"]).dt.to_period("W").dt.start_time
    t = (d.groupby(["week", "area_name"]).size().reset_index(name="Вакансий"))
    fig = px.bar(t, x="week", y="Вакансий", color="area_name", barmode="group",
                 labels={"week": "Неделя публикации", "area_name": "Город"},
                 color_discrete_map=COLORS)
    return _styled(fig)


def fig_salary_hist(df: pd.DataFrame):
    """Распределение зарплат (netto) с наложением городов."""
    d = df.dropna(subset=["salary_net"])
    fig = px.histogram(d, x="salary_net", color="area_name", barmode="overlay",
                       histnorm="percent", opacity=0.6, nbins=40,
                       labels={"salary_net": "Зарплата netto, ₽",
                               "area_name": "Город", "percent": "% вакансий"},
                       color_discrete_map=COLORS)
    return _styled(fig)


def fig_area_compare(df: pd.DataFrame):
    """Сравнение городов: объём выборки и медианные зарплаты."""
    rows = []
    for city, g in df.groupby("area_name"):
        sal = g["salary_net"].dropna()
        rows.append({"Город": city, "Метрика": "Вакансий", "Значение": len(g)})
        if len(sal):
            rows.append({"Город": city, "Метрика": "Медиана зарплаты, ₽",
                         "Значение": sal.median()})
    t = pd.DataFrame(rows)
    fig = px.bar(t, x="Метрика", y="Значение", color="Город", barmode="group",
                 labels={"Значение": ""}, color_discrete_map=COLORS)
    return _styled(fig)


def fig_salary_box(df: pd.DataFrame):
    """Разброс зарплат по городам (box-plot)."""
    d = df.dropna(subset=["salary_net"])
    fig = px.box(d, x="area_name", y="salary_net", color="area_name",
                 labels={"area_name": "Город", "salary_net": "Зарплата netto, ₽"},
                 color_discrete_map=COLORS)
    return _styled(fig)


def fig_top_skills(df: pd.DataFrame, top: int = 20):
    """Топ навыков: ключевые навыки из карточек + регэксп-резерв."""
    s = (df["key_skills"].dropna().astype(str)
         .str.split(";").explode().str.strip())
    s = s[s != ""].value_counts().head(top).sort_values()
    fig = px.bar(x=s.values, y=s.index, orientation="h",
                 labels={"x": "Вакансий с навыком", "y": ""})
    fig.update_traces(marker_color="#4f8ef7")
    return _styled(fig, height=560)


def fig_experience(df: pd.DataFrame):
    """Медианная зарплата по грейдам, с разбивкой по городам."""
    d = df.dropna(subset=["salary_net"]).copy()
    d["Грейд"] = d["experience"].map(EXP_LABELS).fillna("Не указан")
    t = (d.groupby(["Грейд", "area_name"])["salary_net"].median()
         .reset_index(name="Медиана"))
    t["порядок"] = t["Грейд"].map({v: i for i, v in enumerate(EXP_ORDER)})
    t = t.sort_values("порядок")
    fig = px.bar(t, x="Грейд", y="Медиана", color="area_name", barmode="group",
                 labels={"area_name": "Город", "Медиана": "Медиана, ₽"},
                 category_orders={"Грейд": EXP_ORDER + ["Не указан"]},
                 color_discrete_map=COLORS)
    return _styled(fig)


def fig_top_companies(df: pd.DataFrame, top: int = 20):
    """Топ работодателей по числу вакансий (с накоплением по городам)."""
    t = (df.groupby(["employer_name", "area_name"]).size()
         .reset_index(name="Вакансий"))
    tot = t.groupby("employer_name")["Вакансий"].sum()
    top_names = tot.sort_values(ascending=False).head(top).index
    t = t[t["employer_name"].isin(top_names)]
    order = tot[top_names].sort_values().index.tolist()
    fig = px.bar(t, x="Вакансий", y="employer_name", color="area_name",
                 orientation="h", barmode="stack",
                 labels={"employer_name": "", "area_name": "Город"},
                 color_discrete_map=COLORS)
    fig.update_yaxes(categoryorder="array", categoryarray=order)
    return _styled(fig, height=640)


def fig_company_salary(df: pd.DataFrame, top: int = 15):
    """Медианная зарплата у топ-компаний (только с указанной вилкой)."""
    d = df.dropna(subset=["salary_net"])
    t = (d.groupby("employer_name")["salary_net"]
         .agg(n="count", median="median"))
    t = t[t["n"] >= 3].sort_values("median", ascending=False).head(top)
    t = t.sort_values("median")
    fig = px.bar(x=t["median"].round(-2), y=t.index, orientation="h",
                 labels={"x": "Медианная зарплата, ₽", "y": ""},
                 text=t["n"].astype(int))
    fig.update_traces(marker_color="#f78d4f", texttemplate="%{text} вка.",
                      textposition="outside")
    return _styled(fig, height=520)

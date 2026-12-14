import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True, "scrollZoom": False}
INCOME_COLOR = "#22c55e"
EXPENSE_COLOR = "#f87171"


def apply_theme(fig: go.Figure) -> go.Figure:
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, system-ui, sans-serif", "size": 12, "color": "#0b1220"},
        margin={"l": 8, "r": 8, "t": 32, "b": 8},
        legend={"orientation": "h", "y": 1.12, "x": 1, "xanchor": "right", "title": None},
        hoverlabel={"bgcolor": "#0f172a", "font": {"color": "#fff"}},
        uirevision="keep",
        autosize=True,
        height=300,
    )
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(gridcolor="#e2e8f0", zeroline=False, title=None, tickformat=",.0f",
                     automargin=True)
    return fig


def to_html(fig: go.Figure) -> str:
    return apply_theme(fig).to_html(full_html=False, include_plotlyjs=False, config=PLOTLY_CONFIG)


def empty_chart_html(text: str = "Нет данных за период") -> str:
    return f'<div class="chart-empty text-muted">{text}</div>'


def income_vs_expenses(df: pd.DataFrame) -> str:
    if df.empty or (df["income"].sum() == 0 and df["expenses"].sum() == 0):
        return empty_chart_html()
    long = df.melt(id_vars="month", value_vars=["income", "expenses"],
                   var_name="kind", value_name="amount")
    long["kind"] = long["kind"].map({"income": "Доходы", "expenses": "Расходы"})
    fig = px.bar(long, x="month", y="amount", color="kind", barmode="group",
                 color_discrete_map={"Доходы": INCOME_COLOR, "Расходы": EXPENSE_COLOR})
    fig.update_traces(marker_cornerradius=6,
                      hovertemplate="%{x}<br>%{y:,.2f}<extra>%{fullData.name}</extra>")
    return to_html(fig)


def donut_by_category(df: pd.DataFrame) -> str:
    if df.empty or df["total"].sum() == 0:
        return empty_chart_html()
    fig = px.pie(df, names="category", values="total", hole=0.6, color="category",
                 color_discrete_map=dict(zip(df["category"], df["color"])))
    fig.update_traces(textinfo="percent", sort=False,
                      hovertemplate="%{label}<br>%{value:,.2f} (%{percent})<extra></extra>")
    fig = apply_theme(fig)
    fig.update_layout(legend={"orientation": "v", "y": 0.5, "x": 1.02, "xanchor": "left"})
    return fig.to_html(full_html=False, include_plotlyjs=False, config=PLOTLY_CONFIG)


def daily_income_vs_expenses(df: pd.DataFrame) -> str:
    if df.empty or (df["income"].sum() == 0 and df["expenses"].sum() == 0):
        return empty_chart_html()
    long = df.melt(id_vars="day", value_vars=["income", "expenses"],
                   var_name="kind", value_name="amount")
    long["kind"] = long["kind"].map({"income": "Доходы", "expenses": "Расходы"})
    fig = px.bar(long, x="day", y="amount", color="kind", barmode="group",
                 color_discrete_map={"Доходы": INCOME_COLOR, "Расходы": EXPENSE_COLOR})
    fig.update_traces(marker_cornerradius=3,
                      hovertemplate="%{x|%d.%m.%Y}<br>%{y:,.2f}<extra>%{fullData.name}</extra>")
    fig.update_xaxes(tickformat="%d.%m", type="date")
    return to_html(fig)

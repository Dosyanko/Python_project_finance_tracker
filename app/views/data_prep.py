from datetime import date

import pandas as pd

from app.views.formatting import short_month_label

OTHER_COLOR = "#94a3b8"


def fill_empty_months(df: pd.DataFrame, months: int = 6, end: date | None = None) -> pd.DataFrame:
    end_period = pd.Period(end or date.today(), freq="M")
    idx = pd.period_range(end=end_period, periods=months, freq="M")
    data = df.copy()
    if data.empty:
        data = pd.DataFrame({"income": [], "expenses": []}, index=pd.PeriodIndex([], freq="M"))
    else:
        data["period"] = pd.PeriodIndex(pd.to_datetime(data["month"]), freq="M")
        data = data.groupby("period")[["income", "expenses"]].sum()
    data = data.reindex(idx, fill_value=0).astype(float)
    data["month"] = [short_month_label(p.to_timestamp().date()) for p in data.index]
    return data.reset_index(drop=True)[["month", "income", "expenses"]]


def fold_small_categories(df: pd.DataFrame, keep: int = 6) -> pd.DataFrame:
    data = df.sort_values("total", ascending=False).reset_index(drop=True)
    if len(data) <= keep:
        return data
    head, tail = data.iloc[:keep], data.iloc[keep:]
    other = pd.DataFrame([{"category": "Other", "total": tail["total"].sum(), "color": OTHER_COLOR}])
    return pd.concat([head, other], ignore_index=True)

from datetime import date

import pandas as pd

from views.data_prep import fill_empty_months, fold_small_categories


def test_fill_empty_months_adds_zeros():
    df = pd.DataFrame([
        {"month": date(2026, 10, 1), "income": 100.0, "expenses": 40.0},
        {"month": date(2026, 10, 1), "income": 0.0, "expenses": 10.0},
        {"month": date(2026, 12, 1), "income": 0.0, "expenses": 5.0},
    ])
    result = fill_empty_months(df, months=4, end=date(2026, 12, 15))
    assert len(result) == 4
    assert result["income"].tolist() == [0.0, 100.0, 0.0, 0.0]
    assert result["expenses"].tolist() == [0.0, 50.0, 0.0, 5.0]


def test_fill_empty_months_on_empty_frame():
    df = pd.DataFrame(columns=["month", "income", "expenses"])
    result = fill_empty_months(df, months=3, end=date(2026, 12, 1))
    assert result["income"].sum() == 0
    assert len(result) == 3


def test_fold_small_categories():
    df = pd.DataFrame([{"category": f"c{i}", "total": float(i), "color": "#000"} for i in range(1, 6)])
    result = fold_small_categories(df, keep=3)
    assert result["category"].tolist() == ["c5", "c4", "c3", "Прочее"]
    assert result.iloc[-1]["total"] == 3.0

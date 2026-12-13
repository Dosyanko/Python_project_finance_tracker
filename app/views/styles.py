ACCOUNT_STYLES: dict[str, tuple[str, str]] = {
    "checking": ("primary", "bank"),
    "savings": ("info", "piggy-bank"),
    "credit": ("danger", "credit-card"),
    "cash": ("success", "cash-stack"),
}

ACCOUNT_TYPE_LABELS: dict[str, str] = {
    "checking": "Расчётный",
    "savings": "Сберегательный",
    "credit": "Кредитный",
    "cash": "Наличные",
}

CATEGORY_KIND_LABELS: dict[str, str] = {"expense": "Расход", "income": "Доход"}

TX_TYPE_LABELS: dict[str, str] = {"expense": "Расход", "income": "Доход"}


def account_style(account_type: str) -> tuple[str, str]:
    return ACCOUNT_STYLES.get(account_type, ("secondary", "cash"))


def account_type_label(account_type: str) -> str:
    return ACCOUNT_TYPE_LABELS.get(account_type, account_type)

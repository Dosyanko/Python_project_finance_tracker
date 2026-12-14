from dataclasses import dataclass


@dataclass(frozen=True)
class NavItem:
    title: str
    url: str
    exact: bool = True


NAV_ITEMS: list[NavItem] = [
    NavItem("Dashboard", "/"),
    NavItem("Wallets", "/wallets", exact=False),
    NavItem("Transactions", "/transactions", exact=False),
    NavItem("Categories", "/categories", exact=False),
    NavItem("Budgets", "/budgets", exact=False),
    NavItem("Analytics", "/analytics", exact=False),
]


def is_active(current_path: str, item_url: str, exact: bool = True) -> bool:
    path = current_path.rstrip("/") or "/"
    target = item_url.rstrip("/") or "/"
    if exact:
        return path == target
    return path == target or path.startswith(target + "/")

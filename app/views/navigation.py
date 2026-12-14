from dataclasses import dataclass

@dataclass(frozen=True)
class NavItem:
    title: str
    url: str
    icon: str          
    exact: bool = True 

NAV_ITEMS: list[NavItem] = [
    NavItem("Dashboard",    "/", "grid-1x2"),
    NavItem("Accounts",     "/accounts", "bank", exact=False),
    NavItem("Transactions", "/transactions", "arrow-left-right", exact=False),
    NavItem("Categories",   "/categories", "tag", exact=False),
    NavItem("Budgets",      "/budgets", "target", exact=False),
    NavItem("Reports",      "/reports", "bar-chart-line", exact=False),
    NavItem("Import",       "/import", "upload", exact=False),
]

def is_active(current_path: str, item_url: str, exact: bool = True) -> bool:
    path = current_path.rstrip("/") or "/"
    target = item_url.rstrip("/") or "/"
    if exact:
        return path == target
    return path == target or path.startswith(target + "/")
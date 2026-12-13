from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode


@dataclass(frozen=True)
class Page:
    items: list[Any]
    page: int
    per_page: int
    total: int
    base_url: str = ""
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def total_pages(self) -> int:
        return max(1, -(-self.total // self.per_page))

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages

    def window(self, radius: int = 2) -> list[int]:
        lo = max(1, self.page - radius)
        hi = min(self.total_pages, self.page + radius)
        return list(range(lo, hi + 1))

    def url(self, page: int) -> str:
        query = {k: v for k, v in self.params.items() if v not in (None, "")}
        query["page"] = page
        return f"{self.base_url}?{urlencode(query)}"


def paginate(items: list[Any], page: int, per_page: int, **kwargs: Any) -> Page:
    total = len(items)
    pages = max(1, -(-total // per_page))
    page = min(max(1, page), pages)
    start = (page - 1) * per_page
    return Page(items[start:start + per_page], page, per_page, total, **kwargs)

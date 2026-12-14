from views.pagination import Page, paginate


def test_total_pages_and_flags():
    page = Page(items=[], page=2, per_page=10, total=25)
    assert page.total_pages == 3
    assert page.has_prev and page.has_next


def test_empty_has_one_page():
    assert Page([], 1, 10, 0).total_pages == 1


def test_window():
    assert Page([], 5, 10, 100).window() == [3, 4, 5, 6, 7]
    assert Page([], 1, 10, 100).window() == [1, 2, 3]


def test_url_keeps_filters_and_drops_empty():
    page = Page([], 1, 10, 30, base_url="/transactions", params={"q": "uber", "account": None})
    assert page.url(2) == "/transactions?q=uber&page=2"


def test_paginate_clamps_page():
    page = paginate(list(range(25)), 99, 10)
    assert page.page == 3
    assert page.items == [20, 21, 22, 23, 24]

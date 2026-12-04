import pytest
from app.views.navigation import NAV_ITEMS, is_active

@pytest.mark.parametrize("path,url,exact,want", [
    ("/", "/", True, True),
    ("/accounts", "/accounts", True, True),
    ("/accounts/5/edit", "/accounts", False, True),
    ("/accounts/5/edit", "/accounts", True, False),
    ("/accounts-extra", "/accounts", False, False),
    ("", "/", True, True),
])
def test_is_active(path, url, exact, want):
    assert is_active(path, url, exact) is want

def test_urls_unique_and_icons_set():
    urls = [i.url for i in NAV_ITEMS]
    assert len(urls) == len(set(urls))
    assert all(i.icon and i.title for i in NAV_ITEMS)
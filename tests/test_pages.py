import pytest
from httpx import ASGITransport, AsyncClient

from main import app
from repositories.memory import MemoryStore

PAGES = ["/", "/accounts", "/accounts/new", "/categories", "/categories/new", "/transactions",
         "/transactions/new", "/budgets", "/budgets/new", "/reports", "/ui-kit"]


@pytest.mark.parametrize("url", PAGES)
async def test_page_opens(client, url):
    response = await client.get(url)
    assert response.status_code == 200
    assert "app-sidebar" in response.text


async def test_active_menu_item(client):
    response = await client.get("/categories")
    assert 'class="nav-link active"\n     href="/categories"' in response.text


async def test_404_page(client):
    response = await client.get("/no-such-page")
    assert response.status_code == 404
    assert "Такой страницы нет" in response.text


async def test_create_account_validation_keeps_values(client):
    response = await client.post("/accounts/new", data={"name": "X", "type": "cash",
                                                        "currency": "BYN", "initial_balance": "abc"})
    assert response.status_code == 422
    assert 'value="X"' in response.text
    assert "is-invalid" in response.text


async def test_create_account_redirects_with_flash(client, store: MemoryStore):
    response = await client.post("/accounts/new", data={"name": "Вклад", "type": "savings",
                                                        "currency": "BYN", "initial_balance": "100"})
    assert response.status_code == 303
    assert any(a.name == "Вклад" for a in store.accounts.values())
    page = await client.get("/accounts")
    assert "Счёт «Вклад» создан" in page.text


async def test_delete_via_htmx_returns_hx_redirect(client, store: MemoryStore):
    account_id = next(iter(store.accounts))
    response = await client.post(f"/accounts/{account_id}/delete", headers={"HX-Request": "true"})
    assert response.headers["HX-Redirect"] == "/accounts"
    assert account_id not in store.accounts


async def test_transactions_htmx_returns_partial(client):
    response = await client.get("/transactions?q=Netflix", headers={"HX-Request": "true"})
    assert response.status_code == 200
    assert "<html" not in response.text
    assert "Netflix" in response.text


async def test_uncategorized_filter(client, store: MemoryStore):
    response = await client.get("/transactions?category=none", headers={"HX-Request": "true"})
    expected = sum(1 for t in store.transactions.values() if t.category_id is None)
    assert f"Найдено: {expected}" in response.text


async def test_change_category_returns_row(client, store: MemoryStore):
    tx = next(t for t in store.transactions.values() if t.category_id is None)
    category_id = next(iter(store.categories))
    response = await client.post(f"/transactions/{tx.id}/category",
                                 data={"category_id": str(category_id)}, headers={"HX-Request": "true"})
    assert response.text.lstrip().startswith("<tr")
    assert tx.category_id == category_id


async def test_reports_partial_contains_plotly(client):
    response = await client.get("/reports?months=3", headers={"HX-Request": "true"})
    assert "Plotly.newPlot" in response.text
    assert "<html" not in response.text




def test_seed_has_no_accounts_or_transactions():
    from repositories.memory import MemoryStore, seed
    empty = MemoryStore()
    seed(empty)
    assert not empty.accounts and not empty.transactions
    assert empty.categories


async def test_empty_store_pages_open(client, store: MemoryStore):
    store.accounts.clear()
    store.transactions.clear()
    for url in ("/", "/accounts", "/transactions", "/budgets", "/reports"):
        response = await client.get(url)
        assert response.status_code == 200, url


async def test_api_requires_login(client):
    response = await client.get("/api/wallets")
    assert response.status_code == 401
    assert response.json() == {"detail": "Пользователь не авторизован"}


async def test_api_routes_are_under_prefix(client):
    paths = (await client.get("/openapi.json")).json()["paths"]
    assert "/api/auth/register" in paths
    assert "/api/transactions" in paths
    assert not any(p.startswith("/transactions") for p in paths)


async def test_guest_sees_home_page():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as guest:
        response = await guest.get("/")
    assert response.status_code == 200
    assert 'href="/login"' in response.text
    assert 'href="/register"' in response.text
    assert "app-sidebar" not in response.text


@pytest.mark.parametrize("url", ["/accounts", "/transactions", "/budgets", "/reports"])
async def test_guest_is_sent_to_login(url):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as guest:
        response = await guest.get(url)
    assert response.status_code == 303
    assert response.headers["location"] == f"/login?next={url}"


async def test_logged_in_user_sees_logout(client):
    response = await client.get("/accounts")
    assert 'action="/logout"' in response.text
    assert 'href="/login"' not in response.text

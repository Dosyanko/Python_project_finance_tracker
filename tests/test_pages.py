import pytest

PAGES = ["/", "/wallets", "/wallets/new", "/categories", "/categories/new", "/transactions",
         "/budgets", "/budgets/new", "/analytics", "/account/password", "/ui-kit"]
PROTECTED = ["/wallets", "/categories", "/transactions", "/transactions/new", "/budgets",
             "/analytics", "/account/password"]


@pytest.mark.parametrize("url", PAGES)
async def test_page_opens(db_client, url):
    response = await db_client.get(url)
    assert response.status_code == 200
    assert "app-sidebar" in response.text


@pytest.mark.parametrize("url", ["/wallets", "/categories", "/transactions", "/budgets",
                                 "/analytics"])
async def test_active_menu_item(db_client, url):
    response = await db_client.get(url)
    assert f'class="nav-link active"\n     href="{url}"' in response.text


async def test_menu_has_no_old_pages(db_client):
    response = await db_client.get("/")
    assert 'href="/accounts"' not in response.text
    assert 'href="/reports"' not in response.text


async def test_404_page(db_client):
    response = await db_client.get("/no-such-page")
    assert response.status_code == 404
    assert "Такой страницы нет" in response.text
    assert 'action="/logout"' in response.text


async def test_guest_sees_home_page(guest):
    response = await guest.get("/")
    assert response.status_code == 200
    assert 'href="/login"' in response.text
    assert 'href="/register"' in response.text
    assert "app-sidebar" not in response.text


@pytest.mark.parametrize("url", PROTECTED)
async def test_guest_is_sent_to_login(guest, url):
    response = await guest.get(url)
    assert response.status_code == 303
    assert response.headers["location"] == f"/login?next={url}"


async def test_guest_htmx_gets_hx_redirect(guest):
    response = await guest.get("/transactions", headers={"HX-Request": "true"})
    assert response.headers["HX-Redirect"] == "/login?next=/transactions"


async def test_logged_in_user_sees_logout(db_client):
    response = await db_client.get("/wallets")
    assert 'action="/logout"' in response.text
    assert 'href="/login"' not in response.text


async def test_api_requires_login(guest):
    response = await guest.get("/api/wallets")
    assert response.status_code == 401
    assert response.json() == {"detail": "Пользователь не авторизован"}


async def test_api_routes_are_under_prefix(guest):
    paths = (await guest.get("/openapi.json")).json()["paths"]
    assert "/api/auth/register" in paths
    assert "/api/transactions" in paths
    assert not any(p.startswith("/transactions") for p in paths)


async def test_api_shares_session_with_pages(db_client):
    response = await db_client.get("/api/auth/me", headers={"accept": "application/json"})
    assert response.status_code == 200
    assert response.json()["email"] == "owner@example.com"

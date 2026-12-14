import re

from conftest import PASSWORD, register

NEW_PASSWORD = "brandnew123"


def errors(response) -> list[str]:
    return re.findall(r'invalid-feedback">([^<]+)', response.text)


async def test_register_validation(guest):
    response = await guest.post("/register", data={"name": "М", "email": "bad",
                                                   "password": "123", "password_confirm": "1"})
    assert response.status_code == 422
    assert "Введите корректный email" in errors(response)
    assert "Минимум 8 символов" in errors(response)
    assert 'value="123"' not in response.text


async def test_register_mismatch_and_duplicate(guest):
    response = await guest.post("/register", data={"name": "Миша", "email": "m@x.by",
                                                   "password": PASSWORD,
                                                   "password_confirm": "other1234"})
    assert "Пароли не совпадают" in errors(response)
    await register(guest, "m@x.by")
    await guest.post("/logout")
    again = await guest.post("/register", data={"name": "Миша", "email": "M@X.BY",
                                                "password": PASSWORD,
                                                "password_confirm": PASSWORD})
    assert again.status_code == 409
    assert "уже зарегистрирован" in again.text


async def test_login_logout_and_next(guest):
    await register(guest, "m@x.by")
    response = await guest.post("/logout")
    assert response.headers["location"] == "/"
    wrong = await guest.post("/login", data={"email": "m@x.by", "password": "nope"})
    assert wrong.status_code == 400
    assert "Неверный email или пароль" in wrong.text
    ok = await guest.post("/login", data={"email": "M@x.by", "password": PASSWORD,
                                          "next": "/budgets"})
    assert ok.headers["location"] == "/budgets"
    assert (await guest.get("/login")).headers["location"] == "/"


async def test_login_ignores_external_next(guest):
    await register(guest, "m@x.by")
    await guest.post("/logout")
    response = await guest.post("/login", data={"email": "m@x.by", "password": PASSWORD,
                                                "next": "//evil.com"})
    assert response.headers["location"] == "/"


async def test_change_password(db_client):
    wrong = await db_client.post("/account/password",
                                 data={"current_password": "nope", "new_password": NEW_PASSWORD,
                                       "new_password_confirm": NEW_PASSWORD})
    assert "Неверный текущий пароль" in errors(wrong)
    ok = await db_client.post("/account/password",
                              data={"current_password": PASSWORD, "new_password": NEW_PASSWORD,
                                    "new_password_confirm": NEW_PASSWORD})
    assert ok.status_code == 303
    await db_client.post("/logout")
    login = await db_client.post("/login", data={"email": "owner@example.com",
                                                 "password": NEW_PASSWORD})
    assert login.status_code == 303


async def test_password_reset_flow(guest):
    await register(guest, "m@x.by")
    await guest.post("/logout")
    unknown = await guest.post("/password/forgot", data={"email": "nobody@x.by"})
    page = await guest.get(unknown.headers["location"])
    assert "Если такой email" in page.text
    assert "код сброса" not in page.text

    sent = await guest.post("/password/forgot", data={"email": "m@x.by"})
    page = await guest.get(sent.headers["location"])
    code = re.search(r"код сброса (\d{6})", page.text).group(1)
    assert 'value="m@x.by"' in page.text

    bad = "000000" if code != "000000" else "111111"
    data = {"email": "m@x.by", "code": bad, "new_password": NEW_PASSWORD,
            "new_password_confirm": NEW_PASSWORD}
    assert "Неверный или просроченный код" in errors(await guest.post("/password/reset",
                                                                      data=data))
    data["code"] = code
    done = await guest.post("/password/reset", data=data)
    assert done.headers["location"] == "/login"
    assert (await guest.post("/password/reset", data=data)).status_code == 400
    login = await guest.post("/login", data={"email": "m@x.by", "password": NEW_PASSWORD})
    assert login.status_code == 303

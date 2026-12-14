from fastapi import Request

FLASH_KEY = "_flashes"


def flash(request: Request, message: str, kind: str = "success") -> None:
    flashes = list(request.session.get(FLASH_KEY, []))
    flashes.append({"kind": kind, "message": message})
    request.session[FLASH_KEY] = flashes


def pop_flashes(request: Request) -> list[dict[str, str]]:
    return request.session.pop(FLASH_KEY, [])

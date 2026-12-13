from typing import Annotated

from fastapi import Depends

from app.repositories.memory import MemoryStore, store


def get_store() -> MemoryStore:
    return store


Store = Annotated[MemoryStore, Depends(get_store)]

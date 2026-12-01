from collections.abc import Generator

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db


def database_session() -> Generator[Session, None, None]:
    try:
        yield from get_db()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import database_session
from app.main import app


@pytest.fixture(scope="session")
def database_url():
    value = os.getenv("DATABASE_URL")
    if not value:
        pytest.skip("Set DATABASE_URL to a PostGIS test database for integration tests")
    return value


@pytest.fixture
def client(database_url):
    engine = create_engine(database_url, pool_pre_ping=True)
    connection = engine.connect()
    outer_transaction = connection.begin()
    test_factory = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")

    def override_database():
        with test_factory() as session:
            yield session

    app.dependency_overrides[database_session] = override_database
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    outer_transaction.rollback()
    connection.close()
    engine.dispose()

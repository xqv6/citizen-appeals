import os

import pytest
from mysql.connector import Error as MySQLError

from app.database import AppealRepository, Database
from app.services import AppealService


@pytest.fixture
def database():
    db = Database(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        name=os.getenv("TEST_DB_NAME", "citizen_appeals_test"),
    )
    try:
        db.connect()
    except MySQLError as error:
        pytest.skip(f"MySQL недоступен: {error}")
    db.drop_tables()
    db.create_tables()
    yield db
    db.drop_tables()
    db.close()


@pytest.fixture
def service(database):
    return AppealService(AppealRepository(database))

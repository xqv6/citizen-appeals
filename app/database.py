import os
import re
from datetime import date
from pathlib import Path

import mysql.connector

from app.models import Appeal, Category, Executor, Status

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"
NAME_PATTERN = re.compile(r"[A-Za-z0-9_]+")


class Database:
    def __init__(self, host: str, port: int, user: str, password: str, name: str):
        if not NAME_PATTERN.fullmatch(name):
            raise ValueError("Имя базы данных может содержать только латинские буквы, цифры и _")
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.name = name
        self.connection = None

    @classmethod
    def from_env(cls) -> "Database":
        return cls(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            name=os.getenv("DB_NAME", "citizen_appeals"),
        )

    def _server_connection(self):
        return mysql.connector.connect(
            host=self.host, port=self.port, user=self.user, password=self.password
        )

    def connect(self) -> None:
        server = self._server_connection()
        cursor = server.cursor()
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{self.name}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        cursor.close()
        server.close()
        self.connection = mysql.connector.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.name,
        )

    def create_tables(self) -> None:
        statements = SCHEMA_PATH.read_text(encoding="utf-8").split(";")
        cursor = self.connection.cursor()
        for statement in statements:
            if statement.strip():
                cursor.execute(statement)
        cursor.close()
        self.connection.commit()

    def drop_tables(self) -> None:
        cursor = self.connection.cursor()
        cursor.execute("DROP TABLE IF EXISTS appeals, executors, categories")
        cursor.close()
        self.connection.commit()

    def close(self) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None


class AppealRepository:
    SORT_COLUMNS = {
        "deadline": "a.deadline",
        "created": "a.created_date",
        "status": "a.status",
        "id": "a.id",
    }

    BASE_SELECT = """
        SELECT a.id, a.citizen_name, a.contact, a.text, a.category_id, a.executor_id,
               a.status, a.created_date, a.deadline,
               c.name AS category_name,
               COALESCE(e.full_name, '') AS executor_name
        FROM appeals a
        JOIN categories c ON c.id = a.category_id
        LEFT JOIN executors e ON e.id = a.executor_id
    """

    def __init__(self, database: Database):
        self.db = database

    def _fetch_all(self, query: str, params: tuple = ()) -> list[dict]:
        cursor = self.db.connection.cursor(dictionary=True)
        cursor.execute(query, params)
        rows = cursor.fetchall()
        cursor.close()
        return rows

    def _fetch_one(self, query: str, params: tuple = ()) -> dict | None:
        rows = self._fetch_all(query, params)
        return rows[0] if rows else None

    def _write(self, query: str, params: tuple = ()) -> int:
        cursor = self.db.connection.cursor()
        cursor.execute(query, params)
        self.db.connection.commit()
        last_id = cursor.lastrowid
        cursor.close()
        return last_id

    @staticmethod
    def _to_appeal(row: dict) -> Appeal:
        return Appeal(
            id=row["id"],
            citizen_name=row["citizen_name"],
            contact=row["contact"],
            text=row["text"],
            category_id=row["category_id"],
            executor_id=row["executor_id"],
            status=Status(row["status"]),
            created_date=row["created_date"],
            deadline=row["deadline"],
            category_name=row["category_name"],
            executor_name=row["executor_name"],
        )

    def add_category(self, name: str) -> Category:
        category_id = self._write("INSERT INTO categories (name) VALUES (%s)", (name,))
        return Category(id=category_id, name=name)

    def find_category(self, category_id: int) -> Category | None:
        row = self._fetch_one("SELECT id, name FROM categories WHERE id = %s", (category_id,))
        return Category(**row) if row else None

    def find_category_by_name(self, name: str) -> Category | None:
        row = self._fetch_one("SELECT id, name FROM categories WHERE name = %s", (name,))
        return Category(**row) if row else None

    def list_categories(self) -> list[Category]:
        return [Category(**row) for row in self._fetch_all("SELECT id, name FROM categories ORDER BY name")]

    def add_executor(self, full_name: str, position: str) -> Executor:
        executor_id = self._write(
            "INSERT INTO executors (full_name, position) VALUES (%s, %s)", (full_name, position)
        )
        return Executor(id=executor_id, full_name=full_name, position=position)

    def find_executor(self, executor_id: int) -> Executor | None:
        row = self._fetch_one(
            "SELECT id, full_name, position FROM executors WHERE id = %s", (executor_id,)
        )
        return Executor(**row) if row else None

    def list_executors(self) -> list[Executor]:
        rows = self._fetch_all("SELECT id, full_name, position FROM executors ORDER BY full_name")
        return [Executor(**row) for row in rows]

    def add_appeal(self, appeal: Appeal) -> Appeal:
        appeal.id = self._write(
            """
            INSERT INTO appeals (citizen_name, contact, text, category_id, executor_id,
                                 status, created_date, deadline)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                appeal.citizen_name,
                appeal.contact,
                appeal.text,
                appeal.category_id,
                appeal.executor_id,
                appeal.status.value,
                appeal.created_date,
                appeal.deadline,
            ),
        )
        return self.get_appeal(appeal.id)

    def get_appeal(self, appeal_id: int) -> Appeal | None:
        row = self._fetch_one(self.BASE_SELECT + " WHERE a.id = %s", (appeal_id,))
        return self._to_appeal(row) if row else None

    def update_appeal(self, appeal: Appeal) -> None:
        self._write(
            """
            UPDATE appeals
            SET citizen_name = %s, contact = %s, text = %s, category_id = %s,
                executor_id = %s, status = %s, deadline = %s
            WHERE id = %s
            """,
            (
                appeal.citizen_name,
                appeal.contact,
                appeal.text,
                appeal.category_id,
                appeal.executor_id,
                appeal.status.value,
                appeal.deadline,
                appeal.id,
            ),
        )

    def delete_appeal(self, appeal_id: int) -> None:
        self._write("DELETE FROM appeals WHERE id = %s", (appeal_id,))

    def list_appeals(
        self,
        sort_by: str,
        search: str | None = None,
        status: Status | None = None,
        category_id: int | None = None,
        executor_id: int | None = None,
    ) -> list[Appeal]:
        conditions: list[str] = []
        params: list = []
        if search:
            conditions.append("(a.text LIKE %s OR a.citizen_name LIKE %s)")
            params.extend([f"%{search}%", f"%{search}%"])
        if status is not None:
            conditions.append("a.status = %s")
            params.append(status.value)
        if category_id is not None:
            conditions.append("a.category_id = %s")
            params.append(category_id)
        if executor_id is not None:
            conditions.append("a.executor_id = %s")
            params.append(executor_id)
        where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
        query = f"{self.BASE_SELECT}{where} ORDER BY {self.SORT_COLUMNS[sort_by]}, a.id"
        return [self._to_appeal(row) for row in self._fetch_all(query, tuple(params))]

    def list_overdue(self, today: date) -> list[Appeal]:
        query = (
            self.BASE_SELECT
            + " WHERE a.status <> %s AND a.deadline < %s ORDER BY a.deadline, a.id"
        )
        rows = self._fetch_all(query, (Status.DONE.value, today))
        return [self._to_appeal(row) for row in rows]

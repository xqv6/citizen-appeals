from dataclasses import dataclass
from datetime import date
from enum import Enum


class Status(str, Enum):
    NEW = "Новое"
    IN_PROGRESS = "В работе"
    DONE = "Рассмотрено"


@dataclass
class Category:
    id: int
    name: str


@dataclass
class Executor:
    id: int
    full_name: str
    position: str


@dataclass
class Appeal:
    id: int | None
    citizen_name: str
    contact: str
    text: str
    category_id: int
    status: Status
    created_date: date
    deadline: date
    executor_id: int | None = None
    category_name: str = ""
    executor_name: str = ""

    def is_overdue(self, today: date) -> bool:
        return self.status != Status.DONE and today > self.deadline

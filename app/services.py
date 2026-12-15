from datetime import date, timedelta

from app.database import AppealRepository
from app.models import Appeal, Category, Executor, Status
from app.validators import (
    MAX_NAME_LENGTH,
    MAX_TEXT_LENGTH,
    ValidationError,
    require_text,
    validate_contact,
    validate_deadline,
    validate_positive_id,
    validate_status,
)

DEFAULT_TERM_DAYS = 30
SORT_FIELDS = ("deadline", "created", "status", "id")


class NotFoundError(LookupError):
    """Запрошенная запись не найдена."""


class AppealService:
    def __init__(self, repository: AppealRepository):
        self.repo = repository

    def add_category(self, name: str) -> Category:
        name = require_text(name, "Название категории", 100)
        if self.repo.find_category_by_name(name):
            raise ValidationError(f"Категория «{name}» уже существует")
        return self.repo.add_category(name)

    def list_categories(self) -> list[Category]:
        return self.repo.list_categories()

    def add_executor(self, full_name: str, position: str) -> Executor:
        full_name = require_text(full_name, "ФИО исполнителя", MAX_NAME_LENGTH)
        position = require_text(position, "Должность", 100)
        return self.repo.add_executor(full_name, position)

    def list_executors(self) -> list[Executor]:
        return self.repo.list_executors()

    def get_category(self, category_id: int) -> Category:
        category = self.repo.find_category(validate_positive_id(category_id, "Категория"))
        if category is None:
            raise NotFoundError(f"Категория с номером {category_id} не найдена")
        return category

    def get_executor(self, executor_id: int) -> Executor:
        executor = self.repo.find_executor(validate_positive_id(executor_id, "Исполнитель"))
        if executor is None:
            raise NotFoundError(f"Исполнитель с номером {executor_id} не найден")
        return executor

    def get_appeal(self, appeal_id: int) -> Appeal:
        appeal = self.repo.get_appeal(validate_positive_id(appeal_id, "Номер обращения"))
        if appeal is None:
            raise NotFoundError(f"Обращение с номером {appeal_id} не найдено")
        return appeal

    def register_appeal(
        self,
        citizen_name: str,
        contact: str,
        text: str,
        category_id: int,
        created_date: date,
        term_days: int = DEFAULT_TERM_DAYS,
    ) -> Appeal:
        citizen_name = require_text(citizen_name, "ФИО заявителя", MAX_NAME_LENGTH)
        contact = validate_contact(contact)
        text = require_text(text, "Текст обращения", MAX_TEXT_LENGTH)
        self.get_category(category_id)
        deadline = validate_deadline(created_date, created_date + timedelta(days=term_days))
        appeal = Appeal(
            id=None,
            citizen_name=citizen_name,
            contact=contact,
            text=text,
            category_id=validate_positive_id(category_id, "Категория"),
            status=Status.NEW,
            created_date=created_date,
            deadline=deadline,
        )
        return self.repo.add_appeal(appeal)

    def edit_appeal(
        self,
        appeal_id: int,
        citizen_name: str | None = None,
        contact: str | None = None,
        text: str | None = None,
    ) -> Appeal:
        appeal = self.get_appeal(appeal_id)
        if citizen_name is not None:
            appeal.citizen_name = require_text(citizen_name, "ФИО заявителя", MAX_NAME_LENGTH)
        if contact is not None:
            appeal.contact = validate_contact(contact)
        if text is not None:
            appeal.text = require_text(text, "Текст обращения", MAX_TEXT_LENGTH)
        self.repo.update_appeal(appeal)
        return self.get_appeal(appeal_id)

    def assign_executor(self, appeal_id: int, executor_id: int) -> Appeal:
        appeal = self.get_appeal(appeal_id)
        executor = self.get_executor(executor_id)
        appeal.executor_id = executor.id
        if appeal.status == Status.NEW:
            appeal.status = Status.IN_PROGRESS
        self.repo.update_appeal(appeal)
        return self.get_appeal(appeal_id)

    def change_status(self, appeal_id: int, status_value: str) -> Appeal:
        appeal = self.get_appeal(appeal_id)
        status = validate_status(status_value)
        if status != Status.NEW and appeal.executor_id is None:
            raise ValidationError("Нельзя изменить статус без назначенного исполнителя")
        appeal.status = status
        self.repo.update_appeal(appeal)
        return self.get_appeal(appeal_id)

    def delete_appeal(self, appeal_id: int) -> None:
        self.get_appeal(appeal_id)
        self.repo.delete_appeal(appeal_id)

    def find_appeals(
        self,
        search: str | None = None,
        status_value: str | None = None,
        category_id: int | None = None,
        executor_id: int | None = None,
        sort_by: str = "deadline",
    ) -> list[Appeal]:
        if sort_by not in SORT_FIELDS:
            raise ValidationError(f"Сортировка должна быть одной из: {', '.join(SORT_FIELDS)}")
        status = validate_status(status_value) if status_value else None
        if category_id is not None:
            category_id = validate_positive_id(category_id, "Категория")
        if executor_id is not None:
            executor_id = validate_positive_id(executor_id, "Исполнитель")
        return self.repo.list_appeals(
            sort_by=sort_by,
            search=search.strip() if search else None,
            status=status,
            category_id=category_id,
            executor_id=executor_id,
        )

    def overdue_appeals(self, today: date) -> list[Appeal]:
        return self.repo.list_overdue(today)

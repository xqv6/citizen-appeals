from datetime import date

import pytest

from app.models import Status
from app.services import NotFoundError
from app.validators import ValidationError

CREATED = date(2026, 12, 1)


@pytest.fixture
def category(service):
    return service.add_category("Жилищные вопросы")


@pytest.fixture
def executor(service):
    return service.add_executor("Смирнова Анна Павловна", "Начальник отдела")


def register(service, category, text="Нет горячей воды", created=CREATED, citizen="Иванов Иван"):
    return service.register_appeal(citizen, "ivanov@mail.ru", text, category.id, created)


def test_register_appeal_sets_new_status_and_30_day_deadline(service, category):
    appeal = register(service, category)
    assert appeal.id is not None
    assert appeal.status == Status.NEW
    assert appeal.deadline == date(2026, 12, 31)
    assert appeal.category_name == "Жилищные вопросы"


def test_register_appeal_rejects_empty_text(service, category):
    with pytest.raises(ValidationError):
        register(service, category, text="   ")


def test_register_appeal_rejects_unknown_category(service):
    with pytest.raises(NotFoundError):
        service.register_appeal("Иванов", "ivanov@mail.ru", "Текст", 999, CREATED)


def test_duplicate_category_name_is_rejected(service, category):
    with pytest.raises(ValidationError):
        service.add_category("Жилищные вопросы")


def test_assign_executor_moves_new_appeal_in_progress(service, category, executor):
    appeal = register(service, category)
    updated = service.assign_executor(appeal.id, executor.id)
    assert updated.executor_id == executor.id
    assert updated.status == Status.IN_PROGRESS
    assert updated.executor_name == "Смирнова Анна Павловна"


def test_status_cannot_be_done_without_executor(service, category):
    appeal = register(service, category)
    with pytest.raises(ValidationError):
        service.change_status(appeal.id, "Рассмотрено")


def test_finished_appeal_is_not_overdue(service, category, executor):
    appeal = register(service, category)
    service.assign_executor(appeal.id, executor.id)
    service.change_status(appeal.id, "Рассмотрено")
    assert service.overdue_appeals(date(2027, 2, 1)) == []


def test_overdue_appeals_returns_only_unfinished_past_deadline(service, category, executor):
    late = register(service, category, text="Просроченное", created=date(2026, 10, 1))
    fresh = register(service, category, text="Свежее", created=date(2026, 12, 10))
    service.assign_executor(late.id, executor.id)
    overdue = service.overdue_appeals(date(2026, 12, 15))
    assert [item.id for item in overdue] == [late.id]
    assert fresh.id not in [item.id for item in overdue]


def test_search_finds_appeal_by_text_fragment(service, category):
    register(service, category, text="Не работает лифт в подъезде")
    register(service, category, text="Шумные соседи по ночам")
    found = service.find_appeals(search="лифт")
    assert len(found) == 1
    assert "лифт" in found[0].text


def test_filter_by_status_and_category(service, category, executor):
    other = service.add_category("Транспорт")
    first = register(service, category)
    register(service, other, text="Нет остановки автобуса")
    service.assign_executor(first.id, executor.id)
    result = service.find_appeals(status_value="В работе", category_id=category.id)
    assert [item.id for item in result] == [first.id]


def test_sort_by_deadline_orders_earliest_first(service, category):
    later = register(service, category, created=date(2026, 12, 10), text="Позже")
    earlier = register(service, category, created=date(2026, 11, 1), text="Раньше")
    result = service.find_appeals(sort_by="deadline")
    assert [item.id for item in result] == [earlier.id, later.id]


def test_edit_appeal_changes_citizen_name(service, category):
    appeal = register(service, category)
    updated = service.edit_appeal(appeal.id, citizen_name="Петров Пётр")
    assert updated.citizen_name == "Петров Пётр"
    assert updated.text == appeal.text


def test_deleted_appeal_cannot_be_found(service, category):
    appeal = register(service, category)
    service.delete_appeal(appeal.id)
    with pytest.raises(NotFoundError):
        service.get_appeal(appeal.id)


def test_invalid_sort_field_is_rejected(service):
    with pytest.raises(ValidationError):
        service.find_appeals(sort_by="drop table")

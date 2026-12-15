from datetime import date

from mysql.connector import Error as MySQLError

from app.models import Appeal
from app.services import AppealService, NotFoundError
from app.validators import ValidationError, parse_date

MENU = """
=== Система учета обращений граждан ===
1 - Зарегистрировать обращение
2 - Список обращений (поиск, фильтр, сортировка)
3 - Назначить исполнителя
4 - Изменить статус обращения
5 - Редактировать обращение
6 - Удалить обращение
7 - Просроченные обращения
8 - Категории и исполнители
0 - Выход
"""

SORT_MENU = "Сортировка: 1 - по сроку, 2 - по дате обращения, 3 - по статусу, 4 - по номеру"
SORT_CHOICES = {"1": "deadline", "2": "created", "3": "status", "4": "id"}


class ConsoleInterface:
    def __init__(self, service: AppealService, input_func=input, output_func=print):
        self.service = service
        self.ask = input_func
        self.out = output_func

    def run(self) -> None:
        actions = {
            "1": self.register,
            "2": self.list_appeals,
            "3": self.assign,
            "4": self.change_status,
            "5": self.edit,
            "6": self.delete,
            "7": self.overdue,
            "8": self.references,
        }
        while True:
            self.out(MENU)
            choice = self.ask("Выберите пункт: ").strip()
            if choice == "0":
                self.out("Работа завершена")
                return
            action = actions.get(choice)
            if action is None:
                self.out("Неизвестный пункт меню")
                continue
            try:
                action()
            except (ValidationError, NotFoundError) as error:
                self.out(f"Ошибка: {error}")
            except MySQLError as error:
                self.out(f"Ошибка базы данных: {error}")

    def register(self) -> None:
        citizen = self.ask("ФИО заявителя: ")
        contact = self.ask("Контакт (email или телефон): ")
        text = self.ask("Текст обращения: ")
        self.show_categories()
        category_id = self.ask("Номер категории: ")
        created = self.ask("Дата обращения (ГГГГ-ММ-ДД, пусто - сегодня): ").strip()
        created_date = parse_date(created, "Дата обращения") if created else date.today()
        appeal = self.service.register_appeal(citizen, contact, text, category_id, created_date)
        self.out(f"Обращение №{appeal.id} зарегистрировано, срок рассмотрения: {appeal.deadline}")

    def list_appeals(self) -> None:
        search = self.ask("Поиск по тексту или ФИО (пусто - без поиска): ").strip()
        status = self.ask("Статус (Новое / В работе / Рассмотрено, пусто - любой): ").strip()
        self.show_categories()
        category = self.ask("Номер категории (пусто - любая): ").strip()
        self.out(SORT_MENU)
        sort_choice = self.ask("Сортировка: ").strip() or "1"
        if sort_choice not in SORT_CHOICES:
            raise ValidationError("Неизвестный вариант сортировки")
        appeals = self.service.find_appeals(
            search=search or None,
            status_value=status or None,
            category_id=category or None,
            sort_by=SORT_CHOICES[sort_choice],
        )
        self.print_appeals(appeals)

    def assign(self) -> None:
        appeal_id = self.ask("Номер обращения: ")
        self.show_executors()
        executor_id = self.ask("Номер исполнителя: ")
        appeal = self.service.assign_executor(appeal_id, executor_id)
        self.out(f"Обращению №{appeal.id} назначен исполнитель, статус: {appeal.status.value}")

    def change_status(self) -> None:
        appeal_id = self.ask("Номер обращения: ")
        status = self.ask("Новый статус (Новое / В работе / Рассмотрено): ")
        appeal = self.service.change_status(appeal_id, status)
        self.out(f"Статус обращения №{appeal.id}: {appeal.status.value}")

    def edit(self) -> None:
        appeal_id = self.ask("Номер обращения: ")
        self.out("Пустой ответ означает, что поле не меняется")
        citizen = self.ask("Новое ФИО заявителя: ").strip() or None
        contact = self.ask("Новый контакт: ").strip() or None
        text = self.ask("Новый текст обращения: ").strip() or None
        appeal = self.service.edit_appeal(appeal_id, citizen, contact, text)
        self.out(f"Обращение №{appeal.id} обновлено")

    def delete(self) -> None:
        appeal_id = self.ask("Номер обращения: ")
        confirm = self.ask("Удалить обращение? (да/нет): ").strip().lower()
        if confirm == "да":
            self.service.delete_appeal(appeal_id)
            self.out("Обращение удалено")
        else:
            self.out("Удаление отменено")

    def overdue(self) -> None:
        self.print_appeals(self.service.overdue_appeals(date.today()))

    def references(self) -> None:
        self.out("Категории:")
        self.show_categories()
        self.out("Исполнители:")
        self.show_executors()
        choice = self.ask("Добавить категорию (1), исполнителя (2), Enter - назад: ").strip()
        if choice == "1":
            self.service.add_category(self.ask("Название категории: "))
            self.out("Категория добавлена")
        elif choice == "2":
            full_name = self.ask("ФИО исполнителя: ")
            position = self.ask("Должность: ")
            self.service.add_executor(full_name, position)
            self.out("Исполнитель добавлен")

    def show_categories(self) -> None:
        for category in self.service.list_categories():
            self.out(f"  {category.id}. {category.name}")

    def show_executors(self) -> None:
        for executor in self.service.list_executors():
            self.out(f"  {executor.id}. {executor.full_name} ({executor.position})")

    def print_appeals(self, appeals: list[Appeal]) -> None:
        if not appeals:
            self.out("Обращения не найдены")
            return
        today = date.today()
        for appeal in appeals:
            overdue = " [ПРОСРОЧЕНО]" if appeal.is_overdue(today) else ""
            self.out(
                f"№{appeal.id} | {appeal.created_date} | срок {appeal.deadline}{overdue} | "
                f"{appeal.status.value} | {appeal.category_name} | "
                f"исполнитель: {appeal.executor_name or '-'} | {appeal.citizen_name}"
            )

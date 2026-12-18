"""Графический интерфейс приложения на стандартном tkinter/ttk.

Все операции выполняются через AppealService, поэтому правила проверки данных,
статусов и сроков одинаковы для GUI и консольного режима.
"""
from __future__ import annotations

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk

from mysql.connector import Error as MySQLError

from app.models import Appeal, Status
from app.services import AppealService, NotFoundError
from app.validators import ValidationError, parse_date

SORT_CHOICES = {
    "по сроку рассмотрения": "deadline",
    "по дате обращения": "created",
    "по статусу": "status",
    "по номеру": "id",
}
STATUS_VALUES = [s.value for s in Status]


class AppealDialog(tk.Toplevel):
    """Форма добавления или редактирования обращения."""

    def __init__(self, master: "AppealsApp", categories: list, appeal: Appeal | None = None):
        super().__init__(master)
        self.master_app = master
        self.appeal = appeal
        self.category_map = {c.name: c.id for c in categories}
        self.result = None

        self.title("Редактирование обращения" if appeal else "Новое обращение")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        body = ttk.Frame(self, padding=12)
        body.grid(row=0, column=0, sticky="nsew")

        ttk.Label(body, text="ФИО заявителя:").grid(row=0, column=0, sticky="w", pady=4)
        self.name_var = tk.StringVar(value=appeal.citizen_name if appeal else "")
        ttk.Entry(body, textvariable=self.name_var, width=52).grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(body, text="Контакт (email/телефон):").grid(row=1, column=0, sticky="w", pady=4)
        self.contact_var = tk.StringVar(value=appeal.contact if appeal else "")
        ttk.Entry(body, textvariable=self.contact_var, width=52).grid(row=1, column=1, sticky="ew", pady=4)

        ttk.Label(body, text="Категория:").grid(row=2, column=0, sticky="w", pady=4)
        self.category_var = tk.StringVar()
        self.category_combo = ttk.Combobox(body, textvariable=self.category_var, values=list(self.category_map), state="readonly", width=49)
        self.category_combo.grid(row=2, column=1, sticky="ew", pady=4)
        if appeal:
            for name, cid in self.category_map.items():
                if cid == appeal.category_id:
                    self.category_var.set(name)
                    break
        elif categories:
            self.category_var.set(categories[0].name)

        ttk.Label(body, text="Дата обращения (ГГГГ-ММ-ДД):").grid(row=3, column=0, sticky="w", pady=4)
        self.date_var = tk.StringVar(value=(appeal.created_date.isoformat() if appeal else date.today().isoformat()))
        self.date_entry = ttk.Entry(body, textvariable=self.date_var, width=52)
        self.date_entry.grid(row=3, column=1, sticky="ew", pady=4)
        if appeal:
            self.date_entry.configure(state="disabled")

        ttk.Label(body, text="Срок рассмотрения (дней):").grid(row=4, column=0, sticky="w", pady=4)
        self.term_var = tk.StringVar(value="30")
        self.term_entry = ttk.Entry(body, textvariable=self.term_var, width=52)
        self.term_entry.grid(row=4, column=1, sticky="ew", pady=4)
        if appeal:
            self.term_entry.configure(state="disabled")

        ttk.Label(body, text="Текст обращения:").grid(row=5, column=0, sticky="nw", pady=4)
        self.text_widget = tk.Text(body, width=52, height=8, wrap="word")
        self.text_widget.grid(row=5, column=1, sticky="ew", pady=4)
        if appeal:
            self.text_widget.insert("1.0", appeal.text)

        buttons = ttk.Frame(body)
        buttons.grid(row=6, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="Сохранить", command=self.save).pack(side="left", padx=4)
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="left")

        self.bind("<Escape>", lambda _: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._center()

    def _center(self) -> None:
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = self.master.winfo_rootx() + (self.master.winfo_width() - w) // 2
        y = self.master.winfo_rooty() + (self.master.winfo_height() - h) // 2
        self.geometry(f"+{max(x,0)}+{max(y,0)}")

    def save(self) -> None:
        category_name = self.category_var.get().strip()
        if category_name not in self.category_map:
            messagebox.showerror("Ошибка", "Выберите категорию", parent=self)
            return
        category_id = self.category_map[category_name]
        text = self.text_widget.get("1.0", "end").strip()
        try:
            if self.appeal:
                self.result = self.master_app.service.edit_appeal(
                    self.appeal.id, self.name_var.get(), self.contact_var.get(), text
                )
            else:
                created = parse_date(self.date_var.get(), "Дата обращения")
                try:
                    term_days = int(self.term_var.get().strip())
                except ValueError:
                    raise ValidationError("Срок рассмотрения должен быть целым числом дней")
                self.result = self.master_app.service.register_appeal(
                    self.name_var.get(), self.contact_var.get(), text, category_id, created, term_days
                )
            self.destroy()
        except (ValidationError, NotFoundError, MySQLError) as error:
            messagebox.showerror("Ошибка", str(error), parent=self)


class ChoiceDialog(tk.Toplevel):
    """Диалог выбора одного значения из списка."""

    def __init__(self, master: tk.Misc, title: str, label: str, values: list[str]):
        super().__init__(master)
        self.title(title)
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.result: str | None = None

        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=label).pack(anchor="w", pady=(0, 4))
        self.var = tk.StringVar(value=values[0] if values else "")
        combo = ttk.Combobox(body, textvariable=self.var, values=values, state="readonly", width=40)
        combo.pack(fill="x")
        buttons = ttk.Frame(body)
        buttons.pack(anchor="e", pady=(10, 0))
        ttk.Button(buttons, text="OK", command=self.confirm).pack(side="left", padx=4)
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda _: self.destroy())

    def confirm(self) -> None:
        value = self.var.get().strip()
        if not value:
            messagebox.showerror("Ошибка", "Выберите значение", parent=self)
            return
        self.result = value
        self.destroy()


class ReferenceDialog(tk.Toplevel):
    """Диалог добавления записи в справочник."""

    def __init__(self, master: tk.Misc, title: str, fields: list[str]):
        super().__init__(master)
        self.title(title)
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.result: list[str] | None = None

        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)
        self.vars: list[tk.StringVar] = []
        for i, field in enumerate(fields):
            ttk.Label(body, text=field).grid(row=i, column=0, sticky="w", pady=4)
            var = tk.StringVar()
            ttk.Entry(body, textvariable=var, width=40).grid(row=i, column=1, sticky="ew", pady=4)
            self.vars.append(var)
        buttons = ttk.Frame(body)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="Добавить", command=self.confirm).pack(side="left", padx=4)
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda _: self.destroy())

    def confirm(self) -> None:
        values = [v.get().strip() for v in self.vars]
        if any(not v for v in values):
            messagebox.showerror("Ошибка", "Заполните все поля", parent=self)
            return
        self.result = values
        self.destroy()


class AppealsApp(tk.Tk):
    """Главное окно приложения (стандартный tkinter/ttk)."""

    def __init__(self, service: AppealService):
        super().__init__()
        self.service = service
        self.selected_id: int | None = None
        self.categories = []
        self.executors = []

        self.title("Система учета обращений граждан")
        self.geometry("1200x720")
        self.minsize(980, 600)

        self._build_ui()
        self.refresh_all()

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=8)
        top.pack(fill="both", expand=True)

        # Верхняя панель действий
        actions = ttk.Frame(top)
        actions.pack(fill="x", pady=(0, 6))
        ttk.Button(actions, text="Добавить", command=self.add_appeal).pack(side="left", padx=2)
        ttk.Button(actions, text="Изменить", command=self.edit_appeal).pack(side="left", padx=2)
        ttk.Button(actions, text="Удалить", command=self.delete_appeal).pack(side="left", padx=2)
        ttk.Button(actions, text="Назначить исполнителя", command=self.assign_executor).pack(side="left", padx=10)
        ttk.Button(actions, text="Сменить статус", command=self.change_status).pack(side="left", padx=2)
        ttk.Button(actions, text="Обновить", command=self.refresh_all).pack(side="right", padx=2)

        # Фильтры
        filters = ttk.LabelFrame(top, text="Поиск / фильтр / сортировка", padding=6)
        filters.pack(fill="x", pady=(0, 6))

        ttk.Label(filters, text="Поиск:").grid(row=0, column=0, sticky="w", padx=4)
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(filters, textvariable=self.search_var, width=28)
        search_entry.grid(row=0, column=1, sticky="w", padx=4)
        search_entry.bind("<Return>", lambda _: self.refresh_all())

        ttk.Label(filters, text="Статус:").grid(row=0, column=2, sticky="w", padx=4)
        self.status_var = tk.StringVar(value="")
        self.status_combo = ttk.Combobox(filters, textvariable=self.status_var, values=[""] + STATUS_VALUES, state="readonly", width=16)
        self.status_combo.grid(row=0, column=3, sticky="w", padx=4)

        ttk.Label(filters, text="Категория:").grid(row=0, column=4, sticky="w", padx=4)
        self.category_filter_var = tk.StringVar(value="")
        self.category_filter = ttk.Combobox(filters, textvariable=self.category_filter_var, values=[""], state="readonly", width=20)
        self.category_filter.grid(row=0, column=5, sticky="w", padx=4)

        ttk.Label(filters, text="Исполнитель:").grid(row=0, column=6, sticky="w", padx=4)
        self.executor_filter_var = tk.StringVar(value="")
        self.executor_filter = ttk.Combobox(filters, textvariable=self.executor_filter_var, values=[""], state="readonly", width=24)
        self.executor_filter.grid(row=0, column=7, sticky="w", padx=4)

        ttk.Label(filters, text="Сортировка:").grid(row=1, column=0, sticky="w", padx=4, pady=(6, 0))
        self.sort_var = tk.StringVar(value="по сроку рассмотрения")
        sort_combo = ttk.Combobox(filters, textvariable=self.sort_var, values=list(SORT_CHOICES.keys()), state="readonly", width=25)
        sort_combo.grid(row=1, column=1, sticky="w", padx=4, pady=(6, 0))
        sort_combo.bind("<<ComboboxSelected>>", lambda _: self.refresh_all())

        ttk.Button(filters, text="Применить", command=self.refresh_all).grid(row=1, column=2, padx=4, pady=(6, 0), sticky="w")
        ttk.Button(filters, text="Сбросить", command=self.reset_filters).grid(row=1, column=3, padx=4, pady=(6, 0), sticky="w")

        # Вкладки
        notebook = ttk.Notebook(top)
        notebook.pack(fill="both", expand=True)

        self.tab_appeals = ttk.Frame(notebook, padding=4)
        self.tab_overdue = ttk.Frame(notebook, padding=4)
        self.tab_categories = ttk.Frame(notebook, padding=4)
        self.tab_executors = ttk.Frame(notebook, padding=4)
        notebook.add(self.tab_appeals, text="Обращения")
        notebook.add(self.tab_overdue, text="Просроченные")
        notebook.add(self.tab_categories, text="Категории")
        notebook.add(self.tab_executors, text="Исполнители")

        self.appeals_tree = self._make_appeals_tree(self.tab_appeals)
        self.overdue_tree = self._make_appeals_tree(self.tab_overdue)

        # Справочник категорий
        cat_bar = ttk.Frame(self.tab_categories)
        cat_bar.pack(fill="x", pady=(0, 4))
        ttk.Button(cat_bar, text="Добавить категорию", command=self.add_category).pack(side="left")
        self.categories_tree = self._make_simple_tree(self.tab_categories, [("id", "№", 60), ("name", "Название категории", 500)])

        # Справочник исполнителей
        ex_bar = ttk.Frame(self.tab_executors)
        ex_bar.pack(fill="x", pady=(0, 4))
        ttk.Button(ex_bar, text="Добавить исполнителя", command=self.add_executor).pack(side="left")
        self.executors_tree = self._make_simple_tree(self.tab_executors, [("id", "№", 60), ("full_name", "ФИО", 320), ("position", "Должность", 300)])

        # Строка состояния
        self.status_var_text = tk.StringVar(value="Готово")
        status = ttk.Label(self, textvariable=self.status_var_text, relief="sunken", anchor="w", padding=4)
        status.pack(fill="x", side="bottom")

    def _make_appeals_tree(self, parent: ttk.Frame) -> ttk.Treeview:
        columns = ("id", "created", "deadline", "status", "category", "executor", "citizen", "contact", "text")
        tree = ttk.Treeview(parent, columns=columns, show="headings", selectmode="browse")
        headings = {
            "id": ("№", 50),
            "created": ("Дата", 90),
            "deadline": ("Срок", 90),
            "status": ("Статус", 110),
            "category": ("Категория", 150),
            "executor": ("Исполнитель", 180),
            "citizen": ("Заявитель", 180),
            "contact": ("Контакт", 150),
            "text": ("Текст обращения", 320),
        }
        for col, (title, width) in headings.items():
            tree.heading(col, text=title)
            tree.column(col, width=width, anchor="w")

        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        tree.bind("<<TreeviewSelect>>", self._on_select)
        tree.bind("<Double-1>", lambda _: self.edit_appeal())
        return tree

    def _make_simple_tree(self, parent: ttk.Frame, columns: list[tuple[str, str, int]]) -> ttk.Treeview:
        cols = [c[0] for c in columns]
        tree = ttk.Treeview(parent, columns=cols, show="headings", selectmode="browse")
        for key, title, width in columns:
            tree.heading(key, text=title)
            tree.column(key, width=width, anchor="w")
        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        return tree

    def _on_select(self, _event=None) -> None:
        tree = self._current_tree()
        sel = tree.selection()
        if not sel:
            return
        values = tree.item(sel[0], "values")
        if values:
            try:
                self.selected_id = int(values[0])
            except (TypeError, ValueError):
                pass

    def _current_tree(self) -> ttk.Treeview:
        # Если фокус на вкладке просроченных — используем её, иначе основную
        try:
            focused = self.focus_get()
            if focused is self.overdue_tree:
                return self.overdue_tree
        except Exception:
            pass
        return self.appeals_tree

    def _run(self, action, success: str | None = None):
        try:
            result = action()
            if success:
                self.status_var_text.set(success)
            return result
        except (ValidationError, NotFoundError, MySQLError) as error:
            messagebox.showerror("Ошибка", str(error), parent=self)
            self.status_var_text.set(f"Ошибка: {error}")
            return None

    def refresh_all(self) -> None:
        categories = self._run(lambda: self.service.list_categories())
        executors = self._run(lambda: self.service.list_executors())
        if categories is None or executors is None:
            return
        self.categories = categories
        self.executors = executors

        cat_values = [""] + [c.name for c in categories]
        ex_values = [""] + [e.full_name for e in executors]
        self.category_filter.configure(values=cat_values)
        self.executor_filter.configure(values=ex_values)

        appeals = self._filtered_appeals()
        overdue = self._run(lambda: self.service.overdue_appeals(date.today())) or []
        self._fill_appeals_tree(self.appeals_tree, appeals)
        self._fill_appeals_tree(self.overdue_tree, overdue)
        self._fill_categories()
        self._fill_executors()
        self.status_var_text.set(
            f"Обращений показано: {len(appeals)} | Просроченных: {len(overdue)} | Готово"
        )

    def _filtered_appeals(self) -> list[Appeal]:
        status = self.status_var.get().strip() or None
        category_name = self.category_filter_var.get().strip()
        executor_name = self.executor_filter_var.get().strip()
        category_id = next((c.id for c in self.categories if c.name == category_name), None)
        executor_id = next((e.id for e in self.executors if e.full_name == executor_name), None)
        sort_by = SORT_CHOICES.get(self.sort_var.get(), "deadline")
        return self._run(lambda: self.service.find_appeals(
            search=self.search_var.get().strip() or None,
            status_value=status,
            category_id=category_id,
            executor_id=executor_id,
            sort_by=sort_by,
        )) or []

    def _fill_appeals_tree(self, tree: ttk.Treeview, appeals: list[Appeal]) -> None:
        for item in tree.get_children():
            tree.delete(item)
        today = date.today()
        for a in appeals:
            mark = " (просрочено)" if a.is_overdue(today) else ""
            tree.insert("", "end", iid=f"{tree.winfo_name()}-{a.id}", values=(
                a.id,
                a.created_date.isoformat(),
                a.deadline.isoformat() + mark,
                a.status.value,
                a.category_name,
                a.executor_name or "—",
                a.citizen_name,
                a.contact,
                a.text,
            ))

    def _fill_categories(self) -> None:
        for item in self.categories_tree.get_children():
            self.categories_tree.delete(item)
        for c in self.categories:
            self.categories_tree.insert("", "end", values=(c.id, c.name))

    def _fill_executors(self) -> None:
        for item in self.executors_tree.get_children():
            self.executors_tree.delete(item)
        for e in self.executors:
            self.executors_tree.insert("", "end", values=(e.id, e.full_name, e.position))

    def reset_filters(self) -> None:
        self.search_var.set("")
        self.status_var.set("")
        self.category_filter_var.set("")
        self.executor_filter_var.set("")
        self.sort_var.set("по сроку рассмотрения")
        self.refresh_all()

    def _get_selected_appeal_id(self) -> int | None:
        # проверяем обе таблицы
        for tree in (self.appeals_tree, self.overdue_tree):
            sel = tree.selection()
            if sel:
                values = tree.item(sel[0], "values")
                if values:
                    try:
                        return int(values[0])
                    except (TypeError, ValueError):
                        pass
        if self.selected_id is not None:
            return self.selected_id
        messagebox.showinfo("Выбор", "Сначала выберите обращение в списке.", parent=self)
        return None

    def add_appeal(self) -> None:
        if not self.categories:
            messagebox.showwarning("Нет категорий", "Сначала добавьте хотя бы одну категорию на вкладке «Категории».", parent=self)
            return
        dialog = AppealDialog(self, self.categories)
        self.wait_window(dialog)
        if dialog.result:
            self.refresh_all()
            self.status_var_text.set(f"Обращение №{dialog.result.id} зарегистрировано")

    def edit_appeal(self) -> None:
        appeal_id = self._get_selected_appeal_id()
        if appeal_id is None:
            return
        appeal = self._run(lambda: self.service.get_appeal(appeal_id))
        if appeal is None:
            return
        dialog = AppealDialog(self, self.categories, appeal)
        self.wait_window(dialog)
        if dialog.result:
            self.refresh_all()
            self.status_var_text.set(f"Обращение №{appeal_id} обновлено")

    def delete_appeal(self) -> None:
        appeal_id = self._get_selected_appeal_id()
        if appeal_id is None:
            return
        if not messagebox.askyesno("Подтверждение", f"Удалить обращение №{appeal_id}?", parent=self):
            return
        if self._run(lambda: self.service.delete_appeal(appeal_id), f"Обращение №{appeal_id} удалено") is not None:
            self.selected_id = None
            self.refresh_all()

    def assign_executor(self) -> None:
        appeal_id = self._get_selected_appeal_id()
        if appeal_id is None:
            return
        if not self.executors:
            messagebox.showwarning("Нет исполнителей", "Сначала добавьте исполнителя на вкладке «Исполнители».", parent=self)
            return
        names = [e.full_name for e in self.executors]
        dialog = ChoiceDialog(self, "Назначить исполнителя", "Исполнитель:", names)
        self.wait_window(dialog)
        if not dialog.result:
            return
        executor = next((e for e in self.executors if e.full_name == dialog.result), None)
        if executor is None:
            return
        updated = self._run(lambda: self.service.assign_executor(appeal_id, executor.id))
        if updated:
            self.refresh_all()
            self.status_var_text.set(f"Обращению №{appeal_id} назначен исполнитель: {updated.executor_name}")

    def change_status(self) -> None:
        appeal_id = self._get_selected_appeal_id()
        if appeal_id is None:
            return
        dialog = ChoiceDialog(self, "Смена статуса", "Новый статус:", STATUS_VALUES)
        self.wait_window(dialog)
        if not dialog.result:
            return
        updated = self._run(lambda: self.service.change_status(appeal_id, dialog.result))
        if updated:
            self.refresh_all()
            self.status_var_text.set(f"Статус обращения №{appeal_id}: {updated.status.value}")

    def add_category(self) -> None:
        dialog = ReferenceDialog(self, "Новая категория", ["Название категории:"])
        self.wait_window(dialog)
        if not dialog.result:
            return
        if self._run(lambda: self.service.add_category(dialog.result[0]), "Категория добавлена") is not None:
            self.refresh_all()

    def add_executor(self) -> None:
        dialog = ReferenceDialog(self, "Новый исполнитель", ["ФИО исполнителя:", "Должность:"])
        self.wait_window(dialog)
        if not dialog.result:
            return
        if self._run(lambda: self.service.add_executor(dialog.result[0], dialog.result[1]), "Исполнитель добавлен") is not None:
            self.refresh_all()

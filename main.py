import argparse
from tkinter import messagebox

from mysql.connector import Error as MySQLError

from app.database import AppealRepository, Database
from app.interface import ConsoleInterface
from app.services import AppealService


def _show_error(message: str, gui: bool) -> None:
    """Показывает сообщение об ошибке в окне или в терминале."""
    if gui:
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Система учета обращений граждан", message)
            root.destroy()
            return
        except Exception:
            pass
    print(message)


def main() -> None:
    parser = argparse.ArgumentParser(description="Система учета обращений граждан")
    parser.add_argument(
        "--console", action="store_true",
        help="запустить консольный интерфейс вместо графического",
    )
    args = parser.parse_args()
    gui = not args.console

    database = Database.from_env()
    try:
        database.connect()
        database.create_tables()
    except MySQLError as error:
        _show_error(f"Не удалось подключиться к MySQL: {error}", gui)
        return

    try:
        repo = AppealRepository(database)
        repo.seed_demo_data()
        service = AppealService(repo)
        if gui:
            from app.gui import AppealsApp
            AppealsApp(service).mainloop()
        else:
            ConsoleInterface(service).run()
    finally:
        database.close()


if __name__ == "__main__":
    main()

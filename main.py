from mysql.connector import Error as MySQLError

from app.database import AppealRepository, Database
from app.interface import ConsoleInterface
from app.services import AppealService


def main() -> None:
    database = Database.from_env()
    try:
        database.connect()
        database.create_tables()
    except MySQLError as error:
        print(f"Не удалось подключиться к MySQL: {error}")
        return
    try:
        service = AppealService(AppealRepository(database))
        ConsoleInterface(service).run()
    finally:
        database.close()


if __name__ == "__main__":
    main()

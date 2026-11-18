
import sqlite3
from pathlib import Path

from werkzeug.security import generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "database.db"


def init_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA foreign_keys = ON")

        # Пользователи
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('admin', 'student')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Направления обучения
        connection.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT
            )
        """)

        # Индивидуальные программы учеников
        connection.execute("""
            CREATE TABLE IF NOT EXISTS enrollments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                course_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'completed')),
                started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                completed_at TEXT,
                teacher_comment TEXT,
                comment_updated_at TEXT,
                FOREIGN KEY (student_id) REFERENCES users(id),
                FOREIGN KEY (course_id) REFERENCES courses(id)
            )
        """)

        # Темы индивидуальных программ
        connection.execute("""
            CREATE TABLE IF NOT EXISTS topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                enrollment_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                status TEXT NOT NULL DEFAULT 'locked'
                    CHECK (status IN ('locked', 'in_progress', 'completed')),
                availability TEXT NOT NULL DEFAULT 'locked'
                    CHECK (availability IN ('locked', 'open')),
                progress TEXT NOT NULL DEFAULT 'not_started'
                    CHECK (progress IN ('not_started', 'in_progress', 'completed')),
                position INTEGER NOT NULL DEFAULT 0,
                status_updated_at TEXT,
                FOREIGN KEY (enrollment_id) REFERENCES enrollments(id)
            )
        """)

        # Проверяем существующие поля таблицы topics
        topic_columns = {
            column["name"]
            for column in connection.execute(
                "PRAGMA table_info(topics)"
            ).fetchall()
        }

        migration_needed = (
            "availability" not in topic_columns
            or "progress" not in topic_columns
        )

        # Добавляем доступность, если её ещё нет
        if "availability" not in topic_columns:
            connection.execute("""
                ALTER TABLE topics
                ADD COLUMN availability TEXT NOT NULL DEFAULT 'locked'
                CHECK (availability IN ('locked', 'open'))
            """)

        # Добавляем прогресс, если его ещё нет
        if "progress" not in topic_columns:
            connection.execute("""
                ALTER TABLE topics
                ADD COLUMN progress TEXT NOT NULL DEFAULT 'not_started'
                CHECK (progress IN ('not_started', 'in_progress', 'completed'))
            """)

        # Переносим старые статусы в новые поля
        if migration_needed:
            connection.execute("""
                UPDATE topics
                SET
                    availability = CASE
                        WHEN status = 'locked' THEN 'locked'
                        ELSE 'open'
                    END,
                    progress = CASE
                        WHEN status = 'in_progress' THEN 'in_progress'
                        WHEN status = 'completed' THEN 'completed'
                        ELSE 'not_started'
                    END
            """)

        connection.commit()
        print("Структура базы данных проверена.")

    finally:
        connection.close()


def create_admin():
    connection = sqlite3.connect(DATABASE)

    try:
        admin = connection.execute(
            "SELECT id FROM users WHERE role = 'admin'"
        ).fetchone()

        if admin:
            print("Администратор уже существует. Создание отменено.")
            return

        print("\nСоздание учётной записи администратора")

        name = input("Твоё имя: ").strip()
        username = input("Логин: ").strip()

        if not name or not username:
            print("Имя и логин не могут быть пустыми.")
            return

        existing_user = connection.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        if existing_user:
            print("Такой логин уже занят.")
            return

        while True:
            password = input("Пароль (минимум 12 символов): ")
            password_confirm = input("Повтори пароль: ")

            if len(password) < 12:
                print("Пароль слишком короткий.")
                continue

            if password != password_confirm:
                print("Пароли не совпадают.")
                continue

            break

        password_hash = generate_password_hash(password)

        connection.execute("""
            INSERT INTO users (name, username, password_hash, role)
            VALUES (?, ?, ?, 'admin')
        """, (name, username, password_hash))

        connection.commit()

        print("\nАдминистратор успешно создан.")

    finally:
        connection.close()


if __name__ == "__main__":
    init_db()
    create_admin()

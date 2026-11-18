
import sqlite3
from pathlib import Path
from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    abort
)

from werkzeug.security import check_password_hash, generate_password_hash


app = Flask(__name__)
app.config["SECRET_KEY"] = "temporary-development-secret-key"

# Путь к базе данных
BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "database" / "database.db"


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session or session.get("role") != "admin":
            return redirect(url_for("login"))

        return view(*args, **kwargs)

    return wrapped_view


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_db_connection()

        try:
            user = connection.execute(
                "SELECT * FROM users WHERE username = ?",
                (username,)
            ).fetchone()
        finally:
            connection.close()

        if user and check_password_hash(user["password_hash"], password):
            if user["role"] != "admin":
                flash("Эта учётная запись не имеет доступа к админке.")
                return redirect(url_for("login"))

            session.clear()
            session["user_id"] = user["id"]
            session["role"] = user["role"]

            return redirect(url_for("admin"))

        flash("Неверный логин или пароль.")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/admin")
@admin_required
def admin():
    connection = get_db_connection()

    try:
        students = connection.execute(
            """
            SELECT id, name, username, created_at
            FROM users
            WHERE role = ?
            ORDER BY id DESC
            """,
            ("student",)
        ).fetchall()
    finally:
        connection.close()

    return render_template(
        "admin.html",
        students=students
    )


@app.route("/admin/students/add", methods=["POST"])
@admin_required
def add_student():
    name = request.form.get("name", "").strip()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if not name or not username or not password:
        flash("Заполни все поля.")
        return redirect(url_for("admin"))

    if len(password) < 12:
        flash("Пароль должен содержать минимум 12 символов.")
        return redirect(url_for("admin"))

    password_hash = generate_password_hash(password)

    connection = get_db_connection()

    try:
        connection.execute(
            """
            INSERT INTO users (name, username, password_hash, role)
            VALUES (?, ?, ?, ?)
            """,
            (name, username, password_hash, "student")
        )

        connection.commit()

    except sqlite3.IntegrityError:
        flash("Такой логин уже существует.")
        return redirect(url_for("admin"))

    finally:
        connection.close()

    flash("Ученик успешно добавлен.")
    return redirect(url_for("admin"))


@app.route("/admin/students/<int:student_id>")
@admin_required
def student_profile(student_id):
    connection = get_db_connection()

    try:
        student = connection.execute(
            """
            SELECT id, name, username, created_at
            FROM users
            WHERE id = ? AND role = ?
            """,
            (student_id, "student")
        ).fetchone()

        if student is None:
            abort(404)

        programs = connection.execute(
            """
            SELECT
                enrollments.id,
                enrollments.status,
                enrollments.started_at,
                enrollments.completed_at,
                courses.name AS course_name,
                courses.description AS course_description
            FROM enrollments
            JOIN courses ON enrollments.course_id = courses.id
            WHERE enrollments.student_id = ?
            ORDER BY enrollments.id DESC
            """,
            (student_id,)
        ).fetchall()

    finally:
        connection.close()

    return render_template(
        "student.html",
        student=student,
        programs=programs
    )


@app.route("/admin/students/<int:student_id>/courses/add", methods=["POST"])
@admin_required
def add_student_course(student_id):
    course_name = request.form.get("course_name", "").strip()
    course_description = request.form.get("course_description", "").strip()

    if not course_name:
        flash("Укажи название программы.")
        return redirect(url_for("student_profile", student_id=student_id))

    connection = get_db_connection()

    try:
        student = connection.execute(
            "SELECT id FROM users WHERE id = ? AND role = 'student'",
            (student_id,)
        ).fetchone()

        if student is None:
            abort(404)

        course = connection.execute(
            "SELECT id FROM courses WHERE name = ?",
            (course_name,)
        ).fetchone()

        if course is None:
            cursor = connection.execute(
                """
                INSERT INTO courses (name, description)
                VALUES (?, ?)
                """,
                (course_name, course_description)
            )
            course_id = cursor.lastrowid
        else:
            course_id = course["id"]

        existing_program = connection.execute(
            """
            SELECT id FROM enrollments
            WHERE student_id = ? AND course_id = ? AND status = 'active'
            """,
            (student_id, course_id)
        ).fetchone()

        if existing_program:
            flash("У ученика уже есть активная программа этого направления.")
        else:
            connection.execute(
                """
                INSERT INTO enrollments (student_id, course_id)
                VALUES (?, ?)
                """,
                (student_id, course_id)
            )
            connection.commit()
            flash("Программа обучения успешно создана.")

    finally:
        connection.close()

    return redirect(url_for("student_profile", student_id=student_id))


@app.route("/admin/programs/<int:program_id>")
@admin_required
def program_editor(program_id):
    connection = get_db_connection()

    try:
        program = connection.execute(
            """
            SELECT
                enrollments.id,
                enrollments.status,
                enrollments.started_at,
                enrollments.completed_at,
                enrollments.teacher_comment,
                courses.name AS course_name,
                courses.description AS course_description,
                users.id AS student_id,
                users.name AS student_name
            FROM enrollments
            JOIN courses ON enrollments.course_id = courses.id
            JOIN users ON enrollments.student_id = users.id
            WHERE enrollments.id = ?
            """,
            (program_id,)
        ).fetchone()

        if program is None:
            abort(404)

        topics = connection.execute(
            """
            SELECT
                id,
                title,
                description,
                availability,
                progress,
                position
            FROM topics
            WHERE enrollment_id = ?
            ORDER BY position ASC, id ASC
            """,
            (program_id,)
        ).fetchall()

    finally:
        connection.close()

    return render_template(
        "program.html",
        program=program,
        topics=topics
    )


@app.route("/admin/programs/<int:program_id>/topics/add", methods=["POST"])
@admin_required
def add_topic(program_id):
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()

    if not title:
        flash("Укажи название темы.")
        return redirect(url_for("program_editor", program_id=program_id))

    connection = get_db_connection()

    try:
        program = connection.execute(
            "SELECT id FROM enrollments WHERE id = ?",
            (program_id,)
        ).fetchone()

        if program is None:
            abort(404)

        position = connection.execute(
            """
            SELECT COALESCE(MAX(position), 0) + 1
            FROM topics
            WHERE enrollment_id = ?
            """,
            (program_id,)
        ).fetchone()[0]

        connection.execute(
            """
            INSERT INTO topics (
                enrollment_id,
                title,
                description,
                status,
                availability,
                progress,
                position
            )
            VALUES (?, ?, ?, 'locked', 'locked', 'not_started', ?)
            """,
            (program_id, title, description, position)
        )

        connection.commit()
        flash("Учебная тема успешно добавлена.")

    finally:
        connection.close()

    return redirect(url_for("program_editor", program_id=program_id))


@app.route("/admin/topics/<int:topic_id>/availability", methods=["POST"])
@admin_required
def update_topic_availability(topic_id):
    availability = request.form.get("availability")

    if availability not in ("open", "locked"):
        abort(400)

    connection = get_db_connection()

    try:
        topic = connection.execute(
            "SELECT enrollment_id FROM topics WHERE id = ?",
            (topic_id,)
        ).fetchone()

        if topic is None:
            abort(404)

        connection.execute(
            """
            UPDATE topics
            SET availability = ?
            WHERE id = ?
            """,
            (availability, topic_id)
        )

        connection.commit()

        if availability == "open":
            flash("Тема открыта для ученика.")
        else:
            flash("Тема закрыта для ученика.")

    finally:
        connection.close()

    return redirect(url_for(
        "program_editor",
        program_id=topic["enrollment_id"]
    ))


@app.route("/admin/topics/<int:topic_id>/edit", methods=["POST"])
@admin_required
def edit_topic(topic_id):
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()

    if not title:
        flash("Название темы не может быть пустым.")
        return redirect(request.referrer or url_for("admin"))

    connection = get_db_connection()

    try:
        topic = connection.execute(
            "SELECT enrollment_id FROM topics WHERE id = ?",
            (topic_id,)
        ).fetchone()

        if topic is None:
            abort(404)

        connection.execute(
            """
            UPDATE topics
            SET title = ?, description = ?
            WHERE id = ?
            """,
            (title, description, topic_id)
        )

        connection.commit()
        flash("Тема успешно обновлена.")

    finally:
        connection.close()

    return redirect(url_for(
        "program_editor",
        program_id=topic["enrollment_id"]
    ))

@app.route("/admin/topics/<int:topic_id>/move", methods=["POST"])
@admin_required
def move_topic(topic_id):
    direction = request.form.get("direction")

    if direction not in ("up", "down"):
        abort(400)

    connection = get_db_connection()

    try:
        topic = connection.execute(
            """
            SELECT id, enrollment_id, position
            FROM topics
            WHERE id = ?
            """,
            (topic_id,)
        ).fetchone()

        if topic is None:
            abort(404)

        if direction == "up":
            neighbor = connection.execute(
                """
                SELECT id, position
                FROM topics
                WHERE enrollment_id = ? AND position < ?
                ORDER BY position DESC, id DESC
                LIMIT 1
                """,
                (topic["enrollment_id"], topic["position"])
            ).fetchone()
        else:
            neighbor = connection.execute(
                """
                SELECT id, position
                FROM topics
                WHERE enrollment_id = ? AND position > ?
                ORDER BY position ASC, id ASC
                LIMIT 1
                """,
                (topic["enrollment_id"], topic["position"])
            ).fetchone()

        if neighbor is not None:
            connection.execute(
                "UPDATE topics SET position = ? WHERE id = ?",
                (neighbor["position"], topic["id"])
            )

            connection.execute(
                "UPDATE topics SET position = ? WHERE id = ?",
                (topic["position"], neighbor["id"])
            )

            connection.commit()

            flash("Порядок тем изменён.")

    finally:
        connection.close()

    return redirect(url_for(
        "program_editor",
        program_id=topic["enrollment_id"]
    ))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)


from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, abort
)

from extensions import get_db_connection
from decorators import admin_required
import sqlite3
from werkzeug.security import generate_password_hash

students_bp = Blueprint("students", __name__)

@students_bp.route("/admin/students/new")
@admin_required
def new_student():
    return render_template("add_student.html")

@students_bp.route("/admin/students/add", methods=["POST"])
@admin_required
def add_student():
    name = request.form.get("name", "").strip()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if not name or not username or not password:
        flash("Заполни все поля.")
        return redirect(url_for("admin.admin"))

    if len(password) < 12:
        flash("Пароль должен содержать минимум 12 символов.")
        return redirect(url_for("admin.admin"))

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
        return redirect(url_for("admin.admin"))

    finally:
        connection.close()

    flash("Ученик успешно добавлен.")
    return redirect(url_for("admin.admin"))

@students_bp.route("/admin/students/<int:student_id>")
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


@students_bp.route(
    "/admin/students/<int:student_id>/courses/add",
    methods=["POST"]
)
@admin_required
def add_student_course(student_id):
    course_name = request.form.get("course_name", "").strip()
    course_description = request.form.get("course_description", "").strip()

    if not course_name:
        flash("Укажи название программы.")
        return redirect(
            url_for("students.student_profile", student_id=student_id)
        )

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

    return redirect(
        url_for("students.student_profile", student_id=student_id)
    )

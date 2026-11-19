from flask import Blueprint, render_template

from extensions import get_db_connection
from decorators import admin_required


admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin")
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
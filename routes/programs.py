
from flask import (
    Blueprint,
    redirect,
    render_template,
    abort,
    url_for,
    request,
    flash
)

from extensions import get_db_connection
from decorators import admin_required


programs_bp = Blueprint("programs", __name__)


@programs_bp.route(
    "/admin/programs/<int:program_id>/topics/add",
    methods=["POST"]
)
@admin_required
def add_topic(program_id):
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()

    if not title:
        flash("Укажи название темы.")
        return redirect(
            url_for("programs.program_editor", program_id=program_id)
        )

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

    return redirect(
        url_for("programs.program_editor", program_id=program_id)
    )


@programs_bp.route("/admin/programs/<int:program_id>")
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
            """
            ,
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


@programs_bp.route(
    "/admin/topics/<int:topic_id>/availability",
    methods=["POST"]
)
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

    return redirect(
        url_for(
            "programs.program_editor",
            program_id=topic["enrollment_id"]
        )
    )


@programs_bp.route(
    "/admin/topics/<int:topic_id>/edit",
    methods=["POST"]
)
@admin_required
def edit_topic(topic_id):
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()

    connection = get_db_connection()

    try:
        topic = connection.execute(
            "SELECT enrollment_id FROM topics WHERE id = ?",
            (topic_id,)
        ).fetchone()

        if topic is None:
            abort(404)

        if not title:
            flash("Название темы не может быть пустым.")
            return redirect(
                url_for(
                    "programs.program_editor",
                    program_id=topic["enrollment_id"]
                )
            )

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

    return redirect(
        url_for(
            "programs.program_editor",
            program_id=topic["enrollment_id"]
        )
    )


@programs_bp.route(
    "/admin/topics/<int:topic_id>/move",
    methods=["POST"]
)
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

    return redirect(
        url_for(
            "programs.program_editor",
            program_id=topic["enrollment_id"]
        )
    )

from functools import wraps

from flask import session, redirect, url_for


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if (
            "user_id" not in session
            or session.get("role") != "admin"
        ):
            return redirect(url_for("auth.login"))

        return function(*args, **kwargs)

    return wrapper


from flask import Flask, render_template

from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.students import students_bp
from routes.programs import programs_bp


app = Flask(__name__)

app.config["SECRET_KEY"] = "temporary-development-secret-key"

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(students_bp)
app.register_blueprint(programs_bp)


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(debug=True)

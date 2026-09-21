import os

from flask import Flask, render_template
from flask_login import LoginManager

from models import db, User
from routes.auth_routes import auth_bp
from routes.admin_routes import admin_bp
from routes.examiner_routes import examiner_bp
from routes.student_routes import student_bp
from routes.api_routes import api_bp
from routes.scorecard_routes import scorecard_bp


# Flask application ka main object yahan create hota hai.
app = Flask(__name__)


# Ye settings Flask ko secret key aur SQLite database ke saath connect karti hain.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "emp-development-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///emp.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# SQLAlchemy ko Flask application ke saath connect kar rahe hain.
db.init_app(app)


# Flask-Login user ke login session ko manage karta hai.
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.init_app(app)


# Flask-Login session se user ID lekar database se User object load karta hai.
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# Public landing page.
@app.route("/")
def home():
    return render_template("home.html")


# Project ke according Admin pehle se available rahega.
def create_admin():
    admin = User.query.filter_by(role="Admin").first()

    if not admin:
        admin = User(
            name="Administrator",
            email="admin@emp.local",
            role="Admin",
            is_active=True,
            is_approved=True
        )
        admin.set_password("admin123")
        db.session.add(admin)
        db.session.commit()


# Authentication, Admin, Examiner aur Student blueprints register kar rahe hain.
app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(examiner_bp)
app.register_blueprint(student_bp)
app.register_blueprint(api_bp)
app.register_blueprint(scorecard_bp)


# Application start hote waqt missing database tables automatically create ho jayengi.
with app.app_context():
    db.create_all()
    create_admin()


# app.py directly run hone par Flask development server start hota hai.
if __name__ == "__main__":
    app.run(debug=True)

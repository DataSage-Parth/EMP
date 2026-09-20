import os

from flask import Flask, render_template
from flask_login import LoginManager

from models import db, User
from routes.auth_routes import auth_bp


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


# Flask-Login ko batata hai ki session se user ID milne ke baad
# database se actual User object kaise find karna hai.
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# Ye application ka public landing page hai.
@app.route("/")
def home():
    return render_template("home.html")


# Project start hote hi ek Admin account available hona chahiye.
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


# Authentication ke saare routes ko main Flask application mein register kar rahe hain.
app.register_blueprint(auth_bp)


# Application start hote waqt agar tables nahi hain to unhe create kar do.
with app.app_context():
    db.create_all()
    create_admin()


# Ye condition ensure karti hai ki server tabhi start ho jab app.py directly run ho.
if __name__ == "__main__":
    app.run(debug=True)

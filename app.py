import os

from flask import Flask, render_template
from flask_login import LoginManager

from models import db, User
from routes.auth_routes import auth_bp


app = Flask(__name__)

# Basic Flask configuration
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "emp-development-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///emp.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

# Flask-Login handles user sessions
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.init_app(app)


# Load the logged-in user from the database
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# Landing page
@app.route("/")
def home():
    return render_template("home.html")


# Create the required pre-existing Admin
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


app.register_blueprint(auth_bp)

with app.app_context():
    # Create database tables automatically
    db.create_all()
    create_admin()


if __name__ == "__main__":
    app.run(debug=True)

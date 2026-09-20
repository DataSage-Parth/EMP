import os

from flask import Flask, render_template
from flask_login import LoginManager

from models import db, User
from routes.auth_routes import auth_bp


# Create the main Flask application object.
app = Flask(__name__)


# These settings connect Flask with the secret key and SQLite database.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "emp-development-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///emp.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# Connect SQLAlchemy with our Flask application.
db.init_app(app)


# Flask-Login is used to keep track of the user who is currently logged in.
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.init_app(app)


# Flask-Login calls this function whenever it needs to find the logged-in user.
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# This is the public landing page of the application.
@app.route("/")
def home():
    return render_template("home.html")


# The project requires one Admin account to exist from the beginning.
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


# Register the authentication blueprint so its routes become part of the application.
app.register_blueprint(auth_bp)


# Create all database tables when the application starts.
with app.app_context():
    db.create_all()
    create_admin()


# Start the Flask development server when this file is run directly.
if __name__ == "__main__":
    app.run(debug=True)

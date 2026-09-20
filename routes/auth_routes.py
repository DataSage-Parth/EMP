from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from models import ExaminerProfile, User, db


# Blueprint keeps all authentication routes together in one file.
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


# Generate the next student ID starting from 1001.
def next_student_id():
    last_id = db.session.query(db.func.max(User.student_id)).scalar()
    return 1001 if last_id is None or last_id < 1001 else last_id + 1


# Generate examiner IDs in the format E001, E002, E003 and so on.
def next_examiner_id():
    last_id = db.session.query(db.func.max(
        db.cast(db.func.substr(User.examiner_id, 2), db.Integer)
    )).scalar()
    number = 1 if last_id is None else last_id + 1
    return f"E{number:03d}"


# GET shows the login page and POST processes the submitted login form.
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        # Read the values entered in the HTML form.
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Find the account using the email entered by the user.
        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
        elif not user.is_active:
            flash("Your account is inactive.", "warning")
        elif user.role == "Examiner" and not user.is_approved:
            flash("Your examiner account is waiting for Admin approval.", "warning")
        else:
            # Flask-Login creates the user session after successful authentication.
            login_user(user)

            if user.role == "Admin":
                return redirect(url_for("home"))
            if user.role == "Examiner":
                return redirect(url_for("home"))
            return redirect(url_for("home"))

    return render_template("auth/login.html")


# Student registration creates a new Student account in the database.
@auth_bp.route("/register/student", methods=["GET", "POST"])
def register_student():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        # Collect registration data from the HTML form.
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        contact = request.form.get("contact", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Please fill all required fields.", "danger")
        elif password != confirm_password:
            flash("Passwords do not match.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            # Create the student and assign the next available student ID.
            student = User(
                student_id=next_student_id(),
                name=name,
                email=email,
                role="Student",
                contact_details=contact,
                is_active=True,
                is_approved=True
            )

            student.set_password(password)
            db.session.add(student)
            db.session.commit()

            # Show the generated ID so the student knows their portal ID.
            flash(
                f"Registration successful. Your Student ID is {student.student_id}.",
                "success"
            )
            return redirect(url_for("auth.login"))

    return render_template("auth/register_student.html")


# Examiner registration creates an account that needs Admin approval.
@auth_bp.route("/register/examiner", methods=["GET", "POST"])
def register_examiner():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        # Collect examiner details from the registration form.
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        contact = request.form.get("contact", "").strip()
        department = request.form.get("department", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password or not department:
            flash("Please fill all required fields.", "danger")
        elif password != confirm_password:
            flash("Passwords do not match.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            # Create the examiner with a readable E001-style ID.
            examiner = User(
                examiner_id=next_examiner_id(),
                name=name,
                email=email,
                role="Examiner",
                contact_details=contact,
                department=department,
                is_active=True,
                is_approved=False
            )
            examiner.set_password(password)

            # Keep additional examiner information in a separate profile.
            profile = ExaminerProfile(
                user=examiner,
                name=name,
                contact_details=contact,
                department=department,
                status="Pending"
            )

            db.session.add(examiner)
            db.session.add(profile)
            db.session.commit()

            # Examiner must wait for Admin approval before logging in.
            flash(
                f"Registration successful. Your Examiner ID is {examiner.examiner_id}. "
                "Wait for Admin approval before logging in.",
                "success"
            )
            return redirect(url_for("auth.login"))

    return render_template("auth/register_examiner.html")


# Logout removes the current user's login session.
@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from models import ExaminerProfile, User, db


# Authentication ke saare routes ko ek separate Blueprint mein rakha hai.
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


# Student ID 1001 se start hogi aur next available number milega.
def next_student_id():
    last_id = db.session.query(db.func.max(User.student_id)).scalar()
    return 1001 if last_id is None or last_id < 1001 else last_id + 1


# Examiner ID E001 format mein generate hogi.
def next_examiner_id():
    last_id = db.session.query(
        db.func.max(db.cast(db.func.substr(User.examiner_id, 2), db.Integer))
    ).scalar()
    number = 1 if last_id is None else last_id + 1
    return f"E{number:03d}"


# GET par login page dikhta hai aur POST par credentials verify hote hain.
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if current_user.role == "Admin":
            return redirect(url_for("admin.dashboard"))
        if current_user.role == "Examiner":
            return redirect(url_for("examiner.dashboard"))
        if current_user.role == "Student":
            return redirect(url_for("student.dashboard"))
        return redirect(url_for("home"))

    if request.method == "POST":
        # HTML form se email aur password receive kar rahe hain.
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Email ke basis par database se user find kar rahe hain.
        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
        elif not user.is_active:
            flash("Your account is inactive.", "warning")
        elif user.role == "Examiner" and not user.is_approved:
            flash("Your examiner account is waiting for Admin approval.", "warning")
        else:
            # Correct credentials hone par Flask-Login session create karta hai.
            login_user(user)

            if user.role == "Admin":
                return redirect(url_for("admin.dashboard"))
            if user.role == "Examiner":
                return redirect(url_for("examiner.dashboard"))
            if user.role == "Student":
                return redirect(url_for("student.dashboard"))
            return redirect(url_for("home"))

    return render_template("auth/login.html")


# Student registration route.
@auth_bp.route("/register/student", methods=["GET", "POST"])
def register_student():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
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
            # Student ID backend automatically generate karta hai.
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

            flash(
                f"Registration successful. Your Student ID is {student.student_id}.",
                "success"
            )
            return redirect(url_for("auth.login"))

    return render_template("auth/register_student.html")


# Examiner self-registration route; Admin approval ke baad hi login allowed hoga.
@auth_bp.route("/register/examiner", methods=["GET", "POST"])
def register_examiner():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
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
            # Self-register karne wale examiner ko pending state mein create karte hain.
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

            # Profile mein bhi Pending status store karte hain.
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

            flash(
                f"Registration successful. Your Examiner ID is {examiner.examiner_id}. "
                "Wait for Admin approval before logging in.",
                "success"
            )
            return redirect(url_for("auth.login"))

    return render_template("auth/register_examiner.html")


# Logout se current login session remove ho jata hai.
@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))

from datetime import datetime
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import (
    Booking,
    BookingHistory,
    Course,
    Examination,
    ExaminationRubric,
    ExaminationSlot,
    ExaminerProfile,
    User,
    db,
)


# Admin ke saare routes ko ek separate Blueprint mein rakha hai.
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# Ye decorator ensure karta hai ki sirf logged-in Admin hi admin pages open kare.
def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "Admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


# Form ke datetime-local value ko Python datetime mein convert karta hai.
def parse_datetime(value):
    if not value:
        return None
    return datetime.fromisoformat(value)


# Student IDs 1001, 1002, 1003... ke liye next number generate hota hai.
def next_student_id():
    last_id = db.session.query(db.func.max(User.student_id)).scalar()
    return 1001 if last_id is None or last_id < 1001 else last_id + 1


# Examiner IDs E001, E002, E003... ke liye next number generate hota hai.
def next_examiner_id():
    last_id = db.session.query(
        db.func.max(db.cast(db.func.substr(User.examiner_id, 2), db.Integer))
    ).scalar()
    return f"E{1 if last_id is None else last_id + 1:03d}"


# Admin dashboard par important counts cards mein dikhaye jaate hain.
@admin_bp.route("/")
@admin_required
def dashboard():
    counts = {
        "courses": Course.query.count(),
        "examinations": Examination.query.count(),
        "examiners": User.query.filter_by(role="Examiner").count(),
        "students": User.query.filter_by(role="Student").count(),
        "slots": ExaminationSlot.query.count(),
        "bookings": Booking.query.count(),
    }
    return render_template("admin/dashboard.html", counts=counts)


# -------------------- COURSES --------------------


# Course list ke saath name/code se simple search.
@admin_bp.route("/courses")
@admin_required
def courses():
    search = request.args.get("search", "").strip()

    query = Course.query
    if search:
        query = query.filter(
            db.or_(
                Course.course_name.ilike(f"%{search}%"),
                Course.course_code.ilike(f"%{search}%")
            )
        )

    return render_template(
        "admin/courses.html",
        courses=query.order_by(Course.course_name).all(),
        search=search,
    )


# Naya course create karne ka route.
@admin_bp.route("/courses/add", methods=["GET", "POST"])
@admin_required
def add_course():
    if request.method == "POST":
        code = request.form.get("course_code", "").strip()
        name = request.form.get("course_name", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "Active")

        if not code or not name:
            flash("Course code and course name are required.", "danger")
        elif Course.query.filter_by(course_code=code).first():
            flash("Course code already exists.", "danger")
        else:
            course = Course(
                course_code=code,
                course_name=name,
                description=description,
                status=status,
            )
            db.session.add(course)
            db.session.commit()
            flash("Course created successfully.", "success")
            return redirect(url_for("admin.courses"))

    return render_template("admin/course_form.html", course=None)


# Existing course edit karne ka route.
@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_course(course_id):
    course = db.get_or_404(Course, course_id)

    if request.method == "POST":
        code = request.form.get("course_code", "").strip()
        name = request.form.get("course_name", "").strip()

        duplicate = Course.query.filter(
            Course.course_code == code,
            Course.id != course.id
        ).first()

        if not code or not name:
            flash("Course code and course name are required.", "danger")
        elif duplicate:
            flash("Course code already exists.", "danger")
        else:
            course.course_code = code
            course.course_name = name
            course.description = request.form.get("description", "").strip()
            course.status = request.form.get("status", "Active")
            db.session.commit()
            flash("Course updated successfully.", "success")
            return redirect(url_for("admin.courses"))

    return render_template("admin/course_form.html", course=course)


# Course remove karne ke liye simple POST action.
@admin_bp.route("/courses/<int:course_id>/delete", methods=["POST"])
@admin_required
def delete_course(course_id):
    course = db.get_or_404(Course, course_id)
    db.session.delete(course)
    db.session.commit()
    flash("Course removed successfully.", "success")
    return redirect(url_for("admin.courses"))


# -------------------- EXAMINATIONS --------------------


# Examination list aur name/course/status se search.
@admin_bp.route("/examinations")
@admin_required
def examinations():
    search = request.args.get("search", "").strip()

    query = Examination.query.join(Course)
    if search:
        query = query.filter(
            db.or_(
                Examination.name.ilike(f"%{search}%"),
                Course.course_name.ilike(f"%{search}%"),
                Examination.status.ilike(f"%{search}%")
            )
        )

    return render_template(
        "admin/examinations.html",
        examinations=query.order_by(Examination.id.desc()).all(),
        search=search,
    )


# Examination create aur edit dono ke liye common form.
@admin_bp.route("/examinations/add", methods=["GET", "POST"])
@admin_bp.route("/examinations/<int:examination_id>/edit", methods=["GET", "POST"])
@admin_required
def examination_form(examination_id=None):
    examination = db.get_or_404(Examination, examination_id) if examination_id else None
    courses = Course.query.filter_by(status="Active").order_by(Course.course_name).all()
    examiners = User.query.filter_by(role="Examiner").order_by(User.name).all()

    if request.method == "POST":
        course_id = request.form.get("course_id", type=int)
        examiner_id = request.form.get("examiner_id", type=int)
        name = request.form.get("name", "").strip()

        if not course_id or not name:
            flash("Course and examination name are required.", "danger")
        else:
            if examination is None:
                examination = Examination()
                db.session.add(examination)

            examination.course_id = course_id
            examination.examiner_id = examiner_id or None
            examination.name = name
            examination.examination_type = request.form.get("examination_type", "Viva")
            examination.duration = request.form.get("duration", type=int) or 0
            examination.maximum_marks = request.form.get("maximum_marks", type=float) or 0
            examination.slot_creation_start = parse_datetime(
                request.form.get("slot_creation_start")
            )
            examination.slot_creation_end = parse_datetime(
                request.form.get("slot_creation_end")
            )
            examination.slot_booking_start = parse_datetime(
                request.form.get("slot_booking_start")
            )
            examination.slot_booking_end = parse_datetime(
                request.form.get("slot_booking_end")
            )
            examination.status = request.form.get("status", "Draft")

            db.session.commit()
            flash("Examination saved successfully.", "success")
            return redirect(url_for("admin.examinations"))

    return render_template(
        "admin/examination_form.html",
        examination=examination,
        courses=courses,
        examiners=examiners,
    )


# Examination delete.
@admin_bp.route("/examinations/<int:examination_id>/delete", methods=["POST"])
@admin_required
def delete_examination(examination_id):
    examination = db.get_or_404(Examination, examination_id)
    db.session.delete(examination)
    db.session.commit()
    flash("Examination removed successfully.", "success")
    return redirect(url_for("admin.examinations"))


# Admin manually examiner slot creation ko open/close kar sakta hai.
@admin_bp.route("/examinations/<int:examination_id>/toggle-slot-creation", methods=["POST"])
@admin_required
def toggle_slot_creation(examination_id):
    examination = db.get_or_404(Examination, examination_id)
    examination.slot_creation_open = not examination.slot_creation_open
    db.session.commit()
    state = "opened" if examination.slot_creation_open else "closed"
    flash(f"Examiner slot creation {state}.", "success")
    return redirect(url_for("admin.examinations"))


# Admin manually student slot booking ko open/close kar sakta hai.
@admin_bp.route("/examinations/<int:examination_id>/toggle-slot-booking", methods=["POST"])
@admin_required
def toggle_slot_booking(examination_id):
    examination = db.get_or_404(Examination, examination_id)
    examination.slot_booking_open = not examination.slot_booking_open
    db.session.commit()
    state = "opened" if examination.slot_booking_open else "closed"
    flash(f"Student slot booking {state}.", "success")
    return redirect(url_for("admin.examinations"))


# -------------------- RUBRICS --------------------


# Selected examination ke saare rubrics manage karne ka page.
@admin_bp.route("/examinations/<int:examination_id>/rubrics")
@admin_required
def rubrics(examination_id):
    examination = db.get_or_404(Examination, examination_id)
    return render_template(
        "admin/rubrics.html",
        examination=examination,
        rubrics=examination.rubrics,
    )


# Rubric create ya edit.
@admin_bp.route("/examinations/<int:examination_id>/rubrics/add", methods=["GET", "POST"])
@admin_bp.route("/rubrics/<int:rubric_id>/edit", methods=["GET", "POST"])
@admin_required
def rubric_form(examination_id=None, rubric_id=None):
    rubric = db.get_or_404(ExaminationRubric, rubric_id) if rubric_id else None

    if examination_id:
        examination = db.get_or_404(Examination, examination_id)
    else:
        examination = rubric.examination

    if request.method == "POST":
        if rubric is None:
            rubric = ExaminationRubric(examination=examination)
            db.session.add(rubric)

        rubric.criterion_name = request.form.get("criterion_name", "").strip()
        rubric.maximum_marks = request.form.get("maximum_marks", type=float) or 0
        rubric.weightage = request.form.get("weightage", type=float)
        rubric.description = request.form.get("description", "").strip()

        if not rubric.criterion_name:
            flash("Criterion name is required.", "danger")
        else:
            db.session.commit()
            flash("Rubric saved successfully.", "success")
            return redirect(url_for("admin.rubrics", examination_id=examination.id))

    return render_template(
        "admin/rubric_form.html",
        examination=examination,
        rubric=rubric,
    )


# Rubric remove.
@admin_bp.route("/rubrics/<int:rubric_id>/delete", methods=["POST"])
@admin_required
def delete_rubric(rubric_id):
    rubric = db.get_or_404(ExaminationRubric, rubric_id)
    examination_id = rubric.examination_id
    db.session.delete(rubric)
    db.session.commit()
    flash("Rubric removed successfully.", "success")
    return redirect(url_for("admin.rubrics", examination_id=examination_id))


# -------------------- EXAMINERS --------------------


# Examiner list mein name aur Examiner ID se search.
@admin_bp.route("/examiners")
@admin_required
def examiners():
    search = request.args.get("search", "").strip()

    query = User.query.filter_by(role="Examiner")
    if search:
        query = query.filter(
            db.or_(
                User.name.ilike(f"%{search}%"),
                User.examiner_id.ilike(f"%{search}%")
            )
        )

    return render_template(
        "admin/examiners.html",
        examiners=query.order_by(User.name).all(),
        search=search,
    )


# Admin directly examiner add bhi kar sakta hai.
@admin_bp.route("/examiners/add", methods=["GET", "POST"])
@admin_required
def add_examiner():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        contact = request.form.get("contact", "").strip()
        department = request.form.get("department", "").strip()
        password = request.form.get("password", "")

        if not name or not email or not department or not password:
            flash("Please fill all required fields.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            examiner = User(
                examiner_id=next_examiner_id(),
                name=name,
                email=email,
                contact_details=contact,
                department=department,
                role="Examiner",
                is_active=True,
                is_approved=True,
            )
            examiner.set_password(password)

            profile = ExaminerProfile(
                user=examiner,
                name=name,
                contact_details=contact,
                department=department,
                status="Approved",
            )

            db.session.add(examiner)
            db.session.add(profile)
            db.session.commit()
            flash(f"Examiner {examiner.examiner_id} added successfully.", "success")
            return redirect(url_for("admin.examiners"))

    return render_template("admin/examiner_form.html")


# Pending examiner ko approve karne ka action.
@admin_bp.route("/examiners/<int:examiner_id>/approve", methods=["POST"])
@admin_required
def approve_examiner(examiner_id):
    examiner = db.get_or_404(User, examiner_id)
    if examiner.role != "Examiner":
        abort(404)

    examiner.is_approved = True
    examiner.is_active = True

    if examiner.examiner_profile:
        examiner.examiner_profile.status = "Approved"

    db.session.commit()
    flash("Examiner approved successfully.", "success")
    return redirect(url_for("admin.examiners"))


# Examiner ko deactivate ya reactivate karne ka action.
@admin_bp.route("/examiners/<int:examiner_id>/toggle-active", methods=["POST"])
@admin_required
def toggle_examiner_active(examiner_id):
    examiner = db.get_or_404(User, examiner_id)
    if examiner.role != "Examiner":
        abort(404)

    examiner.is_active = not examiner.is_active
    db.session.commit()

    state = "activated" if examiner.is_active else "deactivated"
    flash(f"Examiner {state} successfully.", "success")
    return redirect(url_for("admin.examiners"))


# -------------------- STUDENTS --------------------


# Student ko name ya roll number se search kar sakte hain.
@admin_bp.route("/students")
@admin_required
def students():
    search = request.args.get("search", "").strip()

    query = User.query.filter_by(role="Student")
    if search:
        filters = [User.name.ilike(f"%{search}%")]
        if search.isdigit():
            filters.append(User.student_id == int(search))
        query = query.filter(db.or_(*filters))

    return render_template(
        "admin/students.html",
        students=query.order_by(User.student_id).all(),
        search=search,
    )


# Student account ko deactivate/reactivate karne ka simple admin action.
@admin_bp.route("/students/<int:student_id>/toggle-active", methods=["POST"])
@admin_required
def toggle_student_active(student_id):
    student = db.get_or_404(User, student_id)
    if student.role != "Student":
        abort(404)

    student.is_active = not student.is_active
    db.session.commit()

    state = "activated" if student.is_active else "deactivated"
    flash(f"Student {state} successfully.", "success")
    return redirect(url_for("admin.students"))


# -------------------- HISTORICAL DATA --------------------


# Admin ko examinations, slots, bookings aur evaluations ka complete historical view.
@admin_bp.route("/history")
@admin_required
def history():
    examinations = Examination.query.order_by(Examination.id.desc()).all()
    return render_template("admin/history.html", examinations=examinations)


# -------------------- SLOTS AND BOOKINGS --------------------


# Admin ko saare examination slots ek hi page par dikhte hain.
@admin_bp.route("/slots")
@admin_required
def slots():
    slots = ExaminationSlot.query.order_by(
        ExaminationSlot.date,
        ExaminationSlot.start_time
    ).all()

    return render_template("admin/slots.html", slots=slots)


# Admin kisi booking ko same examination ke doosre slot mein reschedule kar sakta hai.
@admin_bp.route("/bookings/<int:booking_id>/reschedule", methods=["POST"])
@admin_required
def reschedule_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    new_slot_id = request.form.get("slot_id", type=int)
    new_slot = db.get_or_404(ExaminationSlot, new_slot_id)

    old_slot = booking.slot

    # Reschedule sirf same examination ke slots ke beech allowed hai.
    if new_slot.examination_id != old_slot.examination_id:
        flash("Booking can only be moved within the same examination.", "danger")
        return redirect(url_for("admin.slots"))

    if new_slot.id == old_slot.id:
        flash("Booking is already in this slot.", "warning")
        return redirect(url_for("admin.slots"))

    new_slot_start = datetime.combine(new_slot.date, new_slot.start_time)
    if new_slot_start <= datetime.now():
        flash("A booking cannot be moved to a past or already-started slot.", "danger")
        return redirect(url_for("admin.slots"))

    if booking.status == "Booked" and new_slot.available_seats <= 0:
        flash("The selected slot is full.", "danger")
        return redirect(url_for("admin.slots"))

    # Same examination mein student ki doosri active booking nahi honi chahiye.
    duplicate = (
        Booking.query.join(ExaminationSlot)
        .filter(
            Booking.student_id == booking.student_id,
            Booking.status == "Booked",
            ExaminationSlot.examination_id == old_slot.examination_id,
            Booking.id != booking.id
        )
        .first()
    )
    if duplicate:
        flash("This student already has another active booking for this examination.", "danger")
        return redirect(url_for("admin.slots"))

    # Purane slot ki seat free hoti hai aur naye slot mein ek seat consume hoti hai.
    if booking.status == "Booked":
        old_slot.available_seats = min(
            old_slot.maximum_student_capacity,
            old_slot.available_seats + 1
        )
        old_slot.status = "Available"
        new_slot.available_seats -= 1
        if new_slot.available_seats == 0:
            new_slot.status = "Full"
        else:
            new_slot.status = "Available"

    old_slot_id = old_slot.id
    booking.slot_id = new_slot.id

    db.session.add(BookingHistory(
        booking_id=booking.id,
        student_id=booking.student_id,
        slot_id=new_slot.id,
        action="Rescheduled",
        changed_by=current_user.id,
        note=f"Admin moved booking from slot {old_slot_id} to slot {new_slot.id}."
    ))

    db.session.commit()

    flash("Booking rescheduled successfully.", "success")
    return redirect(url_for("admin.slots"))

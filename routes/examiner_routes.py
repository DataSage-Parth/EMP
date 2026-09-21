from datetime import datetime, date
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import Booking, BookingHistory, Evaluation, Examination, ExaminationSlot, User, db


# Examiner ke saare routes ko separate Blueprint mein rakha hai.
examiner_bp = Blueprint("examiner", __name__, url_prefix="/examiner")


# Ye decorator ensure karta hai ki sirf approved aur active Examiner hi
# examiner dashboard aur examiner ke protected features use kar sake.
def examiner_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "Examiner":
            abort(403)

        if not current_user.is_active or not current_user.is_approved:
            flash("Your examiner account is not active or approved.", "warning")
            return redirect(url_for("auth.login"))

        return view(*args, **kwargs)

    return wrapped_view


# Current time ko examination timeline ke saath compare karne ke liye helper.
def now():
    return datetime.now()


# Slot create karne se pehle configured creation window check hoti hai.
def slot_creation_allowed(examination):
    if not examination.slot_creation_open:
        return False

    current = now()

    if examination.slot_creation_start and current < examination.slot_creation_start:
        return False

    if examination.slot_creation_end and current > examination.slot_creation_end:
        return False

    return True


# Student booking start hone ke baad examiner existing slot ko change/remove
# nahi kar sakta, kyunki students ne slot choose karna start kar diya hai.
def slot_edit_allowed(examination):
    current = now()

    if examination.slot_booking_start and current >= examination.slot_booking_start:
        return False

    if examination.slot_booking_end and current > examination.slot_booking_end:
        return False

    return True


# Examiner ko sirf apni assigned examinations milengi.
@examiner_bp.route("/")
@examiner_required
def dashboard():
    examinations = Examination.query.filter_by(
        examiner_id=current_user.id
    ).order_by(Examination.id.desc()).all()

    slots = ExaminationSlot.query.filter_by(
        examiner_id=current_user.id
    ).order_by(
        ExaminationSlot.date,
        ExaminationSlot.start_time
    ).all()

    booked_students = sum(
        1 for slot in slots for booking in slot.bookings if booking.status == "Booked"
    )

    pending_evaluations = 0
    for slot in slots:
        for booking in slot.bookings:
            if booking.status == "Booked":
                rubric_count = len(slot.examination.rubrics)
                evaluation_count = len(booking.evaluations)
                if rubric_count > evaluation_count:
                    pending_evaluations += 1

    return render_template(
        "examiner/dashboard.html",
        examinations=examinations,
        slots=slots,
        booked_students=booked_students,
        pending_evaluations=pending_evaluations,
    )


# Examiner apna profile dekh aur update kar sakta hai.
@examiner_bp.route("/profile", methods=["GET", "POST"])
@examiner_required
def profile():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()
        department = request.form.get("department", "").strip()

        if not name or not department:
            flash("Name and department are required.", "danger")
        else:
            current_user.name = name
            current_user.contact_details = contact
            current_user.department = department

            if current_user.examiner_profile:
                current_user.examiner_profile.name = name
                current_user.examiner_profile.contact_details = contact
                current_user.examiner_profile.department = department

            db.session.commit()
            flash("Profile updated successfully.", "success")
            return redirect(url_for("examiner.profile"))

    return render_template("examiner/profile.html")


# Assigned examinations ko alag page par bhi view kiya ja sakta hai.
@examiner_bp.route("/examinations")
@examiner_required
def examinations():
    examinations = Examination.query.filter_by(
        examiner_id=current_user.id
    ).order_by(Examination.id.desc()).all()

    return render_template(
        "examiner/examinations.html",
        examinations=examinations,
    )


# Examiner sirf apni assigned examination ke liye slot create kar sakta hai.
@examiner_bp.route("/examinations/<int:examination_id>/slots/add", methods=["GET", "POST"])
@examiner_required
def add_slot(examination_id):
    examination = db.get_or_404(Examination, examination_id)

    if examination.examiner_id != current_user.id:
        abort(403)

    if not slot_creation_allowed(examination):
        flash("Slot creation is currently closed or outside the configured timeline.", "warning")
        return redirect(url_for("examiner.examinations"))

    if request.method == "POST":
        slot_date = request.form.get("date", "").strip()
        start_value = request.form.get("start_time", "").strip()
        end_value = request.form.get("end_time", "").strip()
        capacity = request.form.get("maximum_student_capacity", type=int)

        try:
            slot_date_value = date.fromisoformat(slot_date)
            from datetime import time
            start_time_value = time.fromisoformat(start_value)
            end_time_value = time.fromisoformat(end_value)
        except ValueError:
            flash("Please enter a valid date and time.", "danger")
            return render_template(
                "examiner/slot_form.html",
                examination=examination,
                slot=None,
            )

        if not capacity or capacity < 1:
            flash("Capacity must be at least 1.", "danger")
        elif start_time_value >= end_time_value:
            flash("End time must be after start time.", "danger")
        else:
            slot = ExaminationSlot(
                examination_id=examination.id,
                examiner_id=current_user.id,
                date=slot_date_value,
                start_time=start_time_value,
                end_time=end_time_value,
                maximum_student_capacity=capacity,
                available_seats=capacity,
                status="Available",
            )
            db.session.add(slot)
            db.session.commit()
            flash("Examination slot created successfully.", "success")
            return redirect(url_for("examiner.examinations"))

    return render_template(
        "examiner/slot_form.html",
        examination=examination,
        slot=None,
    )


# Existing slot ko booking start hone se pehle update kiya ja sakta hai.
@examiner_bp.route("/slots/<int:slot_id>/edit", methods=["GET", "POST"])
@examiner_required
def edit_slot(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)

    if slot.examiner_id != current_user.id:
        abort(403)

    if not slot_edit_allowed(slot.examination):
        flash("This slot can no longer be edited because student booking has started.", "warning")
        return redirect(url_for("examiner.examinations"))

    if request.method == "POST":
        slot_date = request.form.get("date", "").strip()
        start_value = request.form.get("start_time", "").strip()
        end_value = request.form.get("end_time", "").strip()
        capacity = request.form.get("maximum_student_capacity", type=int)

        try:
            slot.date = date.fromisoformat(slot_date)
            from datetime import time
            slot.start_time = time.fromisoformat(start_value)
            slot.end_time = time.fromisoformat(end_value)
        except ValueError:
            flash("Please enter valid date and time values.", "danger")
            return render_template(
                "examiner/slot_form.html",
                examination=slot.examination,
                slot=slot,
            )

        if not capacity or capacity < len(slot.bookings):
            flash("Capacity cannot be smaller than the current number of bookings.", "danger")
        elif slot.start_time >= slot.end_time:
            flash("End time must be after start time.", "danger")
        else:
            booked_count = len([b for b in slot.bookings if b.status == "Booked"])
            slot.maximum_student_capacity = capacity
            slot.available_seats = capacity - booked_count
            slot.status = "Available" if slot.available_seats > 0 else "Full"
            db.session.commit()
            flash("Examination slot updated successfully.", "success")
            return redirect(url_for("examiner.examinations"))

    return render_template(
        "examiner/slot_form.html",
        examination=slot.examination,
        slot=slot,
    )


# Slot ko booking start hone se pehle remove kiya ja sakta hai.
@examiner_bp.route("/slots/<int:slot_id>/delete", methods=["POST"])
@examiner_required
def delete_slot(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)

    if slot.examiner_id != current_user.id:
        abort(403)

    if not slot_edit_allowed(slot.examination):
        flash("This slot can no longer be removed because student booking has started.", "warning")
    elif slot.bookings:
        flash("A slot with bookings cannot be removed.", "danger")
    else:
        db.session.delete(slot)
        db.session.commit()
        flash("Examination slot removed successfully.", "success")

    return redirect(url_for("examiner.examinations"))


# Examiner apne slots aur unmein booked students dekh sakta hai.
@examiner_bp.route("/slots")
@examiner_required
def slots():
    slots = ExaminationSlot.query.filter_by(
        examiner_id=current_user.id
    ).order_by(
        ExaminationSlot.date,
        ExaminationSlot.start_time
    ).all()

    return render_template("examiner/slots.html", slots=slots)


# Selected slot ke students ko dekhne ka page.
@examiner_bp.route("/slots/<int:slot_id>/students")
@examiner_required
def slot_students(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)

    if slot.examiner_id != current_user.id:
        abort(403)

    return render_template(
        "examiner/students.html",
        slot=slot,
    )


# Examiner sirf apne slot mein booked student ko evaluate kar sakta hai.
@examiner_bp.route("/bookings/<int:booking_id>/evaluate", methods=["GET", "POST"])
@examiner_required
def evaluate_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    slot = booking.slot

    if slot.examiner_id != current_user.id:
        abort(403)

    if booking.status != "Booked":
        flash("Only active booked students can be evaluated.", "warning")
        return redirect(url_for("examiner.slots"))

    rubrics = slot.examination.rubrics

    if request.method == "POST":
        total_marks = 0

        for rubric in rubrics:
            marks = request.form.get(f"marks_{rubric.id}", type=float)
            remarks = request.form.get(f"remarks_{rubric.id}", "").strip()

            if marks is None or marks < 0 or marks > rubric.maximum_marks:
                flash(
                    f"Marks for '{rubric.criterion_name}' must be between 0 and {rubric.maximum_marks}.",
                    "danger",
                )
                return render_template(
                    "examiner/evaluate.html",
                    booking=booking,
                    rubrics=rubrics,
                )

            evaluation = Evaluation.query.filter_by(
                booking_id=booking.id,
                rubric_id=rubric.id,
            ).first()

            if evaluation is None:
                evaluation = Evaluation(
                    booking_id=booking.id,
                    rubric_id=rubric.id,
                )
                db.session.add(evaluation)

            evaluation.marks = marks
            evaluation.remarks = remarks
            total_marks += marks

        if not rubrics:
            flash("No rubric has been configured for this examination.", "warning")
        else:
            booking.final_marks = total_marks
            booking.feedback = request.form.get("feedback", "").strip()
            db.session.commit()
            flash("Evaluation saved successfully.", "success")
            return redirect(url_for("examiner.slot_students", slot_id=slot.id))

    return render_template(
        "examiner/evaluate.html",
        booking=booking,
        rubrics=rubrics,
    )


# Examiner examination ka operational status update kar sakta hai.
@examiner_bp.route("/examinations/<int:examination_id>/status", methods=["POST"])
@examiner_required
def update_status(examination_id):
    examination = db.get_or_404(Examination, examination_id)

    if examination.examiner_id != current_user.id:
        abort(403)

    status = request.form.get("status", "")

    if status not in {"Open", "Closed", "Completed"}:
        flash("Invalid examination status.", "danger")
    elif status == "Completed":
        # Completed karne se pehle current examiner ke booked students ki
        # rubric-wise evaluation complete honi chahiye.
        pending = 0
        for slot in examination.slots:
            if slot.examiner_id != current_user.id:
                continue

            for booking in slot.bookings:
                if booking.status == "Booked" and len(booking.evaluations) < len(examination.rubrics):
                    pending += 1

        if pending:
            flash(
                f"{pending} booked student evaluation(s) are still pending.",
                "warning"
            )
        else:
            examination.status = status

            # Examination complete hone par active bookings ko Completed mark karte hain.
            # Isse Student history aur result status consistent rehta hai.
            for slot in examination.slots:
                for booking in slot.bookings:
                    if booking.status == "Booked":
                        booking.status = "Completed"
                        db.session.add(BookingHistory(
                            booking_id=booking.id,
                            student_id=booking.student_id,
                            slot_id=slot.id,
                            action="Completed",
                            changed_by=current_user.id,
                            note="Examination completed and booking closed."
                        ))

            db.session.commit()
            flash("Examination marked as Completed.", "success")
    else:
        examination.status = status
        db.session.commit()
        flash(f"Examination status changed to {status}.", "success")

    return redirect(url_for("examiner.examinations"))

from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import Booking, BookingHistory, Examination, ExaminationSlot, Evaluation, User, db


# Student ke saare routes ko separate Blueprint mein rakha hai.
student_bp = Blueprint("student", __name__, url_prefix="/student")


# Ye decorator ensure karta hai ki sirf active logged-in Student hi student pages open kare.
def student_required(view):
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "Student":
            abort(403)
        if not current_user.is_active:
            abort(403)
        return view(*args, **kwargs)

    wrapped_view.__name__ = view.__name__
    return wrapped_view


# Current time se check karte hain ki student booking window ke andar hai ya nahi.
def booking_window_open(examination):
    if not examination.slot_booking_open:
        return False

    current = datetime.now()

    if examination.slot_booking_start and current < examination.slot_booking_start:
        return False

    if examination.slot_booking_end and current > examination.slot_booking_end:
        return False

    return True


# Student dashboard par uske bookings aur available examinations ka summary dikhta hai.
@student_bp.route("/")
@student_required
def dashboard():
    bookings = Booking.query.filter_by(
        student_id=current_user.id
    ).order_by(Booking.booking_date.desc()).all()

    upcoming_bookings = [
        booking for booking in bookings
        if booking.status == "Booked"
        and booking.slot.date
        and datetime.combine(booking.slot.date, booking.slot.start_time) >= datetime.now()
    ]

    completed_results = [
        booking for booking in bookings
        if booking.status == "Completed"
        or (
            booking.slot.examination.status == "Completed"
            and booking.final_marks is not None
        )
    ]

    available_examinations = Examination.query.filter_by(
        status="Open"
    ).order_by(Examination.id.desc()).all()

    return render_template(
        "student/dashboard.html",
        bookings=bookings,
        upcoming_bookings=upcoming_bookings,
        completed_results=completed_results,
        available_examinations=available_examinations,
    )


# Student available examinations ko search karke unke slots dekh sakta hai.
@student_bp.route("/examinations")
@student_required
def examinations():
    search = request.args.get("search", "").strip()

    query = Examination.query.filter_by(status="Open")

    if search:
        query = query.join(Examination.course).filter(
            db.or_(
                Examination.name.ilike(f"%{search}%"),
                Examination.examination_type.ilike(f"%{search}%")
            )
        )

    examinations = query.order_by(Examination.id.desc()).all()

    return render_template(
        "student/examinations.html",
        examinations=examinations,
        search=search,
    )


# Selected examination ke open slots student ko dikhte hain.
@student_bp.route("/examinations/<int:examination_id>/slots")
@student_required
def examination_slots(examination_id):
    examination = db.get_or_404(Examination, examination_id)

    if examination.status != "Open":
        flash("This examination is not currently open for booking.", "warning")
        return redirect(url_for("student.examinations"))

    slots = ExaminationSlot.query.filter_by(
        examination_id=examination.id
    ).order_by(
        ExaminationSlot.date,
        ExaminationSlot.start_time
    ).all()

    existing_bookings = {
        booking.slot_id: booking
        for booking in current_user.bookings
        if booking.slot.examination_id == examination.id
        and booking.status == "Booked"
    }

    return render_template(
        "student/slots.html",
        examination=examination,
        slots=slots,
        existing_bookings=existing_bookings,
        booking_window_open=booking_window_open(examination),
    )


# Student available slot ko book karta hai.
@student_bp.route("/slots/<int:slot_id>/book", methods=["POST"])
@student_required
def book_slot(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)
    examination = slot.examination

    if examination.status != "Open":
        flash("This examination is not open for booking.", "warning")
        return redirect(url_for("student.examinations"))

    if not booking_window_open(examination):
        flash("Student booking is currently closed or outside the configured timeline.", "warning")
        return redirect(url_for("student.examination_slots", examination_id=examination.id))

    if slot.status not in {"Available", "Open"} or slot.available_seats <= 0:
        flash("This slot is no longer available.", "warning")
        return redirect(url_for("student.examination_slots", examination_id=examination.id))

    slot_start = datetime.combine(slot.date, slot.start_time)
    if slot_start <= datetime.now():
        flash("A past or already-started slot cannot be booked.", "warning")
        return redirect(url_for("student.examination_slots", examination_id=examination.id))

    existing = Booking.query.filter_by(
        student_id=current_user.id,
        slot_id=slot.id
    ).first()

    if existing and existing.status == "Booked":
        flash("You have already booked this slot.", "warning")
        return redirect(url_for("student.examination_slots", examination_id=examination.id))

    # Same examination ke kisi aur active slot ko book karne se duplicate booking prevent hoti hai.
    same_exam_booking = (
        Booking.query.join(ExaminationSlot)
        .filter(
            Booking.student_id == current_user.id,
            ExaminationSlot.examination_id == examination.id,
            Booking.status == "Booked"
        )
        .first()
    )

    if same_exam_booking:
        flash("You already have a booking for this examination.", "warning")
        return redirect(url_for("student.examination_slots", examination_id=examination.id))

    if existing and existing.status == "Cancelled":
        booking = existing
        booking.status = "Booked"
        booking.booking_date = datetime.now()
    else:
        booking = Booking(
            student_id=current_user.id,
            slot_id=slot.id,
            status="Booked",
        )
        db.session.add(booking)

    slot.available_seats -= 1
    if slot.available_seats == 0:
        slot.status = "Full"

    db.session.add(booking)
    db.session.flush()

    db.session.add(BookingHistory(
        booking_id=booking.id,
        student_id=current_user.id,
        slot_id=slot.id,
        action="Booked",
        changed_by=current_user.id,
        note="Student booked examination slot."
    ))

    db.session.commit()

    flash("Examination slot booked successfully.", "success")
    return redirect(url_for("student.bookings"))


# Student apni booking history aur current booking status dekh sakta hai.
@student_bp.route("/bookings")
@student_required
def bookings():
    bookings = Booking.query.filter_by(
        student_id=current_user.id
    ).order_by(Booking.booking_date.desc()).all()

    return render_template(
        "student/bookings.html",
        bookings=bookings,
    )


# Student examination start hone se pehle apni booking cancel kar sakta hai.
@student_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@student_required
def cancel_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.student_id != current_user.id:
        abort(403)

    if booking.status != "Booked":
        flash("Only active bookings can be cancelled.", "warning")
        return redirect(url_for("student.bookings"))

    slot_start = datetime.combine(
        booking.slot.date,
        booking.slot.start_time
    )

    if datetime.now() >= slot_start:
        flash("A booking cannot be cancelled after the examination slot has started.", "warning")
        return redirect(url_for("student.bookings"))

    booking.status = "Cancelled"

    db.session.add(BookingHistory(
        booking_id=booking.id,
        student_id=current_user.id,
        slot_id=booking.slot_id,
        action="Cancelled",
        changed_by=current_user.id,
        note="Student cancelled examination booking."
    ))

    if booking.slot.available_seats < booking.slot.maximum_student_capacity:
        booking.slot.available_seats += 1
        booking.slot.status = "Available"

    db.session.commit()

    flash("Booking cancelled successfully.", "success")
    return redirect(url_for("student.bookings"))


# Student apne completed examination results dekh sakta hai.
@student_bp.route("/results")
@student_required
def results():
    bookings = Booking.query.filter_by(
        student_id=current_user.id
    ).join(Booking.slot).join(ExaminationSlot.examination).filter(
        Examination.status == "Completed"
    ).order_by(Booking.booking_date.desc()).all()

    return render_template(
        "student/results.html",
        bookings=bookings,
    )


# Ek result ke rubric-wise marks aur examiner feedback ko detail mein dikhata hai.
@student_bp.route("/results/<int:booking_id>")
@student_required
def result_detail(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.student_id != current_user.id:
        abort(403)

    if booking.slot.examination.status != "Completed":
        flash("Result is not published yet.", "warning")
        return redirect(url_for("student.results"))

    evaluations = Evaluation.query.filter_by(
        booking_id=booking.id
    ).join(Evaluation.rubric).all()

    return render_template(
        "student/result_detail.html",
        booking=booking,
        evaluations=evaluations,
    )


# Student apna basic profile update kar sakta hai.
@student_bp.route("/profile", methods=["GET", "POST"])
@student_required
def profile():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()

        if not name:
            flash("Name is required.", "danger")
        else:
            current_user.name = name
            current_user.contact_details = contact
            db.session.commit()
            flash("Profile updated successfully.", "success")
            return redirect(url_for("student.profile"))

    return render_template("student/profile.html")

from datetime import datetime
from functools import wraps

from flask import Blueprint, abort, jsonify, request
from flask_login import current_user, login_required

from models import Booking, BookingHistory, Examination, ExaminationSlot, User, db


api_bp = Blueprint("api", __name__, url_prefix="/api")


# API bhi same role-based access control follow karegi jo web pages follow karte hain.
def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles or not current_user.is_active:
                abort(403)
            if current_user.role == "Examiner" and not current_user.is_approved:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def examiner_data(user):
    return {
        "id": user.id,
        "examiner_id": user.examiner_id,
        "name": user.name,
        "email": user.email,
        "department": user.department,
        "contact_details": user.contact_details,
        "is_active": user.is_active,
        "is_approved": user.is_approved,
    }


def student_data(user):
    return {
        "id": user.id,
        "student_id": user.student_id,
        "name": user.name,
        "email": user.email,
        "department": user.department,
        "contact_details": user.contact_details,
        "is_active": user.is_active,
    }


def examination_data(examination):
    return {
        "id": examination.id,
        "name": examination.name,
        "course_id": examination.course_id,
        "course_code": examination.course.course_code,
        "course_name": examination.course.course_name,
        "examination_type": examination.examination_type,
        "duration": examination.duration,
        "maximum_marks": examination.maximum_marks,
        "status": examination.status,
        "examiner_id": examination.examiner_id,
        "slot_creation_open": examination.slot_creation_open,
        "slot_booking_open": examination.slot_booking_open,
        "slot_creation_start": examination.slot_creation_start.isoformat() if examination.slot_creation_start else None,
        "slot_creation_end": examination.slot_creation_end.isoformat() if examination.slot_creation_end else None,
        "slot_booking_start": examination.slot_booking_start.isoformat() if examination.slot_booking_start else None,
        "slot_booking_end": examination.slot_booking_end.isoformat() if examination.slot_booking_end else None,
    }


def booking_data(booking):
    return {
        "id": booking.id,
        "student_id": booking.student_id,
        "student_roll": booking.student.student_id,
        "student_name": booking.student.name,
        "slot_id": booking.slot_id,
        "examination_id": booking.slot.examination_id,
        "examination_name": booking.slot.examination.name,
        "examiner_id": booking.slot.examiner_id,
        "slot_date": booking.slot.date.isoformat(),
        "start_time": booking.slot.start_time.isoformat(),
        "end_time": booking.slot.end_time.isoformat(),
        "booking_date": booking.booking_date.isoformat(),
        "status": booking.status,
        "final_marks": booking.final_marks,
        "feedback": booking.feedback,
    }


# Admin ko saare examinations aur baaki authenticated roles ko relevant examinations milte hain.
@api_bp.route("/examinations", methods=["GET"])
@role_required("Admin", "Examiner", "Student")
def examinations():
    query = Examination.query.order_by(Examination.id.desc())

    if current_user.role == "Examiner":
        query = query.filter_by(examiner_id=current_user.id)
    elif current_user.role == "Student":
        query = query.filter_by(status="Open")

    return jsonify({
        "count": query.count(),
        "examinations": [examination_data(item) for item in query.all()],
    })


@api_bp.route("/examinations/<int:examination_id>", methods=["GET"])
@role_required("Admin", "Examiner", "Student")
def examination_detail(examination_id):
    examination = db.get_or_404(Examination, examination_id)

    if current_user.role == "Examiner" and examination.examiner_id != current_user.id:
        abort(403)
    if current_user.role == "Student" and examination.status != "Open":
        abort(403)

    return jsonify(examination_data(examination))


# Admin ko saare examiners aur Examiner ko apna record milta hai.
@api_bp.route("/examiners", methods=["GET"])
@role_required("Admin", "Examiner")
def examiners():
    if current_user.role == "Examiner":
        users = [current_user]
    else:
        users = User.query.filter_by(role="Examiner").order_by(User.name).all()

    return jsonify({
        "count": len(users),
        "examiners": [examiner_data(user) for user in users],
    })


@api_bp.route("/examiners/<int:user_id>", methods=["GET"])
@role_required("Admin", "Examiner")
def examiner_detail(user_id):
    user = db.get_or_404(User, user_id)

    if user.role != "Examiner":
        abort(404)
    if current_user.role == "Examiner" and user.id != current_user.id:
        abort(403)

    return jsonify(examiner_data(user))


# Admin ko saare students aur Student ko apna record milta hai.
@api_bp.route("/students", methods=["GET"])
@role_required("Admin", "Student", "Examiner")
def students():
    if current_user.role == "Student":
        users = [current_user]
    else:
        users = User.query.filter_by(role="Student").order_by(User.student_id).all()

    return jsonify({
        "count": len(users),
        "students": [student_data(user) for user in users],
    })


@api_bp.route("/students/<int:user_id>", methods=["GET"])
@role_required("Admin", "Student", "Examiner")
def student_detail(user_id):
    user = db.get_or_404(User, user_id)

    if user.role != "Student":
        abort(404)
    if current_user.role == "Student" and user.id != current_user.id:
        abort(403)

    return jsonify(student_data(user))


# Booking API role ke hisaab se records ko restrict karti hai.
@api_bp.route("/bookings", methods=["GET"])
@role_required("Admin", "Examiner", "Student")
def bookings():
    query = Booking.query.order_by(Booking.booking_date.desc())

    if current_user.role == "Student":
        query = query.filter_by(student_id=current_user.id)
    elif current_user.role == "Examiner":
        query = query.join(ExaminationSlot).filter(
            ExaminationSlot.examiner_id == current_user.id
        )

    items = query.all()

    return jsonify({
        "count": len(items),
        "bookings": [booking_data(item) for item in items],
    })


@api_bp.route("/bookings/<int:booking_id>", methods=["GET"])
@role_required("Admin", "Examiner", "Student")
def booking_detail(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if current_user.role == "Student" and booking.student_id != current_user.id:
        abort(403)
    if current_user.role == "Examiner" and booking.slot.examiner_id != current_user.id:
        abort(403)

    return jsonify(booking_data(booking))


# Student API se future open slot book kar sakta hai.
@api_bp.route("/bookings", methods=["POST"])
@role_required("Student")
def create_booking():
    data = request.get_json(silent=True) or {}
    slot_id = data.get("slot_id")

    if not isinstance(slot_id, int):
        return jsonify({"error": "slot_id must be an integer."}), 400

    slot = db.session.get(ExaminationSlot, slot_id)
    if not slot:
        return jsonify({"error": "Slot not found."}), 404

    examination = slot.examination
    now = datetime.now()

    if examination.status != "Open":
        return jsonify({"error": "Examination is not open."}), 400
    if not examination.slot_booking_open:
        return jsonify({"error": "Student booking is closed."}), 400
    if examination.slot_booking_start and now < examination.slot_booking_start:
        return jsonify({"error": "Booking period has not started."}), 400
    if examination.slot_booking_end and now > examination.slot_booking_end:
        return jsonify({"error": "Booking period has ended."}), 400
    if slot.available_seats <= 0 or slot.status not in {"Available", "Open"}:
        return jsonify({"error": "Slot is full or unavailable."}), 400

    existing = Booking.query.filter_by(
        student_id=current_user.id,
        slot_id=slot.id
    ).first()

    if existing and existing.status == "Booked":
        return jsonify({"error": "You already booked this slot."}), 409

    duplicate = (
        Booking.query.join(ExaminationSlot)
        .filter(
            Booking.student_id == current_user.id,
            Booking.status == "Booked",
            ExaminationSlot.examination_id == examination.id,
        )
        .first()
    )

    if duplicate:
        return jsonify({"error": "You already have a booking for this examination."}), 409

    if existing and existing.status == "Cancelled":
        booking = existing
        booking.status = "Booked"
        booking.booking_date = now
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

    db.session.flush()
    db.session.add(BookingHistory(\n        booking_id=booking.id,\n        student_id=current_user.id,\n        slot_id=slot.id,\n        action="Booked",\n        changed_by=current_user.id,\n        note="Student booked examination slot through API."\n    ))\n    db.session.commit()\n\n    return jsonify({\n        "message": "Booking created successfully.",
        "booking": booking_data(booking),
    }), 201


@api_bp.route("/bookings/<int:booking_id>", methods=["DELETE"])
@role_required("Admin", "Student")
def cancel_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if current_user.role == "Student" and booking.student_id != current_user.id:
        abort(403)

    if booking.status != "Booked":
        return jsonify({"error": "Only active bookings can be cancelled."}), 400

    start = datetime.combine(booking.slot.date, booking.slot.start_time)
    if datetime.now() >= start:
        return jsonify({"error": "Booking cannot be cancelled after slot start."}), 400

    booking.status = "Cancelled"
    db.session.add(BookingHistory(\n        booking_id=booking.id,\n        student_id=booking.student_id,\n        slot_id=booking.slot_id,\n        action="Cancelled",\n        changed_by=current_user.id,\n        note="Booking cancelled through API."\n    ))\n    booking.slot.available_seats = min(
        booking.slot.maximum_student_capacity,
        booking.slot.available_seats + 1,
    )
    booking.slot.status = "Available"

    db.session.commit()

    return jsonify({
        "message": "Booking cancelled successfully.",
        "booking": booking_data(booking),
    })

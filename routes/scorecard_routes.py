from io import BytesIO
from functools import wraps

from flask import Blueprint, abort, flash, redirect, send_file, url_for
from flask_login import current_user, login_required
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from models import Booking, db


scorecard_bp = Blueprint("scorecard", __name__)


# Sirf active logged-in student ko apna scorecard download karne diya gaya hai.
def student_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "Student" or not current_user.is_active:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@scorecard_bp.route("/student/results/<int:booking_id>/scorecard")
@student_required
def download_scorecard(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.student_id != current_user.id:
        abort(403)

    if booking.slot.examination.status != "Completed":
        flash("Scorecard is available only after the examination is completed.", "warning")
        return redirect(url_for("student.result_detail", booking_id=booking.id))

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    pdf.setTitle("Examination Scorecard")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, height - 60, "Examination Scorecard")

    y = height - 100
    pdf.setFont("Helvetica", 11)

    details = [
        ("Student", booking.student.name),
        ("Student ID", str(booking.student.student_id)),
        ("Examination", booking.slot.examination.name),
        ("Course", booking.slot.examination.course.course_code),
        ("Examiner", booking.slot.examiner.name),
        ("Exam Date", booking.slot.date.strftime("%d %b %Y")),
        ("Final Marks", f"{booking.final_marks:g}" if booking.final_marks is not None else "Not available"),
        ("Maximum Marks", f"{booking.slot.examination.maximum_marks:g}"),
    ]

    for label, value in details:
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(50, y, f"{label}:")
        pdf.setFont("Helvetica", 11)
        pdf.drawString(155, y, value[:85])
        y -= 22

    y -= 10
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, y, "Rubric-wise Evaluation")
    y -= 25

    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(50, y, "Criterion")
    pdf.drawString(280, y, "Marks")
    pdf.drawString(350, y, "Maximum")
    pdf.drawString(430, y, "Remarks")
    y -= 18

    pdf.setFont("Helvetica", 9)

    for evaluation in booking.evaluations:
        criterion = evaluation.rubric.criterion_name[:35]
        remarks = (evaluation.remarks or "-")[:28]

        pdf.drawString(50, y, criterion)
        pdf.drawString(280, y, f"{evaluation.marks:g}")
        pdf.drawString(350, y, f"{evaluation.rubric.maximum_marks:g}")
        pdf.drawString(430, y, remarks)
        y -= 18

        if y < 80:
            pdf.showPage()
            y = height - 60
            pdf.setFont("Helvetica", 9)

    if y < 120:
        pdf.showPage()
        y = height - 60

    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(50, y, "Overall Feedback")
    y -= 20
    pdf.setFont("Helvetica", 10)

    feedback = booking.feedback or "No overall feedback provided."
    for line in feedback.splitlines() or [""]:
        pdf.drawString(50, y, line[:100])
        y -= 15
        if y < 50:
            pdf.showPage()
            y = height - 60
            pdf.setFont("Helvetica", 10)

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"scorecard_{booking.student.student_id}_{booking.id}.pdf",
        mimetype="application/pdf",
    )

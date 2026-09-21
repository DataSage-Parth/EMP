from datetime import datetime, date, time, timedelta

from app import app
from models import (
    Booking,
    Course,
    Examination,
    ExaminationRubric,
    ExaminationSlot,
    ExaminerProfile,
    User,
    db,
)


# Demo data ko repeat run karne par duplicate na ho, isliye pehle check kar rahe hain.
with app.app_context():
    admin = User.query.filter_by(role="Admin").first()

    examiner = User.query.filter_by(email="examiner@emp.local").first()
    if not examiner:
        examiner = User(
            examiner_id="E001",
            name="Demo Examiner",
            email="examiner@emp.local",
            role="Examiner",
            department="Computer Science",
            contact_details="9999999999",
            is_active=True,
            is_approved=True,
        )
        examiner.set_password("examiner123")
        db.session.add(examiner)
        db.session.flush()

        db.session.add(ExaminerProfile(
            user=examiner,
            name=examiner.name,
            department=examiner.department,
            contact_details=examiner.contact_details,
            status="Approved",
        ))

    student = User.query.filter_by(email="student@emp.local").first()
    if not student:
        student = User(
            student_id=1001,
            name="Demo Student",
            email="student@emp.local",
            role="Student",
            department="Data Science",
            contact_details="8888888888",
            is_active=True,
            is_approved=True,
        )
        student.set_password("student123")
        db.session.add(student)
        db.session.flush()

    course = Course.query.filter_by(course_code="CS101").first()
    if not course:
        course = Course(
            course_code="CS101",
            course_name="Programming Fundamentals",
            description="Demo course for the Examination Management Portal.",
            status="Active",
        )
        db.session.add(course)
        db.session.flush()

    examination = Examination.query.filter_by(name="Demo Viva Examination").first()
    if not examination:
        now = datetime.now()
        examination = Examination(
            course_id=course.id,
            examiner_id=examiner.id,
            name="Demo Viva Examination",
            examination_type="Viva",
            duration=15,
            maximum_marks=20,
            slot_creation_start=now - timedelta(days=1),
            slot_creation_end=now + timedelta(days=7),
            slot_booking_start=now - timedelta(hours=1),
            slot_booking_end=now + timedelta(days=5),
            slot_creation_open=True,
            slot_booking_open=True,
            status="Open",
        )
        db.session.add(examination)
        db.session.flush()

        db.session.add_all([
            ExaminationRubric(
                examination_id=examination.id,
                criterion_name="Technical Knowledge",
                maximum_marks=10,
                weightage=50,
                description="Understanding of the technical concepts.",
            ),
            ExaminationRubric(
                examination_id=examination.id,
                criterion_name="Communication",
                maximum_marks=10,
                weightage=50,
                description="Clarity and confidence while answering.",
            ),
        ])

    slot = ExaminationSlot.query.filter_by(
        examination_id=examination.id,
        examiner_id=examiner.id,
    ).first()

    if not slot:
        slot = ExaminationSlot(
            examination_id=examination.id,
            examiner_id=examiner.id,
            date=date.today() + timedelta(days=2),
            start_time=time(10, 0),
            end_time=time(10, 15),
            maximum_student_capacity=10,
            available_seats=10,
            status="Available",
        )
        db.session.add(slot)

    db.session.commit()

    print("Demo data seeded successfully.")
    print("Admin    : admin@emp.local / admin123")
    print("Examiner : examiner@emp.local / examiner123")
    print("Student  : student@emp.local / student123")

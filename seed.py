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


with app.app_context():
    now = datetime.now()

    # 15 demo examiners.
    examiners = []
    for i in range(1, 16):
        email = f"examiner{i}@emp.local"
        examiner = User.query.filter_by(email=email).first()

        if not examiner:
            examiner = User(
                examiner_id=f"E{i:03d}",
                name=f"Demo Examiner {i}",
                email=email,
                role="Examiner",
                department=["Computer Science", "Data Science", "AI & ML"][i % 3],
                contact_details=f"90000000{i:02d}",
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

        examiners.append(examiner)

    # 20 demo students.
    students = []
    for i in range(1, 21):
        email = f"student{i}@emp.local"
        student = User.query.filter_by(email=email).first()

        if not student:
            student = User(
                student_id=1000 + i,
                name=f"Demo Student {i}",
                email=email,
                role="Student",
                department=["Data Science", "Computer Science", "Programming"][i % 3],
                contact_details=f"80000000{i:02d}",
                is_active=True,
                is_approved=True,
            )
            student.set_password("student123")
            db.session.add(student)
            db.session.flush()

        students.append(student)

    # 10 demo courses.
    courses = []
    course_names = [
        "Programming Fundamentals",
        "Data Structures",
        "Database Management",
        "Web Development",
        "Statistics",
        "Machine Learning",
        "Operating Systems",
        "Computer Networks",
        "Software Engineering",
        "Artificial Intelligence",
    ]

    for i, name in enumerate(course_names, 1):
        code = f"CS{i:03d}"
        course = Course.query.filter_by(course_code=code).first()

        if not course:
            course = Course(
                course_code=code,
                course_name=name,
                description=f"Demo course for {name}.",
                status="Active",
            )
            db.session.add(course)
            db.session.flush()

        courses.append(course)

    # 15 examinations.
    examinations = []
    exam_types = ["Viva", "Practical", "Theory"]

    for i in range(1, 16):
        name = f"Demo Examination {i}"
        examination = Examination.query.filter_by(name=name).first()

        if not examination:
            examiner = examiners[(i - 1) % len(examiners)]
            examination = Examination(
                course_id=courses[(i - 1) % len(courses)].id,
                examiner_id=examiner.id,
                name=name,
                examination_type=exam_types[(i - 1) % len(exam_types)],
                duration=15 + ((i - 1) % 4) * 15,
                maximum_marks=50 if i % 2 else 100,
                slot_creation_start=now - timedelta(days=2),
                slot_creation_end=now + timedelta(days=10),
                slot_booking_start=now - timedelta(days=1),
                slot_booking_end=now + timedelta(days=7),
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
                    maximum_marks=25 if i % 2 else 50,
                    weightage=50,
                    description="Understanding of the subject.",
                ),
                ExaminationRubric(
                    examination_id=examination.id,
                    criterion_name="Communication",
                    maximum_marks=25 if i % 2 else 50,
                    weightage=50,
                    description="Clarity and communication skills.",
                ),
            ])

        examinations.append(examination)

    db.session.commit()

    # 30 slots distributed across examinations.
    slots = []
    for i in range(30):
        examination = examinations[i % len(examinations)]
        examiner = examination.assigned_examiner

        existing = ExaminationSlot.query.filter_by(
            examination_id=examination.id,
            examiner_id=examiner.id,
        ).order_by(ExaminationSlot.id).all()

        if len(existing) > i // len(examinations):
            slot = existing[i // len(examinations)]
        else:
            slot = ExaminationSlot(
                examination_id=examination.id,
                examiner_id=examiner.id,
                date=date.today() + timedelta(days=2 + (i % 10)),
                start_time=time(9 + (i % 6), 0),
                end_time=time(9 + (i % 6), 30),
                maximum_student_capacity=10,
                available_seats=10,
                status="Available",
            )
            db.session.add(slot)
            db.session.flush()

        slots.append(slot)

    db.session.commit()

    # 15 demo bookings.
    for i, student in enumerate(students[:15]):
        slot = slots[i % len(slots)]

        if Booking.query.filter_by(
            student_id=student.id,
            slot_id=slot.id,
        ).first():
            continue

        if slot.available_seats <= 0:
            continue

        booking = Booking(
            student_id=student.id,
            slot_id=slot.id,
            status="Booked",
        )
        db.session.add(booking)
        slot.available_seats -= 1
        slot.status = "Full" if slot.available_seats == 0 else "Available"

    db.session.commit()

    print("Demo data seeded successfully.")
    print("Created/checked: 15 examiners, 20 students, 10 courses,")
    print("15 examinations, 30 slots and 15 bookings.")
    print("Examiner password: examiner123")
    print("Student password: student123")
    print("Admin: admin@emp.local / admin123")

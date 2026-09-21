from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash


# SQLAlchemy ka common object, jise saare models use karenge.
db = SQLAlchemy()


# Admin, Examiner aur Student tino ke liye common User table hai.
class User(UserMixin, db.Model):
    __tablename__ = "users"

    # Database ka internal primary key.
    id = db.Column(db.Integer, primary_key=True)

    # Student ke liye readable roll number 1001, 1002, 1003... hoga.
    student_id = db.Column(db.Integer, unique=True, index=True)

    # Examiner ke liye readable ID E001, E002, E003... hogi.
    examiner_id = db.Column(db.String(10), unique=True, index=True)

    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)

    # Password ka actual text store nahi hota, sirf secure hash store hota hai.
    password_hash = db.Column(db.String(255), nullable=False)

    # Is field se pata chalega user Admin, Examiner ya Student hai.
    role = db.Column(db.String(20), nullable=False)

    contact_details = db.Column(db.String(255))
    department = db.Column(db.String(120))
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    # Examiner ko Admin approve karega, tab ye True hoga.
    is_approved = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Ek Examiner ka ek profile record.
    examiner_profile = db.relationship(
        "ExaminerProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )

    # Ek Examiner ko multiple examinations assign ki ja sakti hain.
    examinations = db.relationship(
        "Examination",
        back_populates="assigned_examiner",
        foreign_keys="Examination.examiner_id"
    )

    # Ek Examiner ke multiple slots ho sakte hain.
    slots = db.relationship(
        "ExaminationSlot",
        back_populates="examiner",
        cascade="all, delete-orphan"
    )

    # Ek Student ki multiple bookings ho sakti hain.
    bookings = db.relationship(
        "Booking",
        back_populates="student",
        foreign_keys="Booking.student_id",
        cascade="all, delete-orphan"
    )

    # Password ko hash karke database mein save karte hain.
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    # Login ke waqt entered password ko stored hash se compare karte hain.
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


# Courses ki basic information.
class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    course_name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default="Active", nullable=False)

    # Ek course ke multiple examinations ho sakte hain.
    examinations = db.relationship(
        "Examination",
        back_populates="course",
        cascade="all, delete-orphan"
    )


# Examination ki main information.
class Examination(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    name = db.Column(db.String(150), nullable=False)
    examination_type = db.Column(db.String(30), nullable=False)
    duration = db.Column(db.Integer, nullable=False)
    maximum_marks = db.Column(db.Float, nullable=False)

    # Examiner ko slot create karne ki allowed timeline.
    slot_creation_start = db.Column(db.DateTime)
    slot_creation_end = db.Column(db.DateTime)

    # Students ko slot book karne ki allowed timeline.
    slot_booking_start = db.Column(db.DateTime)
    slot_booking_end = db.Column(db.DateTime)

    # Admin manually slot creation aur booking ko open/close bhi kar sakta hai.
    slot_creation_open = db.Column(db.Boolean, default=False, nullable=False)
    slot_booking_open = db.Column(db.Boolean, default=False, nullable=False)

    status = db.Column(db.String(20), default="Draft", nullable=False)

    # Examination ko Course ke saath connect karte hain.
    course = db.relationship("Course", back_populates="examinations")

    # Examination ko assigned Examiner ke saath connect karte hain.
    assigned_examiner = db.relationship(
        "User",
        back_populates="examinations",
        foreign_keys=[examiner_id]
    )

    # Ek examination ke multiple rubrics ho sakte hain.
    rubrics = db.relationship(
        "ExaminationRubric",
        back_populates="examination",
        cascade="all, delete-orphan"
    )

    # Ek examination ke multiple time slots ho sakte hain.
    slots = db.relationship(
        "ExaminationSlot",
        back_populates="examination",
        cascade="all, delete-orphan"
    )


# Examination ke marking criteria.
class ExaminationRubric(db.Model):
    __tablename__ = "examination_rubrics"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    criterion_name = db.Column(db.String(150), nullable=False)
    maximum_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float)
    description = db.Column(db.Text)

    # Har rubric ek examination se belong karta hai.
    examination = db.relationship("Examination", back_populates="rubrics")

    # Isi rubric ke according bookings evaluate hongi.
    evaluations = db.relationship(
        "Evaluation",
        back_populates="rubric",
        cascade="all, delete-orphan"
    )


# Examination ke date, time aur capacity wale slots.
class ExaminationSlot(db.Model):
    __tablename__ = "examination_slots"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)

    maximum_student_capacity = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default="Available", nullable=False)

    # Slot kis examination ka hai.
    examination = db.relationship("Examination", back_populates="slots")

    # Slot ko kaunsa examiner handle kar raha hai.
    examiner = db.relationship("User", back_populates="slots")

    # Ek slot mein multiple student bookings ho sakti hain.
    bookings = db.relationship(
        "Booking",
        back_populates="slot",
        cascade="all, delete-orphan"
    )


# Student aur examination slot ko connect karne wali table.
class Booking(db.Model):
    __tablename__ = "bookings"

    # Same student same slot ko do baar book nahi kar sakta.
    __table_args__ = (
        db.UniqueConstraint("student_id", "slot_id", name="uq_student_slot"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("examination_slots.id"), nullable=False)

    booking_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    status = db.Column(db.String(20), default="Booked", nullable=False)
    final_marks = db.Column(db.Float)
    feedback = db.Column(db.Text)

    # Booking ko student se connect karte hain.
    student = db.relationship(
        "User",
        back_populates="bookings",
        foreign_keys=[student_id]
    )

    # Booking ko selected slot se connect karte hain.
    slot = db.relationship("ExaminationSlot", back_populates="bookings")

    # Ek booking mein multiple rubric-wise evaluations ho sakti hain.
    evaluations = db.relationship(
        "Evaluation",
        back_populates="booking",
        cascade="all, delete-orphan"
    )

    # Booking ke saare lifecycle changes yahan permanently available rahenge.
    history = db.relationship(
        "BookingHistory",
        back_populates="booking",
        cascade="all, delete-orphan"
    )


# Booking ke har important change ka permanent audit/history record.
class BookingHistory(db.Model):
    __tablename__ = "booking_history"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("examination_slots.id"), nullable=False)
    action = db.Column(db.String(30), nullable=False)
    changed_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    changed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    note = db.Column(db.Text)

    # Original/current booking se history ko connect karte hain.
    booking = db.relationship("Booking", back_populates="history")
    student = db.relationship("User", foreign_keys=[student_id])
    slot = db.relationship("ExaminationSlot")
    actor = db.relationship("User", foreign_keys=[changed_by])


# Examiner ke diye hue rubric-wise marks.
class Evaluation(db.Model):
    __tablename__ = "evaluations"

    # Same booking aur same rubric ka duplicate evaluation prevent karta hai.
    __table_args__ = (
        db.UniqueConstraint("booking_id", "rubric_id", name="uq_booking_rubric"),
    )

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=False)
    rubric_id = db.Column(db.Integer, db.ForeignKey("examination_rubrics.id"), nullable=False)
    marks = db.Column(db.Float, nullable=False)
    remarks = db.Column(db.Text)

    booking = db.relationship("Booking", back_populates="evaluations")
    rubric = db.relationship("ExaminationRubric", back_populates="evaluations")


# Examiner ki extra information ke liye separate profile.
class ExaminerProfile(db.Model):
    __tablename__ = "examiner_profiles"

    id = db.Column(db.Integer, primary_key=True)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    contact_details = db.Column(db.String(255))
    department = db.Column(db.String(120))
    status = db.Column(db.String(20), default="Pending", nullable=False)

    # Profile ko main User record ke saath connect karte hain.
    user = db.relationship("User", back_populates="examiner_profile")

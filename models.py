from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash


# SQLAlchemy object is shared by all database models.
db = SQLAlchemy()


# One common user table is used for Admin, Examiner and Student accounts.
class User(UserMixin, db.Model):
    __tablename__ = "users"

    # id is the internal primary key used by the database.
    id = db.Column(db.Integer, primary_key=True)

    # Students get a separate readable ID such as 1001, 1002, 1003.
    student_id = db.Column(db.Integer, unique=True, index=True)

    # Examiners get a readable ID such as E001, E002, E003.
    examiner_id = db.Column(db.String(10), unique=True, index=True)

    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)

    # We store a hashed password instead of storing the real password.
    password_hash = db.Column(db.String(255), nullable=False)

    # This tells us whether the user is Admin, Examiner or Student.
    role = db.Column(db.String(20), nullable=False)

    contact_details = db.Column(db.String(255))
    department = db.Column(db.String(120))
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    # Examiner accounts can remain pending until Admin approves them.
    is_approved = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # One examiner can have one examiner profile.
    examiner_profile = db.relationship(
        "ExaminerProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )

    # One examiner can be assigned to many examinations.
    examinations = db.relationship(
        "Examination",
        back_populates="assigned_examiner",
        foreign_keys="Examination.examiner_id"
    )

    # One examiner can create many examination slots.
    slots = db.relationship(
        "ExaminationSlot",
        back_populates="examiner",
        cascade="all, delete-orphan"
    )

    # One student can make many bookings.
    bookings = db.relationship(
        "Booking",
        back_populates="student",
        foreign_keys="Booking.student_id",
        cascade="all, delete-orphan"
    )

    # Convert the password into a secure hash before saving it.
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    # Compare a login password with the stored password hash.
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


# Stores the courses available in the examination system.
class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    course_name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default="Active", nullable=False)

    # A course can have multiple examinations.
    examinations = db.relationship(
        "Examination",
        back_populates="course",
        cascade="all, delete-orphan"
    )


# Stores the main examination information.
class Examination(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    name = db.Column(db.String(150), nullable=False)
    examination_type = db.Column(db.String(30), nullable=False)
    duration = db.Column(db.Integer, nullable=False)
    maximum_marks = db.Column(db.Float, nullable=False)

    # These fields control when slots can be created and booked.
    slot_creation_start = db.Column(db.DateTime)
    slot_creation_end = db.Column(db.DateTime)
    slot_booking_start = db.Column(db.DateTime)
    slot_booking_end = db.Column(db.DateTime)

    status = db.Column(db.String(20), default="Draft", nullable=False)

    # Link the examination back to its course.
    course = db.relationship("Course", back_populates="examinations")

    # Link the examination to the examiner assigned by Admin.
    assigned_examiner = db.relationship(
        "User",
        back_populates="examinations",
        foreign_keys=[examiner_id]
    )

    # An examination can have multiple rubric criteria.
    rubrics = db.relationship(
        "ExaminationRubric",
        back_populates="examination",
        cascade="all, delete-orphan"
    )

    # An examination can have multiple time slots.
    slots = db.relationship(
        "ExaminationSlot",
        back_populates="examination",
        cascade="all, delete-orphan"
    )


# Stores the marking criteria used for an examination.
class ExaminationRubric(db.Model):
    __tablename__ = "examination_rubrics"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    criterion_name = db.Column(db.String(150), nullable=False)
    maximum_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float)
    description = db.Column(db.Text)

    # Each rubric belongs to one examination.
    examination = db.relationship("Examination", back_populates="rubrics")

    # A rubric can be used while evaluating many bookings.
    evaluations = db.relationship(
        "Evaluation",
        back_populates="rubric",
        cascade="all, delete-orphan"
    )


# Stores the date, time and capacity of an examination slot.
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

    # Each slot belongs to one examination.
    examination = db.relationship("Examination", back_populates="slots")

    # Each slot is handled by one examiner.
    examiner = db.relationship("User", back_populates="slots")

    # One slot can contain multiple student bookings.
    bookings = db.relationship(
        "Booking",
        back_populates="slot",
        cascade="all, delete-orphan"
    )


# Connects a student with an examination slot.
class Booking(db.Model):
    __tablename__ = "bookings"

    # The same student cannot book the exact same slot twice.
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

    # Connect the booking back to the student.
    student = db.relationship(
        "User",
        back_populates="bookings",
        foreign_keys=[student_id]
    )

    # Connect the booking back to its selected slot.
    slot = db.relationship("ExaminationSlot", back_populates="bookings")

    # A booking can contain multiple rubric-wise evaluations.
    evaluations = db.relationship(
        "Evaluation",
        back_populates="booking",
        cascade="all, delete-orphan"
    )


# Stores the marks and remarks given for a rubric criterion.
class Evaluation(db.Model):
    __tablename__ = "evaluations"

    # One rubric should be evaluated only once for a particular booking.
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


# Stores extra information specifically related to an examiner.
class ExaminerProfile(db.Model):
    __tablename__ = "examiner_profiles"

    id = db.Column(db.Integer, primary_key=True)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    contact_details = db.Column(db.String(255))
    department = db.Column(db.String(120))
    status = db.Column(db.String(20), default="Pending", nullable=False)

    # Connect the profile to the main User record.
    user = db.relationship("User", back_populates="examiner_profile")

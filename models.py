from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash


# SQLAlchemy ka ek common object banaya hai jise saare models use karenge.
db = SQLAlchemy()


# Admin, Examiner aur Student tino ke liye ek hi common User table use ki gayi hai.
class User(UserMixin, db.Model):
    __tablename__ = "users"

    # Ye database ka internal primary key hai.
    id = db.Column(db.Integer, primary_key=True)

    # Student ke liye readable ID 1001, 1002, 1003... generate hogi.
    student_id = db.Column(db.Integer, unique=True, index=True)

    # Examiner ke liye readable ID E001, E002, E003... generate hogi.
    examiner_id = db.Column(db.String(10), unique=True, index=True)

    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)

    # Password ko direct database mein save nahi karte, sirf uska hash save hota hai.
    password_hash = db.Column(db.String(255), nullable=False)

    # Is field se pata chalega ki user Admin, Examiner ya Student hai.
    role = db.Column(db.String(20), nullable=False)

    contact_details = db.Column(db.String(255))
    department = db.Column(db.String(120))
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    # Examiner registration ke baad Admin approval ke liye ye field useful hai.
    is_approved = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Ek Examiner ka ek hi profile record hoga.
    examiner_profile = db.relationship(
        "ExaminerProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )

    # Ek examiner ko multiple examinations assign ki ja sakti hain.
    examinations = db.relationship(
        "Examination",
        back_populates="assigned_examiner",
        foreign_keys="Examination.examiner_id"
    )

    # Ek examiner multiple examination slots create/handle kar sakta hai.
    slots = db.relationship(
        "ExaminationSlot",
        back_populates="examiner",
        cascade="all, delete-orphan"
    )

    # Ek student multiple examination slots book kar sakta hai.
    bookings = db.relationship(
        "Booking",
        back_populates="student",
        foreign_keys="Booking.student_id",
        cascade="all, delete-orphan"
    )

    # Registration/login ke time plain password ko secure hash mein convert karte hain.
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    # Login ke time entered password ko stored hash ke saath check karte hain.
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


# Institution ke courses ki basic information yahan store hogi.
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


# Ye table actual examination ki main details store karegi.
class Examination(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    name = db.Column(db.String(150), nullable=False)
    examination_type = db.Column(db.String(30), nullable=False)
    duration = db.Column(db.Integer, nullable=False)
    maximum_marks = db.Column(db.Float, nullable=False)

    # In fields se slot creation aur booking ki allowed time window maintain hogi.
    slot_creation_start = db.Column(db.DateTime)
    slot_creation_end = db.Column(db.DateTime)
    slot_booking_start = db.Column(db.DateTime)
    slot_booking_end = db.Column(db.DateTime)

    status = db.Column(db.String(20), default="Draft", nullable=False)

    # Examination ko uske course ke saath connect kar rahe hain.
    course = db.relationship("Course", back_populates="examinations")

    # Examination ko assigned examiner ke saath connect kar rahe hain.
    assigned_examiner = db.relationship(
        "User",
        back_populates="examinations",
        foreign_keys=[examiner_id]
    )

    # Ek examination mein multiple rubric/marking criteria ho sakte hain.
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


# Examination ke marking/evaluation criteria yahan store honge.
class ExaminationRubric(db.Model):
    __tablename__ = "examination_rubrics"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    criterion_name = db.Column(db.String(150), nullable=False)
    maximum_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float)
    description = db.Column(db.Text)

    # Har rubric ek particular examination se belong karta hai.
    examination = db.relationship("Examination", back_populates="rubrics")

    # Isi rubric ke basis par multiple bookings ko evaluate kiya ja sakta hai.
    evaluations = db.relationship(
        "Evaluation",
        back_populates="rubric",
        cascade="all, delete-orphan"
    )


# Examiner ke banaye hue examination slots ki details yahan store hongi.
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

    # Har slot ek examination ke under aata hai.
    examination = db.relationship("Examination", back_populates="slots")

    # Har slot ko ek examiner handle karega.
    examiner = db.relationship("User", back_populates="slots")

    # Ek slot mein multiple students booking kar sakte hain.
    bookings = db.relationship(
        "Booking",
        back_populates="slot",
        cascade="all, delete-orphan"
    )


# Student aur examination slot ke beech ka connection Booking table maintain karegi.
class Booking(db.Model):
    __tablename__ = "bookings"

    # Same student same slot ko do baar book na kar sake, isliye unique constraint hai.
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

    # Booking ko student ke saath connect karte hain.
    student = db.relationship(
        "User",
        back_populates="bookings",
        foreign_keys=[student_id]
    )

    # Booking ko selected examination slot ke saath connect karte hain.
    slot = db.relationship("ExaminationSlot", back_populates="bookings")

    # Ek booking mein multiple rubric-wise evaluations ho sakti hain.
    evaluations = db.relationship(
        "Evaluation",
        back_populates="booking",
        cascade="all, delete-orphan"
    )


# Examiner ne kis rubric ke liye kitne marks diye, ye table store karti hai.
class Evaluation(db.Model):
    __tablename__ = "evaluations"

    # Same booking aur same rubric ka duplicate evaluation prevent karte hain.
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


# Examiner ki extra information ko separate profile table mein rakha gaya hai.
class ExaminerProfile(db.Model):
    __tablename__ = "examiner_profiles"

    id = db.Column(db.Integer, primary_key=True)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    contact_details = db.Column(db.String(255))
    department = db.Column(db.String(120))
    status = db.Column(db.String(20), default="Pending", nullable=False)

    # Profile ko main User record ke saath connect kar rahe hain.
    user = db.relationship("User", back_populates="examiner_profile")

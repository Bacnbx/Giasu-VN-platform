from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'tutor' | 'student' (phụ huynh/học viên)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    tutor_profile = db.relationship("TutorProfile", backref="user", uselist=False, cascade="all, delete-orphan")
    student_profile = db.relationship("StudentProfile", backref="user", uselist=False, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class TutorProfile(db.Model):
    __tablename__ = "tutor_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    degree = db.Column(db.Text, nullable=False)          # Bằng cấp / chứng chỉ
    subjects = db.Column(db.String(255), nullable=False)  # Môn có thể dạy
    goals = db.Column(db.Text, nullable=False)            # Mục tiêu giảng dạy
    contact_method = db.Column(db.String(255), nullable=False)  # Zalo/SĐT/Email...
    schedule_desc = db.Column(db.Text, nullable=False)    # Thời khoá biểu mong muốn
    fee_per_session = db.Column(db.Integer, nullable=False)  # VNĐ / buổi


class StudentProfile(db.Model):
    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    contact_method = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    grade_level = db.Column(db.String(120), nullable=False)  # lớp / cấp học
    desired_time = db.Column(db.Text, nullable=False)


class ClassPost(db.Model):
    """Bài đăng tìm gia sư do phụ huynh/học viên tạo."""
    __tablename__ = "class_posts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    subject = db.Column(db.String(255), nullable=False)
    grade_level = db.Column(db.String(120), nullable=False)
    desired_time = db.Column(db.Text, nullable=False)
    criteria_text = db.Column(db.Text, nullable=True)  # tiêu chí thêm (yêu cầu bằng cấp, kinh nghiệm...)
    budget = db.Column(db.Integer, nullable=True)       # học phí mong muốn / buổi
    status = db.Column(db.String(20), default="open")  # open | matched | closed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    student = db.relationship("User", foreign_keys=[student_id])


class MatchRequest(db.Model):
    """Một gia sư ứng tuyển / được ghép với 1 bài đăng."""
    __tablename__ = "match_requests"

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("class_posts.id"), nullable=False)
    tutor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    status = db.Column(
        db.String(30), default="pending"
    )  # pending | confirmed_by_tutor | confirmed_by_parent | confirmed | unlocked | closed
    ai_suitability_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    post = db.relationship("ClassPost", backref="match_requests")
    tutor = db.relationship("User", foreign_keys=[tutor_id])

    tutor_confirmed = db.Column(db.Boolean, default=False)
    parent_confirmed = db.Column(db.Boolean, default=False)
    tutor_paid_unlock = db.Column(db.Boolean, default=False)
    parent_paid_unlock = db.Column(db.Boolean, default=False)


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("match_requests.id"), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)  # null nếu do AI gửi hộ
    content = db.Column(db.Text, nullable=False)
    is_ai = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    match = db.relationship("MatchRequest", backref="messages")
    sender = db.relationship("User", foreign_keys=[sender_id])


class ScheduledClass(db.Model):
    """Lớp học chính thức sau khi đã chốt + mở khoá liên hệ."""
    __tablename__ = "scheduled_classes"

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("match_requests.id"), nullable=False)
    tutor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    subject = db.Column(db.String(255), nullable=False)
    fee_per_session = db.Column(db.Integer, nullable=False)
    meeting_link = db.Column(db.String(500), nullable=True)  # Google Meet / Zoom ...
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    tutor = db.relationship("User", foreign_keys=[tutor_id])
    student = db.relationship("User", foreign_keys=[student_id])
    sessions = db.relationship("SessionLog", backref="class_", cascade="all, delete-orphan")
    payments = db.relationship("Payment", backref="class_", cascade="all, delete-orphan")


class SessionLog(db.Model):
    """Một buổi học trong lớp."""
    __tablename__ = "session_logs"

    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("scheduled_classes.id"), nullable=False)

    session_date = db.Column(db.String(50), nullable=False)
    topic = db.Column(db.Text, nullable=True)          # nội dung đã học (gia sư thêm)
    homework = db.Column(db.Text, nullable=True)        # bài tập gia sư giao
    homework_submission = db.Column(db.Text, nullable=True)  # bài nộp của học sinh
    submitted_at = db.Column(db.DateTime, nullable=True)

    tutor_marked_done = db.Column(db.Boolean, default=False)
    student_marked_done = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Payment(db.Model):
    """Thông báo / ghi nhận thu học phí định kỳ."""
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("scheduled_classes.id"), nullable=False)

    period_label = db.Column(db.String(120), nullable=False)  # vd: "Tháng 7/2026"
    sessions_count = db.Column(db.Integer, nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default="notified")  # notified | paid
    notified_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime, nullable=True)


class Review(db.Model):
    """Đánh giá 2 chiều giữa gia sư và học viên/phụ huynh sau khi học cùng nhau."""
    __tablename__ = "reviews"
    __table_args__ = (
        db.UniqueConstraint("class_id", "reviewer_id", name="uq_review_per_class_reviewer"),
    )

    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("scheduled_classes.id"), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    reviewee_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    rating = db.Column(db.Integer, nullable=False)  # 1-5
    comment = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    class_ = db.relationship("ScheduledClass", backref="reviews")
    reviewer = db.relationship("User", foreign_keys=[reviewer_id])
    reviewee = db.relationship("User", foreign_keys=[reviewee_id])


def get_rating_summary(user_id):
    """Trả về (điểm trung bình, số lượt đánh giá) của 1 user (dù là gia sư hay học viên)."""
    reviews = Review.query.filter_by(reviewee_id=user_id).all()
    if not reviews:
        return None, 0
    avg = sum(r.rating for r in reviews) / len(reviews)
    return round(avg, 1), len(reviews)

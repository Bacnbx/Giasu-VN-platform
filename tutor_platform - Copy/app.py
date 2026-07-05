from datetime import datetime

from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user
)

from config import Config
from models import (
    db, User, TutorProfile, StudentProfile, ClassPost, MatchRequest,
    Message, ScheduledClass, SessionLog, Payment, Review, get_rating_summary
)
import ai_helper


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    @app.context_processor
    def inject_helpers():
        return dict(get_rating_summary=get_rating_summary)

    # ---------------------------------------------------------------
    # Trang chủ / Auth
    # ---------------------------------------------------------------
    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return render_template("index.html")

    @app.route("/register")
    def register_role():
        return render_template("register_role.html")

    @app.route("/register/tutor", methods=["GET", "POST"])
    def register_tutor():
        if request.method == "POST":
            f = request.form
            if User.query.filter_by(email=f["email"]).first():
                flash("Email đã được sử dụng.", "danger")
                return redirect(url_for("register_tutor"))
            user = User(name=f["name"], email=f["email"], role="tutor")
            user.set_password(f["password"])
            db.session.add(user)
            db.session.flush()

            profile = TutorProfile(
                user_id=user.id,
                degree=f["degree"],
                subjects=f["subjects"],
                goals=f["goals"],
                contact_method=f["contact_method"],
                schedule_desc=f["schedule_desc"],
                fee_per_session=int(f["fee_per_session"]),
            )
            db.session.add(profile)
            db.session.commit()

            login_user(user)
            flash("Đăng ký gia sư thành công!", "success")
            return redirect(url_for("dashboard"))

        return render_template("register_tutor.html")

    @app.route("/register/student", methods=["GET", "POST"])
    def register_student():
        if request.method == "POST":
            f = request.form
            if User.query.filter_by(email=f["email"]).first():
                flash("Email đã được sử dụng.", "danger")
                return redirect(url_for("register_student"))
            user = User(name=f["name"], email=f["email"], role="student")
            user.set_password(f["password"])
            db.session.add(user)
            db.session.flush()

            profile = StudentProfile(
                user_id=user.id,
                contact_method=f["contact_method"],
                subject=f["subject"],
                grade_level=f["grade_level"],
                desired_time=f["desired_time"],
            )
            db.session.add(profile)

            # Tự tạo luôn 1 bài đăng tìm gia sư ban đầu từ thông tin đăng ký
            post = ClassPost(
                student_id=user.id,
                subject=f["subject"],
                grade_level=f["grade_level"],
                desired_time=f["desired_time"],
                criteria_text=f.get("criteria_text", ""),
                budget=int(f["budget"]) if f.get("budget") else None,
            )
            db.session.add(post)
            db.session.commit()

            login_user(user)
            flash("Đăng ký học viên/phụ huynh thành công!", "success")
            return redirect(url_for("dashboard"))

        return render_template("register_student.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = User.query.filter_by(email=request.form["email"]).first()
            if user and user.check_password(request.form["password"]):
                login_user(user)
                return redirect(url_for("dashboard"))
            flash("Sai email hoặc mật khẩu.", "danger")
        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("index"))

    # ---------------------------------------------------------------
    # Dashboard chung -> điều hướng theo vai trò
    # ---------------------------------------------------------------
    @app.route("/dashboard")
    @login_required
    def dashboard():
        if current_user.role == "tutor":
            return redirect(url_for("tutor_dashboard"))
        return redirect(url_for("student_dashboard"))

    # ---------------------------------------------------------------
    # GIA SƯ
    # ---------------------------------------------------------------
    @app.route("/tutor/dashboard")
    @login_required
    def tutor_dashboard():
        if current_user.role != "tutor":
            abort(403)
        my_matches = MatchRequest.query.filter_by(tutor_id=current_user.id).all()
        my_classes = ScheduledClass.query.filter_by(tutor_id=current_user.id).all()
        return render_template(
            "dashboard_tutor.html", matches=my_matches, classes=my_classes
        )

    @app.route("/tutor/browse")
    @login_required
    def browse_posts():
        if current_user.role != "tutor":
            abort(403)
        posts = ClassPost.query.filter_by(status="open").order_by(ClassPost.created_at.desc()).all()
        return render_template("browse_posts.html", posts=posts)

    @app.route("/tutor/post/<int:post_id>/ai_check")
    @login_required
    def ai_check_post(post_id):
        if current_user.role != "tutor":
            abort(403)
        post = ClassPost.query.get_or_404(post_id)
        note = ai_helper.evaluate_tutor_fit(current_user.tutor_profile, post)
        return render_template("ai_check_result.html", post=post, note=note)

    @app.route("/tutor/post/<int:post_id>/apply", methods=["POST"])
    @login_required
    def apply_post(post_id):
        if current_user.role != "tutor":
            abort(403)
        post = ClassPost.query.get_or_404(post_id)

        existing = MatchRequest.query.filter_by(post_id=post.id, tutor_id=current_user.id).first()
        if existing:
            return redirect(url_for("chat", match_id=existing.id))

        match = MatchRequest(post_id=post.id, tutor_id=current_user.id)
        db.session.add(match)
        db.session.flush()

        use_ai_draft = request.form.get("use_ai_draft") == "1"
        if use_ai_draft:
            draft = ai_helper.draft_intro_message(current_user.tutor_profile, post)
            msg = Message(match_id=match.id, sender_id=current_user.id, content=draft, is_ai=True)
        else:
            content = request.form.get("message", "Xin chào, tôi muốn ứng tuyển dạy lớp này.")
            msg = Message(match_id=match.id, sender_id=current_user.id, content=content)
        db.session.add(msg)
        db.session.commit()

        return redirect(url_for("chat", match_id=match.id))

    # ---------------------------------------------------------------
    # HỌC VIÊN / PHỤ HUYNH
    # ---------------------------------------------------------------
    @app.route("/student/dashboard")
    @login_required
    def student_dashboard():
        if current_user.role != "student":
            abort(403)
        my_posts = ClassPost.query.filter_by(student_id=current_user.id).all()
        my_classes = ScheduledClass.query.filter_by(student_id=current_user.id).all()
        return render_template("dashboard_student.html", posts=my_posts, classes=my_classes)

    @app.route("/student/post/new", methods=["GET", "POST"])
    @login_required
    def new_post():
        if current_user.role != "student":
            abort(403)
        if request.method == "POST":
            f = request.form
            post = ClassPost(
                student_id=current_user.id,
                subject=f["subject"],
                grade_level=f["grade_level"],
                desired_time=f["desired_time"],
                criteria_text=f.get("criteria_text", ""),
                budget=int(f["budget"]) if f.get("budget") else None,
            )
            db.session.add(post)
            db.session.commit()
            flash("Đã đăng tin tìm gia sư.", "success")
            return redirect(url_for("student_dashboard"))
        return render_template("new_post.html")

    @app.route("/student/tutors")
    @login_required
    def browse_tutors():
        if current_user.role != "student":
            abort(403)
        tutors = TutorProfile.query.join(User).all()
        my_posts = ClassPost.query.filter_by(student_id=current_user.id, status="open").all()
        return render_template("browse_tutors.html", tutors=tutors, my_posts=my_posts)

    @app.route("/student/tutor/<int:tutor_user_id>/invite", methods=["POST"])
    @login_required
    def invite_tutor(tutor_user_id):
        if current_user.role != "student":
            abort(403)
        post_id = int(request.form["post_id"])
        post = ClassPost.query.get_or_404(post_id)
        if post.student_id != current_user.id:
            abort(403)

        existing = MatchRequest.query.filter_by(post_id=post.id, tutor_id=tutor_user_id).first()
        if existing:
            return redirect(url_for("chat", match_id=existing.id))

        match = MatchRequest(post_id=post.id, tutor_id=tutor_user_id)
        db.session.add(match)
        db.session.flush()
        msg = Message(
            match_id=match.id,
            sender_id=current_user.id,
            content="Xin chào, tôi quan tâm và muốn mời bạn dạy cho lớp này.",
        )
        db.session.add(msg)
        db.session.commit()
        return redirect(url_for("chat", match_id=match.id))

    # ---------------------------------------------------------------
    # NHẮN TIN / CHỐT GIA SƯ
    # ---------------------------------------------------------------
    def _authorize_match(match):
        if current_user.id not in (match.tutor_id, match.post.student_id):
            abort(403)

    @app.route("/match/<int:match_id>/chat", methods=["GET", "POST"])
    @login_required
    def chat(match_id):
        match = MatchRequest.query.get_or_404(match_id)
        _authorize_match(match)

        if request.method == "POST":
            content = request.form.get("content", "").strip()
            if content:
                db.session.add(Message(match_id=match.id, sender_id=current_user.id, content=content))
                db.session.commit()
            return redirect(url_for("chat", match_id=match.id))

        messages = Message.query.filter_by(match_id=match.id).order_by(Message.created_at.asc()).all()
        counterpart = match.tutor if current_user.id == match.post.student_id else match.post.student
        return render_template(
            "chat.html", match=match, messages=messages, counterpart=counterpart,
            unlock_fee=Config.UNLOCK_CONTACT_FEE,
        )

    @app.route("/match/<int:match_id>/confirm", methods=["POST"])
    @login_required
    def confirm_match(match_id):
        match = MatchRequest.query.get_or_404(match_id)
        _authorize_match(match)

        if current_user.id == match.tutor_id:
            match.tutor_confirmed = True
        else:
            match.parent_confirmed = True

        if match.tutor_confirmed and match.parent_confirmed:
            match.status = "confirmed"
            db.session.add(Message(
                match_id=match.id, sender_id=None, is_ai=True,
                content="✅ Cả hai bên đã xác nhận chốt gia sư. Vui lòng hoàn tất bước mở khoá liên hệ bên dưới."
            ))
        else:
            match.status = "confirmed_by_tutor" if current_user.id == match.tutor_id else "confirmed_by_parent"

        db.session.commit()
        flash("Đã ghi nhận xác nhận chốt.", "success")
        return redirect(url_for("chat", match_id=match.id))

    @app.route("/match/<int:match_id>/unlock", methods=["POST"])
    @login_required
    def unlock_contact(match_id):
        """Mô phỏng bước 'trả phí nhỏ hoặc xem quảng cáo' để mở khoá liên hệ."""
        match = MatchRequest.query.get_or_404(match_id)
        _authorize_match(match)

        if match.status != "confirmed":
            flash("Cần cả hai bên xác nhận chốt trước khi mở khoá liên hệ.", "warning")
            return redirect(url_for("chat", match_id=match.id))

        if current_user.id == match.tutor_id:
            match.tutor_paid_unlock = True
        else:
            match.parent_paid_unlock = True
        db.session.commit()

        if match.tutor_paid_unlock and match.parent_paid_unlock:
            match.status = "unlocked"
            db.session.commit()

            tutor_profile = match.tutor.tutor_profile
            student_profile = match.post.student.student_profile
            db.session.add(Message(
                match_id=match.id, sender_id=None, is_ai=True,
                content=(
                    f"🔓 Đã mở khoá thông tin liên hệ.\n"
                    f"- Liên hệ gia sư: {tutor_profile.contact_method}\n"
                    f"- Liên hệ phụ huynh/học viên: {student_profile.contact_method}"
                )
            ))

            new_class = ScheduledClass(
                match_id=match.id,
                tutor_id=match.tutor_id,
                student_id=match.post.student_id,
                subject=match.post.subject,
                fee_per_session=match.post.budget or match.tutor.tutor_profile.fee_per_session,
            )
            db.session.add(new_class)
            match.post.status = "matched"
            db.session.commit()

            flash("Đã mở khoá liên hệ và tạo lớp học!", "success")
            return redirect(url_for("class_detail", class_id=new_class.id))

        flash("Đã ghi nhận. Chờ phía còn lại hoàn tất mở khoá.", "info")
        return redirect(url_for("chat", match_id=match.id))

    # ---------------------------------------------------------------
    # LỚP HỌC ĐÃ LÊN LỊCH
    # ---------------------------------------------------------------
    def _authorize_class(cls):
        if current_user.id not in (cls.tutor_id, cls.student_id):
            abort(403)

    @app.route("/class/<int:class_id>")
    @login_required
    def class_detail(class_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        sessions = SessionLog.query.filter_by(class_id=cls.id).order_by(SessionLog.session_date.asc()).all()
        payments = Payment.query.filter_by(class_id=cls.id).order_by(Payment.notified_at.desc()).all()
        unpaid_sessions = [s for s in sessions if s.tutor_marked_done and s.student_marked_done]
        return render_template(
            "class_detail.html", cls=cls, sessions=sessions, payments=payments,
            completed_count=len(unpaid_sessions),
        )

    @app.route("/class/<int:class_id>/meeting_link", methods=["POST"])
    @login_required
    def set_meeting_link(class_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        cls.meeting_link = request.form.get("meeting_link", "").strip()
        db.session.commit()
        return redirect(url_for("class_detail", class_id=cls.id))

    @app.route("/class/<int:class_id>/session/new", methods=["POST"])
    @login_required
    def add_session(class_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        if current_user.id != cls.tutor_id:
            abort(403)
        s = SessionLog(
            class_id=cls.id,
            session_date=request.form["session_date"],
            topic=request.form.get("topic", ""),
            homework=request.form.get("homework", ""),
        )
        db.session.add(s)
        db.session.commit()
        return redirect(url_for("class_detail", class_id=cls.id))

    @app.route("/class/<int:class_id>/session/<int:session_id>/mark_done", methods=["POST"])
    @login_required
    def mark_session_done(class_id, session_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        s = SessionLog.query.get_or_404(session_id)

        if current_user.id == cls.tutor_id:
            s.tutor_marked_done = True
        else:
            s.student_marked_done = True
        db.session.commit()
        return redirect(url_for("class_detail", class_id=cls.id))

    @app.route("/class/<int:class_id>/session/<int:session_id>/submit_homework", methods=["POST"])
    @login_required
    def submit_homework(class_id, session_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        if current_user.id != cls.student_id:
            abort(403)
        s = SessionLog.query.get_or_404(session_id)
        s.homework_submission = request.form.get("homework_submission", "")
        s.submitted_at = datetime.utcnow()
        db.session.commit()
        return redirect(url_for("class_detail", class_id=cls.id))

    @app.route("/class/<int:class_id>/notify_payment", methods=["POST"])
    @login_required
    def notify_payment(class_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        if current_user.id != cls.tutor_id:
            abort(403)

        sessions = SessionLog.query.filter_by(class_id=cls.id).all()
        completed = [s for s in sessions if s.tutor_marked_done and s.student_marked_done]
        already_paid_sessions = sum(p.sessions_count for p in cls.payments)
        pending_count = max(len(completed) - already_paid_sessions, 0)

        if pending_count == 0:
            flash("Không có buổi học mới nào cần thu phí.", "info")
            return redirect(url_for("class_detail", class_id=cls.id))

        amount = pending_count * cls.fee_per_session
        payment = Payment(
            class_id=cls.id,
            period_label=request.form.get("period_label", datetime.utcnow().strftime("Kỳ %m/%Y")),
            sessions_count=pending_count,
            amount=amount,
            status="notified",
        )
        db.session.add(payment)
        db.session.commit()
        flash(f"Đã gửi thông báo thu học phí: {amount:,} VNĐ cho {pending_count} buổi.", "success")
        return redirect(url_for("class_detail", class_id=cls.id))

    @app.route("/class/<int:class_id>/payment/<int:payment_id>/mark_paid", methods=["POST"])
    @login_required
    def mark_paid(class_id, payment_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        payment = Payment.query.get_or_404(payment_id)
        payment.status = "paid"
        payment.paid_at = datetime.utcnow()
        db.session.commit()
        return redirect(url_for("class_detail", class_id=cls.id))

    # ---------------------------------------------------------------
    # ĐÁNH GIÁ (gia sư <-> học viên/phụ huynh)
    # ---------------------------------------------------------------
    @app.route("/class/<int:class_id>/review", methods=["GET", "POST"])
    @login_required
    def review_class(class_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)

        is_tutor = current_user.id == cls.tutor_id
        counterpart = cls.student if is_tutor else cls.tutor
        counterpart_label = "học viên/phụ huynh" if is_tutor else "gia sư"

        completed_sessions = [
            s for s in cls.sessions if s.tutor_marked_done and s.student_marked_done
        ]

        my_review = Review.query.filter_by(class_id=cls.id, reviewer_id=current_user.id).first()

        if request.method == "POST":
            if not completed_sessions:
                flash("Cần có ít nhất 1 buổi học đã được cả hai bên xác nhận trước khi đánh giá.", "warning")
                return redirect(url_for("review_class", class_id=cls.id))

            rating = int(request.form["rating"])
            comment = request.form.get("comment", "").strip()

            if my_review:
                my_review.rating = rating
                my_review.comment = comment
            else:
                my_review = Review(
                    class_id=cls.id,
                    reviewer_id=current_user.id,
                    reviewee_id=counterpart.id,
                    rating=rating,
                    comment=comment,
                )
                db.session.add(my_review)
            db.session.commit()
            flash(f"Đã lưu đánh giá của bạn về {counterpart_label}.", "success")
            return redirect(url_for("class_detail", class_id=cls.id))

        counterpart_review = Review.query.filter_by(
            class_id=cls.id, reviewer_id=counterpart.id
        ).first()

        avg, count = get_rating_summary(counterpart.id)

        return render_template(
            "review_class.html", cls=cls, counterpart=counterpart,
            counterpart_label=counterpart_label, my_review=my_review,
            counterpart_review=counterpart_review, can_review=bool(completed_sessions),
            avg=avg, count=count,
        )

    # ---------------------------------------------------------------
    # AI HỖ TRỢ HỌC SINH: hỏi lý thuyết + tính tổng chi phí
    # ---------------------------------------------------------------
    @app.route("/class/<int:class_id>/ai_ask", methods=["GET", "POST"])
    @login_required
    def ai_ask(class_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        answer = None
        question = ""
        if request.method == "POST":
            question = request.form.get("question", "")
            answer = ai_helper.ask_theory_question(question, subject_context=cls.subject)
        return render_template("ai_ask.html", cls=cls, answer=answer, question=question)

    @app.route("/class/<int:class_id>/cost_estimate", methods=["GET", "POST"])
    @login_required
    def cost_estimate(class_id):
        cls = ScheduledClass.query.get_or_404(class_id)
        _authorize_class(cls)
        result = None
        if request.method == "POST":
            sessions_count = int(request.form.get("sessions_count", 0))
            extra_fee = int(request.form.get("extra_fee", 0) or 0)
            note = request.form.get("note", "")
            result = ai_helper.calculate_total_cost(sessions_count, cls.fee_per_session, extra_fee, note)
        return render_template("cost_estimate.html", cls=cls, result=result)

    return app


app = create_app()

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)

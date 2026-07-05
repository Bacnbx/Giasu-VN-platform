"""
Module bọc các lời gọi tới Google Gemini API cho 2 nhóm chức năng:
1. Hỗ trợ GIA SƯ: đánh giá mức độ phù hợp giữa hồ sơ gia sư và tiêu chí bài đăng
   của phụ huynh/học viên, và soạn sẵn tin nhắn giới thiệu.
2. Hỗ trợ HỌC SINH: giải đáp lý thuyết cơ bản + tính tổng học phí dự kiến.

Cần đặt biến môi trường GOOGLE_API_KEY trước khi chạy (xem README.md).
Lấy API key tại: https://aistudio.google.com/app/apikey
Nếu chưa có API key, các hàm sẽ trả về phản hồi fallback để giao diện vẫn hoạt động được.
"""

from config import Config

try:
    import google.generativeai as genai
    if Config.GOOGLE_API_KEY:
        genai.configure(api_key=Config.GOOGLE_API_KEY)
        _configured = True
    else:
        _configured = False
except ImportError:
    genai = None
    _configured = False

MODEL = Config.AI_MODEL


def _call_gemini(system_prompt: str, user_prompt: str, max_tokens: int = 600) -> str:
    if not _configured or genai is None:
        return (
            "[AI chưa được cấu hình] Vui lòng thiết lập biến môi trường GOOGLE_API_KEY "
            "để bật tính năng này (xem README.md)."
        )
    try:
        model = genai.GenerativeModel(
            model_name=MODEL,
            system_instruction=system_prompt,
        )
        resp = model.generate_content(
            user_prompt,
            generation_config=genai.types.GenerationConfig(max_output_tokens=max_tokens),
        )
        text = (resp.text or "").strip()
        return text or "(AI không trả về nội dung)"
    except Exception as e:
        return f"[Lỗi khi gọi AI] {e}"


def evaluate_tutor_fit(tutor_profile, post) -> str:
    """Đánh giá gia sư có phù hợp với bài đăng tìm gia sư hay không."""
    system_prompt = (
        "Bạn là trợ lý tuyển dụng gia sư. Hãy đánh giá khách quan, ngắn gọn (khoảng 4-6 câu) "
        "mức độ phù hợp giữa hồ sơ gia sư và tiêu chí của phụ huynh/học viên. "
        "Nêu rõ: điểm phù hợp, điểm còn thiếu/rủi ro, và kết luận nên/không nên ứng tuyển. "
        "Trả lời bằng tiếng Việt."
    )
    user_prompt = f"""
HỒ SƠ GIA SƯ:
- Bằng cấp/chứng chỉ: {tutor_profile.degree}
- Môn có thể dạy: {tutor_profile.subjects}
- Mục tiêu giảng dạy: {tutor_profile.goals}
- Thời khoá biểu có thể dạy: {tutor_profile.schedule_desc}
- Học phí mong muốn: {tutor_profile.fee_per_session:,} VNĐ/buổi

BÀI ĐĂNG TÌM GIA SƯ:
- Môn học: {post.subject}
- Lớp/cấp học: {post.grade_level}
- Thời gian mong muốn: {post.desired_time}
- Tiêu chí thêm: {post.criteria_text or "(không có)"}
- Ngân sách: {f"{post.budget:,} VNĐ/buổi" if post.budget else "(không nêu)"}

Hãy đánh giá mức độ phù hợp.
"""
    return _call_gemini(system_prompt, user_prompt)


def draft_intro_message(tutor_profile, post) -> str:
    """Soạn sẵn tin nhắn giới thiệu bản thân gửi tới phụ huynh."""
    system_prompt = (
        "Bạn giúp gia sư soạn một tin nhắn giới thiệu bản thân ngắn gọn, lịch sự, chuyên nghiệp "
        "gửi tới phụ huynh/học viên để ứng tuyển dạy kèm. Tối đa 5 câu. Tiếng Việt."
    )
    user_prompt = f"""
Hồ sơ gia sư: bằng cấp: {tutor_profile.degree}; môn dạy: {tutor_profile.subjects};
mục tiêu giảng dạy: {tutor_profile.goals}; học phí: {tutor_profile.fee_per_session:,} VNĐ/buổi.

Bài đăng cần: môn {post.subject}, lớp {post.grade_level}, thời gian mong muốn {post.desired_time},
tiêu chí thêm: {post.criteria_text or "không có"}.

Hãy soạn tin nhắn giới thiệu để gửi cho phụ huynh.
"""
    return _call_gemini(system_prompt, user_prompt, max_tokens=300)


def ask_theory_question(question: str, subject_context: str = "") -> str:
    """AI hỗ trợ học sinh giải thích lý thuyết / bài tập cơ bản."""
    system_prompt = (
        "Bạn là trợ giảng AI thân thiện, giải thích lý thuyết và cách tính toán một cách "
        "dễ hiểu, có ví dụ minh hoạ ngắn gọn, dùng tiếng Việt. Không giải hộ bài kiểm tra/thi, "
        "chỉ hỗ trợ ôn tập kiến thức."
    )
    user_prompt = f"Môn học liên quan: {subject_context or 'không rõ'}\nCâu hỏi của học sinh: {question}"
    return _call_gemini(system_prompt, user_prompt, max_tokens=700)


def calculate_total_cost(sessions_count: int, fee_per_session: int, extra_fee: int = 0, note: str = "") -> dict:
    """Tính tổng chi phí học tập - phép tính đơn giản, không cần gọi AI, nhưng
    kèm giải thích ngắn từ AI nếu muốn diễn giải chi tiết."""
    total = sessions_count * fee_per_session + extra_fee
    explanation = _call_gemini(
        "Bạn là trợ lý tài chính học tập. Diễn giải ngắn gọn (2-3 câu) cách tính tổng học phí cho phụ huynh/học sinh, bằng tiếng Việt.",
        f"Số buổi: {sessions_count}, học phí/buổi: {fee_per_session:,} VNĐ, phụ phí khác: {extra_fee:,} VNĐ. "
        f"Ghi chú: {note or 'không có'}. Tổng cộng: {total:,} VNĐ.",
        max_tokens=200,
    )
    return {"total": total, "explanation": explanation}

import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'tutor_platform.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # AI client (Google Gemini) config
    GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "")
    AI_MODEL = os.environ.get("AI_MODEL", "gemini-1.5-flash")

    # "Phí nhỏ" để mở khoá liên hệ khi chốt gia sư (giả lập, chưa nối cổng thanh toán thật)
    UNLOCK_CONTACT_FEE = int(os.environ.get("UNLOCK_CONTACT_FEE", 10000))  # VNĐ

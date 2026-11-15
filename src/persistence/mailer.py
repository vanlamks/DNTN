"""Gửi email qua SMTP (mặc định Gmail, miễn phí).

Cấu hình trong .env:
  SMTP_HOST=smtp.gmail.com   SMTP_PORT=587
  SMTP_USER=<gmail của đồ án>   SMTP_PASSWORD=<mật khẩu ứng dụng 16 ký tự, KHÔNG phải mật khẩu đăng nhập Gmail>
  MAIL_FROM=Credit Risk PCA <gmail của đồ án>   (không bắt buộc)
Chưa cấu hình SMTP_USER/SMTP_PASSWORD thì chạy ở "chế độ phát triển": không gửi, chỉ ghi nội dung thư
(kèm liên kết đặt lại) vào log của backend để vẫn demo được.
"""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

from dotenv import load_dotenv

from pathlib import Path

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
logger = logging.getLogger(__name__)


def mail_configured() -> bool:
    return bool(os.getenv("SMTP_USER", "").strip() and os.getenv("SMTP_PASSWORD", "").strip())


def send_mail(to: str, subject: str, body: str) -> bool:
    """Trả True nếu đã gửi thật, False nếu ở chế độ phát triển hoặc gửi lỗi (không ném lỗi ra ngoài)."""
    if not mail_configured():
        logger.warning("[MAIL – chế độ phát triển, chưa cấu hình SMTP] Tới: %s | %s\n%s", to, subject, body)
        return False
    user = os.getenv("SMTP_USER").strip()
    msg = EmailMessage()
    msg["From"] = os.getenv("MAIL_FROM", "").strip() or user
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    port = int(os.getenv("SMTP_PORT", "587"))
    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(user, os.getenv("SMTP_PASSWORD").strip())
            smtp.send_message(msg)
        return True
    except Exception:  # noqa: BLE001 — không để lỗi mạng/SMTP làm hỏng API; chi tiết ghi log
        logger.exception("Gửi email thất bại (tới %s)", to)
        return False

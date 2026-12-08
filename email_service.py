import os
import smtplib
from email.message import EmailMessage


def build_deal_email(full_name: str, visits_count: int, promo_title: str) -> tuple[str, str]:
    name = (full_name or "Guest").strip()
    title = (promo_title or "Returning Guest Special Deal").strip()
    subject = f"{title} - Hotel Access & Automation"
    body = (
        f"Hello {name},\n\n"
        f"Thank you for staying with us again ({visits_count} prior visit(s)). "
        f"As a returning guest, here is your exclusive offer:\n\n"
        f"  Offer: {title}\n\n"
        f"Reach out to the front desk or check in through our booking system to redeem.\n\n"
        f"Best regards,\n"
        f"Hotel Access & Automation Team"
    )
    return subject, body


def send_email(to_email: str, subject: str, body: str) -> None:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()

    if not smtp_host or not smtp_user or not smtp_pass:
        raise RuntimeError(
            "Missing SMTP configuration. Set SMTP_HOST, SMTP_USER, and SMTP_PASS in .env."
        )

    msg = EmailMessage()
    msg["From"] = smtp_from
    msg["To"] = to_email.strip()
    msg["Subject"] = subject
    msg.set_content(body)

    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10) as server:
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)


def send_deal_to_customer(
    to_email: str,
    full_name: str,
    visits_count: int,
    promo_title: str,
) -> None:
    subject, body = build_deal_email(full_name, visits_count, promo_title)
    send_email(to_email, subject, body)
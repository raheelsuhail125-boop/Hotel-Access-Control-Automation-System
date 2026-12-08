import os
import smtplib
from email.message import EmailMessage
from database import get_db_connection


def _get_room_snapshot() -> list[dict]:
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT room_number, is_available, available_from
                FROM rooms
                ORDER BY room_number
                """
            )
            return [dict(row) for row in cur.fetchall()]


def handle_chat_assistant(data: dict) -> dict:
    question = (data.get("question") or "").strip()
    q_lower = question.lower()

    if not question:
        return {
            "status": "error",
            "message": "Please provide a question for the registration assistant.",
        }

    if any(word in q_lower for word in ("room", "empty", "available", "vacant", "free", "timing", "time")):
        rooms = _get_room_snapshot()
        open_rooms = [str(r["room_number"]) for r in rooms if r.get("is_available")]
        booked_rooms = [
            f"{r['room_number']} (free at {r['available_from']})"
            for r in rooms
            if not r.get("is_available")
        ]

        parts = []
        if open_rooms:
            parts.append(f"Available rooms right now: {', '.join(open_rooms)}.")
        else:
            parts.append("No rooms are available right now.")
        if booked_rooms:
            parts.append(f"Currently occupied: {', '.join(booked_rooms)}.")

        return {
            "status": "ok",
            "question": question,
            "reply": " ".join(parts),
        }

    if any(word in q_lower for word in ("strike", "ban", "rule", "offence", "offense")):
        return {
            "status": "ok",
            "question": question,
            "reply": "Guests accumulate strikes for rule offences; reaching 3 strikes bans both the CNIC and client IP.",
        }

    if any(word in q_lower for word in ("discount", "returning", "deal", "promo")):
        return {
            "status": "ok",
            "question": question,
            "reply": "Returning customers with prior completed stays qualify for discounts and promotional deal emails.",
        }

    return {
        "status": "ok",
        "question": question,
        "reply": "You can ask about real-time room availability, check-in/booking timings, returning-customer discounts, or strike/ban rules.",
    }


def _send_smtp_email(to_email: str, subject: str, body: str) -> None:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()

    if not smtp_host or not smtp_user or not smtp_pass:
        raise RuntimeError("SMTP credentials not configured in environment (.env).")

    msg = EmailMessage()
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)


def handle_send_deals_email(data: dict) -> dict:
    promo_title = (data.get("promo_title") or "Returning Guest Special Deal").strip()

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT full_name, email, visits_count
                FROM customers
                WHERE visits_count > 0
                  AND email IS NOT NULL
                  AND TRIM(email) <> ''
                """
            )
            recipients = [dict(row) for row in cur.fetchall()]

    if not recipients:
        return {
            "status": "ok",
            "sent_count": 0,
            "message": "No returning customers with valid email addresses found.",
        }

    sent = []
    failed = []
    for cust in recipients:
        email_addr = cust["email"].strip()
        name = cust.get("full_name") or "Guest"
        body = (
            f"Hello {name},\n\n"
            f"Thank you for staying with us ({cust.get('visits_count', 1)} prior visit(s)). "
            f"Here is your offer: {promo_title}.\n"
        )
        try:
            _send_smtp_email(email_addr, promo_title, body)
            sent.append(email_addr)
        except Exception as exc:
            failed.append({"email": email_addr, "error": str(exc)})

    return {
        "status": "ok" if sent or not failed else "error",
        "sent_count": len(sent),
        "sent_to": sent,
        "failed": failed,
        "message": f"Processed {len(recipients)} returning customer(s): {len(sent)} sent, {len(failed)} failed.",
    }
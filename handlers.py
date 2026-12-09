import os
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from database import get_db_connection


def _get_room_columns() -> set[str]:
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'rooms'
                """
            )
            return {dict(row)["column_name"] for row in cur.fetchall()}


def _get_room_snapshot() -> list[dict]:
    cols = _get_room_columns()
    select_cols = ["room_number", "is_available"]
    if "available_from" in cols:
        select_cols.append("available_from")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {", ".join(select_cols)}
                FROM rooms
                ORDER BY room_number
                """
            )
            rows = [dict(row) for row in cur.fetchall()]
            for r in rows:
                r.setdefault("available_from", "N/A")
            return rows


def handle_register_or_check(data: dict, client_ip: str = "") -> dict:
    cnic = (data.get("cnic") or "").strip()
    full_name = (data.get("full_name") or data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    resolved_ip = (client_ip or data.get("client_ip") or data.get("ip") or "").strip()

    if not cnic:
        return {"status": "error", "message": "CNIC is required."}

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT cnic, full_name, email, visits_count, strikes, is_banned
                    FROM customers
                    WHERE cnic = %s
                    """,
                    (cnic,),
                )
                row = cur.fetchone()

                if row:
                    cust = dict(row)
                    visits = (cust.get("visits_count") or 0) + 1
                    strikes = cust.get("strikes") or 0
                    banned = bool(cust.get("is_banned")) or strikes >= 3
                    cur.execute(
                        """
                        UPDATE customers
                        SET visits_count = %s,
                            last_ip = %s,
                            is_banned = %s,
                            full_name = COALESCE(NULLIF(%s, ''), full_name),
                            email = COALESCE(NULLIF(%s, ''), email)
                        WHERE cnic = %s
                        """,
                        (visits, resolved_ip, banned, full_name, email, cnic),
                    )
                    return {
                        "status": "ok",
                        "returning": True,
                        "cnic": cnic,
                        "visits_count": visits,
                        "strikes": strikes,
                        "is_banned": banned,
                    }

                cur.execute(
                    """
                    INSERT INTO customers (cnic, full_name, email, last_ip, visits_count, strikes, is_banned)
                    VALUES (%s, %s, %s, %s, 1, 0, FALSE)
                    """,
                    (cnic, full_name, email, resolved_ip),
                )

        return {
            "status": "ok",
            "returning": False,
            "cnic": cnic,
            "visits_count": 1,
            "strikes": 0,
            "is_banned": False,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def handle_check_availability(data: dict, client_ip: str = "") -> dict:
    try:
        rooms = _get_room_snapshot()
        return {"status": "ok", "rooms": rooms}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def handle_book_room(data: dict, client_ip: str = "") -> dict:
    cnic = (data.get("cnic") or data.get("customer_cnic") or "").strip()
    room_number = str(
        data.get("room") or data.get("room_number") or data.get("room_no") or ""
    ).strip()

    raw_hours = data.get("hours")
    if raw_hours is None:
        raw_hours = data.get("duration_hours", 24)
    try:
        duration_hours = int(raw_hours)
    except (TypeError, ValueError):
        duration_hours = 24

    if not cnic or not room_number:
        return {"status": "error", "message": "Both cnic and room_number are required."}

    try:
        cols = _get_room_columns()
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT strikes, is_banned
                    FROM customers
                    WHERE cnic = %s
                    """,
                    (cnic,),
                )
                customer = cur.fetchone()
                if customer:
                    cust_dict = dict(customer)
                    if cust_dict.get("is_banned") or (cust_dict.get("strikes") or 0) >= 3:
                        return {
                            "status": "error",
                            "message": "Guest is banned after reaching 3 strikes.",
                        }

                cur.execute(
                    """
                    SELECT is_available
                    FROM rooms
                    WHERE room_number = %s
                    FOR UPDATE
                    """,
                    (room_number,),
                )
                room = cur.fetchone()
                if not room:
                    return {
                        "status": "error",
                        "message": f"Room {room_number} does not exist.",
                    }

                room_dict = dict(room)
                if not room_dict.get("is_available"):
                    return {
                        "status": "error",
                        "message": f"Room {room_number} is currently unavailable.",
                    }

                if "available_from" in cols:
                    next_free = (datetime.now(timezone.utc) + timedelta(hours=duration_hours)).isoformat()
                    cur.execute(
                        """
                        UPDATE rooms
                        SET is_available = FALSE, available_from = %s
                        WHERE room_number = %s
                        """,
                        (next_free, room_number),
                    )
                else:
                    cur.execute(
                        """
                        UPDATE rooms
                        SET is_available = FALSE
                        WHERE room_number = %s
                        """,
                        (room_number,),
                    )

                cur.execute(
                    """
                    UPDATE customers
                    SET visits_count = COALESCE(visits_count, 0) + 1
                    WHERE cnic = %s
                    """,
                    (cnic,),
                )

        return {
            "status": "ok",
            "message": f"Room {room_number} booked for {duration_hours}h for CNIC {cnic}.",
            "cnic": cnic,
            "room_number": room_number,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def handle_record_strike(data: dict, client_ip: str = "") -> dict:
    cnic = (data.get("cnic") or "").strip()
    reason = (data.get("reason") or "Rule violation").strip()

    if not cnic:
        return {"status": "error", "message": "CNIC is required."}

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT strikes
                    FROM customers
                    WHERE cnic = %s
                    FOR UPDATE
                    """,
                    (cnic,),
                )
                customer = cur.fetchone()
                if not customer:
                    return {
                        "status": "error",
                        "message": f"Customer with CNIC {cnic} not found.",
                    }

                cust_dict = dict(customer)
                new_strikes = (cust_dict.get("strikes") or 0) + 1
                banned = new_strikes >= 3

                cur.execute(
                    """
                    UPDATE customers
                    SET strikes = %s, is_banned = %s
                    WHERE cnic = %s
                    """,
                    (new_strikes, banned, cnic),
                )

        return {
            "status": "ok",
            "cnic": cnic,
            "strikes": new_strikes,
            "is_banned": banned,
            "reason": reason,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def handle_chat_assistant(data: dict, client_ip: str = "") -> dict:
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
            f"{r['room_number']} (free at {r.get('available_from', 'N/A')})"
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

    with smtplib.SMTP(smtp_host, smtp_port, timeout=4) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)


def handle_send_deals_email(data: dict, client_ip: str = "") -> dict:
    promo_title = (data.get("promo_title") or "Returning Guest Special Deal").strip()

    try:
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
    except Exception as exc:
        return {"status": "error", "message": str(exc)}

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
        "status": "ok" if sent else "error",
        "sent_count": len(sent),
        "sent_to": sent,
        "failed": failed,
        "message": f"Processed {len(recipients)} returning customer(s): {len(sent)} sent, {len(failed)} failed.",
    }
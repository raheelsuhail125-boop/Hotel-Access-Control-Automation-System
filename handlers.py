from datetime import datetime, timedelta
from typing import Any

from database import get_db_connection

MAX_STRIKES = 3
RETURNING_DISCOUNT_PERCENT = 10
DEFAULT_BOOKING_HOURS = 24


def _is_ip_banned(cur, ip_address: str | None) -> dict[str, Any] | None:
    if not ip_address:
        return None
    cur.execute(
        "SELECT ip_address, cnic, reason, banned_at FROM banned_ips WHERE ip_address = %s",
        (ip_address,),
    )
    return cur.fetchone()


def _release_expired_rooms(cur) -> None:
    cur.execute(
        """
        UPDATE rooms
        SET is_available = TRUE, booked_until = NULL
        WHERE is_available = FALSE
          AND booked_until IS NOT NULL
          AND booked_until <= CURRENT_TIMESTAMP
        """
    )


def handle_register_or_check(data: dict[str, Any], client_ip: str) -> dict[str, Any]:
    cnic = str(data.get("cnic", "")).strip()
    full_name = str(data.get("full_name", "")).strip() or None
    email = str(data.get("email", "")).strip() or None

    if not cnic:
        return {"status": "error", "message": "CNIC is required."}

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            _release_expired_rooms(cur)

            banned_ip = _is_ip_banned(cur, client_ip)
            cur.execute("SELECT * FROM customers WHERE cnic = %s", (cnic,))
            customer = cur.fetchone()

            if banned_ip or (customer and customer["is_banned"]):
                if customer and not customer["is_banned"]:
                    cur.execute(
                        """
                        UPDATE customers
                        SET is_banned = TRUE, last_ip = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE cnic = %s
                        """,
                        (client_ip, cnic),
                    )
                if banned_ip and cnic and not banned_ip["cnic"]:
                    cur.execute(
                        "UPDATE banned_ips SET cnic = %s WHERE ip_address = %s",
                        (cnic, client_ip),
                    )
                return {
                    "status": "blocked",
                    "banned": True,
                    "cnic": cnic,
                    "client_ip": client_ip,
                    "message": "Access denied: CNIC or IP address is permanently banned due to offences.",
                }

            if customer is None:
                cur.execute(
                    """
                    INSERT INTO customers (cnic, full_name, email, last_ip, visits_count, strikes, is_banned)
                    VALUES (%s, %s, %s, %s, 0, 0, FALSE)
                    RETURNING *
                    """,
                    (cnic, full_name, email, client_ip),
                )
                customer = cur.fetchone()
                return {
                    "status": "ok",
                    "registered": True,
                    "returning_customer": False,
                    "discount_percent": 0,
                    "strikes": customer["strikes"],
                    "visits_count": customer["visits_count"],
                    "cnic": cnic,
                    "client_ip": client_ip,
                    "message": "New customer registered and IP recorded.",
                }

            cur.execute(
                """
                UPDATE customers
                SET last_ip = %s,
                    full_name = COALESCE(%s, full_name),
                    email = COALESCE(%s, email),
                    updated_at = CURRENT_TIMESTAMP
                WHERE cnic = %s
                RETURNING *
                """,
                (client_ip, full_name, email, cnic),
            )
            customer = cur.fetchone()

            is_returning = customer["visits_count"] > 0
            discount = RETURNING_DISCOUNT_PERCENT if is_returning else 0

            return {
                "status": "ok",
                "registered": False,
                "returning_customer": is_returning,
                "discount_percent": discount,
                "strikes": customer["strikes"],
                "visits_count": customer["visits_count"],
                "cnic": cnic,
                "client_ip": client_ip,
                "message": (
                    f"Welcome back! Returning customer discount of {discount}% applies."
                    if is_returning
                    else "Customer found. No prior completed stays yet (0% discount)."
                ),
            }


def handle_check_availability(_data: dict[str, Any]) -> dict[str, Any]:
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            _release_expired_rooms(cur)
            cur.execute(
                """
                SELECT room_number, room_type, base_rate, is_available, booked_until
                FROM rooms
                ORDER BY room_number ASC
                """
            )
            rows = cur.fetchall()

    rooms: list[dict[str, Any]] = []
    for row in rows:
        booked_until_str = (
            row["booked_until"].isoformat(sep=" ", timespec="minutes")
            if row["booked_until"]
            else None
        )
        rooms.append(
            {
                "room": row["room_number"],
                "type": row["room_type"],
                "base_rate": float(row["base_rate"]),
                "available": row["is_available"],
                "booked_until": booked_until_str,
                "available_now": row["is_available"],
                "next_open_at": None if row["is_available"] else booked_until_str,
            }
        )

    return {"status": "ok", "rooms": rooms}


def handle_book_room(data: dict[str, Any], client_ip: str) -> dict[str, Any]:
    cnic = str(data.get("cnic", "")).strip()
    room_number = str(data.get("room", "")).strip()
    hours_raw = data.get("hours", DEFAULT_BOOKING_HOURS)

    if not cnic or not room_number:
        return {"status": "error", "message": "Both CNIC and room number are required."}

    try:
        hours = int(hours_raw)
        if hours <= 0:
            raise ValueError()
    except (TypeError, ValueError):
        return {"status": "error", "message": "Booking duration 'hours' must be a positive integer."}

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            _release_expired_rooms(cur)

            if _is_ip_banned(cur, client_ip):
                return {
                    "status": "blocked",
                    "banned": True,
                    "message": "Booking rejected: this IP address is banned.",
                }

            cur.execute("SELECT * FROM customers WHERE cnic = %s", (cnic,))
            customer = cur.fetchone()
            if customer is None:
                return {
                    "status": "error",
                    "message": "Customer not registered. Register with CNIC first.",
                }

            if customer["is_banned"]:
                cur.execute(
                    """
                    INSERT INTO banned_ips (ip_address, cnic, reason)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (ip_address) DO NOTHING
                    """,
                    (client_ip, cnic, "Attempted booking while CNIC banned"),
                )
                return {
                    "status": "blocked",
                    "banned": True,
                    "message": "Booking rejected: this CNIC is banned.",
                }

            cur.execute("SELECT * FROM rooms WHERE room_number = %s", (room_number,))
            room = cur.fetchone()
            if room is None:
                return {"status": "error", "message": f"Room {room_number} does not exist."}

            if not room["is_available"]:
                free_at = (
                    room["booked_until"].isoformat(sep=" ", timespec="minutes")
                    if room["booked_until"]
                    else "unknown time"
                )
                return {
                    "status": "unavailable",
                    "room": room_number,
                    "available": False,
                    "booked_until": free_at,
                    "message": f"Room {room_number} is currently booked until {free_at}.",
                }

            discount_percent = RETURNING_DISCOUNT_PERCENT if customer["visits_count"] > 0 else 0
            base_rate = float(room["base_rate"])
            final_rate = round(base_rate * (1 - discount_percent / 100.0), 2)

            now = datetime.now()
            booked_until = now + timedelta(hours=hours)

            cur.execute(
                """
                UPDATE rooms
                SET is_available = FALSE, booked_until = %s
                WHERE room_number = %s
                """,
                (booked_until, room_number),
            )

            cur.execute(
                """
                UPDATE customers
                SET visits_count = visits_count + 1,
                    last_ip = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE cnic = %s
                """,
                (client_ip, cnic),
            )

            cur.execute(
                """
                INSERT INTO booking_logs
                    (cnic, room_number, client_ip, discount_percent, booked_from, booked_until, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'CONFIRMED')
                RETURNING id
                """,
                (cnic, room_number, client_ip, discount_percent, now, booked_until),
            )
            booking_id = cur.fetchone()["id"]

            return {
                "status": "ok",
                "booking_id": booking_id,
                "cnic": cnic,
                "room": room_number,
                "client_ip": client_ip,
                "discount_percent": discount_percent,
                "base_rate": base_rate,
                "final_rate": final_rate,
                "booked_from": now.isoformat(sep=" ", timespec="minutes"),
                "booked_until": booked_until.isoformat(sep=" ", timespec="minutes"),
                "message": f"Room {room_number} booked until {booked_until.strftime('%Y-%m-%d %H:%M')}.",
            }


def handle_record_strike(data: dict[str, Any], client_ip: str) -> dict[str, Any]:
    cnic = str(data.get("cnic", "")).strip()
    reason = str(data.get("reason", "")).strip() or "Rule/policy violation"

    if not cnic:
        return {"status": "error", "message": "CNIC is required to record a strike."}

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM customers WHERE cnic = %s", (cnic,))
            customer = cur.fetchone()

            if customer is None:
                cur.execute(
                    """
                    INSERT INTO customers (cnic, last_ip, visits_count, strikes, is_banned)
                    VALUES (%s, %s, 0, 0, FALSE)
                    RETURNING *
                    """,
                    (cnic, client_ip),
                )
                customer = cur.fetchone()

            new_strikes = customer["strikes"] + 1
            should_ban = new_strikes >= MAX_STRIKES or customer["is_banned"]
            target_ip = customer["last_ip"] or client_ip

            cur.execute(
                """
                UPDATE customers
                SET strikes = %s,
                    is_banned = %s,
                    last_ip = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE cnic = %s
                """,
                (new_strikes, should_ban, client_ip, cnic),
            )

            cur.execute(
                """
                INSERT INTO offence_logs (cnic, client_ip, reason, strike_number)
                VALUES (%s, %s, %s, %s)
                """,
                (cnic, client_ip, reason, new_strikes),
            )

            if should_ban and target_ip:
                cur.execute(
                    """
                    INSERT INTO banned_ips (ip_address, cnic, reason)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (ip_address) DO UPDATE
                    SET cnic = EXCLUDED.cnic, reason = EXCLUDED.reason
                    """,
                    (target_ip, cnic, f"Banned at {new_strikes} strikes: {reason}"),
                )

            return {
                "status": "ok",
                "cnic": cnic,
                "strikes": new_strikes,
                "max_strikes": MAX_STRIKES,
                "banned": should_ban,
                "banned_ip": target_ip if should_ban else None,
                "message": (
                    f"Strike {new_strikes}/{MAX_STRIKES} recorded. CNIC {cnic} and IP {target_ip} are now BANNED."
                    if should_ban
                    else f"Strike {new_strikes}/{MAX_STRIKES} recorded for CNIC {cnic}."
                ),
            }


def handle_send_deals_email(data: dict[str, Any]) -> dict[str, Any]:
    promo_title = str(data.get("promo_title", "")).strip() or "Returning Guest Special Offer"
    discount_percent = int(data.get("discount_percent", RETURNING_DISCOUNT_PERCENT))

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT cnic, full_name, email, visits_count
                FROM customers
                WHERE visits_count > 0
                  AND is_banned = FALSE
                  AND email IS NOT NULL
                  AND TRIM(email) <> ''
                """
            )
            recipients = cur.fetchall()

    # TODO: Wire SMTP / email provider here to actually dispatch emails to `recipients`
    return {
        "status": "ok",
        "promo_title": promo_title,
        "discount_percent": discount_percent,
        "recipient_count": len(recipients),
        "recipients": [r["email"] for r in recipients],
        "message": f"Prepared '{promo_title}' ({discount_percent}% off) for {len(recipients)} returning customers.",
    }


def handle_chat_assistant(data: dict[str, Any]) -> dict[str, Any]:
    question = str(data.get("question", "")).strip()
    if not question:
        return {"status": "error", "message": "Please enter a question for the assistant."}

    q_lower = question.lower()
    if "cnic" in q_lower or "register" in q_lower:
        reply = (
            "First-time guests register using their CNIC, and their IP address is recorded for security. "
            "Returning guests with past stays automatically qualify for a discount."
        )
    elif "strike" in q_lower or "ban" in q_lower:
        reply = (
            f"Offences add strikes to a guest's record. Reaching {MAX_STRIKES} strikes permanently bans both "
            "the CNIC and associated IP address from future bookings."
        )
    elif "discount" in q_lower or "deal" in q_lower:
        reply = (
            f"Returning customers receive a {RETURNING_DISCOUNT_PERCENT}% discount on eligible bookings and "
            "can receive promotional deal emails when an email address is on file."
        )
    elif "room" in q_lower or "available" in q_lower or "timing" in q_lower:
        reply = (
            "Room availability and exact booking end times are tracked in real time so you can see "
            "which rooms are open now or when a booked room becomes free."
        )
    else:
        # TODO: Replace with an LLM API call (e.g., Gemini API) if you want open-ended Q&A
        reply = (
            "I can help with CNIC registration, IP tracking, returning-customer discounts, "
            "room availability/timings, and the 3-strike ban policy. Ask me anything about those!"
        )

    return {"status": "ok", "question": question, "reply": reply}
import json
import os
import socket
import threading

HOST = os.getenv("SERVER_HOST", "0.0.0.0")
PORT = int(os.getenv("SERVER_PORT", "9000"))


def send_json(conn: socket.socket, payload: dict) -> None:
    raw = (json.dumps(payload) + "\n").encode("utf-8")
    conn.sendall(raw)


def route_request(request: dict, client_ip: str) -> dict:
    action = request.get("action", "")
    data = request.get("data", {})

    # TODO: Connect handlers.py to PostgreSQL for CNIC, IP, strikes, bans, and bookings
    if action == "register_or_check":
        cnic = data.get("cnic", "").strip()
        return {
            "status": "ok",
            "message": "Registration/returning-customer check placeholder",
            "client_ip": client_ip,
            "cnic": cnic,
            "returning_customer": False,
            "discount_percent": 0,
        }

    if action == "check_availability":
        return {
            "status": "ok",
            "rooms": [
                {"room": "101", "available": True, "available_till": "2026-12-10 12:00"},
                {"room": "102", "available": False, "available_till": None},
            ],
        }

    if action == "book_room":
        return {
            "status": "ok",
            "message": "Room booking placeholder (check ban/strikes and log event)",
            "client_ip": client_ip,
        }

    if action == "record_strike":
        return {
            "status": "ok",
            "message": "Strike recorded placeholder (ban CNIC & IP after 3 strikes)",
        }

    if action == "send_deals_email":
        return {
            "status": "ok",
            "message": "Returning-customer deal email hook placeholder",
        }

    if action == "chat_assistant":
        question = data.get("question", "")
        return {
            "status": "ok",
            "reply": f"Registration assistant placeholder for: {question}",
        }

    return {"status": "error", "message": f"Unknown action: {action}"}


def handle_client(conn: socket.socket, addr: tuple[str, int]) -> None:
    client_ip = addr[0]
    buffer = ""

    try:
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break

            buffer += chunk.decode("utf-8")
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue

                try:
                    request = json.loads(line)
                    response = route_request(request, client_ip)
                except json.JSONDecodeError:
                    response = {"status": "error", "message": "Invalid JSON"}

                send_json(conn, response)
    finally:
        conn.close()


def main() -> None:
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((HOST, PORT))
    server_sock.listen(50)
    print(f"Hotel Access Server listening on {HOST}:{PORT}")

    try:
        while True:
            conn, addr = server_sock.accept()
            thread = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            thread.start()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server_sock.close()


if __name__ == "__main__":
    main()
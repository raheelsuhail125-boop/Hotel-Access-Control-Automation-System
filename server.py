import json
import os
import socket
import threading

#uvicorn app.main:app --app-dir .\backend --host 127.0.0.1 --port 8000 --reload
# npm run dev

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from database import init_db
from handlers import (
    handle_book_room,
    handle_chat_assistant,
    handle_check_availability,
    handle_record_strike,
    handle_register_or_check,
    handle_send_deals_email,
)

HOST = os.getenv("SERVER_HOST", "0.0.0.0")
PORT = int(os.getenv("SERVER_PORT", "9000"))

ACTION_HANDLERS = {
    "register_or_check": lambda data, ip: handle_register_or_check(data, ip),
    "check_availability": lambda data, _ip: handle_check_availability(data),
    "book_room": lambda data, ip: handle_book_room(data, ip),
    "record_strike": lambda data, ip: handle_record_strike(data, ip),
    "send_deals_email": lambda data, _ip: handle_send_deals_email(data),
    "chat_assistant": lambda data, _ip: handle_chat_assistant(data),
}


def send_json(conn: socket.socket, payload: dict) -> None:
    raw = (json.dumps(payload) + "\n").encode("utf-8")
    conn.sendall(raw)


def route_request(request: dict, client_ip: str) -> dict:
    if not isinstance(request, dict):
        return {"status": "error", "message": "Request must be a JSON object."}

    action = request.get("action", "")
    data = request.get("data", {})
    if not isinstance(data, dict):
        return {"status": "error", "message": "'data' must be a JSON object."}

    handler = ACTION_HANDLERS.get(action)
    if handler is None:
        return {"status": "error", "message": f"Unknown action: {action}"}

    try:
        return handler(data, client_ip)
    except Exception as exc:
        return {"status": "error", "message": f"Server error: {exc}"}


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
    init_db()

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
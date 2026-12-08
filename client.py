import json
import os
import socket

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

SERVER_IP = os.getenv("SERVER_IP", "127.0.0.1")
SERVER_PORT = int(os.getenv("SERVER_PORT", "9000"))


def send_command(payload: dict) -> dict:
    with socket.create_connection((SERVER_IP, SERVER_PORT), timeout=5) as sock:
        message = (json.dumps(payload) + "\n").encode("utf-8")
        sock.sendall(message)

        chunks = []
        while True:
            data = sock.recv(4096)
            if not data:
                break
            chunks.append(data.decode("utf-8"))
            if "\n" in "".join(chunks):
                break

        raw_response = "".join(chunks).split("\n", 1)[0].strip()
        return json.loads(raw_response) if raw_response else {"status": "error", "message": "Empty response"}


def _prompt_optional_int(label: str, default: int) -> int:
    raw = input(f"{label} (default {default}): ").strip()
    if not raw:
        return default
    try:
        val = int(raw)
        return val if val > 0 else default
    except ValueError:
        print(f"Invalid number, using default {default}.")
        return default


def show_menu() -> None:
    print("\n--- Hotel Access & Check-In Client ---")
    print("1. Register / Check Customer (CNIC)")
    print("2. Check Room Availability & Timings")
    print("3. Book a Room")
    print("4. Record Offence Strike (3 strikes = Ban)")
    print("5. Send Deals Email to Returning Customers")
    print("6. Ask Registration AI Chatbot")
    print("0. Exit")


def main() -> None:
    while True:
        show_menu()
        choice = input("Select option: ").strip()

        if choice == "1":
            cnic = input("Enter CNIC: ").strip()
            full_name = input("Full Name (optional): ").strip()
            email = input("Email (optional): ").strip()
            payload_data = {"cnic": cnic}
            if full_name:
                payload_data["full_name"] = full_name
            if email:
                payload_data["email"] = email
            res = send_command({"action": "register_or_check", "data": payload_data})
        elif choice == "2":
            res = send_command({"action": "check_availability", "data": {}})
        elif choice == "3":
            cnic = input("Enter CNIC: ").strip()
            room = input("Enter Room Number: ").strip()
            hours = _prompt_optional_int("Duration in hours", 24)
            res = send_command({
                "action": "book_room",
                "data": {"cnic": cnic, "room": room, "hours": hours},
            })
        elif choice == "4":
            cnic = input("Enter CNIC: ").strip()
            reason = input("Offence reason: ").strip()
            res = send_command({"action": "record_strike", "data": {"cnic": cnic, "reason": reason}})
        elif choice == "5":
            promo_title = input("Promo title (optional): ").strip()
            data = {"promo_title": promo_title} if promo_title else {}
            res = send_command({"action": "send_deals_email", "data": data})
        elif choice == "6":
            question = input("Ask registration question: ").strip()
            res = send_command({"action": "chat_assistant", "data": {"question": question}})
        elif choice == "0":
            break
        else:
            print("Invalid option.")
            continue

        print("Response:", json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
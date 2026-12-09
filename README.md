cat <<'EOF' > README.md
# Hotel Access Control & Automation System

A modular client-server TCP application in Python backed by PostgreSQL 16, supporting CNIC and IP guest registration, real-time room availability, offence strike tracking (three-strike ban), promotional SMTP emails, and a registration assistant chatbot.

## Project Structure

- `server.py` — Multithreaded TCP server listening for client connections.
- `client.py` — Interactive CLI client for registration, room availability, bookings, strikes, deals email, and chatbot queries.
- `handlers.py` — Request handling, business rules, and PostgreSQL queries.
- `database.py` — PostgreSQL connection pooling/management and schema setup.
- `email_service.py` — SMTP email formatting and delivery for returning-guest deals.
- `models.py` — Optional Pydantic request/response schemas.
- `main.py` — Optional FastAPI entrypoint wiring HTTP routes to handlers.
- `.env.example` — Template for database, server, security, and SMTP environment variables.
- `requirements.txt` — Python dependencies for the project environment.

## Setup (WSL Ubuntu + Windows PostgreSQL)

1. **Create and activate the virtual environment:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
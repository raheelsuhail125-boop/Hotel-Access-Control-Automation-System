import os
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor

DEFAULT_DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/hostel_db"


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


@contextmanager
def get_db_connection():
    conn = psycopg2.connect(get_database_url(), cursor_factory=RealDictCursor)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    schema_sql = """
    CREATE TABLE IF NOT EXISTS customers (
        id SERIAL PRIMARY KEY,
        cnic VARCHAR(20) UNIQUE NOT NULL,
        full_name VARCHAR(120),
        email VARCHAR(160),
        last_ip VARCHAR(45),
        visits_count INTEGER NOT NULL DEFAULT 0,
        strikes INTEGER NOT NULL DEFAULT 0,
        is_banned BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS banned_ips (
        ip_address VARCHAR(45) PRIMARY KEY,
        cnic VARCHAR(20),
        reason TEXT,
        banned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS rooms (
        room_number VARCHAR(20) PRIMARY KEY,
        room_type VARCHAR(50) NOT NULL DEFAULT 'Standard',
        base_rate NUMERIC(10, 2) NOT NULL DEFAULT 5000.00,
        is_available BOOLEAN NOT NULL DEFAULT TRUE,
        booked_until TIMESTAMP NULL
    );

    CREATE TABLE IF NOT EXISTS booking_logs (
        id SERIAL PRIMARY KEY,
        cnic VARCHAR(20) NOT NULL,
        room_number VARCHAR(20) NOT NULL,
        client_ip VARCHAR(45),
        discount_percent INTEGER NOT NULL DEFAULT 0,
        booked_from TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        booked_until TIMESTAMP NOT NULL,
        status VARCHAR(30) NOT NULL DEFAULT 'CONFIRMED',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS offence_logs (
        id SERIAL PRIMARY KEY,
        cnic VARCHAR(20) NOT NULL,
        client_ip VARCHAR(45),
        reason TEXT NOT NULL,
        strike_number INTEGER NOT NULL,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """

    seed_rooms_sql = """
    INSERT INTO rooms (room_number, room_type, base_rate, is_available, booked_until)
    VALUES
        ('101', 'Single', 4500.00, TRUE, NULL),
        ('102', 'Single', 4500.00, TRUE, NULL),
        ('201', 'Double', 7500.00, TRUE, NULL),
        ('202', 'Deluxe', 10000.00, TRUE, NULL)
    ON CONFLICT (room_number) DO NOTHING;
    """

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
            cur.execute(seed_rooms_sql)


if __name__ == "__main__":
    init_db()
    print("Database tables initialized and seed rooms ready.")
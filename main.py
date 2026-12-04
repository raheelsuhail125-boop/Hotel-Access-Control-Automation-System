import os
import socket
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import User, GuestPass
from schemas import UserRegister, UserLogin, PasswordChange, PassCreate, PassStatusUpdate
from security import hash_password, verify_password, encrypt_text, decrypt_text, create_token, decode_token

load_dotenv()
SERVER_IP = os.getenv("SERVER_IP", "127.0.0.1")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Hostel Guest Pass Manager")

def api_response(status_code: int, message: str, data=None):
    return JSONResponse(
        status_code=status_code,
        content={"success": status_code < 400, "message": message, "data": data}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return api_response(400, "Invalid input data", exc.errors())

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return api_response(exc.status_code, exc.detail)

def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get("token")
    if not token:
        raise HTTPException(status_code=401, detail="Not logged in")
    try:
        payload = decode_token(token)
        user = db.query(User).filter(User.id == int(payload["sub"])).first()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

@app.get("/api/v1/health")
def health_check(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return api_response(200, "Health status", {
        "hostname": socket.gethostname(),
        "ip": SERVER_IP,
        "database": db_ok
    })

@app.get("/api/v1/whoami")
def whoami(request: Request):
    client_ip = request.client.host
    kind = "local" if client_ip in ("127.0.0.1", SERVER_IP) else "remote"
    return api_response(200, "Connection info", {
        "client_ip": client_ip,
        "server_ip": SERVER_IP,
        "type": kind
    })

@app.post("/api/v1/auth/register")
def register(body: UserRegister, db: Session = Depends(get_db)):
    if body.role not in ("user", "admin"):
        raise HTTPException(status_code=400, detail="Role must be user or admin")
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(email=body.email, password_hash=hash_password(body.password), role=body.role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return api_response(201, "Registered successfully", {"id": user.id, "email": user.email, "role": user.role})

@app.post("/api/v1/auth/login")
def login(body: UserLogin, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_token(user.id, user.role)
    res = api_response(200, "Logged in", {"id": user.id, "email": user.email, "role": user.role})
    res.set_cookie(key="token", value=token, httponly=True, secure=COOKIE_SECURE, samesite="strict")
    return res

@app.post("/api/v1/auth/logout")
def logout():
    res = api_response(200, "Logged out")
    res.delete_cookie("token")
    return res

@app.post("/api/v1/auth/change-password")
def change_password(body: PasswordChange, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong old password")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return api_response(200, "Password updated")

@app.get("/api/v1/auth/me")
def me(user: User = Depends(get_current_user)):
    return api_response(200, "Current user", {"id": user.id, "email": user.email, "role": user.role})

@app.post("/api/v1/passes")
def create_pass(body: PassCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    new_pass = GuestPass(
        student_id=user.id,
        visitor_name=body.visitor_name,
        encrypted_cnic=encrypt_text(body.cnic),
        visit_date=body.visit_date
    )
    db.add(new_pass)
    db.commit()
    db.refresh(new_pass)
    return api_response(201, "Guest pass created", {
        "id": new_pass.id,
        "visitor_name": new_pass.visitor_name,
        "cnic": body.cnic,
        "visit_date": new_pass.visit_date,
        "status": new_pass.status
    })

@app.get("/api/v1/passes")
def list_passes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    passes = db.query(GuestPass).all() if user.role == "admin" else db.query(GuestPass).filter(GuestPass.student_id == user.id).all()
    result = [
        {
            "id": p.id,
            "student_id": p.student_id,
            "visitor_name": p.visitor_name,
            "cnic": decrypt_text(p.encrypted_cnic),
            "visit_date": p.visit_date,
            "status": p.status
        }
        for p in passes
    ]
    return api_response(200, "Passes fetched", result)

@app.patch("/api/v1/passes/{pass_id}")
def update_pass_status(pass_id: int, body: PassStatusUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if body.status not in ("approved", "revoked"):
        raise HTTPException(status_code=400, detail="Status must be approved or revoked")
    guest_pass = db.query(GuestPass).filter(GuestPass.id == pass_id).first()
    if not guest_pass:
        raise HTTPException(status_code=404, detail="Pass not found")
    guest_pass.status = body.status
    db.commit()
    return api_response(200, f"Pass {body.status}", {"id": guest_pass.id, "status": guest_pass.status})

@app.delete("/api/v1/passes/{pass_id}")
def delete_pass(pass_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    guest_pass = db.query(GuestPass).filter(GuestPass.id == pass_id).first()
    if not guest_pass:
        raise HTTPException(status_code=404, detail="Pass not found")
    if user.role != "admin" and guest_pass.student_id != user.id:
        raise HTTPException(status_code=403, detail="Not allowed")
    db.delete(guest_pass)
    db.commit()
    return api_response(200, "Pass deleted")

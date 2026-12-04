from pydantic import BaseModel, EmailStr, Field

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4)
    role: str = "user"

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class PasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(min_length=4)

class PassCreate(BaseModel):
    visitor_name: str = Field(min_length=2)
    cnic: str = Field(min_length=5)
    visit_date: str

class PassStatusUpdate(BaseModel):
    status: str

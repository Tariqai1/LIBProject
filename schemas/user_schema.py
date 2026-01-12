# file: schemas/user_schema.py
from pydantic import BaseModel, EmailStr, Field, validator # <-- FIX: Import validator
from typing import Optional, List
from datetime import datetime

# Assuming permission_schema exists and defines a basic Permission schema
from .permission_schema import Permission as PermissionSchema

# --- Role Schemas ---
class RoleBase(BaseModel):
    name: str = Field(..., min_length=3, max_length=50)

class RoleCreate(RoleBase):
    pass

class RoleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=50)

class Role(RoleBase):
    id: int
    # Optional: Add timestamps if they exist in your Role model
    # created_at: datetime
    # updated_at: datetime

    class Config:
        from_attributes = True # Pydantic V2+ (formerly orm_mode)

class RoleWithPermissions(Role):
    permissions: List[PermissionSchema] = []

    class Config:
        from_attributes = True


# --- User Schemas ---
class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    full_name: Optional[str] = Field(None, max_length=100)

class UserCreate(UserBase):
    password: str = Field(..., min_length=8)
    role_id: int

class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, alias="fullName", max_length=100)
    role_id: Optional[int] = None
    status: Optional[str] = Field(None)

    class Config:
        populate_by_name = True # Allow alias 'fullName'


# --- Schema for returning a user (excludes password) ---
class User(UserBase):
    id: int
    status: str = Field("Active")
    role: Optional[Role] = None # Include the nested Role object
    date_joined: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Schema for user profile (minimal info)
class UserProfile(BaseModel):
    id: int
    username: str
    full_name: Optional[str] = None
    email: EmailStr

    class Config:
        from_attributes = True
        
# --- NEW SCHEMAS FOR 'MY PROFILE' PAGE ---

# Schema for user updating their OWN profile (only full_name)
class UserMeUpdate(BaseModel):
    full_name: Optional[str] = Field(None, max_length=100)
    # email: Optional[EmailStr] = None # Optional: Add if you want users to change email

# Schema for changing password
class ChangePasswordSchema(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)
    confirm_password: str

    # --- FIX: Use Pydantic v2 style for validation if possible, ---
    # --- but validator() decorator is used here as per your code ---
    @validator('confirm_password')
    def passwords_match(cls, v, values):
        # 'values' is a dict of fields already processed
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('New password and confirmation password do not match.')
        return v
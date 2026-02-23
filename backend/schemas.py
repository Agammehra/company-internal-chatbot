"""
schemas.py - Pydantic request/response models
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, field_validator

from config import ROLES


# ── Auth ───────────────────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type:   str = "bearer"
    expires_in:   int   # seconds
    user:         "UserPublic"


# ── User ───────────────────────────────────────────────────────────────────────
class UserPublic(BaseModel):
    id:         int
    username:   str
    email:      str
    full_name:  str
    role:       str
    department: Optional[str]
    is_active:  bool
    created_at: datetime

    class Config:
        from_attributes = True


class UserCreate(BaseModel):
    username:   str
    email:      str
    full_name:  str
    password:   str
    role:       str = "employee"
    department: Optional[str] = None

    @field_validator("role")
    @classmethod
    def validate_role(cls, v):
        if v not in ROLES:
            raise ValueError(f"Role must be one of: {', '.join(ROLES)}")
        return v


class UserUpdate(BaseModel):
    full_name:  Optional[str] = None
    role:       Optional[str] = None
    department: Optional[str] = None
    is_active:  Optional[bool] = None

    @field_validator("role")
    @classmethod
    def validate_role(cls, v):
        if v is not None and v not in ROLES:
            raise ValueError(f"Role must be one of: {', '.join(ROLES)}")
        return v


# ── Chat ───────────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    query:     str
    n_results: int = 5

    @field_validator("query")
    @classmethod
    def validate_query(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Query cannot be empty.")
        if len(v) > 2000:
            raise ValueError("Query too long (max 2000 characters).")
        return v


class SourceDoc(BaseModel):
    file:       str
    department: str
    relevance:  float
    snippet:    str


class ChatResponse(BaseModel):
    answer:                  str
    sources:                 List[SourceDoc]
    confidence:              float
    chunks_retrieved:        int
    accessible_departments:  List[str]
    query:                   str
    role:                    str


# ── Admin ─────────────────────────────────────────────────────────────────────
class AuditLogPublic(BaseModel):
    id:                   int
    user_id:              int
    action:               str
    query:                Optional[str]
    departments_accessed: Optional[str]
    timestamp:            datetime
    ip_address:           Optional[str]

    class Config:
        from_attributes = True


class IngestResponse(BaseModel):
    message:      str
    chunks_total: int


TokenResponse.model_rebuild()

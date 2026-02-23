"""
models.py - SQLAlchemy ORM models for user management and audit logging
"""
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, DateTime, Boolean, Text, ForeignKey, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from config import DATABASE_URL

Base = declarative_base()

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class User(Base):
    __tablename__ = "users"

    id         = Column(Integer, primary_key=True, index=True)
    username   = Column(String(64), unique=True, nullable=False, index=True)
    email      = Column(String(128), unique=True, nullable=False)
    full_name  = Column(String(128), nullable=False)
    hashed_password = Column(String(256), nullable=False)
    role       = Column(String(32), nullable=False, default="employee")
    department = Column(String(64), nullable=True)
    is_active  = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)

    audit_logs = relationship("AuditLog", back_populates="user", cascade="all, delete")

    def __repr__(self):
        return f"<User {self.username} role={self.role}>"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    action     = Column(String(64), nullable=False)   # e.g. "login", "query", "access_denied"
    query      = Column(Text, nullable=True)
    response_summary = Column(Text, nullable=True)
    departments_accessed = Column(String(256), nullable=True)
    timestamp  = Column(DateTime, default=datetime.utcnow)
    ip_address = Column(String(64), nullable=True)

    user = relationship("User", back_populates="audit_logs")

    def __repr__(self):
        return f"<AuditLog user={self.user_id} action={self.action}>"


def get_db():
    """Dependency: yields a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables."""
    Base.metadata.create_all(bind=engine)

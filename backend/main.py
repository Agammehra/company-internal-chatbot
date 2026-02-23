"""
main.py - FastAPI application entry point
Provides: Auth, Chat (RAG), User management (admin), Audit logs
"""
import logging
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, status, Request, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from config import JWT_EXPIRE_MINUTES, ROLE_PERMISSIONS, ROLES
from models import User, AuditLog, get_db, init_db
from auth import (
    hash_password, verify_password,
    create_access_token, get_current_user, require_role,
)
from schemas import (
    LoginRequest, TokenResponse, UserPublic, UserCreate, UserUpdate,
    ChatRequest, ChatResponse, SourceDoc, AuditLogPublic, IngestResponse,
)
from vector_store import ingest_documents
from rag_pipeline import rag_query

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Company Internal Chatbot API",
    description="Secure RAG-powered chatbot with Role-Based Access Control",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)


# ── Startup ────────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    logger.info("Initialising database...")
    init_db()
    _seed_default_users()
    logger.info("Triggering document ingestion (background)...")
    # Ingest runs once; subsequent calls are no-ops unless force_reload=True
    try:
        count = ingest_documents()
        logger.info("Vector store ready with %d chunks.", count)
    except Exception as e:
        logger.warning("Document ingestion failed on startup: %s", e)


def _seed_default_users():
    """Create sample users for demo purposes if they don't exist."""
    db = next(get_db())
    sample_users = [
        {"username": "admin",    "email": "admin@company.com",    "full_name": "System Admin",    "password": "Admin@123",   "role": "c_level",    "department": "Executive"},
        {"username": "alice",    "email": "alice@company.com",    "full_name": "Alice Finance",   "password": "Finance@123", "role": "finance",    "department": "Finance"},
        {"username": "bob",      "email": "bob@company.com",      "full_name": "Bob Marketing",   "password": "Market@123",  "role": "marketing",  "department": "Marketing"},
        {"username": "carol",    "email": "carol@company.com",    "full_name": "Carol HR",        "password": "HRPass@123",  "role": "hr",         "department": "Human Resources"},
        {"username": "dave",     "email": "dave@company.com",     "full_name": "Dave Engineer",   "password": "Eng@12345",   "role": "engineering","department": "Engineering"},
        {"username": "employee", "email": "emp@company.com",      "full_name": "General Employee","password": "Emp@12345",   "role": "employee",   "department": "General"},
    ]
    for u in sample_users:
        if not db.query(User).filter(User.username == u["username"]).first():
            db.add(User(
                username=u["username"], email=u["email"], full_name=u["full_name"],
                hashed_password=hash_password(u["password"]),
                role=u["role"], department=u["department"],
            ))
    db.commit()
    db.close()
    logger.info("Default users seeded.")


# ── Audit Logging Helper ───────────────────────────────────────────────────────
def _log_action(db: Session, user_id: int, action: str, query: str = None,
                response_summary: str = None, departments: str = None, ip: str = None):
    db.add(AuditLog(
        user_id=user_id, action=action, query=query,
        response_summary=response_summary,
        departments_accessed=departments, ip_address=ip,
    ))
    db.commit()


# ══════════════════════════════════════════════════════════════════════════════
# AUTH ROUTES
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/api/auth/login", response_model=TokenResponse, tags=["Auth"])
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate a user and return a JWT access token."""
    user = db.query(User).filter(User.username == body.username).first()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")

    token = create_access_token({"sub": user.username, "role": user.role})
    user.last_login = datetime.utcnow()
    db.commit()

    _log_action(db, user.id, "login", ip=request.client.host if request.client else None)
    return TokenResponse(
        access_token=token,
        expires_in=JWT_EXPIRE_MINUTES * 60,
        user=UserPublic.model_validate(user),
    )


@app.get("/api/auth/me", response_model=UserPublic, tags=["Auth"])
def get_me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user's profile."""
    return current_user


@app.post("/api/auth/logout", tags=["Auth"])
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Log out (client should discard the token; server logs the action)."""
    _log_action(db, current_user.id, "logout")
    return {"message": "Logged out successfully."}


# ══════════════════════════════════════════════════════════════════════════════
# CHAT ROUTES
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/api/chat/query", response_model=ChatResponse, tags=["Chat"])
def chat_query(
    body: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Submit a natural-language query.
    Results are filtered according to the user's role and RBAC permissions.
    """
    logger.info("Query from %s (role=%s): %s", current_user.username, current_user.role, body.query)

    result = rag_query(body.query, current_user.role, n_results=body.n_results)

    # Audit
    depts_accessed = ",".join({s["department"] for s in result["sources"]})
    _log_action(
        db, current_user.id, "query",
        query=body.query,
        response_summary=result["answer"][:200],
        departments=depts_accessed or None,
        ip=request.client.host if request.client else None,
    )

    return ChatResponse(
        answer=result["answer"],
        sources=[SourceDoc(**s) for s in result["sources"]],
        confidence=result["confidence"],
        chunks_retrieved=result["chunks_retrieved"],
        accessible_departments=result["accessible_departments"],
        query=body.query,
        role=current_user.role,
    )


@app.get("/api/chat/permissions", tags=["Chat"])
def get_permissions(current_user: User = Depends(get_current_user)):
    """Return the current user's RBAC permissions (which departments they can query)."""
    return {
        "role": current_user.role,
        "accessible_departments": ROLE_PERMISSIONS.get(current_user.role, ["general"]),
    }


# ══════════════════════════════════════════════════════════════════════════════
# ADMIN ROUTES  (c_level only)
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/api/admin/users", response_model=List[UserPublic], tags=["Admin"])
def list_users(
    _: User = Depends(require_role("c_level")),
    db: Session = Depends(get_db),
):
    """List all users (admin only)."""
    return db.query(User).all()


@app.post("/api/admin/users", response_model=UserPublic, status_code=201, tags=["Admin"])
def create_user(
    body: UserCreate,
    _: User = Depends(require_role("c_level")),
    db: Session = Depends(get_db),
):
    """Create a new user (admin only)."""
    if db.query(User).filter(
        (User.username == body.username) | (User.email == body.email)
    ).first():
        raise HTTPException(status_code=409, detail="Username or email already exists.")
    user = User(
        username=body.username, email=body.email, full_name=body.full_name,
        hashed_password=hash_password(body.password),
        role=body.role, department=body.department,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.patch("/api/admin/users/{user_id}", response_model=UserPublic, tags=["Admin"])
def update_user(
    user_id: int,
    body: UserUpdate,
    _: User = Depends(require_role("c_level")),
    db: Session = Depends(get_db),
):
    """Update a user's role, department, or status (admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


@app.delete("/api/admin/users/{user_id}", tags=["Admin"])
def delete_user(
    user_id: int,
    current_admin: User = Depends(require_role("c_level")),
    db: Session = Depends(get_db),
):
    """Delete a user (admin only). Cannot delete yourself."""
    if user_id == current_admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    db.delete(user)
    db.commit()
    return {"message": f"User '{user.username}' deleted."}


@app.get("/api/admin/audit-logs", response_model=List[AuditLogPublic], tags=["Admin"])
def get_audit_logs(
    limit: int = 100,
    user_id: Optional[int] = None,
    _: User = Depends(require_role("c_level")),
    db: Session = Depends(get_db),
):
    """Retrieve audit logs (admin only)."""
    q = db.query(AuditLog)
    if user_id:
        q = q.filter(AuditLog.user_id == user_id)
    return q.order_by(AuditLog.timestamp.desc()).limit(limit).all()


# ══════════════════════════════════════════════════════════════════════════════
# VECTOR STORE MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/api/admin/ingest", response_model=IngestResponse, tags=["Admin"])
def trigger_ingest(
    force_reload: bool = False,
    _: User = Depends(require_role("c_level")),
):
    """Re-index all documents into the vector store (admin only)."""
    count = ingest_documents(force_reload=force_reload)
    return IngestResponse(
        message=f"Ingestion {'completed' if force_reload else 'skipped (already populated)'}.",
        chunks_total=count,
    )


# ══════════════════════════════════════════════════════════════════════════════
# HEALTH CHECK
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/health", tags=["System"])
def health():
    return {"status": "ok", "service": "Company Internal Chatbot API"}


@app.get("/", tags=["System"])
def root():
    return {
        "message": "Company Internal Chatbot API",
        "docs":    "/docs",
        "version": "1.0.0",
    }

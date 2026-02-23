# 🤖 Company Internal Chatbot with RBAC

A **secure, RAG-powered internal chatbot** for company knowledge retrieval with role-based access control (RBAC). Built with FastAPI, Streamlit, ChromaDB, and JWT authentication.

---

## 📐 Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Streamlit Frontend                        │
│   Login → Chat UI → Role-Filtered Responses → Source Docs   │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP + JWT
┌──────────────────────▼──────────────────────────────────────┐
│                  FastAPI Backend                             │
│   Auth (JWT) → RBAC Middleware → RAG Pipeline               │
│                                                              │
│   ┌──────────────┐    ┌───────────────┐    ┌─────────────┐  │
│   │  SQLite DB   │    │  ChromaDB     │    │   LLM API   │  │
│   │  (users,     │    │  (embeddings, │    │ (OpenAI /   │  │
│   │   audit logs)│    │   vector idx) │    │  HuggingFace│  │
│   └──────────────┘    └───────────────┘    └─────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 🔒 Role-Based Access Control

| Role        | Finance | Marketing | HR | Engineering | General |
|-------------|:-------:|:---------:|:--:|:-----------:|:-------:|
| C-Level     | ✅ | ✅ | ✅ | ✅ | ✅ |
| Finance     | ✅ | ❌ | ❌ | ❌ | ✅ |
| Marketing   | ❌ | ✅ | ❌ | ❌ | ✅ |
| HR          | ❌ | ❌ | ✅ | ❌ | ✅ |
| Engineering | ❌ | ❌ | ❌ | ✅ | ✅ |
| Employee    | ❌ | ❌ | ❌ | ❌ | ✅ |

---

## 🚀 Quick Start

### 1. Clone & Setup

```bash
git clone <your-repo>
cd chatbot
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your LLM API keys
```

**Required for LLM responses:**
- **OpenAI**: Set `OPENAI_API_KEY=sk-...` and `LLM_PROVIDER=openai`
- **HuggingFace**: Set `HUGGINGFACE_API_KEY=hf_...` and `LLM_PROVIDER=huggingface`
- **Demo Mode** (no key needed): Works without any LLM key using mock responses.

### 3. Ingest Documents

```bash
# From project root
python scripts/ingest.py
# Force re-index:
python scripts/ingest.py --force
```

### 4. Start Backend

```bash
cd backend
uvicorn main:app --reload --port 8000
```

API docs available at: http://localhost:8000/docs

### 5. Start Frontend

```bash
cd frontend
streamlit run app.py
```

Open: http://localhost:8501

---

## 🐳 Docker Deployment

```bash
# Copy and configure environment
cp .env.example .env

# Start all services
docker-compose up --build

# Frontend: http://localhost:8501
# Backend API: http://localhost:8000/docs
```

---

## 👤 Default Users

| Username | Password    | Role        | Access |
|----------|-------------|-------------|--------|
| admin    | Admin@123   | C-Level     | All departments |
| alice    | Finance@123 | Finance     | Finance + General |
| bob      | Market@123  | Marketing   | Marketing + General |
| carol    | HRPass@123  | HR          | HR + General |
| dave     | Eng@12345   | Engineering | Engineering + General |
| employee | Emp@12345   | Employee    | General only |

> ⚠️ **Change all passwords in production!**

---

## 📁 Project Structure

```
chatbot/
├── backend/
│   ├── main.py           # FastAPI app, all routes
│   ├── auth.py           # JWT + password hashing
│   ├── models.py         # SQLAlchemy ORM (User, AuditLog)
│   ├── schemas.py        # Pydantic request/response models
│   ├── vector_store.py   # ChromaDB ingestion + semantic search
│   ├── rag_pipeline.py   # RAG pipeline + LLM integration
│   └── config.py         # Centralized configuration
│
├── frontend/
│   ├── app.py            # Streamlit UI
│   └── .streamlit/
│       └── config.toml   # Theme configuration
│
├── data/
│   ├── finance/          # Financial reports, budgets
│   ├── marketing/        # Campaign reports, market analysis
│   ├── hr/               # Employee handbook, policies
│   ├── engineering/      # Technical architecture, processes
│   └── general/          # Company handbook, general policies
│
├── scripts/
│   └── ingest.py         # CLI ingestion script
│
├── tests/
│   └── test_rbac_and_auth.py  # Unit + integration tests
│
├── requirements.txt
├── docker-compose.yml
├── Dockerfile.backend
├── Dockerfile.frontend
└── .env.example
```

---

## 🧪 Running Tests

```bash
# Unit tests only (no server needed)
pytest tests/ -v -m "not integration"

# All tests including integration (requires running backend)
pytest tests/ -v
```

---

## 🔌 API Reference

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/login` | Login, get JWT token |
| GET | `/api/auth/me` | Current user profile |
| POST | `/api/auth/logout` | Logout (audit log) |

### Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat/query` | Submit a RAG query |
| GET | `/api/chat/permissions` | View your RBAC permissions |

### Admin (C-Level only)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/admin/users` | List all users |
| POST | `/api/admin/users` | Create user |
| PATCH | `/api/admin/users/{id}` | Update user |
| DELETE | `/api/admin/users/{id}` | Delete user |
| GET | `/api/admin/audit-logs` | View audit logs |
| POST | `/api/admin/ingest` | Re-index documents |

---

## 📊 Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend | FastAPI (Python 3.11+) |
| Frontend | Streamlit |
| Vector Database | ChromaDB |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 |
| LLM | OpenAI GPT-3.5 / HuggingFace (configurable) |
| Database | SQLite (SQLAlchemy ORM) |
| Authentication | PyJWT + bcrypt |
| RAG Framework | LangChain |

---

## 🔐 Security Notes

- Change `JWT_SECRET_KEY` in production
- Use HTTPS in production (reverse proxy with Nginx/Caddy)
- Replace SQLite with PostgreSQL for production workloads
- Restrict CORS origins in `main.py`
- All queries are audit-logged with user ID, timestamp, and departments accessed

---

## 📄 License
MIT License. See LICENSE for details.

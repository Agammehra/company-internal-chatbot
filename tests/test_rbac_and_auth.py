"""
tests/test_rbac_and_auth.py
Run with: pytest tests/ -v
"""
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from config import ROLE_PERMISSIONS, ROLES


# ── RBAC Unit Tests ────────────────────────────────────────────────────────────
class TestRBACPermissions:
    """Validate role-based access control logic."""

    def test_c_level_has_all_departments(self):
        depts = ROLE_PERMISSIONS["c_level"]
        assert "finance"     in depts
        assert "marketing"   in depts
        assert "hr"          in depts
        assert "engineering" in depts
        assert "general"     in depts

    def test_finance_cannot_access_hr(self):
        assert "hr" not in ROLE_PERMISSIONS["finance"]

    def test_finance_cannot_access_engineering(self):
        assert "engineering" not in ROLE_PERMISSIONS["finance"]

    def test_hr_cannot_access_finance(self):
        assert "finance" not in ROLE_PERMISSIONS["hr"]

    def test_marketing_cannot_access_hr(self):
        assert "hr" not in ROLE_PERMISSIONS["marketing"]

    def test_engineering_cannot_access_marketing(self):
        assert "marketing" not in ROLE_PERMISSIONS["engineering"]

    def test_employee_can_only_access_general(self):
        assert ROLE_PERMISSIONS["employee"] == ["general"]

    def test_all_roles_can_access_general(self):
        for role in ROLES:
            assert "general" in ROLE_PERMISSIONS[role], f"Role '{role}' should access 'general'"

    def test_all_roles_defined(self):
        expected = {"c_level", "finance", "marketing", "hr", "engineering", "employee"}
        assert set(ROLES) == expected


# ── Auth Tests ─────────────────────────────────────────────────────────────────
class TestPasswordHashing:
    def test_hash_and_verify(self):
        from auth import hash_password, verify_password
        hashed = hash_password("TestPass@123")
        assert verify_password("TestPass@123", hashed)
        assert not verify_password("WrongPass", hashed)

    def test_different_hashes_for_same_password(self):
        from auth import hash_password
        h1 = hash_password("samepassword")
        h2 = hash_password("samepassword")
        assert h1 != h2  # bcrypt uses random salt


class TestJWT:
    def test_token_creation_and_decode(self):
        from auth import create_access_token, decode_token
        token = create_access_token({"sub": "testuser", "role": "finance"})
        payload = decode_token(token)
        assert payload["sub"] == "testuser"
        assert payload["role"] == "finance"

    def test_invalid_token_raises(self):
        from auth import decode_token
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            decode_token("not.a.valid.token")
        assert exc.value.status_code == 401

    def test_expired_token_raises(self):
        import jwt
        from datetime import datetime, timedelta
        from auth import decode_token
        from config import JWT_SECRET_KEY, JWT_ALGORITHM
        from fastapi import HTTPException

        expired_payload = {
            "sub": "testuser",
            "exp": datetime.utcnow() - timedelta(seconds=1),
        }
        expired_token = jwt.encode(expired_payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
        with pytest.raises(HTTPException) as exc:
            decode_token(expired_token)
        assert exc.value.status_code == 401


# ── Vector Store Tests ─────────────────────────────────────────────────────────
class TestVectorStore:
    def test_text_cleaning(self):
        from vector_store import _clean_text
        raw   = "Hello   World\n\nExtra   spaces"
        clean = _clean_text(raw)
        assert "  " not in clean
        assert "Hello World" in clean

    def test_infer_department_from_path(self):
        from vector_store import _infer_department
        assert _infer_department("/data/finance/report.md")    == "finance"
        assert _infer_department("/data/hr/handbook.md")       == "hr"
        assert _infer_department("/data/engineering/arch.md")  == "engineering"
        assert _infer_department("/data/marketing/campaign.md")== "marketing"
        assert _infer_department("/data/general/policy.md")    == "general"
        assert _infer_department("/data/unknown/file.md")      == "general"  # fallback


# ── Integration Tests (requires running backend) ───────────────────────────────
class TestAPIIntegration:
    """Integration tests — skip if backend not running."""
    BASE_URL = "http://localhost:8000"

    def _login(self, username="admin", password="Admin@123"):
        import requests
        r = requests.post(f"{self.BASE_URL}/api/auth/login",
                          json={"username": username, "password": password}, timeout=5)
        return r

    @pytest.mark.integration
    def test_health_endpoint(self):
        import requests
        r = requests.get(f"{self.BASE_URL}/health", timeout=5)
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    @pytest.mark.integration
    def test_login_success(self):
        r = self._login()
        assert r.status_code == 200
        data = r.json()
        assert "access_token" in data
        assert data["user"]["role"] == "c_level"

    @pytest.mark.integration
    def test_login_failure(self):
        import requests
        r = requests.post(f"{self.BASE_URL}/api/auth/login",
                          json={"username": "admin", "password": "wrongpass"}, timeout=5)
        assert r.status_code == 401

    @pytest.mark.integration
    def test_chat_query_finance_role(self):
        import requests
        token = self._login("alice", "Finance@123").json()["access_token"]
        r = requests.post(
            f"{self.BASE_URL}/api/chat/query",
            json={"query": "What was our Q1 revenue?", "n_results": 3},
            headers={"Authorization": f"Bearer {token}"}, timeout=30,
        )
        assert r.status_code == 200
        data = r.json()
        assert "answer" in data
        assert data["role"] == "finance"
        # Finance user should only see finance/general sources
        for src in data["sources"]:
            assert src["department"] in ("finance", "general")

    @pytest.mark.integration
    def test_hr_cannot_query_finance_docs(self):
        import requests
        token = self._login("carol", "HRPass@123").json()["access_token"]
        r = requests.post(
            f"{self.BASE_URL}/api/chat/query",
            json={"query": "What is our EBITDA margin?", "n_results": 5},
            headers={"Authorization": f"Bearer {token}"}, timeout=30,
        )
        assert r.status_code == 200
        data = r.json()
        # HR user should NOT get finance sources
        for src in data["sources"]:
            assert src["department"] != "finance", \
                f"HR user received finance source: {src['file']}"

    @pytest.mark.integration
    def test_admin_cannot_access_admin_routes_as_employee(self):
        import requests
        token = self._login("employee", "Emp@12345").json()["access_token"]
        r = requests.get(
            f"{self.BASE_URL}/api/admin/users",
            headers={"Authorization": f"Bearer {token}"}, timeout=5,
        )
        assert r.status_code == 403

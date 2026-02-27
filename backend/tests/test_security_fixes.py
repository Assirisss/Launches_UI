"""Tests for all 13 security audit fixes.

Covers:
- Fixes 1-3: Startup validation (JWT_SECRET, BOT_TOKEN_ENCRYPTION_KEY, worker decrypt)
- Fixes 4-8: telegram_auth.py validation, generic errors, rate limiting
- Fixes 9-12: telegram_parser.py username validation, session permissions, timeouts, lock
- Fix 13: Worker API authentication
"""
import asyncio
import importlib
import os
import sys
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import ValidationError


# ============================================================
# Fix 1: JWT_SECRET required
# ============================================================

class TestFix1JwtSecret:
    """Fix 1: JWT_SECRET environment variable must be required."""

    def test_jwt_secret_required(self, monkeypatch):
        """Importing security.py without JWT_SECRET raises ValueError."""
        monkeypatch.delenv("JWT_SECRET", raising=False)
        # Force reimport
        if "backend.app.core.security" in sys.modules:
            del sys.modules["backend.app.core.security"]
        # Prevent load_dotenv from re-reading .env file
        with patch("dotenv.load_dotenv", return_value=None):
            with pytest.raises(ValueError, match="JWT_SECRET"):
                importlib.import_module("backend.app.core.security")

    def test_jwt_secret_works_when_set(self, monkeypatch):
        """Importing security.py with JWT_SECRET succeeds."""
        monkeypatch.setenv("JWT_SECRET", "test-key-12345")
        if "backend.app.core.security" in sys.modules:
            del sys.modules["backend.app.core.security"]
        mod = importlib.import_module("backend.app.core.security")
        assert mod.SECRET_KEY == "test-key-12345"


# ============================================================
# Fix 2: BOT_TOKEN_ENCRYPTION_KEY required
# ============================================================

class TestFix2BotEncryptionKey:
    """Fix 2: BOT_TOKEN_ENCRYPTION_KEY must be required."""

    def test_bot_encryption_key_required(self, monkeypatch):
        """Importing telegram_bot_service without key raises ValueError."""
        monkeypatch.delenv("BOT_TOKEN_ENCRYPTION_KEY", raising=False)
        # Must also mock get_pool to avoid DB dependency
        mock_pool = MagicMock()
        with patch("backend.app.services.expert_service.get_pool", return_value=mock_pool), \
             patch("dotenv.load_dotenv", return_value=None):
            # Remove cached module
            if "backend.app.services.telegram_bot_service" in sys.modules:
                del sys.modules["backend.app.services.telegram_bot_service"]
            with pytest.raises(ValueError, match="BOT_TOKEN_ENCRYPTION_KEY"):
                importlib.import_module("backend.app.services.telegram_bot_service")


# ============================================================
# Fix 3: Worker decrypt fail-closed
# ============================================================

class TestFix3WorkerDecrypt:
    """Fix 3: Worker _decrypt_token must raise when cipher is None."""

    def test_worker_decrypt_token_fails_without_cipher(self):
        """Database._decrypt_token raises ValueError when cipher is None."""
        worker_dir = os.path.join(os.path.dirname(__file__), "..", "..", "telegram_bot_worker")
        sys.path.insert(0, worker_dir)
        # Mock config.settings to avoid pydantic-settings picking up .env
        mock_settings = MagicMock()
        sys.modules.pop("database", None)
        sys.modules.pop("config", None)
        with patch.dict(sys.modules, {"config": MagicMock(settings=mock_settings)}):
            from database import Database
            db = Database.__new__(Database)
            db.cipher = None
            with pytest.raises(ValueError, match="BOT_TOKEN_ENCRYPTION_KEY"):
                db._decrypt_token("some-encrypted-token")
        # Cleanup
        sys.modules.pop("database", None)
        sys.path.remove(worker_dir)


# ============================================================
# Fixes 4-6: telegram_auth.py — Pydantic validation
# ============================================================

class TestFix4to6PhoneAndCodeValidation:
    """Fixes 4-6: Input validation on phone, code, password."""

    def _get_models(self):
        from backend.app.routers.telegram_auth import TelegramAuthRequest, TelegramCodeRequest
        return TelegramAuthRequest, TelegramCodeRequest

    # Phone validation

    def test_phone_validation_valid(self):
        AuthReq, _ = self._get_models()
        req = AuthReq(phone="+79991234567")
        assert req.phone == "+79991234567"

    def test_phone_validation_invalid_no_plus(self):
        AuthReq, _ = self._get_models()
        with pytest.raises(ValidationError):
            AuthReq(phone="79991234567")

    def test_phone_validation_invalid_short(self):
        AuthReq, _ = self._get_models()
        with pytest.raises(ValidationError):
            AuthReq(phone="+1")

    def test_phone_validation_invalid_letters(self):
        AuthReq, _ = self._get_models()
        with pytest.raises(ValidationError):
            AuthReq(phone="+7abc1234567")

    # Code validation

    def test_code_validation_valid(self):
        _, CodeReq = self._get_models()
        req = CodeReq(phone="+79991234567", code="12345")
        assert req.code == "12345"

    def test_code_validation_invalid_letters(self):
        _, CodeReq = self._get_models()
        with pytest.raises(ValidationError):
            CodeReq(phone="+79991234567", code="abcd")

    def test_code_validation_invalid_too_long(self):
        _, CodeReq = self._get_models()
        with pytest.raises(ValidationError):
            CodeReq(phone="+79991234567", code="1234567")

    # Password max length

    def test_password_max_length(self):
        _, CodeReq = self._get_models()
        with pytest.raises(ValidationError):
            CodeReq(phone="+79991234567", code="12345", password="A" * 129)

    def test_password_valid_length(self):
        _, CodeReq = self._get_models()
        req = CodeReq(phone="+79991234567", code="12345", password="A" * 128)
        assert len(req.password) == 128


# ============================================================
# Fix 7: _mask_phone
# ============================================================

class TestFix7MaskPhone:
    """Fix 7: _mask_phone shows only last 4 digits."""

    def _get_mask_phone(self):
        from backend.app.routers.telegram_auth import _mask_phone
        return _mask_phone

    def test_mask_phone(self):
        mask = self._get_mask_phone()
        assert mask("+79991234567") == "********4567"

    def test_mask_phone_short(self):
        mask = self._get_mask_phone()
        assert mask("+79") == "****"

    def test_mask_phone_exact_four(self):
        mask = self._get_mask_phone()
        assert mask("1234") == "****"


# ============================================================
# Fix 8: Generic error messages + rate limiting (HTTP tests)
# ============================================================

class TestFix8GenericErrorsAndRateLimit:
    """Fix 8: Error messages don't leak internals; rate limiting works."""

    @pytest.fixture
    def app(self):
        """Create a minimal FastAPI test app with telegram auth router."""
        from fastapi import FastAPI
        from backend.app.routers.telegram_auth import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        return app

    @pytest.fixture
    def client(self, app):
        from fastapi.testclient import TestClient
        return TestClient(app)

    def _mock_current_user(self):
        """Override get_current_user dependency."""
        return {"id": "test-user-123", "email": "test@test.com", "role": "admin"}

    def test_send_code_generic_error_message(self, app, client):
        """send-code returns generic error, not internal exception details."""
        from backend.app.core.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = lambda: self._mock_current_user()

        with patch(
            "backend.app.routers.telegram_auth.TELETHON_AVAILABLE", True
        ), patch(
            "backend.app.routers.telegram_auth.get_telegram_client",
            new_callable=AsyncMock,
            side_effect=Exception("internal db error: connection refused at 10.0.0.5:5432"),
        ), patch(
            "backend.app.routers.telegram_auth.check_rate_limit",
            new_callable=AsyncMock,
            return_value=(False, None),
        ), patch(
            "backend.app.routers.telegram_auth.record_failed_attempt",
            new_callable=AsyncMock,
        ):
            resp = client.post(
                "/api/v1/telegram/auth/send-code",
                json={"phone": "+79991234567"},
            )
            assert resp.status_code == 400
            detail = resp.json()["detail"]
            # Must NOT contain internal details
            assert "10.0.0.5" not in detail
            assert "connection refused" not in detail
            # Must contain user-friendly message
            assert "try again" in detail.lower() or "failed" in detail.lower()

        app.dependency_overrides.clear()

    def test_verify_code_generic_error_message(self, app, client):
        """verify-code returns generic error, not internal exception details."""
        from backend.app.core.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = lambda: self._mock_current_user()

        with patch(
            "backend.app.routers.telegram_auth.TELETHON_AVAILABLE", True
        ), patch(
            "backend.app.routers.telegram_auth.get_telegram_client",
            new_callable=AsyncMock,
            side_effect=Exception("FATAL: password authentication failed for user 'admin'"),
        ), patch(
            "backend.app.routers.telegram_auth.check_rate_limit",
            new_callable=AsyncMock,
            return_value=(False, None),
        ), patch(
            "backend.app.routers.telegram_auth.record_failed_attempt",
            new_callable=AsyncMock,
        ):
            resp = client.post(
                "/api/v1/telegram/auth/verify-code",
                json={"phone": "+79991234567", "code": "12345"},
            )
            assert resp.status_code == 400
            detail = resp.json()["detail"]
            assert "password authentication" not in detail
            assert "try again" in detail.lower() or "failed" in detail.lower()

        app.dependency_overrides.clear()

    def test_send_code_rate_limited(self, app, client):
        """send-code returns 429 when rate limited."""
        from backend.app.core.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = lambda: self._mock_current_user()

        with patch(
            "backend.app.routers.telegram_auth.TELETHON_AVAILABLE", True
        ), patch(
            "backend.app.routers.telegram_auth.check_rate_limit",
            new_callable=AsyncMock,
            return_value=(True, datetime(2099, 1, 1)),
        ):
            resp = client.post(
                "/api/v1/telegram/auth/send-code",
                json={"phone": "+79991234567"},
            )
            assert resp.status_code == 429

        app.dependency_overrides.clear()


# ============================================================
# Fixes 9-12: telegram_parser.py
# ============================================================

class TestFix9ChannelUsernameValidation:
    """Fix 9: extract_channel_username validates input."""

    def _extract(self):
        from backend.app.services.telegram_parser import extract_channel_username
        return extract_channel_username

    def test_valid_url(self):
        assert self._extract()("https://t.me/durov") == "durov"

    def test_at_sign(self):
        assert self._extract()("@durov") == "durov"

    def test_numeric_id(self):
        assert self._extract()("123456") == "123456"

    def test_invalid_traversal(self):
        with pytest.raises(ValueError):
            self._extract()("../etc/passwd")

    def test_invalid_short(self):
        with pytest.raises(ValueError):
            self._extract()("ab")

    def test_empty(self):
        with pytest.raises(ValueError):
            self._extract()("")

    def test_plain_username(self):
        assert self._extract()("durov") == "durov"

    def test_url_with_trailing_slash(self):
        assert self._extract()("https://t.me/durov/") == "durov"


class TestFix10SessionPermissions:
    """Fix 10: Session directory created with 0700, file with 0600."""

    def test_get_session_path_creates_dir_with_0700(self, monkeypatch, tmp_path):
        """_get_session_path creates directory with mode 0o700."""
        from backend.app.services.telegram_parser import _get_session_path

        session_dir = str(tmp_path / "tg_sessions")
        monkeypatch.setenv("TELEGRAM_SESSIONS_DIR", session_dir)
        _get_session_path("test-user")

        # Verify directory was created
        assert os.path.isdir(session_dir)
        # Check permissions (masked by umask, so check at least owner-only)
        mode = os.stat(session_dir).st_mode & 0o777
        # On macOS/Linux the effective mode may differ due to umask,
        # but the intent is 0o700. At minimum, no world/group write.
        assert mode & 0o077 == 0 or mode == 0o700

    def test_secure_session_file_sets_0600(self, tmp_path):
        """_secure_session_file sets 0o600 on existing session file."""
        from backend.app.services.telegram_parser import _secure_session_file

        session_path = str(tmp_path / "test_session")
        session_file = session_path + ".session"
        # Create a dummy session file with open permissions
        with open(session_file, "w") as f:
            f.write("dummy")
        os.chmod(session_file, 0o644)

        _secure_session_file(session_path)

        mode = os.stat(session_file).st_mode & 0o777
        assert mode == 0o600


class TestFix11TimeoutsAndAsync:
    """Fix 11: get_telegram_client is async (uses lock)."""

    def test_get_telegram_client_is_async(self):
        from backend.app.services.telegram_parser import get_telegram_client
        assert asyncio.iscoroutinefunction(get_telegram_client)


class TestFix12ClientsLock:
    """Fix 12: _clients_lock exists for concurrent access safety."""

    def test_clients_lock_exists(self):
        from backend.app.services.telegram_parser import _clients_lock
        assert isinstance(_clients_lock, asyncio.Lock)


# ============================================================
# Fix 13: Worker API authentication
# ============================================================

class TestFix13WorkerApiAuth:
    """Fix 13: Worker API uses shared secret authentication."""

    def test_worker_config_has_auth_secret(self):
        """Worker Settings has worker_auth_secret field."""
        # Read and exec only the Settings class definition, avoiding module-level instantiation
        worker_config_path = os.path.join(
            os.path.dirname(__file__), "..", "..", "telegram_bot_worker", "config.py"
        )
        with open(worker_config_path) as f:
            source = f.read()
        # Extract just the class — check that 'worker_auth_secret' appears in the source
        assert "worker_auth_secret" in source, "worker_auth_secret field not found in worker config.py"

    def test_worker_headers_with_secret(self, monkeypatch):
        """_worker_headers includes X-Worker-Secret when WORKER_AUTH_SECRET is set."""
        monkeypatch.setenv("WORKER_AUTH_SECRET", "my-secret-123")
        # Re-read the module-level var
        import backend.app.services.telegram_bot_service as mod
        original = mod.WORKER_AUTH_SECRET
        mod.WORKER_AUTH_SECRET = "my-secret-123"
        try:
            headers = mod._worker_headers()
            assert headers.get("X-Worker-Secret") == "my-secret-123"
        finally:
            mod.WORKER_AUTH_SECRET = original

    def test_worker_headers_without_secret(self, monkeypatch):
        """_worker_headers returns empty dict when no secret configured."""
        import backend.app.services.telegram_bot_service as mod
        original = mod.WORKER_AUTH_SECRET
        mod.WORKER_AUTH_SECRET = ""
        try:
            headers = mod._worker_headers()
            assert headers == {}
        finally:
            mod.WORKER_AUTH_SECRET = original

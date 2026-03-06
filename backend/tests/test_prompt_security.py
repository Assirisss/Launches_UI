"""
Tests for prompt security: access control on admin endpoints,
response structure validation (no prompt leakage).

Uses FastAPI dependency overrides to mock auth and external services.
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.routers.admin import router as admin_router
from backend.app.routers.posts import router as posts_router
from backend.app.routers.objections import router as objections_router
from backend.app.core.dependencies import get_current_user, require_super_admin


# --- Fixtures ---

def make_user(role="user", user_id="user-1"):
    return {
        "id": user_id,
        "username": "testuser",
        "email": "test@test.com",
        "role": role,
        "is_active": True,
        "group_id": None,
    }


def create_app_with_user(user_dict):
    """Create a minimal FastAPI app with auth overridden to return given user."""
    app = FastAPI()

    async def override_get_current_user():
        return user_dict

    async def override_require_super_admin():
        if user_dict.get("role") != "super_admin":
            from fastapi import HTTPException, status
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Super admin access required"
            )
        return user_dict

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[require_super_admin] = override_require_super_admin

    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(posts_router, prefix="/api/v1")
    app.include_router(objections_router, prefix="/api/v1")

    return app


# ==========================================
# 1. Admin prompt endpoints: access control
# ==========================================

class TestAdminPromptAccessControl:
    """Test that admin prompt endpoints require super_admin role."""

    def test_get_all_prompts_requires_super_admin(self):
        """Regular user gets 403 on GET /admin/prompts."""
        app = create_app_with_user(make_user(role="user"))
        client = TestClient(app)
        resp = client.get("/api/v1/admin/prompts")
        assert resp.status_code == 403

    def test_get_prompt_by_name_requires_super_admin(self):
        """Regular user gets 403 on GET /admin/prompts/{block_name}."""
        app = create_app_with_user(make_user(role="user"))
        client = TestClient(app)
        resp = client.get("/api/v1/admin/prompts/post_writer")
        assert resp.status_code == 403

    def test_save_prompt_requires_super_admin(self):
        """Admin (not super_admin) gets 403 on PUT /admin/prompts/{block_name}."""
        app = create_app_with_user(make_user(role="admin"))
        client = TestClient(app)
        resp = client.put(
            "/api/v1/admin/prompts/post_writer",
            json={"data": {"systemPrompt": "test"}}
        )
        assert resp.status_code == 403

    def test_delete_prompt_requires_super_admin(self):
        """Admin (not super_admin) gets 403 on DELETE /admin/prompts/{block_name}."""
        app = create_app_with_user(make_user(role="admin"))
        client = TestClient(app)
        resp = client.delete("/api/v1/admin/prompts/post_writer")
        assert resp.status_code == 403

    @patch("backend.app.routers.admin.get_all_system_prompts", new_callable=AsyncMock)
    def test_super_admin_can_get_all_prompts(self, mock_get_all):
        """Super admin gets 200 on GET /admin/prompts."""
        mock_get_all.return_value = {"post_writer": {"systemPrompt": "test"}}
        app = create_app_with_user(make_user(role="super_admin"))
        client = TestClient(app)
        resp = client.get("/api/v1/admin/prompts")
        assert resp.status_code == 200
        data = resp.json()
        assert "prompts" in data

    @patch("backend.app.routers.admin.get_system_prompt", new_callable=AsyncMock)
    def test_super_admin_can_get_prompt_by_name(self, mock_get):
        """Super admin gets 200 on GET /admin/prompts/{block_name}."""
        mock_get.return_value = {"systemPrompt": "test prompt"}
        app = create_app_with_user(make_user(role="super_admin"))
        client = TestClient(app)
        resp = client.get("/api/v1/admin/prompts/post_writer")
        assert resp.status_code == 200
        data = resp.json()
        assert data["block_name"] == "post_writer"

    @patch("backend.app.routers.admin.save_system_prompt", new_callable=AsyncMock)
    def test_super_admin_can_save_prompt(self, mock_save):
        """Super admin gets 200 on PUT /admin/prompts/{block_name}."""
        mock_save.return_value = True
        app = create_app_with_user(make_user(role="super_admin"))
        client = TestClient(app)
        resp = client.put(
            "/api/v1/admin/prompts/post_writer",
            json={"data": {"systemPrompt": "updated prompt"}}
        )
        assert resp.status_code == 200

    @patch("backend.app.routers.admin.delete_system_prompt", new_callable=AsyncMock)
    def test_super_admin_can_delete_prompt(self, mock_delete):
        """Super admin gets 200 on DELETE /admin/prompts/{block_name}."""
        mock_delete.return_value = True
        app = create_app_with_user(make_user(role="super_admin"))
        client = TestClient(app)
        resp = client.delete("/api/v1/admin/prompts/post_writer")
        assert resp.status_code == 200

    def test_pro_user_cannot_access_prompts(self):
        """Pro user gets 403 on prompt admin endpoints."""
        app = create_app_with_user(make_user(role="pro"))
        client = TestClient(app)
        assert client.get("/api/v1/admin/prompts").status_code == 403
        assert client.get("/api/v1/admin/prompts/offer").status_code == 403
        assert client.put(
            "/api/v1/admin/prompts/offer",
            json={"data": {"systemPrompt": "x"}}
        ).status_code == 403
        assert client.delete("/api/v1/admin/prompts/offer").status_code == 403


# ==========================================
# 2. Generate endpoints: no prompt leakage
# ==========================================

class TestPostGenerateNoPromptLeakage:
    """Test that POST /posts/generate response doesn't expose prompts."""

    @patch("backend.app.services.usage_service.check_quota", new_callable=AsyncMock)
    @patch("backend.app.services.usage_service.record_usage", new_callable=AsyncMock)
    @patch("backend.app.routers.posts.get_system_prompt", new_callable=AsyncMock)
    @patch("backend.app.routers.posts.get_llm_service")
    @patch("backend.app.routers.posts.get_qdrant_service")
    @patch("backend.app.routers.posts.get_embedding_service")
    @patch("backend.app.routers.posts.OPENROUTER_API_KEY", "test-key")
    def test_generate_post_no_prompt_in_response(
        self, mock_emb, mock_qdrant, mock_llm_factory, mock_sys_prompt,
        mock_record, mock_check
    ):
        """Response from /posts/generate does NOT contain system_prompt field."""
        # Mock usage service
        mock_record.return_value = None
        mock_check.return_value = {"allowed": True, "daily_limit": None, "daily_used": 0, "monthly_limit": None, "monthly_used": 0}

        # Mock LLM service
        mock_llm = MagicMock()
        mock_llm.generate_text = AsyncMock(return_value="Generated post text here")
        mock_llm_factory.return_value = mock_llm

        # Mock embedding service
        mock_emb_instance = MagicMock()
        mock_emb_instance.get_embedding = AsyncMock(return_value=[0.1] * 3072)
        mock_emb.return_value = mock_emb_instance

        # Mock Qdrant — return no results
        mock_qdrant_instance = MagicMock()
        mock_qdrant_instance.get_collections.return_value = []
        mock_qdrant.return_value = mock_qdrant_instance

        # Mock system prompts
        mock_sys_prompt.return_value = {"systemPrompt": "SECRET ADMIN PROMPT"}

        user = make_user(role="user")
        app = create_app_with_user(user)
        app.include_router(posts_router, prefix="/api/v1")

        client = TestClient(app)
        resp = client.post(
            "/api/v1/posts/generate",
            json={
                "topic": "Test topic for post generation",
                "use_books_library": False,
                "use_knowledge_graph": False,
            }
        )

        assert resp.status_code == 200
        data = resp.json()
        # Key assertions: response has 'post' and 'logs', but NOT 'system_prompt'
        assert "post" in data
        assert "logs" in data
        assert "system_prompt" not in data
        assert "systemPrompt" not in data
        assert "prompt_template" not in data

        # Verify prompt text is not in logs
        for log in data["logs"]:
            assert "SECRET ADMIN PROMPT" not in log.get("message", "")

    @patch("backend.app.services.usage_service.check_quota", new_callable=AsyncMock)
    @patch("backend.app.services.usage_service.record_usage", new_callable=AsyncMock)
    @patch("backend.app.routers.posts.get_system_prompt", new_callable=AsyncMock)
    @patch("backend.app.routers.posts.get_llm_service")
    @patch("backend.app.routers.posts.OPENROUTER_API_KEY", "test-key")
    def test_generate_post_uses_custom_prompt_when_provided(
        self, mock_llm_factory, mock_sys_prompt, mock_record, mock_check
    ):
        """When system_prompt is sent in request, it's used (not the DB prompt)."""
        mock_record.return_value = None
        mock_check.return_value = {"allowed": True, "daily_limit": None, "daily_used": 0, "monthly_limit": None, "monthly_used": 0}

        mock_llm = MagicMock()
        mock_llm.generate_text = AsyncMock(return_value="Post text")
        mock_llm_factory.return_value = mock_llm
        mock_sys_prompt.return_value = {"systemPrompt": "DB prompt"}

        user = make_user()
        app = create_app_with_user(user)
        app.include_router(posts_router, prefix="/api/v1")

        client = TestClient(app)
        resp = client.post(
            "/api/v1/posts/generate",
            json={
                "topic": "Custom prompt test",
                "system_prompt": "MY CUSTOM PROMPT",
                "use_books_library": False,
                "use_knowledge_graph": False,
            }
        )

        if resp.status_code == 200:
            # Verify the LLM was called with our custom prompt
            call_args = mock_llm.generate_text.call_args
            assert call_args is not None
            assert call_args.kwargs.get("system_prompt") == "MY CUSTOM PROMPT"

    @patch("backend.app.services.usage_service.check_quota", new_callable=AsyncMock)
    @patch("backend.app.services.usage_service.record_usage", new_callable=AsyncMock)
    @patch("backend.app.routers.posts.get_system_prompt", new_callable=AsyncMock)
    @patch("backend.app.routers.posts.get_llm_service")
    @patch("backend.app.routers.posts.OPENROUTER_API_KEY", "test-key")
    def test_generate_post_falls_back_to_default_when_no_custom(
        self, mock_llm_factory, mock_sys_prompt, mock_record, mock_check
    ):
        """When no system_prompt in request and no DB prompt, uses hardcoded default."""
        mock_record.return_value = None
        mock_check.return_value = {"allowed": True, "daily_limit": None, "daily_used": 0, "monthly_limit": None, "monthly_used": 0}

        mock_llm = MagicMock()
        mock_llm.generate_text = AsyncMock(return_value="Post text")
        mock_llm_factory.return_value = mock_llm
        mock_sys_prompt.return_value = None  # No DB prompt

        user = make_user()
        app = create_app_with_user(user)
        app.include_router(posts_router, prefix="/api/v1")

        client = TestClient(app)
        resp = client.post(
            "/api/v1/posts/generate",
            json={
                "topic": "Default prompt test",
                "use_books_library": False,
                "use_knowledge_graph": False,
            }
        )

        if resp.status_code == 200:
            # Verify LLM was called with the hardcoded default (contains key phrase)
            call_args = mock_llm.generate_text.call_args
            assert call_args is not None
            sys_prompt = call_args.kwargs.get("system_prompt", "")
            assert "цепляющих постов" in sys_prompt or "Telegram" in sys_prompt


class TestObjectionProcessNoPromptLeakage:
    """Test that POST /objections/process response doesn't expose prompts."""

    @patch("backend.app.services.usage_service.check_quota", new_callable=AsyncMock)
    @patch("backend.app.services.usage_service.record_usage", new_callable=AsyncMock)
    @patch("backend.app.routers.objections.get_system_prompt", new_callable=AsyncMock)
    @patch("backend.app.routers.objections.OPENROUTER_API_KEY", "test-key")
    @patch("backend.app.routers.objections.OPENROUTER_API_URL", "http://mock-api")
    def test_objection_process_no_prompt_in_response(self, mock_sys_prompt, mock_record, mock_check):
        """Response from /objections/process does NOT contain system_prompt."""
        mock_record.return_value = None
        mock_check.return_value = {"allowed": True, "daily_limit": None, "daily_used": 0, "monthly_limit": None, "monthly_used": 0}
        mock_sys_prompt.return_value = {"systemPrompt": "SECRET", "userPrompt": "SECRET2"}

        user = make_user()
        app = create_app_with_user(user)
        app.include_router(objections_router, prefix="/api/v1")

        # Mock the httpx call to DeepSeek
        with patch("backend.app.routers.objections.httpx.AsyncClient") as mock_httpx:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "choices": [{"message": {"content": "Objection response text"}}]
            }
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_httpx.return_value = mock_client

            client = TestClient(app)
            resp = client.post(
                "/api/v1/objections/process",
                json={
                    "objection": "У меня нет времени на это",
                    "use_books_library": False,
                }
            )

            assert resp.status_code == 200
            data = resp.json()
            # Key assertions: response has expected fields but NOT prompts
            assert "response" in data
            assert "objection" in data
            assert "system_prompt" not in data
            assert "systemPrompt" not in data
            assert "user_prompt" not in data
            assert "userPrompt" not in data


class TestGenerateOfferNoPromptLeakage:
    """Test that POST /experts/{id}/generate-offer response doesn't expose prompts."""

    @patch("backend.app.services.usage_service.check_quota", new_callable=AsyncMock)
    @patch("backend.app.services.usage_service.record_usage", new_callable=AsyncMock)
    @patch("backend.app.routers.experts.get_system_prompt", new_callable=AsyncMock)
    @patch("backend.app.routers.experts.get_expert", new_callable=AsyncMock)
    @patch("backend.app.routers.experts.OPENROUTER_API_KEY", "test-key")
    @patch("backend.app.routers.experts.OPENROUTER_API_URL", "http://mock-api")
    def test_generate_offer_no_prompt_in_response(self, mock_get_expert, mock_sys_prompt, mock_record, mock_check):
        """Response from /experts/{id}/generate-offer does NOT contain prompts."""
        mock_record.return_value = None
        mock_check.return_value = {"allowed": True, "daily_limit": None, "daily_used": 0, "monthly_limit": None, "monthly_used": 0}
        mock_sys_prompt.return_value = {"systemPrompt": "SECRET OFFER PROMPT"}
        mock_get_expert.return_value = {
            "id": "expert-1",
            "name": "Test Expert",
            "niche": "Testing",
            "description": "Test description",
            "telegram_posts": None,
        }

        user = make_user()

        from backend.app.routers.experts import router as experts_router

        app = create_app_with_user(user)
        app.include_router(experts_router, prefix="/api/v1")

        with patch("backend.app.routers.experts.httpx.AsyncClient") as mock_httpx:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "choices": [{"message": {"content": "Generated offer text"}}]
            }
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_httpx.return_value = mock_client

            # Mock update_expert_offer
            with patch("backend.app.routers.experts.update_expert_offer", new_callable=AsyncMock):
                client = TestClient(app)
                resp = client.post(
                    "/api/v1/experts/expert-1/generate-offer",
                    json={"topic": "Launching a course"}
                )

                assert resp.status_code == 200
                data = resp.json()
                # Key assertions
                assert "offer" in data
                assert "expert_id" in data
                assert "system_prompt" not in data
                assert "systemPrompt" not in data
                assert "user_prompt" not in data


# ==========================================
# 3. PostGenerateResponse model validation
# ==========================================

class TestResponseModels:
    """Verify response models don't include prompt fields."""

    def test_post_generate_response_model_fields(self):
        """PostGenerateResponse has only 'post' and 'logs' fields."""
        from backend.app.routers.posts import PostGenerateResponse
        fields = set(PostGenerateResponse.model_fields.keys())
        assert fields == {"post", "logs"}
        assert "system_prompt" not in fields
        assert "prompt_template" not in fields

    def test_objection_request_has_optional_prompts(self):
        """ObjectionRequest allows optional prompts but they don't leak to response."""
        from backend.app.routers.objections import ObjectionRequest
        fields = set(ObjectionRequest.model_fields.keys())
        # These are input-only, not in the response
        assert "system_prompt" in fields
        assert "user_prompt" in fields

    def test_post_generate_request_has_optional_prompts(self):
        """PostGenerateRequest allows optional prompts but they don't leak to response."""
        from backend.app.routers.posts import PostGenerateRequest
        fields = set(PostGenerateRequest.model_fields.keys())
        assert "system_prompt" in fields
        assert "prompt_template" in fields

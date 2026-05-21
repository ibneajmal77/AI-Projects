"""Integration tests for the FastAPI endpoints."""

import uuid
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient


class TestAuthEndpoints:
    async def test_login_valid_credentials(self, client: AsyncClient, test_user, test_tenant):
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "Password123!"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_invalid_password(self, client: AsyncClient, test_user):
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "wrongpassword"},
        )
        assert response.status_code == 401

    async def test_login_unknown_email(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "Password123!"},
        )
        assert response.status_code == 401


class TestDocumentEndpoints:
    async def test_submit_document_success(
        self, client: AsyncClient, auth_headers: dict, test_tenant
    ):
        with (
            patch("app.api.v1.documents.IngestionValidator") as mock_validator,
            patch("app.api.v1.documents.get_storage_client") as mock_storage,
            patch("app.api.v1.documents.process_document") as mock_task,
            patch("app.api.v1.documents.DocumentRepository") as mock_repo,
        ):
            mock_validator.return_value.validate.return_value = "application/pdf"
            mock_storage.return_value.upload = AsyncMock()
            mock_task.apply_async.return_value = MagicMock(id="task-123")

            mock_doc = MagicMock()
            mock_doc.id = uuid.uuid4()
            mock_repo.return_value.get_by_hash = AsyncMock(return_value=None)
            mock_repo.return_value.create = AsyncMock(return_value=mock_doc)

            content = b"%PDF-1.4 test invoice content"
            response = await client.post(
                "/api/v1/documents/submit",
                files={"file": ("invoice.pdf", BytesIO(content), "application/pdf")},
                headers=auth_headers,
            )
            assert response.status_code == 202

    async def test_submit_without_auth_fails(self, client: AsyncClient):
        content = b"test"
        response = await client.post(
            "/api/v1/documents/submit",
            files={"file": ("test.pdf", BytesIO(content), "application/pdf")},
        )
        assert response.status_code == 401

    async def test_list_documents_requires_auth(self, client: AsyncClient):
        response = await client.get("/api/v1/documents/")
        assert response.status_code == 401

    async def test_get_nonexistent_document(
        self, client: AsyncClient, auth_headers: dict
    ):
        fake_id = uuid.uuid4()
        with patch("app.api.v1.documents.DocumentRepository") as mock_repo:
            mock_repo.return_value.get = AsyncMock(return_value=None)
            response = await client.get(
                f"/api/v1/documents/{fake_id}/status", headers=auth_headers
            )
            assert response.status_code == 404


class TestHealthEndpoints:
    async def test_health_check(self, client: AsyncClient):
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

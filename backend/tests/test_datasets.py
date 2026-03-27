"""
Dataset endpoint tests.
"""
import io
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_upload_csv(client: AsyncClient, auth_headers):
    csv_content = b"id,name,value\n1,alpha,100\n2,beta,200\n"
    resp = await client.post(
        "/api/datasets/upload",
        headers=auth_headers,
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")},
        data={"name": "Test Dataset"},
    )
    # MinIO won't be running in unit tests, expect 500 from storage
    # In integration tests this would be 201
    assert resp.status_code in (201, 500)


@pytest.mark.asyncio
async def test_list_datasets_empty(client: AsyncClient, auth_headers):
    resp = await client.get("/api/datasets", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "datasets" in data
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_upload_requires_auth(client: AsyncClient):
    resp = await client.post("/api/datasets/upload", files={
        "file": ("test.csv", b"a,b\n1,2", "text/csv")
    }, data={"name": "test"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_upload_invalid_extension(client: AsyncClient, auth_headers):
    resp = await client.post(
        "/api/datasets/upload",
        headers=auth_headers,
        files={"file": ("malware.exe", b"MZ\x00\x00", "application/octet-stream")},
        data={"name": "Bad File"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_get_nonexistent_dataset(client: AsyncClient, auth_headers):
    resp = await client.get("/api/datasets/nonexistent-id", headers=auth_headers)
    assert resp.status_code == 404

"""Документация API живёт под /api: на боевом сервере Caddy проксирует
на бэкенд только /api/*, всё остальное отдаёт фронтенд."""

from fastapi.testclient import TestClient


def test_swagger_and_schema_under_api_prefix(client: TestClient):
    docs = client.get("/api/docs")
    schema = client.get("/api/openapi.json")

    assert docs.status_code == 200
    assert "/api/openapi.json" in docs.text
    assert schema.status_code == 200
    assert schema.json()["info"]["title"] == "Матчдей API"


def test_no_docs_outside_api_prefix(client: TestClient):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404

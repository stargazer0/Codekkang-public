import re
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
DATABASE_ENV = {
    "DB_HOST": "mariadb.internal",
    "DB_NAME": "codekkang",
    "DB_USER": "codekkang_app",
    "DB_PASSWORD": "example-test-password",
}


@pytest.fixture
def client():
    from backend.app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clear_database_env(monkeypatch):
    for key in (*DATABASE_ENV, "DB_PORT"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def configured_database(monkeypatch):
    for key, value in DATABASE_ENV.items():
        monkeypatch.setenv(key, value)

    class DatabaseError(Exception):
        pass

    connect = MagicMock()
    monkeypatch.setitem(sys.modules, "pymysql", SimpleNamespace(connect=connect, Error=DatabaseError))
    return connect, DatabaseError


def test_home_serves_the_frontend_entry(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.content == (FRONTEND / "index.html").read_bytes()
    assert re.search(r'href="css/theme-xp\.css(?:\?[^"]+)?"', response.text)


@pytest.mark.parametrize(("path", "media_type"), [
    ("/css/theme-xp.css", "text/css"),
    ("/js/app.js", ("text/javascript", "application/javascript")),
    ("/admin.html", "text/html"),
    ("/static/licenses/exercism-mit.txt", "text/plain"),
])
def test_frontend_files_are_served_from_the_root(client, path, media_type):
    response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(media_type)
    assert response.content == (FRONTEND / path.lstrip("/")).read_bytes()


def test_api_routes_take_precedence_over_the_frontend_mount(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    missing = client.get("/api/does-not-exist")
    assert missing.status_code == 404
    assert "no-store" in missing.headers["cache-control"]


def test_studio_rejects_invalid_submissions_without_echoing_student_code(client):
    url = "/api/studio/551b35d9-0cc5-46b9-918c-889bce9ab734/steps/1/submit"
    response = client.post(url, headers={"X-Codekkang-Request": "1"},
                           json={"code": {"private draft": True}})
    assert response.status_code == 422
    assert "private draft" not in response.text


def test_openapi_documents_health_and_both_readiness_responses(client):
    paths = client.get("/openapi.json").json()["paths"]

    assert {"/api/health", "/api/ready"} <= set(paths)
    assert set(paths["/api/health"]["get"]["responses"]) == {"200"}
    assert set(paths["/api/ready"]["get"]["responses"]) == {"200", "503"}


def test_openapi_documents_registration_and_authenticated_placement(client):
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    assert {"201", "403", "409", "415", "422", "503"} <= set(
        paths["/api/auth/register"]["post"]["responses"]
    )
    form = paths["/api/placement"]["get"]
    attempts = paths["/api/placement/attempts"]["post"]
    assert form["security"] == attempts["security"] == [{"APIKeyCookie": []}]
    assert {"200", "401", "404", "503"} <= set(form["responses"])
    assert {"200", "401", "403", "404", "409", "415", "422", "503"} <= set(attempts["responses"])
    models = schema["components"]["schemas"]
    assert set(models["PlacementForm"]["properties"]) == {"version", "title", "isSample", "questions"}
    assert set(models["PlacementQuestion"]["properties"]) == {"id", "prompt", "choices", "attribution", "level", "code"}


def test_health_is_ok_without_database_configuration(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_is_unavailable_without_database_configuration(client):
    response = client.get("/api/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}


@pytest.mark.parametrize("port", ["", "not-a-port", "0", "65536"])
def test_readiness_rejects_invalid_ports(client, configured_database, monkeypatch, port):
    connect, _ = configured_database
    monkeypatch.setenv("DB_PORT", port)

    response = client.get("/api/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}
    connect.assert_not_called()


@pytest.mark.parametrize(("configured_port", "expected_port"), [(None, 3306), ("3307", 3307)])
def test_readiness_probes_database_and_closes_connection(
    client, configured_database, monkeypatch, configured_port, expected_port
):
    connect, _ = configured_database
    connection = connect.return_value
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (1,)
    if configured_port is not None:
        monkeypatch.setenv("DB_PORT", configured_port)

    response = client.get("/api/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    connect.assert_called_once()
    options = connect.call_args.kwargs
    assert options["host"] == "mariadb.internal"
    assert options["port"] == expected_port
    assert options["database"] == "codekkang"
    assert options["user"] == "codekkang_app"
    assert options["password"] == "example-test-password"
    for timeout in ("connect_timeout", "read_timeout", "write_timeout"):
        assert 0 < options[timeout] <= 5
    cursor.execute.assert_called_once_with("SELECT 1")
    connection.close.assert_called_once()


def test_readiness_hides_connection_errors_without_affecting_health(client, configured_database):
    connect, database_error = configured_database
    connect.side_effect = database_error("database server details")

    response = client.get("/api/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}
    assert client.get("/api/health").json() == {"status": "ok"}
    connect.assert_called_once()


def test_readiness_closes_connection_after_query_error(client, configured_database):
    connect, database_error = configured_database
    connection = connect.return_value
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.execute.side_effect = database_error("query details")

    response = client.get("/api/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}
    connection.close.assert_called_once()

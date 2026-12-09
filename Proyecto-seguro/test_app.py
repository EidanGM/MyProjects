import os
import pytest

os.environ.setdefault("SECRET_KEY", "test-only-secret-key")

import app as flask_app


@pytest.fixture
def client(tmp_path):
    flask_app.DB_NAME = str(tmp_path / "test_usuarios.db")
    flask_app.app.config["SECRET_KEY"] = "test-only-secret-key"
    flask_app.app.config["TESTING"] = True
    flask_app.init_db()
    with flask_app.app.test_client() as client:
        yield client


def test_validacion_entrada_invalida(client):
    res = client.post("/register", json={"email": "no-es-correo", "password": "123"})
    assert res.status_code == 400


def test_prevencion_inyeccion_sql_en_login(client):
    payload_sqli = {"email": "' OR '1'='1' --", "password": "cualquiera"}
    res = client.post("/login", json=payload_sqli)
    assert res.status_code == 401


def test_prevencion_xss_en_registro(client):
    script_malicioso = "<script>alert('XSS')</script>"
    res = client.post(
        "/register",
        json={
            "email": "victima@ejemplo.com",
            "password": "Password123!",
            "bio": script_malicioso,
        },
    )
    assert res.status_code == 201

    login_res = client.post(
        "/login", json={"email": "victima@ejemplo.com", "password": "Password123!"}
    )
    data = login_res.get_json()
    assert "<script>" not in data["bio"]
    assert "&lt;script&gt;" in data["bio"]


def test_rbac_bloquea_usuario_normal_en_ruta_admin(client):
    client.post(
        "/register",
        json={"email": "normal@ejemplo.com", "password": "Password123!"},
    )
    client.post(
        "/login",
        json={"email": "normal@ejemplo.com", "password": "Password123!"},
    )
    res = client.get("/admin/users")
    assert res.status_code == 403


def test_rbac_permite_admin_en_ruta_admin(client):
    client.post(
        "/login",
        json={"email": "admin@ejemplo.com", "password": "Admin1234!"},
    )
    res = client.get("/admin/users")
    assert res.status_code == 200
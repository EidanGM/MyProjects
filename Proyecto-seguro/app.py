import os
import re
import sqlite3
from functools import wraps
from flask import Flask, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from markupsafe import escape

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
if not app.config["SECRET_KEY"]:
    raise RuntimeError("Define la variable de entorno SECRET_KEY antes de iniciar la aplicación.")
DB_NAME = "usuarios.db"


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                bio TEXT DEFAULT ''
            )
        """)
        # Usuario admin inicial para pruebas
        admin_exists = conn.execute(
            "SELECT id FROM users WHERE email = ?", ("admin@ejemplo.com",)
        ).fetchone()
        if not admin_exists:
            conn.execute(
                "INSERT INTO users (email, password_hash, role, bio) VALUES (?, ?, ?, ?)",
                (
                    "admin@ejemplo.com",
                    generate_password_hash("Admin1234!"),
                    "admin",
                    "Administrador del sistema",
                ),
            )


# --- 1. VALIDACIÓN DE ENTRADA ---
EMAIL_REGEX = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w{2,}$")


def validate_credentials(email: str, password: str):
    if not isinstance(email, str) or not isinstance(password, str):
        return False, "Formato de datos inválido."
    email = email.strip()
    if len(email) > 120 or not EMAIL_REGEX.match(email):
        return False, "Correo electrónico inválido."
    if len(password) < 8 or len(password) > 64:
        return False, "La contraseña debe tener entre 8 y 64 caracteres."
    return True, ""


# --- 2. CONTROL DE ACCESO BASADO EN ROLES (RBAC) ---
def require_role(required_role: str):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            user_email = session.get("user_email")
            user_role = session.get("user_role")
            if not user_email:
                return jsonify({"error": "No autenticado"}), 401
            if user_role != required_role:
                return jsonify({"error": "Acceso denegado: permisos insuficientes"}), 403
            return func(*args, **kwargs)
        return wrapper
    return decorator


# --- RUTAS ---
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "")
    password = data.get("password", "")
    bio = data.get("bio", "")

    valid, msg = validate_credentials(email, password)
    if not valid:
        return jsonify({"error": msg}), 400

    # Sanitización contra XSS en texto libre
    safe_bio = str(escape(str(bio)[:200]))
    pwd_hash = generate_password_hash(password)

    try:
        with get_db() as conn:
            # Consulta parametrizada: previene Inyección SQL
            conn.execute(
                "INSERT INTO users (email, password_hash, role, bio) VALUES (?, ?, ?, ?)",
                (email.strip().lower(), pwd_hash, "user", safe_bio),
            )
        return jsonify({"message": "Usuario registrado correctamente"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "El correo ya está registrado"}), 409


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    with get_db() as conn:
        # Consulta parametrizada: impide bypass tipo ' OR '1'='1
        user = conn.execute(
            "SELECT id, email, password_hash, role, bio FROM users WHERE email = ?",
            (email,),
        ).fetchone()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Credenciales inválidas"}), 401

    session["user_email"] = user["email"]
    session["user_role"] = user["role"]

    return jsonify({
        "message": "Inicio de sesión exitoso",
        "email": escape(user["email"]),
        "role": user["role"],
        "bio": user["bio"],
    }), 200


@app.route("/profile", methods=["GET"])
def profile():
    if "user_email" not in session:
        return jsonify({"error": "No autenticado"}), 401
    return jsonify({
        "email": escape(session["user_email"]),
        "role": session["user_role"],
    }), 200


@app.route("/admin/users", methods=["GET"])
@require_role("admin")
def list_users():
    with get_db() as conn:
        rows = conn.execute("SELECT id, email, role, bio FROM users").fetchall()
    users = [
        {
            "id": r["id"],
            "email": escape(r["email"]),
            "role": r["role"],
            "bio": escape(r["bio"]),
        }
        for r in rows
    ]
    return jsonify({"users": users}), 200


if __name__ == "__main__":
    init_db()
    app.run(debug=False)
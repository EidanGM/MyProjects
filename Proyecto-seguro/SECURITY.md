# Resumen de Seguridad del Proyecto

## 1. Vulnerabilidades identificadas
- **Falta de validación de entradas:** Datos de correo y contraseña sin restricciones de formato ni longitud.
- **Inyección SQL (SQLi):** Riesgo de alterar consultas si se concatenan cadenas de texto directamente en sentencias SQL.
- **Cross-Site Scripting (XSS):** Posibilidad de almacenar e inyectar etiquetas HTML/JavaScript maliciosas en campos de perfil (`bio`).
- **Control de acceso débil:** Endpoints administrativos accesibles sin verificar identidad ni rol del usuario.

## 2. Correcciones aplicadas
- **Validación estricta:** Expresión regular para correos y verificación de longitud mínima/máxima de contraseñas antes de operar con la base de datos.
- **Consultas parametrizadas:** Uso de marcadores de posición (`?`) en `sqlite3` para separar datos de la lógica SQL.
- **Autenticación y RBAC:** Almacenamiento de contraseñas con hash (`Werkzeug`) y decorador `@require_role("admin")` para restringir rutas según el rol en sesión.
- **Mitigación de XSS:** Escapado de caracteres especiales HTML mediante `markupsafe.escape` antes de guardar y devolver datos.

## 3. Cómo ayudó GitHub Copilot en el proceso
- Sugirió la estructura del decorador `@require_role` para centralizar la verificación de permisos RBAC.
- Ayudó a reemplazar concatenaciones de SQL por consultas parametrizadas y a detectar puntos donde faltaba escapar salidas contra XSS.
- Generó los casos de prueba en `pytest` simulando cargas maliciosas de SQLi (`' OR '1'='1`) y XSS (`<script>`).

## 4. Configuración de la clave secreta
- La aplicación lee `SECRET_KEY` desde las variables de entorno y no inicia si falta.
- En PowerShell, configura una clave aleatoria para la sesión actual antes de iniciar:
  ```powershell
  $env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
  python app.py
  ```
- En producción, guarda una clave persistente en la configuración segura del entorno. No la incluyas en el código ni en Git.
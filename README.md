# Molaris

CRM de una clínica dental ficticia, hecho con Flask y Supabase para una práctica de ASIR. Los pacientes son inventados.

## Instalación

Necesitas Python 3.12 y un proyecto de Supabase con las tablas y RLS ya creadas.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Crea un archivo `.env` en la raíz. No se sube a Git.

| Variable | Valor |
|---|---|
| `SUPABASE_URL` | URL del proyecto de Supabase |
| `SUPABASE_KEY` | Clave publicable (`sb_publishable_...`). Con una clave secreta, la aplicación no arranca |
| `FLASK_SECRET_KEY` | Texto aleatorio: `python -c "import secrets; print(secrets.token_hex(32))"` |

## Uso

```powershell
.venv\Scripts\flask.exe run
```

Abre <http://127.0.0.1:5000> y entra con un usuario creado en el panel de Supabase, porque el registro está desactivado.

## Pruebas

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check .
```

Supabase está simulado: las pruebas no usan la red ni leen `.env`.

## Despliegue en Vercel

1. Importa el repositorio en Vercel. Detecta Flask por `requirements.txt` y la variable `app` de `app.py`. La versión de Python sale de `.python-version`.
2. Añade las tres variables de entorno en la configuración del proyecto.
3. Despliega.

## Seguridad

- Cada petición usa el token del usuario conectado, así que RLS se aplica siempre.
- La sesión va en una cookie firmada, no cifrada, que JavaScript no puede leer.
- Todos los formularios llevan protección CSRF.
- La baja de un paciente lo pasa a inactivo; no borra sus datos.

La búsqueda distingue tildes: «Garcia» no encuentra «García».

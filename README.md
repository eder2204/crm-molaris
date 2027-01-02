# Molaris

CRM de una clínica dental ficticia, hecho con Flask y Supabase para una práctica de ASIR. Los pacientes son inventados.

## Instalación

Necesitas Python 3.12 y un proyecto de Supabase con las tablas y RLS ya creadas.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Copia `.env.example` como `.env` y rellena los valores. `.env` no se sube a Git.

| Variable | Valor |
|---|---|
| `SUPABASE_URL` | URL del proyecto de Supabase, con `https://` |
| `SUPABASE_KEY` | Clave publicable (`sb_publishable_...`). Con una clave secreta, la aplicación no arranca |
| `FLASK_SECRET_KEY` | Texto aleatorio de al menos 32 caracteres: `python -c "import secrets; print(secrets.token_hex(32))"` |

## Uso

```powershell
.venv\Scripts\flask.exe run
```

Abre <http://127.0.0.1:5000> para ver la página pública de la clínica. El personal entra en `/login` con un usuario creado en el panel de Supabase, porque el registro está desactivado.

### Página pública

- Está en `/`, no necesita sesión y no llama a Supabase.
- Los tratamientos, con su duración y su precio, están en `molaris/publica.py`. Si cambian en la tabla `servicios`, hay que actualizarlos también ahí y en la respuesta de precios de `public/asistente.js`.
- No carga nada de otros servidores: las fuentes están en `public/fuentes/`.
- El asistente da respuestas fijas. Para conectarlo con la IA se cambia la función `responder()` de `public/asistente.js`.
- La clínica es ficticia y las imágenes están generadas con IA.

### Notas y citas

- Las notas se escriben y se leen en la ficha del paciente.
- Para reservar, pulsa «Reservar cita» en la ficha. El fin se calcula con los minutos del servicio.
- El horario es de lunes a viernes, de 9:00 a 14:00 y de 16:00 a 20:00. La base de datos rechaza las citas solapadas o fuera de él.
- Cancelar una cita libera su hueco.
- Las horas se muestran en Europe/Madrid y se guardan en UTC.

## Pruebas

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check .
```

Supabase está simulado: las pruebas no usan la red ni leen `.env`.

### Comprobaciones en GitHub

`.github/workflows/ci.yml` ejecuta cuatro trabajos en cada pull request y en cada push a `main`:

- `lint`: revisa el código y su formato con ruff.
- `pruebas`: ejecuta pytest y falla si la cobertura de `molaris` baja del 70 %.
- `dependencias`: busca vulnerabilidades conocidas en `requirements.txt` con pip-audit.
- `secretos`: busca claves y contraseñas en todo el historial de Git con gitleaks.

## Despliegue en Vercel

1. Importa el repositorio en Vercel. Detecta Flask por `requirements.txt` y la variable `app` de `app.py`. La versión de Python sale de `.python-version`.
2. Añade las tres variables de entorno en la configuración del proyecto.
3. Despliega.

## Seguridad

- Cada petición usa el token del usuario conectado, así que RLS se aplica siempre.
- La sesión va en una cookie firmada, no cifrada, que JavaScript no puede leer.
- La sesión se cierra a las 8 horas del login, aunque haya actividad.
- Todos los formularios llevan protección CSRF.
- La baja de un paciente lo pasa a inactivo; no borra sus datos.

## Límites conocidos

- La web no limita los intentos de login; solo se aplican los límites de Supabase.
- El nombre o teléfono que se busca queda en la URL, y por tanto en el historial y en los registros.
- El token CSRF no cambia al entrar, para que un doble envío del login no dé error.
- La cookie solo lleva `Secure` en Vercel. En otro alojamiento con HTTPS habría que activarlo.
- Sin JavaScript, dos envíos simultáneos podrían duplicar una nota, aunque nunca dan error.
- Si dos personas guardan la misma nota en el mismo paciente en menos de 5 minutos, puede quedar solo una.
- La baja avisa de las citas pendientes, pero no las cancela.
- El panel carga Pico.css y sus fuentes desde jsDelivr, que recibe la IP del personal. La página pública no lo usa.
- Las dependencias indirectas no tienen la versión fijada.

La búsqueda distingue tildes: «Garcia» no encuentra «García».

# Etapa 1: instala las dependencias en un entorno virtual.
FROM python:3.12-slim AS dependencias

ENV PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv

# Solo los requirements: esta capa se reutiliza mientras no cambien, aunque cambie el código.
WORKDIR /dependencias
COPY requirements.txt requirements-docker.txt ./
RUN /opt/venv/bin/pip install --no-cache-dir -r requirements-docker.txt


# Etapa 2: imagen final.
FROM python:3.12-slim

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --system --gid 10001 molaris \
    && useradd --system --uid 10001 --gid molaris --no-create-home --shell /usr/sbin/nologin molaris

COPY --from=dependencias /opt/venv /opt/venv

# El código es de root: la aplicación puede leerlo, pero no modificarlo.
WORKDIR /app
COPY app.py ./
COPY molaris ./molaris
COPY public ./public

USER 10001:10001
EXPOSE 8000

# urlopen falla, y el comando devuelve 1, si no hay respuesta o es un error HTTP.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/salud', timeout=3)"]

# Sin registro de accesos: las búsquedas llevan nombres y teléfonos de pacientes en la URL.
# Sin socket de control: gunicorn lo crearía en la carpeta personal, que este usuario no tiene.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--worker-tmp-dir", "/dev/shm", "--no-control-socket", "app:app"]

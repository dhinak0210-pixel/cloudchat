FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FLASK_ENV=production \
    APP_HOST=0.0.0.0 \
    APP_PORT=5000

WORKDIR /app

# Apply security patches to OS packages and create non-root user
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 cloudchat \
    && useradd --uid 10001 --gid cloudchat --create-home --shell /usr/sbin/nologin cloudchat

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=cloudchat:cloudchat app ./app
COPY --chown=cloudchat:cloudchat wsgi.py ./

USER cloudchat

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"5000\")}/health', timeout=3)" || exit 1

CMD ["sh", "-c", "exec gunicorn --worker-class gthread --workers 1 --threads 100 --bind 0.0.0.0:${PORT:-5000} --access-logfile - --error-logfile - wsgi:app"]

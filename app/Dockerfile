FROM python:3.14.11-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore --only-binary=:all: --require-hashes -r requirements.txt
COPY lampenladen_app ./lampenladen_app
RUN mkdir /data && chown 10001:10001 /data
VOLUME /data
USER 10001:10001
CMD ["sh", "-c", "python -m lampenladen_app.database init && exec gunicorn --bind 0.0.0.0:8000 --workers 2 --threads 4 --worker-tmp-dir /dev/shm --no-control-socket 'lampenladen_app:create_app()'"]

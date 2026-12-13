FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOME=/var/cache/talentsync

WORKDIR /app

# Runtime libraries used by the pinned PDF/OCR stack. OCR is configured with
# gpu=False and the existing faiss-cpu application pin remains unchanged.
RUN apt-get update \
    && apt-get install --no-install-recommends -y libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir --requirement requirements.txt

# .dockerignore excludes resume corpora, local uploads, secrets, and developer
# artifacts while retaining the jobs corpus, FAISS index and application code.
COPY . .

RUN groupadd --system --gid 10001 talentsync \
    && useradd --system --uid 10001 --gid talentsync --home-dir /var/cache/talentsync \
       --no-create-home --shell /usr/sbin/nologin talentsync \
    && mkdir -p /tmp/talentsync/uploads /var/lib/talentsync/storage \
       /var/log/talentsync /var/cache/talentsync /var/backups/talentsync \
    && chown -R talentsync:talentsync /tmp/talentsync /var/lib/talentsync \
       /var/log/talentsync /var/cache/talentsync /var/backups/talentsync \
    && chmod 0700 /var/lib/talentsync/storage /var/cache/talentsync \
       /var/backups/talentsync \
    && chmod 0750 /var/log/talentsync

USER 10001:10001
EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "172.30.50.2"]

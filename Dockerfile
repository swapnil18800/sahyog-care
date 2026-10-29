# One Compose build defines all application images; no host Python/Node/CLI needed.
FROM python:3.11-slim AS api
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY api/requirements.txt /srv/api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt
COPY api /srv/api
COPY scripts/app /srv/scripts/app
COPY docker /srv/docker
COPY data/synthetic/mvp1/v1.1/assets/prescriptions/rx-001.pdf /srv/data/synthetic/mvp1/v1.1/assets/prescriptions/rx-001.pdf
COPY data/synthetic/mvp1/v1.2/assets /srv/data/synthetic/mvp1/v1.2/assets
ENTRYPOINT ["python", "docker/runtime.py"]
CMD ["api"]

FROM node:22-bookworm-slim AS web
WORKDIR /srv/web
ENV NEXT_TELEMETRY_DISABLED=1
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
COPY docker/web-entrypoint.sh /usr/local/bin/sahyog-web
ENTRYPOINT ["sh", "/usr/local/bin/sahyog-web"]

FROM postgres:16-alpine AS database
COPY docker/db-entrypoint.sh /usr/local/bin/sahyog-db
COPY docker/db-init.sh /docker-entrypoint-initdb.d/010-sahyog.sh
ENTRYPOINT ["sh", "/usr/local/bin/sahyog-db"]
CMD ["postgres"]

FROM public.ecr.aws/supabase/gotrue:v2.197.0 AS auth
USER root
COPY docker/auth-entrypoint.sh /usr/local/bin/sahyog-auth
ENTRYPOINT ["sh", "/usr/local/bin/sahyog-auth"]

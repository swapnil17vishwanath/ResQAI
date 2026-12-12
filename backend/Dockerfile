FROM python:3.12-slim AS packages
WORKDIR /build
COPY production.lock .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r production.lock

FROM python:3.12-slim
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
RUN groupadd -g 10001 resqai && useradd -u 10001 -g resqai -M resqai
COPY --from=packages /opt/venv /opt/venv
COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
USER resqai
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]

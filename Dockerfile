FROM python:3.11-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shared shared
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001

FROM base AS selection
COPY selection selection

FROM base AS platform
COPY platform_storage platform_storage

FROM platform AS mailer
COPY mailer mailer

FROM platform AS core
COPY core core

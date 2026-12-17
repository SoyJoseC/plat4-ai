FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

RUN addgroup --system django && adduser --system --ingroup django django

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN python manage.py collectstatic --noinput && \
    mkdir -p /data && \
    chown -R django:django /app /data

ARG APP_VERSION=1.0.0
ENV APP_VERSION=${APP_VERSION}

USER django
EXPOSE 8080

ENTRYPOINT ["sh", "/app/docker-entrypoint.sh"]

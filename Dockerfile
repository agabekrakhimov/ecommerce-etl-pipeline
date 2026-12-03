# Unit-test image. Airflow, Postgres, and dbt stay in docker-compose.yml.
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt

COPY src/ src/
COPY tests/ tests/

CMD ["python", "-m", "pytest", "tests/", "-v"]

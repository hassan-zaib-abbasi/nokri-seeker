FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY pyproject.toml ./
COPY app ./app
COPY cli ./cli
RUN pip install .

COPY seeds ./seeds

RUN useradd --create-home appuser
USER appuser

CMD ["sh", "-c", "uvicorn --factory app.main:create_app --host 0.0.0.0 --port ${API_PORT}"]

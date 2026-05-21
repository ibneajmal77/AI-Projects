FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY configs ./configs

RUN pip install --upgrade pip && pip install .

EXPOSE 8000
CMD ["python", "-m", "fraud_detection.main"]

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.0 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY app ./app
RUN useradd --create-home scanner && mkdir /app/models && chown scanner:scanner /app/models
USER scanner
ENV PATH="/app/.venv/bin:$PATH" MODEL_PATH=/app/models/skill_classifier.joblib
EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]

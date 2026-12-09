# Keep this file to what a local run on another machine needs.
FROM python:3.13-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY scripts ./scripts

# Run as a normal user, not root. The SQLite file lives in /app/data, which that
# user owns (docker compose mounts a volume there).
RUN useradd --create-home library && mkdir /app/data && chown library /app/data
USER library
ENV DATABASE_URL=sqlite:////app/data/library.db

EXPOSE 8000

CMD ["uvicorn", "library_api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

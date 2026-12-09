# Keep this file to what a local run on another machine needs.
FROM python:3.13-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

CMD ["python", "-c", "import library_api; print(library_api.__version__)"]

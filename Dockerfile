FROM node:26.14.0-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM frontend-build AS frontend-test
# The check-list sync test compares the README with the headless check script.
COPY README.md /app/README.md
RUN npm test && touch /tmp/frontend-tests-passed

FROM python:3.15.2-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SERVE_FRONTEND=true
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app backend/app
COPY data data
COPY --from=frontend-build /app/frontend/dist frontend/dist
RUN useradd --create-home appuser
USER appuser
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
# One worker: the store is in memory, and each worker process would hold its own copy of it (D2).
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

FROM runtime AS test
USER root
# This copy makes "--target test" run the frontend tests too.
COPY --from=frontend-test /tmp/frontend-tests-passed /tmp/
COPY backend/requirements-dev.txt backend/pytest.ini /app/backend/
RUN pip install --no-cache-dir -r /app/backend/requirements-dev.txt
COPY backend/tests /app/backend/tests
USER appuser
RUN pytest -q -p no:cacheprovider

FROM runtime AS final

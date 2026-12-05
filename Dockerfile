FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements*.txt ./backend/
ARG ENABLE_SEMANTIC=0
RUN pip install --no-cache-dir -r backend/requirements.txt \
    && if [ "$ENABLE_SEMANTIC" = "1" ]; then \
        pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
        && pip install --no-cache-dir -r backend/requirements-semantic.txt; \
    fi
COPY backend/ ./backend/
COPY --from=frontend /build/dist ./frontend/dist
ENV PAPERRADAR_WEB_DIR=/app/frontend/dist PAPERRADAR_DATA_DIR=/app/data
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.14-slim
WORKDIR /workspace
COPY backend/cloud/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir -r /tmp/requirements.lock
COPY backend /workspace/backend
ENV PYTHONPATH=/workspace PREFECT_SERVER_ANALYTICS_ENABLED=false
CMD ["python", "-m", "backend.cloud.daily", "--config", "/run/deng/pipeline-config.json", "--serve"]

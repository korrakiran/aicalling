FROM python:3.12-slim
WORKDIR /service
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chmod=755 calling ./calling
USER 65534:65534
CMD ["uvicorn", "calling.app:app", "--host", "0.0.0.0", "--port", "8011", "--ws-max-size", "16384", "--no-access-log"]

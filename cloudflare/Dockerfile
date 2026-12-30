FROM --platform=linux/amd64 python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api api
COPY serve.py .
ENV LAYA_THREADS=1 PYTHONUNBUFFERED=1
USER nobody
CMD ["python", "serve.py"]

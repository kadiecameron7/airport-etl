FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY etl/ etl/
COPY tests/ tests/
COPY data/ data/
CMD ["python", "-m", "etl.pipeline"]

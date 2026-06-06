FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY dashboard /app/dashboard
COPY data /app/data

WORKDIR /app/dashboard

EXPOSE 8050

CMD ["python", "dashboard.py"]

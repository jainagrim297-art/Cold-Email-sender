FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
# Dashboard by default; override with:  docker run ... python -m src worker
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]

# Imagen única para todos los servicios Python de AulaSense IA
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY aulasense/ ./aulasense/
COPY .streamlit/ ./.streamlit/

VOLUME ["/data"]
EXPOSE 8501

# Por defecto levanta el dashboard; docker-compose sobrescribe el comando por servicio
CMD ["streamlit", "run", "aulasense/dashboard.py", "--server.port=8501", "--server.address=0.0.0.0"]

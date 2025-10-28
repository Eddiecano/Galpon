# Imagen base con soporte completo para OpenCV y Flask
FROM python:3.12-slim

# Directorio de trabajo dentro del contenedor
WORKDIR /app

# Instalar dependencias del sistema necesarias
RUN apt-get update && apt-get install -y \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    ffmpeg \
    git \
 && apt-get clean && rm -rf /var/lib/apt/lists/*

# Copiar los archivos necesarios del proyecto
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copiar TODO el código fuente
COPY . .

# Exponer el puerto de Flask
EXPOSE 5030

# Ejecutar la aplicación
CMD ["python", "main.py"]
# Используем легковесный образ Python 3.11
FROM python:3.11-slim

# Устанавливаем рабочую директорию внутри контейнера
WORKDIR /app

# Устанавливаем переменные окружения для корректной работы с кириллицей
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8

# Сначала копируем только requirements.txt для кеширования слоёв
COPY requirements.txt .

# Устанавливаем зависимости (этот слой закешируется, если requirements не менялся)
RUN pip install --no-cache-dir -r requirements.txt

# Копируем остальной код проекта
COPY . .

# Создаём директорию для базы данных (будет замаплена через volume)
RUN mkdir -p /app/data

# Указываем точку входа
CMD ["python", "bot.py"]

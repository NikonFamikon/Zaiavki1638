FROM python:3.11-slim

WORKDIR /app

# Копируем зависимости и ставим их (кэшируется отдельно от кода).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем остальной код.
COPY . .

# Запускаем бота.
CMD ["python", "bot.py"]

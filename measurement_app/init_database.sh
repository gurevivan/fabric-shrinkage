# measurement_app/init_database.sh
#!/bin/bash

echo "🚀 Инициализация базы данных системы контроля усадки..."

# Ждем пока база данных будет готова
sleep 5

# Выполняем SQL скрипт
PGPASSWORD=superset psql -h db -U superset -d postgres -f /app/init_db.sql

if [ $? -eq 0 ]; then
    echo "✅ База данных успешно инициализирована!"
else
    echo "❌ Ошибка при инициализации базы данных"
    exit 1
fi
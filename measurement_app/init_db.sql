-- measurement_app/init_db.sql
-- SQL для создания таблиц системы контроля усадки

-- Таблица типов тканей
CREATE TABLE IF NOT EXISTS fabric_types (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Таблица измерений усадки
CREATE TABLE IF NOT EXISTS shrinkage_measurements (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Основные данные
    batch_number VARCHAR(100) NOT NULL,
    fabric_type_id INTEGER REFERENCES fabric_types(id),
    part_rlo VARCHAR(10) NOT NULL,
    measurement_number INTEGER NOT NULL CHECK (measurement_number BETWEEN 1 AND 3),
    measurement_type VARCHAR(10) NOT NULL CHECK (measurement_type IN ('крой', 'метки')),
    measurement_date DATE NOT NULL,
    
    -- Измерения всего куска (см)
    whole_piece_length DECIMAL(10, 2) NOT NULL,
    whole_piece_width DECIMAL(10, 2) NOT NULL,
    
    -- Измерения квадратов (мм)
    square1_length DECIMAL(10, 2) NOT NULL,
    square1_width DECIMAL(10, 2) NOT NULL,
    square2_length DECIMAL(10, 2) NOT NULL,
    square2_width DECIMAL(10, 2) NOT NULL,
    square3_length DECIMAL(10, 2) NOT NULL,
    square3_width DECIMAL(10, 2) NOT NULL,
    
    -- Дополнительная информация
    operator_name VARCHAR(100),
    notes TEXT
);

-- Создаем индексы
CREATE INDEX IF NOT EXISTS idx_shrinkage_batch ON shrinkage_measurements(batch_number);
CREATE INDEX IF NOT EXISTS idx_shrinkage_date ON shrinkage_measurements(measurement_date);
CREATE INDEX IF NOT EXISTS idx_shrinkage_fabric ON shrinkage_measurements(fabric_type_id);
CREATE INDEX IF NOT EXISTS idx_shrinkage_part_rlo ON shrinkage_measurements(part_rlo);

-- Добавляем тестовые данные типов тканей
INSERT INTO fabric_types (name, description) VALUES
    ('Хлопок 100%', 'Натуральный хлопок'),
    ('Лен 100%', 'Натуральный лен'),
    ('Вискоза', 'Искусственное волокно'),
    ('Шелк', 'Натуральный шелк'),
    ('Шерсть', 'Натуральная шерсть'),
    ('Полиэстер', 'Синтетическое волокно'),
    ('Смесовая ткань', 'Смесь хлопка и полиэстера')
ON CONFLICT (name) DO NOTHING;
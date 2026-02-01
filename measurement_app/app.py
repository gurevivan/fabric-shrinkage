from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, validator
from datetime import datetime, date
from typing import Optional
import asyncpg
import os
from contextlib import asynccontextmanager

# Модели данных
class FabricType(BaseModel):
    id: int
    name: str
    description: Optional[str] = None

class ShrinkageMeasurementCreate(BaseModel):
    batch_number: str
    fabric_type_id: int
    part_rlo: str = Field(..., pattern='^(н|с|к)-[1-3]$')
    measurement_number: int = Field(..., ge=1, le=3)
    measurement_type: str = Field(..., pattern='^(крой|метки)$')
    measurement_date: date
    
    # Измерения всего куска (см)
    whole_piece_length: float
    whole_piece_width: float
    
    # Измерения квадратов (мм)
    square1_length: float
    square1_width: float
    square2_length: float
    square2_width: float
    square3_length: float
    square3_width: float
    
    # Дополнительно
    operator_name: Optional[str] = None
    notes: Optional[str] = None
    
    @validator('whole_piece_length', 'whole_piece_width')
    def validate_whole_piece_measurements(cls, v):
        if v <= 0 or v > 1000:
            raise ValueError('Измерение всего куска должно быть от 0.01 до 1000 см')
        return v
    
    @validator('square1_length', 'square1_width', 'square2_length', 'square2_width', 
                'square3_length', 'square3_width')
    def validate_square_measurements(cls, v):
        if v <= 0 or v > 500:
            raise ValueError('Измерение квадрата должно быть от 0.01 до 500 мм')
        return v

# Конфигурация БД
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "db"),
    "port": os.getenv("DB_PORT", "5432"),
    "user": os.getenv("DB_USER", "superset"),
    "password": os.getenv("DB_PASSWORD", "superset"),
    "database": os.getenv("DB_NAME", "postgres")
}

async def init_db():
    """Инициализация подключения к БД"""
    try:
        pool = await asyncpg.create_pool(**DB_CONFIG)
        print("✅ Подключение к БД успешно установлено")
        return pool
    except Exception as e:
        print(f"❌ Ошибка подключения к БД: {e}")
        raise

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = await init_db()
    yield
    await app.state.db.close()

app = FastAPI(
    title="Система контроля усадки ткани",
    description="Система для измерения и контроля усадки ткани с интерактивной схемой",
    version="1.0.0",
    lifespan=lifespan
)

templates = Jinja2Templates(directory="templates")

async def get_fabric_types():
    """Получение списка типов тканей"""
    try:
        async with app.state.db.acquire() as conn:
            fabrics = await conn.fetch("""
                SELECT id, name, description 
                FROM fabric_types 
                ORDER BY name
            """)
            return [dict(fab) for fab in fabrics]
    except Exception as e:
        print(f"Ошибка при получении типов тканей: {e}")
        return []

async def check_duplicate_measurement(batch_number: str, fabric_type_id: int, 
                                     part_rlo: str, measurement_number: int, 
                                     measurement_type: str):
    """Проверка на дублирование измерения"""
    try:
        async with app.state.db.acquire() as conn:
            exists = await conn.fetchval("""
                SELECT EXISTS (
                    SELECT 1 FROM shrinkage_measurements 
                    WHERE batch_number = $1 
                    AND fabric_type_id = $2 
                    AND part_rlo = $3 
                    AND measurement_number = $4 
                    AND measurement_type = $5
                )
            """, batch_number, fabric_type_id, part_rlo, measurement_number, measurement_type)
            
            if exists:
                # Получаем существующую запись для информации
                existing_record = await conn.fetchrow("""
                    SELECT id, measurement_date, created_at 
                    FROM shrinkage_measurements 
                    WHERE batch_number = $1 
                    AND fabric_type_id = $2 
                    AND part_rlo = $3 
                    AND measurement_number = $4 
                    AND measurement_type = $5
                    ORDER BY created_at DESC 
                    LIMIT 1
                """, batch_number, fabric_type_id, part_rlo, measurement_number, measurement_type)
                
                return {
                    "exists": True,
                    "record": dict(existing_record) if existing_record else None
                }
            
            return {"exists": False, "record": None}
            
    except Exception as e:
        print(f"Ошибка при проверке дубликата: {e}")
        return {"exists": False, "record": None}

async def save_measurement(data: dict):
    """Сохранение измерения в БД"""
    query = """
    INSERT INTO shrinkage_measurements (
        batch_number, fabric_type_id, part_rlo, measurement_number, 
        measurement_type, measurement_date, whole_piece_length, 
        whole_piece_width, square1_length, square1_width, 
        square2_length, square2_width, square3_length, square3_width,
        operator_name, notes
    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
    RETURNING id, created_at
    """
    
    try:
        async with app.state.db.acquire() as conn:
            result = await conn.fetchrow(
                query,
                data['batch_number'],
                data['fabric_type_id'],
                data['part_rlo'],
                data['measurement_number'],
                data['measurement_type'],
                data['measurement_date'],
                data['whole_piece_length'],
                data['whole_piece_width'],
                data['square1_length'],
                data['square1_width'],
                data['square2_length'],
                data['square2_width'],
                data['square3_length'],
                data['square3_width'],
                data.get('operator_name'),
                data.get('notes')
            )
            return dict(result) if result else None
    except Exception as e:
        print(f"Ошибка при сохранении измерения: {e}")
        raise

@app.get("/", response_class=HTMLResponse)
async def measurement_form(request: Request):
    """Главная страница с формой измерений"""
    try:
        fabrics = await get_fabric_types()
        today = date.today().isoformat()
        
        return templates.TemplateResponse("shrinkage_form.html", {
            "request": request,
            "fabrics": fabrics,
            "today": today
        })
    except Exception as e:
        print(f"Ошибка при загрузке формы: {e}")
        return templates.TemplateResponse("error.html", {
            "request": request,
            "error_message": f"Ошибка загрузки формы: {str(e)}"
        })

@app.post("/measurements/form/")
async def create_measurement_form(
    request: Request,
    batch_number: str = Form(...),
    fabric_type_id: int = Form(...),
    part_rlo: str = Form(...),
    measurement_number: int = Form(...),
    measurement_type: str = Form(...),
    measurement_date: str = Form(...),
    whole_piece_length: float = Form(...),
    whole_piece_width: float = Form(...),
    square1_length: float = Form(...),
    square1_width: float = Form(...),
    square2_length: float = Form(...),
    square2_width: float = Form(...),
    square3_length: float = Form(...),
    square3_width: float = Form(...),
    operator_name: Optional[str] = Form(None),
    notes: Optional[str] = Form(None)
):
    """Endpoint для формы HTML"""
    try:
        # Преобразуем дату
        measurement_date_obj = datetime.strptime(measurement_date, '%Y-%m-%d').date()
        
        # Проверяем на дубликат
        duplicate_check = await check_duplicate_measurement(
            batch_number=batch_number,
            fabric_type_id=fabric_type_id,
            part_rlo=part_rlo,
            measurement_number=measurement_number,
            measurement_type=measurement_type
        )
        
        if duplicate_check["exists"]:
            existing_record = duplicate_check["record"]
            error_msg = (
                f"⚠️ Такое измерение уже существует в базе!\n\n"
                f"Партия: {batch_number}\n"
                f"Часть рулона: {part_rlo}\n"
                f"Номер измерения: {measurement_number}\n"
                f"Тип измерения: {measurement_type}\n\n"
                f"Запись создана: {existing_record['created_at'].strftime('%d.%m.%Y %H:%M') if existing_record else 'неизвестно'}\n\n"
                f"Пожалуйста, измените одно из полей:\n"
                f"- Номер партии\n"
                f"- Часть рулона\n"
                f"- Номер измерения\n"
                f"- Тип измерения (Крой/Метки)"
            )
            
            fabrics = await get_fabric_types()
            today = date.today().isoformat()
            
            return templates.TemplateResponse("shrinkage_form.html", {
                "request": request,
                "fabrics": fabrics,
                "today": today,
                "error_message": error_msg,
                "form_data": {
                    "batch_number": batch_number,
                    "fabric_type_id": fabric_type_id,
                    "part_rlo": part_rlo,
                    "measurement_number": measurement_number,
                    "measurement_type": measurement_type,
                    "measurement_date": measurement_date,
                    "whole_piece_length": whole_piece_length,
                    "whole_piece_width": whole_piece_width,
                    "square1_length": square1_length,
                    "square1_width": square1_width,
                    "square2_length": square2_length,
                    "square2_width": square2_width,
                    "square3_length": square3_length,
                    "square3_width": square3_width,
                    "operator_name": operator_name,
                    "notes": notes
                }
            })
        
        # Создаем словарь с данными
        data = {
            'batch_number': batch_number,
            'fabric_type_id': fabric_type_id,
            'part_rlo': part_rlo,
            'measurement_number': measurement_number,
            'measurement_type': measurement_type,
            'measurement_date': measurement_date_obj,
            'whole_piece_length': whole_piece_length,
            'whole_piece_width': whole_piece_width,
            'square1_length': square1_length,
            'square1_width': square1_width,
            'square2_length': square2_length,
            'square2_width': square2_width,
            'square3_length': square3_length,
            'square3_width': square3_width,
            'operator_name': operator_name,
            'notes': notes
        }
        
        # Валидируем данные
        measurement = ShrinkageMeasurementCreate(**data)
        
        # Сохраняем в БД
        result = await save_measurement(measurement.dict())
        
        # Получаем обновленный список тканей
        fabrics = await get_fabric_types()
        today = date.today().isoformat()
        
        return templates.TemplateResponse("shrinkage_form.html", {
            "request": request,
            "fabrics": fabrics,
            "today": today,
            "success_message": f"✅ Измерения #{result['id']} успешно сохранены! Дата: {result['created_at'].strftime('%d.%m.%Y %H:%M')}"
        })
        
    except Exception as e:
        print(f"Ошибка при сохранении: {e}")
        fabrics = await get_fabric_types()
        today = date.today().isoformat()
        
        return templates.TemplateResponse("shrinkage_form.html", {
            "request": request,
            "fabrics": fabrics,
            "today": today,
            "error_message": f"❌ Ошибка: {str(e)}"
        })

@app.get("/api/fabrics/")
async def get_fabrics_api():
    """API для получения списка тканей"""
    fabrics = await get_fabric_types()
    return fabrics

@app.get("/measurements/", response_class=HTMLResponse)
async def view_measurements(request: Request):
    """Просмотр всех измерений"""
    try:
        async with app.state.db.acquire() as conn:
            # Получаем измерения с названиями тканей
            measurements = await conn.fetch("""
                SELECT 
                    sm.*,
                    ft.name as fabric_name
                FROM shrinkage_measurements sm
                LEFT JOIN fabric_types ft ON sm.fabric_type_id = ft.id
                ORDER BY sm.created_at DESC
                LIMIT 100
            """)
            
            # Получаем статистику
            stats = await conn.fetchrow("""
                SELECT 
                    COUNT(*) as total_measurements,
                    COUNT(DISTINCT batch_number) as unique_batches,
                    COUNT(DISTINCT fabric_type_id) as unique_fabrics,
                    MIN(measurement_date) as first_date,
                    MAX(measurement_date) as last_date
                FROM shrinkage_measurements
            """)
        
        return templates.TemplateResponse("view_measurements.html", {
            "request": request,
            "measurements": [dict(m) for m in measurements],
            "stats": dict(stats) if stats else {}
        })
        
    except Exception as e:
        print(f"Ошибка при загрузке измерений: {e}")
        return templates.TemplateResponse("error.html", {
            "request": request,
            "error_message": f"Ошибка загрузки измерений: {str(e)}"
        })

@app.get("/health")
async def health_check():
    """Проверка здоровья приложения"""
    try:
        async with app.state.db.acquire() as conn:
            db_status = await conn.fetchval("SELECT 1")
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
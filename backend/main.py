"""
FastAPI приложение для мультимодального анализа конкурентов.
Эндпоинты: /analyze_text, /analyze_image, /parsedemo, /health, /reports
           /analyze_text_and_save, /analyze_image_and_save, /parse_and_save
"""

import logging
import base64
from pathlib import Path
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config import ACTIVE_NICHE, get_active_profile, LOGS_DIR, SCREENSHOTS_DIR
from backend.services.openai_service import OpenAIService
from backend.services.parser_service import ParserService
from backend.services.report_service import (
    json_to_html_report,
    save_report,
    save_text_report,
    save_image_report,
    save_parse_report,
)

# ─────────────────────────────────────────────
# 📝 Логирование
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOGS_DIR / "app.log", encoding="utf-8", mode="w"),
    ],
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# 🚀 Приложение
# ─────────────────────────────────────────────
app = FastAPI(
    title="🎯 Система анализа конкурентов",
    description="Мультимодальная система анализа конкурентов с динамическими нишами. "
                "Поддерживает ниши: онлайн-курсы (ZeroCoder, Практикум, Skillbox) и SaaS для бухгалтерии.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    swagger_ui_parameters={
        "defaultModelsExpandDepth": -1,
        "displayRequestDuration": True,
    },
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Раздача статических файлов (frontend/)
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

# Сервисы
openai_service = OpenAIService()
parser_service = ParserService()


# ─────────────────────────────────────────────
# 📦 Request/Response модели
# ─────────────────────────────────────────────
class AnalyzeTextRequest(BaseModel):
    text: str = Field(..., description="Текст с сайта конкурента (описание, цены, отзывы)")
    temperature: Optional[float] = Field(0.3, description="Креативность AI (0.3 = строго, 0.8 = свободно)", ge=0, le=1)
    max_tokens: Optional[int] = Field(2048, description="Максимум токенов в ответе")


class AnalyzeImageRequest(BaseModel):
    image_url: str = Field(..., description="URL скриншота (base64 data URI или http)")
    prompt: Optional[str] = Field(None, description="Дополнительная инструкция для AI")
    temperature: Optional[float] = Field(0.3, description="Креативность AI", ge=0, le=1)
    max_tokens: Optional[int] = Field(2048, description="Максимум токенов в ответе")


class ParseDemoRequest(BaseModel):
    url: str = Field(..., description="URL сайта конкурента для парсинга")


class AnalyzeTextReportRequest(BaseModel):
    text: str = Field(..., description="Текст с сайта конкурента")
    competitor_name: str = Field("Конкурент", description="Имя конкурента для заголовка отчёта")
    save_to_file: bool = Field(True, description="Сохранить HTML-отчёт в reports/")


class AnalyzeTextAndSaveRequest(BaseModel):
    text: str = Field(..., description="Текст с сайта конкурента")
    competitor_name: str = Field("Конкурент", description="Имя конкурента")


class AnalyzeImageAndSaveRequest(BaseModel):
    image_url: str = Field(..., description="URL скриншота")
    competitor_name: str = Field("Конкурент", description="Имя конкурента")


class ParseAndSaveRequest(BaseModel):
    url: str = Field(..., description="URL сайта конкурента")
    competitor_name: str = Field("Конкурент", description="Имя конкурента")


class NicheInfo(BaseModel):
    active_niche: str
    niche_name: str
    custom_fields: dict
    prompt_additions: str


# ─────────────────────────────────────────────
# 🔌 Эндпоинты
# ─────────────────────────────────────────────
@app.get("/health", summary="Проверка работоспособности", tags=["Системные"])
def health_check():
    """Проверяет, что сервер работает и показывает активную нишу."""
    return {"status": "ok", "active_niche": ACTIVE_NICHE}


@app.get("/niche", response_model=NicheInfo, summary="Информация о нише", tags=["Системные"])
def get_niche_info():
    """Возвращает название активной ниши, кастомные поля и промпт."""
    profile = get_active_profile()
    return NicheInfo(
        active_niche=ACTIVE_NICHE,
        niche_name=profile["name"],
        custom_fields=profile["custom_fields"],
        prompt_additions=profile["prompt_additions"],
    )


@app.post("/analyze_text", summary="Анализ текста конкурента", tags=["Анализ"])
def analyze_text(request: AnalyzeTextRequest):
    """
    Отправьте текст с сайта конкурента (описание курсов, цены, отзывы).
    
    Система вернёт JSON-отчёт с полями:
    - strengths / weaknesses / insights
    - marketing_ethics_score (этичность маркетинга)
    - course_format_score (качество обучения)
    - employment_support (поддержка трудоустройства)
    """
    logger.info("POST /analyze_text: ниша=%s, длина=%d", ACTIVE_NICHE, len(request.text))
    try:
        result = openai_service.analyze_text(
            text=request.text,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )
        return {"status": "success", "niche": ACTIVE_NICHE, "data": result}
    except Exception as e:
        logger.error("Ошибка /analyze_text: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analyze_image", summary="Анализ скриншота", tags=["Анализ"])
def analyze_image(request: AnalyzeImageRequest):
    """
    Отправьте URL скриншота сайта конкурента (base64 data URI или http URL).
    
    AI проанализирует визуальное оформление, маркетинговые элементы и вернёт отчёт.
    """
    logger.info("POST /analyze_image: ниша=%s", ACTIVE_NICHE)
    try:
        result = openai_service.analyze_image(
            image_url=request.image_url,
            prompt=request.prompt,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )
        return {"status": "success", "niche": ACTIVE_NICHE, "data": result}
    except Exception as e:
        logger.error("Ошибка /analyze_image: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/parsedemo", summary="Парсинг сайта конкурента", tags=["Парсинг"])
def parse_demo(request: ParseDemoRequest):
    """
    Введите URL сайта конкурента.
    
    Система:
    1. Откроет сайт в браузере (headless)
    2. Сделает скриншот 1920x1080
    3. Извлечёт заголовок, h1, первый абзац
    4. Вернёт всё в JSON
    """
    logger.info("POST /parsedemo: url=%s", request.url)
    try:
        result = parser_service.parse_competitor(url=request.url)
        return {"status": "success", "data": result}
    except Exception as e:
        logger.error("Ошибка /parsedemo: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────
# 🎨 Эндпоинты для красивых отчётов
# ─────────────────────────────────────────────
@app.post("/analyze_text_report", summary="Анализ текста + HTML-отчёт", tags=["Отчёты"])
def analyze_text_report(request: AnalyzeTextReportRequest):
    """
    Анализирует текст и генерирует красивый HTML-отчёт.
    
    - `competitor_name`: имя конкурента для заголовка отчёта
    - `save_to_file`: сохранить отчёт в папку reports/
    """
    logger.info("POST /analyze_text_report: ниша=%s, конкурент=%s", ACTIVE_NICHE, request.competitor_name)
    
    try:
        # 1. Получаем анализ от AI
        result = openai_service.analyze_text(text=request.text)
        
        # 2. Генерируем HTML
        html_content = json_to_html_report(result, request.competitor_name)
        
        response = {
            "status": "success",
            "niche": ACTIVE_NICHE,
            "competitor": request.competitor_name,
            "data": result,
        }
        
        # 3. Сохраняем файл если нужно
        if request.save_to_file:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{request.competitor_name.replace(' ', '_')}_{timestamp}.html"
            file_path = save_report(html_content, filename)
            response["report_path"] = file_path
            response["message"] = f"Отчёт сохранён: {file_path}"
        
        # 4. Добавляем превью HTML (первые 300 символов)
        response["html_preview"] = html_content[:300] + "..."
        
        return response
        
    except Exception as e:
        logger.error("Ошибка /analyze_text_report: %s", str(e))
        raise HTTPException(status_code=500, detail=f"Не удалось сгенерировать отчёт: {str(e)}")


@app.get("/reports/{filename}", summary="Скачать отчёт", tags=["Отчёты"])
async def get_report(filename: str):
    """
    Возвращает сохранённый HTML-отчёт.
    Открой ссылку в браузере: http://localhost:8000/reports/ZeroCoder_20260414_120000.html
    """
    reports_dir = Path(__file__).resolve().parent.parent / "reports"
    file_path = reports_dir / filename

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Отчёт не найден")

    logger.info("GET /reports/%s: отдаём файл", filename)
    return FileResponse(
        path=file_path,
        media_type="text/html",
        filename=filename,
        headers={"Cache-Control": "no-cache"}
    )


# ─────────────────────────────────────────────
# 💾 Эндпоинты с автосохранением отчётов
# ─────────────────────────────────────────────
@app.post("/analyze_text_and_save", summary="Анализ текста + автосохранение отчёта", tags=["Отчёты"])
def analyze_text_and_save(request: AnalyzeTextAndSaveRequest):
    """
    Анализирует текст конкурента и автоматически сохраняет красивый HTML-отчёт.
    
    Возвращает путь к файлу и данные анализа.
    """
    logger.info("POST /analyze_text_and_save: конкурент=%s", request.competitor_name)
    
    try:
        # 1. Анализ от AI
        result = openai_service.analyze_text(text=request.text)
        
        # 2. Сохраняем отчёт
        report_path = save_text_report(result, request.text, request.competitor_name)
        
        # 3. Формируем ссылку на скачивание
        filename = Path(report_path).name
        download_url = f"/reports/{filename}"
        
        return {
            "status": "success",
            "niche": ACTIVE_NICHE,
            "competitor": request.competitor_name,
            "data": result,
            "report_path": report_path,
            "download_url": download_url,
        }
        
    except Exception as e:
        logger.error("Ошибка /analyze_text_and_save: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analyze_image_and_save", summary="Анализ изображения + автосохранение отчёта", tags=["Отчёты"])
def analyze_image_and_save(request: AnalyzeImageAndSaveRequest):
    """
    Анализирует скриншот конкурента и сохраняет HTML-отчёт.
    """
    logger.info("POST /analyze_image_and_save: конкурент=%s", request.competitor_name)
    
    try:
        # 1. Анализ от AI
        result = openai_service.analyze_image(image_url=request.image_url)
        
        # 2. Сохраняем отчёт (изображение может быть URL или base64)
        report_path = save_image_report(result, request.image_url, request.competitor_name)
        
        filename = Path(report_path).name
        download_url = f"/reports/{filename}"
        
        return {
            "status": "success",
            "niche": ACTIVE_NICHE,
            "competitor": request.competitor_name,
            "data": result,
            "report_path": report_path,
            "download_url": download_url,
        }
        
    except Exception as e:
        logger.error("Ошибка /analyze_image_and_save: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/parse_and_save", summary="Парсинг + анализ + автосохранение отчёта", tags=["Отчёты"])
def parse_and_save(request: ParseAndSaveRequest):
    """
    Парсит сайт конкурента, анализирует контент и сохраняет полный отчёт.
    """
    logger.info("POST /parse_and_save: url=%s, конкурент=%s", request.url, request.competitor_name)
    
    try:
        # 1. Парсинг сайта
        parse_result = parser_service.parse_competitor(url=request.url)
        
        # 2. Анализ распарсенного текста
        text_to_analyze = f"Title: {parse_result.get('title', '')}\nH1: {parse_result.get('h1', '')}\n{parse_result.get('first_paragraph', '')}"
        analysis = openai_service.analyze_text(text=text_to_analyze)
        
        # 3. Сохраняем отчёт со скриншотом
        screenshot_path = parse_result.get("screenshot_path", "")
        report_path = save_parse_report(analysis, request.url, screenshot_path, request.competitor_name)
        
        filename = Path(report_path).name
        download_url = f"/reports/{filename}"
        
        return {
            "status": "success",
            "niche": ACTIVE_NICHE,
            "competitor": request.competitor_name,
            "url": request.url,
            "parse_data": {
                "title": parse_result.get("title"),
                "h1": parse_result.get("h1"),
                "screenshot_path": screenshot_path,
            },
            "data": analysis,
            "report_path": report_path,
            "download_url": download_url,
        }
        
    except Exception as e:
        logger.error("Ошибка /parse_and_save: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────
# 🏠 Главная страница — редирект на UI
# ─────────────────────────────────────────────
@app.get("/", include_in_schema=False)
def home():
    """Редирект на веб-интерфейс."""
    return RedirectResponse(url="/static/simple_ui.html")

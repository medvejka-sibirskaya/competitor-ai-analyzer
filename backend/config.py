"""
Конфигурация мультимодальной системы анализа конкурентов.
Поддержка переключения ниш через ACTIVE_NICHE.
Все чувствительные ключи загружаются из .env через python-dotenv.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Загружаем .env из корня проекта
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# ─────────────────────────────────────────────
# 🔑 Чувствительные данные (только из .env)
# ─────────────────────────────────────────────
# OpenRouter конфигурация
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_API_BASE", "https://openrouter.ai/api/v1")
OPENAI_MODEL = os.getenv("OPENAI_GPT_MODEL", "gpt-4o-mini-2024-07-18")
# Модель для анализа изображений (поддерживает vision)
OPENAI_VISION_MODEL = os.getenv("OPENAI_VISION_MODEL", "openai/gpt-4o-mini")

# Режим демо (без API) — установите true для тестирования UI
MOCK_MODE = os.getenv("MOCK_MODE", "false").lower() == "true"

# Selenium настройки
SELENIUM_BROWSER = os.getenv("SELENIUM_BROWSER", "chrome")
SELENIUM_HEADLESS = os.getenv("SELENIUM_HEADLESS", "true").lower() == "true"

# ─────────────────────────────────────────────
# 🎯 Профили ниш
# ─────────────────────────────────────────────
NICHE_PROFILES = {
    "zero_coder": {
        "name": "Онлайн-курсы (ZeroCoder, Практикум, Skillbox)",
        "custom_fields": {
            "marketing_ethics_score": {
                "type": "float",
                "min": 0.0,
                "max": 10.0,
                "description": "Оценка этичности маркетинга (агрессивные обещания, давление на FOMO)",
            },
            "course_format_score": {
                "type": "float",
                "min": 0.0,
                "max": 10.0,
                "description": "Оценка формата обучения (вебинары, наставничество, практика)",
            },
            "employment_support": {
                "type": "float",
                "min": 0.0,
                "max": 10.0,
                "description": "Уровень поддержки трудоустройства (карьерный центр, стажировки)",
            },
        },
        "prompt_additions": (
            "Анализируй конкурентов в нише онлайн-курсов (ZeroCoder, Практикум, Skillbox). "
            "Обрати внимание на: агрессивный маркетинг, обещания быстрого заработка, "
            "давление на FOMO ('осталось 2 места'), качество образовательной программы, "
            "наличие наставничества и поддержки трудоустройства. "
            "Оцени этичность маркетинговых приёмов по шкале 0-10. "
            "Критикуй пустые обещания вроде 'гарантия трудоустройства' без реальных оснований."
        ),
    },
    "accounting_saas": {
        "name": "SaaS для бухгалтерии и автоматизации",
        "custom_fields": {
            "compliance_score": {
                "type": "float",
                "min": 0.0,
                "max": 10.0,
                "description": "Соответствие регуляторным требованиям (ФЗ, GDPR, 152-ФЗ)",
            },
            "integration_depth": {
                "type": "float",
                "min": 0.0,
                "max": 10.0,
                "description": "Глубина интеграций (1С, банк-клиент, ЭДО, CRM)",
            },
            "data_security_score": {
                "type": "float",
                "min": 0.0,
                "max": 10.0,
                "description": "Уровень безопасности данных (шифрование, бэкапы, аудит)",
            },
        },
        "prompt_additions": (
            "Анализируй конкурентов в нише SaaS для бухгалтерии и автоматизации. "
            "Обрати внимание на: соответствие законодательству (ФЗ, 152-ФЗ, GDPR), "
            "интеграции с 1С, банк-клиентами, ЭДО, уровень безопасности данных, "
            "масштабируемость тарифов. Оцени compliance по шкале 0-10."
        ),
    },
}

# ─────────────────────────────────────────────
# 🔄 Активная ниша (переключатель)
# ─────────────────────────────────────────────
ACTIVE_NICHE = os.getenv("ACTIVE_NICHE", "zero_coder")

# ─────────────────────────────────────────────
# 📝 Базовый промпт для анализа
# ─────────────────────────────────────────────
BASE_ANALYSIS_PROMPT = (
    "Ты — эксперт по конкурентному анализу. "
    "Проведи детальный анализ конкурента по предоставленным данным. "
    "Ответ должен быть в формате JSON со строгой структурой. "
    "Используй ТОЛЬКО следующие поля: strengths (массив строк), weaknesses (массив строк), "
    "insights (массив строк), target_audience_fit (строка), pricing_analysis (строка), "
    "unique_selling_proposition (строка), overall_score (число 0-10). "
    "НЕ создавай вложенные объекты — все поля должны быть на верхнем уровне JSON."
)

# ─────────────────────────────────────────────
# 📂 Пути
# ─────────────────────────────────────────────
SCREENSHOTS_DIR = Path(__file__).resolve().parent.parent / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)


def get_active_profile() -> dict:
    """Возвращает профиль активной ниши."""
    profile = NICHE_PROFILES.get(ACTIVE_NICHE)
    if not profile:
        raise ValueError(
            f"Ниша '{ACTIVE_NICHE}' не найдена. Доступные: {list(NICHE_PROFILES.keys())}"
        )
    return profile
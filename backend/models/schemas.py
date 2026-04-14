"""
Динамические Pydantic-схемы для мультимодального анализа конкурентов.
Функция build_dynamic_schema генерирует модель с кастомными полями из профиля ниши.
Совместимо с Pydantic v2.
"""

from __future__ import annotations
from functools import partial
from typing import Any, Dict, List, Optional, Type
from pydantic import BaseModel, Field, field_validator


# ─────────────────────────────────────────────
# 📦 Базовые поля (общие для всех ниш)
# ─────────────────────────────────────────────
class _BaseCompetitorAnalysis(BaseModel):
    """Базовая структура анализа конкурента."""

    strengths: List[str] = Field(
        default_factory=list,
        description="Сильные стороны конкурента",
    )
    weaknesses: List[str] = Field(
        default_factory=list,
        description="Слабые стороны конкурента",
    )
    insights: List[str] = Field(
        default_factory=list,
        description="Ключевые инсайты и рекомендации",
    )
    target_audience_fit: str = Field(
        default="",
        description="Насколько продукт соответствует целевой аудитории",
    )
    pricing_analysis: str = Field(
        default="",
        description="Анализ ценовой стратегии",
    )
    unique_selling_proposition: str = Field(
        default="",
        description="Уникальное торговое предложение (УТП)",
    )
    overall_score: float = Field(
        default=0.0,
        ge=0.0,
        le=10.0,
        description="Общая оценка конкурента (0-10)",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "strengths": ["Сильный бренд", "Хорошая поддержка"],
                    "weaknesses": ["Высокая цена"],
                    "insights": ["Стоит улучшить UX"],
                    "target_audience_fit": "Хорошо подходит для новичков",
                    "pricing_analysis": "Премиум-сегмент",
                    "unique_selling_proposition": "Первый на рынке с AI-наставником",
                    "overall_score": 7.5,
                }
            ]
        }
    }


# ─────────────────────────────────────────────
# 🔧 Функция динамического построения схемы
# ─────────────────────────────────────────────
def build_dynamic_schema(profile_fields: Dict[str, Dict[str, Any]]) -> Type[BaseModel]:
    """
    Создаёт динамическую Pydantic-модель с кастомными полями из профиля ниши.

    Args:
        profile_fields: dict вида {
            "marketing_ethics_score": {"type": "float", "min": 0.0, "max": 10.0, "description": "..."},
            ...
        }

    Returns:
        Тип (класс) динамической Pydantic-модели.
    """

    # Аннотации и дефолты для кастомных полей
    annotations: Dict[str, Any] = {}
    field_defaults: Dict[str, Any] = {}
    validators: Dict[str, Any] = {}

    type_map = {
        "float": float,
        "int": int,
        "str": str,
        "bool": bool,
    }

    for field_name, field_config in profile_fields.items():
        field_type = type_map.get(field_config.get("type", "float"), float)
        min_val = field_config.get("min", 0.0)
        max_val = field_config.get("max", 10.0)
        description = field_config.get("description", "")

        annotations[field_name] = field_type
        field_defaults[field_name] = Field(
            default=0.0 if field_type is float else (0 if field_type is int else ""),
            ge=min_val,
            le=max_val,
            description=description,
        )

        # Валидатор для проверки диапазона (Pydantic v2 style)
        # Используем partial для корректного захвата переменных в цикле
        validator_name = f"validate_{field_name}"

        def _make_range_validator(fname: str, lo: float, hi: float, v: Any) -> Any:
            if v is None:
                return v
            if v < lo or v > hi:
                raise ValueError(
                    f"{fname} должен быть от {lo} до {hi}, получено {v}"
                )
            return v

        validators[validator_name] = field_validator(field_name, mode="before")(
            partial(_make_range_validator, field_name, min_val, max_val)
        )

    # Создаём динамический класс
    DynamicModel = type(
        "CompetitorAnalysisDynamic",
        (_BaseCompetitorAnalysis,),
        {
            "__annotations__": annotations,
            **field_defaults,
            **validators,
        },
    )

    return DynamicModel


# ─────────────────────────────────────────────
# 🏭 Готовая схема для активной ниши (ленивая)
# ─────────────────────────────────────────────
def get_dynamic_schema() -> Type[BaseModel]:
    """Возвращает динамическую схему для текущей активной ниши."""
    from backend.config import get_active_profile

    profile = get_active_profile()
    return build_dynamic_schema(profile["custom_fields"])

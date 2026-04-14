"""
Сервис OpenAI для мультимодального анализа конкурентов.
Поддерживает динамические промпты и JSON-схемы на основе активной ниши.
"""

import json
import logging
from typing import Any, Dict, Optional, Type

from openai import OpenAI
from pydantic import BaseModel

from backend.config import (
    OPENROUTER_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
    OPENAI_VISION_MODEL,
    BASE_ANALYSIS_PROMPT,
    get_active_profile,
    ACTIVE_NICHE,
    MOCK_MODE,
)
from backend.models.schemas import build_dynamic_schema

# ─────────────────────────────────────────────
# 📝 Логирование
# ─────────────────────────────────────────────
logger = logging.getLogger(__name__)


class OpenAIService:
    """Сервис для работы с OpenAI API (или совместимым прокси)."""

    def __init__(self):
        self.client = OpenAI(
            api_key=OPENROUTER_API_KEY,
            base_url=OPENAI_BASE_URL,
        )
        self.model = OPENAI_MODEL
        self._profile: Optional[Dict[str, Any]] = None
        self._dynamic_schema: Optional[Type[BaseModel]] = None

    def _load_profile(self) -> None:
        """Загружает профиль активной ниши и динамическую схему."""
        if self._profile is None:
            self._profile = get_active_profile()
            self._dynamic_schema = build_dynamic_schema(
                self._profile["custom_fields"]
            )
            logger.info(
                "Загружен профиль ниши: %s (ACTIVE_NICHE=%s)",
                self._profile["name"],
                ACTIVE_NICHE,
            )

    def _build_system_prompt(self) -> str:
        """Формирует системный промпт с учётом активной ниши."""
        self._load_profile()
        additions = self._profile.get("prompt_additions", "")

        # Добавляем имена кастомных полей в промпт
        custom_field_names = list(self._profile.get("custom_fields", {}).keys())
        fields_instruction = ""
        if custom_field_names:
            fields_list = ", ".join(f"`{f}`" for f in custom_field_names)
            fields_instruction = (
                f"\n\nОБЯЗАТЕЛЬНО включи в ответ следующие дополнительные поля: {fields_list}. "
                f"Каждое поле — число от 0 до 10 с кратким обоснованием."
            )

        system_prompt = f"{BASE_ANALYSIS_PROMPT}\n\n{additions}{fields_instruction}"
        logger.debug("Системный промпт (длина: %d символов)", len(system_prompt))
        return system_prompt

    def analyze_text(
        self,
        text: str,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> Dict[str, Any]:
        """
        Анализирует текстовое описание конкурента.

        Args:
            text: Текст для анализа (контент сайта, описание и т.д.)
            temperature: Температура генерации
            max_tokens: Максимальное количество токенов в ответе

        Returns:
            Распарсенный JSON-ответ от модели
        """
        self._load_profile()
        logger.info(
            "analyze_text: длина текста=%d, модель=%s, ниша=%s, mock=%s",
            len(text),
            self.model,
            ACTIVE_NICHE,
            MOCK_MODE,
        )

        # Демо-режим без API
        if MOCK_MODE:
            logger.warning("MOCK_MODE: возвращаю демо-данные для '%s'", text[:50])
            return self._mock_response(text)

        system_prompt = self._build_system_prompt()

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Проведи анализ конкурента:\n\n{text}"},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            logger.info(
                "analyze_text: получен ответ, длина=%d символов",
                len(content) if content else 0,
            )
            logger.debug("Сырой ответ: %s", content)

            # Извлекаем JSON из markdown-блока (если есть)
            if content and "```" in content:
                import re
                match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", content, re.DOTALL)
                if match:
                    content = match.group(1)

            # Парсим JSON
            raw_result = json.loads(content)
            logger.debug("Распарсенный JSON: %s", raw_result)

            # Нормализуем: если модель вернула вложенную структуру, извлекаем данные
            normalized = self._normalize_response(raw_result)
            logger.debug("Нормализованный JSON: %s", normalized)

            # Валидируем через динамическую схему
            validated = self._dynamic_schema.model_validate(normalized)
            return validated.model_dump()

        except Exception as e:
            logger.error("analyze_text: ошибка — %s", str(e))
            raise

    def _normalize_response(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """
        Нормализует ответ модели к ожидаемой схеме.
        Если модель вернула вложенную структуру (competitor_analysis, analysis и т.д.),
        извлекает данные и мапит на базовые поля.
        """
        # Если уже плоская структура с нужными полями — возвращаем как есть
        expected_fields = {"strengths", "weaknesses", "insights", "target_audience_fit",
                          "pricing_analysis", "unique_selling_proposition", "overall_score"}
        if expected_fields.issubset(set(raw.keys())):
            return raw

        # Ищем вложенный объект
        nested = None
        for key in ["competitor_analysis", "analysis", "result", "data"]:
            if key in raw and isinstance(raw[key], dict):
                nested = raw[key]
                break

        if nested is None:
            # Если нет вложенного — используем raw
            nested = raw

        # Рекурсивно ищем нужные поля
        result = {}
        self._extract_fields(nested, result)

        # Добавляем кастомные поля из профиля
        if self._profile:
            for field_name in self._profile.get("custom_fields", {}).keys():
                if field_name not in result:
                    # Ищем в любом вложенном объекте
                    result[field_name] = self._find_field_in_nested(nested, field_name)

        return result

    def _extract_fields(self, source: Dict, target: Dict) -> None:
        """Рекурсивно извлекает поля из вложенной структуры."""
        for key, value in source.items():
            if key in ("strengths", "weaknesses", "insights"):
                if isinstance(value, list):
                    target[key] = value
            elif key in ("target_audience_fit", "pricing_analysis", "unique_selling_proposition"):
                if isinstance(value, str):
                    target[key] = value
            elif key == "overall_score":
                if isinstance(value, (int, float)):
                    target[key] = float(value)
            elif isinstance(value, dict):
                # Рекурсивно ищем вложенные
                self._extract_fields(value, target)

    def _find_field_in_nested(self, data: Dict, field_name: str) -> float:
        """Ищет числовое поле по имени в любой глубине вложенности."""
        if field_name in data:
            val = data[field_name]
            if isinstance(val, (int, float)):
                return float(val)
        for key, value in data.items():
            if isinstance(value, dict):
                result = self._find_field_in_nested(value, field_name)
                if result > 0:
                    return result
        return 0.0

    def analyze_image(
        self,
        image_url: str,
        prompt: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> Dict[str, Any]:
        """
        Анализирует скриншот сайта конкурента (мультимодальный анализ).

        Args:
            image_url: URL изображения (base64 data URI или http URL)
            prompt: Дополнительный пользовательский промпт (опционально)
            temperature: Температура генерации
            max_tokens: Максимальное количество токенов в ответе

        Returns:
            Распарсенный JSON-ответ от модели
        """
        self._load_profile()
        # Для изображений используем vision-модель
        vision_model = OPENAI_VISION_MODEL if OPENAI_VISION_MODEL else self.model
        logger.info(
            "analyze_image: модель=%s (vision=%s), ниша=%s",
            self.model,
            vision_model,
            ACTIVE_NICHE,
        )

        system_prompt = self._build_system_prompt()
        user_prompt = prompt or "Проанализируй скриншот сайта конкурента."

        try:
            response = self.client.chat.completions.create(
                model=vision_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": image_url, "detail": "high"},
                            },
                        ],
                    },
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            logger.info(
                "analyze_image: получен ответ, длина=%d символов",
                len(content) if content else 0,
            )

            result = json.loads(content)
            validated = self._dynamic_schema.model_validate(result)
            return validated.model_dump()

        except Exception as e:
            logger.error("analyze_image: ошибка — %s", str(e))
            raise

    def _mock_response(self, text: str = "") -> dict:
        """Возвращает демо-данные, адаптированные под входной текст."""
        # Определяем ключевые слова для вариации
        text_lower = text.lower()
        is_yandex = any(w in text_lower for w in ["яндекс", "практикум", "yandex"])
        is_skillbox = "skillbox" in text_lower or "скиллбокс" in text_lower
        is_hexlet = "hexlet" in text_lower or "хекслет" in text_lower
        is_zerocoder = "zerocoder" in text_lower or "зерокодер" in text_lower or "zero coder" in text_lower
        
        if is_hexlet:
            return {
                "strengths": [
                    "Практический подход — код с первого урока",
                    "Наставники-практики из реальных компаний",
                    "Открытый контент — можно оценить качество до покупки",
                ],
                "weaknesses": [
                    "Узкая специализация — только программирование",
                    "Нет такой же мощной поддержки трудоустройства как у крупных",
                    "Меньше маркетингового бюджета — менее известный бренд",
                ],
                "insights": [
                    "Отличное соотношение цены и качества обучения",
                    "Подходит для тех, кто хочет именно кодить, а не смотреть видео",
                    "Сообщество выпускников — ценный нетворкинг ресурс",
                ],
                "target_audience_fit": "Для тех, кто хочет серьёзно учиться программированию",
                "pricing_analysis": "Доступный средний сегмент, прозрачное ценообразование",
                "unique_selling_proposition": "Обучение через практику с реальными проектами на GitHub",
                "overall_score": 6.5,
                "marketing_ethics_score": 7.5,
                "course_format_score": 8.0,
                "employment_support": 5.5,
            }
        elif is_zerocoder:
            return {
                "strengths": [
                    "Сильный бренд на рынке онлайн-образования",
                    "Наставники из топ-компаний (Яндекс, Сбер, Тинькофф)",
                    "Бесплатный вебинар для привлечения лидов",
                ],
                "weaknesses": [
                    "Гарантия трудоустройства без реальных оснований",
                    "Давление на FOMO (осталось 3 места)",
                    "Завышенные обещания по зарплате через 3 месяца",
                ],
                "insights": [
                    "Стоит проверить реальные отзывы выпускников",
                    "Программа может быть поверхностной для новичков",
                    "FOMO-маркетинг снижает доверие к бренду",
                ],
                "target_audience_fit": "Подходит для новичков, желающих войти в IT",
                "pricing_analysis": "Средний сегмент, есть рассрочка и скидки",
                "unique_selling_proposition": "Наставники из реальных IT-компаний с опытом",
                "overall_score": 5.5,
                "marketing_ethics_score": 3.0,
                "course_format_score": 6.5,
                "employment_support": 4.0,
            }
        elif is_yandex:
            return {
                "strengths": [
                    "Бренд Яндекса — доверие и узнаваемость",
                    "Практико-ориентированная программа с реальными проектами",
                    "Помощь в трудоустройстве через партнёрскую сеть",
                ],
                "weaknesses": [
                    "Высокая стоимость обучения",
                    "Интенсивный темп — не для всех подходит",
                    "Жёсткие дедлайны и нагрузка на студентов",
                ],
                "insights": [
                    "Программа подходит для мотивированных студентов",
                    "Стоит обратить внимание на менторскую поддержку",
                    "Рыночная цена оправдана качеством контента",
                ],
                "target_audience_fit": "Для целеустремлённых, готовых к интенсивному обучению",
                "pricing_analysis": "Премиум-сегмент, есть рассрочка на 24 месяца",
                "unique_selling_proposition": "Обучение от практиков Яндекса с реальными кейсами",
                "overall_score": 7.0,
                "marketing_ethics_score": 6.5,
                "course_format_score": 8.0,
                "employment_support": 7.5,
            }
        elif is_skillbox:
            return {
                "strengths": [
                    "Огромная библиотека курсов по разным направлениям",
                    "Гибкий график обучения — учись в своём темпе",
                    "Частые акции и скидки делают обучение доступным",
                ],
                "weaknesses": [
                    "Качество курсов варьируется от автора к автору",
                    "Минимум персональной обратной связи",
                    "Агрессивный маркетинг с постоянными рассылками",
                ],
                "insights": [
                    "Хороший выбор для самостоятельного обучения",
                    "Стоит внимательно выбирать курс по отзывам",
                    "Подписка даёт доступ ко всем курсам — это плюс",
                ],
                "target_audience_fit": "Для самостоятельных learners, которым важна гибкость",
                "pricing_analysis": "Подписочная модель, выгодно при длительном обучении",
                "unique_selling_proposition": "Единая подписка на 600+ курсов",
                "overall_score": 5.0,
                "marketing_ethics_score": 4.0,
                "course_format_score": 5.5,
                "employment_support": 3.5,
            }
        else:
            # ZeroCoder / общий
            return {
                "strengths": [
                    "Сильный бренд на рынке онлайн-образования",
                    "Наставники из топ-компаний (Яндекс, Сбер, Тинькофф)",
                    "Бесплатный вебинар для привлечения лидов",
                ],
                "weaknesses": [
                    "Гарантия трудоустройства без реальных оснований",
                    "Давление на FOMO (осталось 3 места)",
                    "Завышенные обещания по зарплате через 3 месяца",
                ],
                "insights": [
                    "Стоит проверить реальные отзывы выпускников",
                    "Программа может быть поверхностной для новичков",
                    "FOMO-маркетинг снижает доверие к бренду",
                ],
                "target_audience_fit": "Подходит для новичков, желающих войти в IT",
                "pricing_analysis": "Средний сегмент, есть рассрочка и скидки",
                "unique_selling_proposition": "Наставники из реальных IT-компаний с опытом",
                "overall_score": 5.5,
                "marketing_ethics_score": 3.0,
                "course_format_score": 6.5,
                "employment_support": 4.0,
            }

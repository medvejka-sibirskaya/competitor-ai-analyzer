# 🎯 Мультимодальная система анализа конкурентов

> **Ниша:** Агрессивный маркетинг онлайн-курсов (ZeroCoder, Практикум, Skillbox)

Система автоматического анализа сайтов конкурентов с использованием AI (OpenRouter + GPT-4o), Selenium-парсинга и динамических JSON-схем. Поддерживает переключение ниш через одну переменную в конфиге.

---

## 🛠️ Стек и архитектура

| Компонент | Технология |
|-----------|------------|
| **Backend** | FastAPI + Uvicorn |
| **AI/ML** | OpenRouter (GPT-4o-mini, Qwen, и др.) |
| **Парсинг** | Selenium (Chrome headless) |
| **Валидация** | Pydantic v2 (динамические схемы) |
| **Desktop** | PyQt6 (опционально) |
| **Конфигурация** | python-dotenv + `.env` |

### Архитектура

```
┌─────────────────────────────────────────────────┐
│                  Desktop (PyQt6)                 │
└──────────────────────┬──────────────────────────┘
                       │ HTTP
┌──────────────────────▼──────────────────────────┐
│               FastAPI Backend                    │
│  ┌─────────────┐  ┌──────────────────────────┐  │
│  │ ParserService│  │    OpenAIService         │  │
│  │ (Selenium)   │──│ (GPT-4o + dynamic schema)│  │
│  └─────────────┘  └──────────────────────────┘  │
│                       │                          │
│  ┌────────────────────┴───────────────────────┐  │
│  │              Config (ниши)                  │  │
│  │  zero_coder │ accounting_saas               │  │
│  └────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
```

---

## 📊 Метрики оценки

### Базовые поля (все ниши)

| Поле | Тип | Описание |
|------|-----|----------|
| `strengths` | `List[str]` | Сильные стороны конкурента |
| `weaknesses` | `List[str]` | Слабые стороны конкурента |
| `insights` | `List[str]` | Ключевые инсайты и рекомендации |
| `target_audience_fit` | `str` | Соответствие целевой аудитории |
| `pricing_analysis` | `str` | Анализ ценовой стратегии |
| `unique_selling_proposition` | `str` | Уникальное торговое предложение |
| `overall_score` | `float (0-10)` | Общая оценка конкурента |

### Кастомные поля — Онлайн-курсы (`zero_coder`)

| Поле | Тип | Описание |
|------|-----|----------|
| `marketing_ethics_score` | `float (0-10)` | Этичность маркетинга (FOMO, агрессивные обещания) |
| `course_format_score` | `float (0-10)` | Качество формата обучения |
| `employment_support` | `float (0-10)` | Поддержка трудоустройства |

### Кастомные поля — SaaS бухгалтерия (`accounting_saas`)

| Поле | Тип | Описание |
|------|-----|----------|
| `compliance_score` | `float (0-10)` | Соответствие регуляторным требованиям |
| `integration_depth` | `float (0-10)` | Глубина интеграций (1С, ЭДО, CRM) |
| `data_security_score` | `float (0-10)` | Уровень безопасности данных |

---

## 🚀 Запуск

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Настройка `.env`

Скопируйте `.env.example` в `.env` и заполните ключи:

```bash
cp .env.example .env
```

```env
OPENROUTER_API_KEY=sk-or-v1-your-key-here
OPENAI_API_BASE=https://openrouter.ai/api/v1
OPENAI_GPT_MODEL=gpt-4o-mini-2024-07-18
ACTIVE_NICHE=zero_coder
SELENIUM_BROWSER=chrome
SELENIUM_HEADLESS=true
```

### 3. Запуск сервера

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Тестирование

Откройте `http://localhost:8000/docs` для Swagger UI.

**Демо-эндпоинт парсинга:**

```bash
curl -X POST "http://localhost:8000/parsedemo" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://zerocoder.ru"}'
```

**Анализ текста:**

```bash
curl -X POST "http://localhost:8000/analyze_text" \
  -H "Content-Type: application/json" \
  -d '{"text": "Описание конкурента..."}'
```

---

## 🔒 Безопасность данных и академическая честность

- **`.env` НЕ попадает в репозиторий** — все чувствительные ключи хранятся только локально
- **Логи** записываются в `logs/` (игнорируются через `.gitignore`)
- **Скриншоты** сохраняются в `screenshots/` (опционально игнорируются)
- Система предназначена для **образовательных и исследовательских целей**
- Данные парсятся из **общедоступных источников** (открытые сайты конкурентов)
- Результаты анализа — **субъективная оценка AI-модели**, а не абсолютная истина

---

## 📸 Скриншоты интерфейса

### Swagger UI — эндпоинты API

![Swagger UI](docs/screenshots/swagger_ui.png)
*Интерфейс Swagger UI с доступными эндпоинтами*

### Результат анализа конкурента

![Analysis Result](docs/screenshots/analysis_result.png)
*Пример JSON-ответа с динамическими полями ниши*

### Desktop-приложение (PyQt6)

![Desktop App](docs/screenshots/desktop_app.png)
*Десктопный интерфейс для запуска анализа*

---

## 📁 Структура проекта

```
├── backend/
│   ├── __init__.py
│   ├── config.py              # Конфигурация, профили ниш
│   ├── main.py                # FastAPI приложение и эндпоинты
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py         # Динамические Pydantic-схемы
│   └── services/
│       ├── __init__.py
│       ├── openai_service.py  # AI-анализ через GPT-4o
│       └── parser_service.py  # Selenium-парсинг сайтов
├── desktop/                   # PyQt6 приложение (опционально)
├── screenshots/               # Скриншоты сайтов
├── logs/                      # Логи работы
├── .env.example               # Шаблон переменных окружения
├── .gitignore
├── requirements.txt
├── build.py                   # Сборка desktop-приложения
└── README.md
```

---

## 🔄 Переключение ниш

Для смены ниши измените одну переменную в `.env`:

```env
ACTIVE_NICHE=accounting_saas  # или zero_coder
```

Перезапустите сервер — все промпты, JSON-схемы и валидаторы обновятся автоматически.

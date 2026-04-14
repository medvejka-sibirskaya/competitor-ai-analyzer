"""
Сервис генерации и сохранения HTML-отчётов для анализа конкурентов.
Поддерживает 3 типа отчётов: текст, изображение, парсинг сайта.
Все отчёты сохраняются в папку reports/ с тёмной темой.
"""

import logging
import base64
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# Папка для отчётов (создаётся автоматически)
REPORTS_DIR = Path(__file__).resolve().parent.parent.parent / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# ─────────────────────────────────────────────
# 🎨 CSS-стили для всех отчётов (тёмная тема)
# ─────────────────────────────────────────────
REPORT_CSS = """
:root {
    --bg: #0f172a; --card: #1e293b; --text: #f8fafc; --muted: #94a3b8;
    --accent: #06b6d4; --accent-glow: rgba(6, 182, 212, 0.2);
    --green: #10b981; --yellow: #f59e0b; --red: #ef4444; --purple: #8b5cf6;
}
* { box-sizing: border-box; }
body {
    font-family: system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text); margin: 0; padding: 40px 20px;
}
.container {
    max-width: 900px; margin: 0 auto; background: var(--card);
    padding: 32px; border-radius: 16px; box-shadow: 0 8px 32px rgba(0,0,0,0.4);
}
h1 { text-align: center; color: var(--accent); margin-bottom: 8px; }
.subtitle { text-align: center; color: var(--muted); margin-bottom: 32px; font-size: 0.95rem; }
.section {
    background: rgba(15, 23, 42, 0.6); padding: 20px; border-radius: 12px;
    margin: 20px 0; border-left: 4px solid var(--accent);
}
.section h3 { color: var(--accent); margin: 0 0 12px 0; font-size: 1.1rem; }
ul { list-style: none; padding: 0; }
li { padding: 8px 0; border-bottom: 1px solid rgba(148,163,184,0.15); }
li:last-child { border-bottom: none; }
li::before { content: "▹ "; color: var(--accent); }
.score-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin: 24px 0; }
.score-card {
    background: rgba(15, 23, 42, 0.8); padding: 16px; border-radius: 10px;
    text-align: center; transition: transform 0.2s;
}
.score-card:hover { transform: translateY(-2px); }
.score-val { font-size: 2rem; font-weight: 700; color: var(--accent); }
.score-label { color: var(--muted); font-size: 0.85rem; margin-top: 4px; }
.bar { height: 8px; background: #0f172a; border-radius: 4px; margin-top: 8px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 4px; transition: width 0.5s ease; }
.summary { background: linear-gradient(135deg, rgba(6,182,212,0.1), rgba(139,92,246,0.1)); border-left-color: var(--purple); }
.summary h3 { color: #a78bfa; }
.source-data { background: rgba(15, 23, 42, 0.4); padding: 16px; border-radius: 8px; margin: 16px 0; font-size: 0.9rem; }
.source-data pre { white-space: pre-wrap; word-break: break-word; color: var(--muted); }
.screenshot-img { max-width: 100%; border-radius: 8px; margin: 16px 0; box-shadow: 0 4px 16px rgba(0,0,0,0.3); }
.footer { text-align: center; margin-top: 40px; color: var(--muted); font-size: 0.85rem; }
.badge {
    display: inline-block; padding: 4px 12px; border-radius: 20px;
    font-size: 0.8rem; font-weight: 600; margin: 4px;
}
.badge-text { background: rgba(6,182,212,0.2); color: var(--accent); }
.badge-image { background: rgba(139,92,246,0.2); color: var(--purple); }
.badge-parse { background: rgba(16,185,129,0.2); color: var(--green); }
"""


def _html_header(competitor_name: str, report_type: str, source_info: str = "") -> str:
    """Генерирует шапку HTML-отчёта."""
    report_date = datetime.now().strftime("%d.%m.%Y %H:%M")
    badge_class = {"text": "badge-text", "image": "badge-image", "parse": "badge-parse"}.get(report_type, "badge-text")
    badge_label = {"text": "📝 Текст", "image": "🖼️ Изображение", "parse": "🌐 Парсинг"}.get(report_type, "Анализ")

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Отчёт: {competitor_name}</title>
    <style>{REPORT_CSS}</style>
</head>
<body>
    <div class="container">
        <h1>📊 {competitor_name}</h1>
        <div class="subtitle">
            <span class="badge {badge_class}">{badge_label}</span>
            • Отчёт от {report_date}
            {source_info}
        </div>
    """


def _html_scores(json_data: Dict[str, Any]) -> str:
    """Генерирует блок с оценками."""
    scores = {
        "marketing_ethics_score": "🛡️ Этичность маркетинга",
        "course_format_score": "📚 Качество формата",
        "employment_support": "💼 Поддержка трудоустройства",
        "compliance_score": "📋 Compliance",
        "integration_depth": "🔗 Глубина интеграций",
        "data_security_score": "🔒 Безопасность данных",
        "overall_score": "🎯 Общая оценка",
    }

    html = '<div class="score-grid">'
    for key, label in scores.items():
        if key in json_data:
            val = json_data[key]
            if isinstance(val, (int, float)):
                pct = max(0, min(100, (val / 10) * 100))
                color = "#10b981" if val >= 7 else ("#f59e0b" if val >= 4 else "#ef4444")
                html += f"""
                <div class="score-card">
                    <div class="score-val">{val:.1f}</div>
                    <div class="score-label">{label}</div>
                    <div class="bar"><div class="bar-fill" style="width:{pct}%; background:{color}"></div></div>
                </div>"""
    html += '</div>'
    return html


def _html_text_blocks(json_data: Dict[str, Any]) -> str:
    """Генерирует текстовые блоки отчёта."""
    blocks = {
        "strengths": ("✅ Сильные стороны", True),
        "weaknesses": ("⚠️ Слабые стороны", True),
        "insights": ("💡 Инсайты и рекомендации", True),
        "target_audience_fit": ("👥 Целевая аудитория", False),
        "pricing_analysis": ("💰 Ценообразование", False),
        "unique_selling_proposition": ("🎯 Уникальное торговое предложение", False),
    }

    html = ""
    for key, (title, is_list) in blocks.items():
        if key in json_data and json_data[key]:
            html += f'<div class="section"><h3>{title}</h3>'
            if is_list and isinstance(json_data[key], list):
                html += "<ul>" + "".join(f"<li>{item}</li>" for item in json_data[key]) + "</ul>"
            else:
                html += f"<p>{json_data[key]}</p>"
            html += "</div>"
    return html


def _html_footer() -> str:
    """Генерирует подвал HTML-отчёта."""
    return """
        <div class="footer">Система анализа конкурентов • FastAPI + OpenRouter (GPT-4o)</div>
    </div>
</body>
</html>"""


# ─────────────────────────────────────────────
# 📝 Функции сохранения отчётов
# ─────────────────────────────────────────────
def save_text_report(analysis: dict, text: str, competitor_name: str = "Конкурент") -> str:
    """
    Сохраняет HTML-отчёт по анализу текста.

    Args:
        analysis: Результат анализа от AI (dict)
        text: Исходный текст для анализа
        competitor_name: Имя конкурента

    Returns:
        Путь к сохранённому файлу
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"text_report_{competitor_name.replace(' ', '_')}_{timestamp}.html"

    # Обрезаем текст если слишком длинный
    text_preview = text[:500] + ("..." if len(text) > 500 else "")

    html = _html_header(competitor_name, "text", f"• Источник: текст ({len(text)} символов)")
    html += _html_scores(analysis)
    html += _html_text_blocks(analysis)

    # Исходный текст
    html += f"""
    <div class="section">
        <h3>📄 Исходный текст</h3>
        <div class="source-data"><pre>{text_preview}</pre></div>
    </div>
    """

    html += _html_footer()
    return _save_html(html, filename)


def save_image_report(analysis: dict, image_path: str, competitor_name: str = "Конкурент") -> str:
    """
    Сохраняет HTML-отчёт по анализу изображения.

    Args:
        analysis: Результат анализа от AI (dict)
        image_path: Путь к изображению
        competitor_name: Имя конкурента

    Returns:
        Путь к сохранённому файлу
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"image_report_{competitor_name.replace(' ', '_')}_{timestamp}.html"

    # Кодируем изображение в base64 для встраивания
    image_html = ""
    try:
        img_path = Path(image_path)
        if img_path.exists():
            with open(img_path, "rb") as f:
                img_data = base64.b64encode(f.read()).decode()
            ext = img_path.suffix.lstrip(".") or "png"
            image_html = f'<img src="data:image/{ext};base64,{img_data}" class="screenshot-img" alt="Скриншот">'
    except Exception as e:
        logger.warning("Не удалось встроить изображение: %s", e)
        image_html = f'<p class="source-data">Изображение: {image_path}</p>'

    html = _html_header(competitor_name, "image", f"• Источник: изображение")
    html += image_html
    html += _html_scores(analysis)
    html += _html_text_blocks(analysis)
    html += _html_footer()

    return _save_html(html, filename)


def save_parse_report(analysis: dict, url: str, screenshot_path: str, competitor_name: str = "Конкурент") -> str:
    """
    Сохраняет HTML-отчёт по парсингу сайта.

    Args:
        analysis: Результат анализа от AI (dict)
        url: URL сайта
        screenshot_path: Путь к скриншоту
        competitor_name: Имя конкурента

    Returns:
        Путь к сохранённому файлу
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"parse_report_{competitor_name.replace(' ', '_')}_{timestamp}.html"

    # Скриншот
    screenshot_html = ""
    try:
        ss_path = Path(screenshot_path)
        if ss_path.exists():
            with open(ss_path, "rb") as f:
                ss_data = base64.b64encode(f.read()).decode()
            screenshot_html = f'<img src="data:image/png;base64,{ss_data}" class="screenshot-img" alt="Скриншот сайта">'
    except Exception as e:
        logger.warning("Не удалось встроить скриншот: %s", e)

    # Данные парсинга
    parse_info = ""
    if analysis.get("title"):
        parse_info += f"<p><strong>Title:</strong> {analysis['title']}</p>"
    if analysis.get("h1"):
        parse_info += f"<p><strong>H1:</strong> {analysis['h1']}</p>"
    if analysis.get("first_paragraph"):
        parse_info += f"<p><strong>Первый абзац:</strong> {analysis['first_paragraph'][:300]}</p>"

    html = _html_header(competitor_name, "parse", f"• URL: {url}")
    html += screenshot_html

    if parse_info:
        html += f'<div class="section"><h3>🌐 Данные парсинга</h3>{parse_info}</div>'

    html += _html_scores(analysis)
    html += _html_text_blocks(analysis)
    html += _html_footer()

    return _save_html(html, filename)


def _save_html(html_content: str, filename: str) -> str:
    """Сохраняет HTML-контент в файл."""
    file_path = REPORTS_DIR / filename
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    logger.info("Отчёт сохранён: %s", file_path)
    return str(file_path)


# ─────────────────────────────────────────────
# 🔄 Обратная совместимость
# ─────────────────────────────────────────────
def json_to_html_report(json_data: Dict[str, Any], competitor_name: str = "Конкурент") -> str:
    """Генерирует HTML-отчёт (обратная совместимость)."""
    html = _html_header(competitor_name, "text")
    html += _html_scores(json_data)
    html += _html_text_blocks(json_data)
    html += _html_footer()
    return html


def save_report(html_content: str, filename: str = "report.html") -> str:
    """Сохраняет HTML-отчёт (обратная совместимость)."""
    return _save_html(html_content, filename)

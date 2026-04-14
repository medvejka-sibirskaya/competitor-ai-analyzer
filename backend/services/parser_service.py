"""
Сервис парсинга сайтов конкурентов через Selenium.
Headless-режим, WebDriverWait, скриншоты, извлечение контента.
"""

import logging
import os
from pathlib import Path
from typing import Dict, Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    WebDriverException,
    NoSuchElementException,
)

from backend.config import SCREENSHOTS_DIR, SELENIUM_HEADLESS

# ─────────────────────────────────────────────
# 📝 Логирование
# ─────────────────────────────────────────────
logger = logging.getLogger(__name__)

# Таймауты
PAGE_LOAD_TIMEOUT = 30  # секунд
WAIT_TIMEOUT = 15  # секунд для WebDriverWait
SCREENSHOT_WIDTH = 1920
SCREENSHOT_HEIGHT = 1080


class ParserService:
    """Сервис для парсинга сайтов конкурентов через Selenium."""

    def __init__(self):
        self.driver: Optional[webdriver.Chrome] = None

    def _create_driver(self) -> webdriver.Chrome:
        """Создаёт и настраивает Chrome WebDriver в headless-режиме."""
        options = Options()
        if SELENIUM_HEADLESS:
            options.add_argument("--headless=new")
        options.add_argument(f"--window-size={SCREENSHOT_WIDTH},{SCREENSHOT_HEIGHT}")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-infobars")
        options.add_argument("--lang=ru-RU")
        options.add_argument(
            "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

        logger.info("Создание Chrome WebDriver (headless=%s)", SELENIUM_HEADLESS)
        return webdriver.Chrome(options=options)

    def parse_competitor(self, url: str) -> Dict:
        """
        Парсит сайт конкурента: скриншот + контент.

        Args:
            url: URL сайта для анализа

        Returns:
            dict с полями: url, title, h1, first_paragraph, screenshot_path, raw_text
        """
        logger.info("Начало парсинга: %s", url)
        self.driver = self._create_driver()

        try:
            self.driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
            self.driver.get(url)

            # Ждём загрузки body
            WebDriverWait(self.driver, WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            # Небольшая задержка для рендеринга JS
            self.driver.implicitly_wait(2)

            # ── Скриншот ──
            screenshot_filename = self._save_screenshot(url)

            # ── Извлечение контента ──
            title = self._safe_get_text(By.TAG_NAME, "title")
            h1 = self._safe_get_text(By.TAG_NAME, "h1")
            first_paragraph = self._get_first_meaningful_paragraph()

            # ── Сырой текст (для дальнейшего анализа) ──
            body = self.driver.find_element(By.TAG_NAME, "body")
            raw_text = body.text[:5000]  # Ограничиваем размер

            result = {
                "url": url,
                "title": title or "",
                "h1": h1 or "",
                "first_paragraph": first_paragraph or "",
                "screenshot_path": screenshot_filename,
                "raw_text": raw_text,
            }

            logger.info(
                "Парсинг завершён: title='%s', h1='%s', screenshot=%s",
                title,
                h1,
                screenshot_filename,
            )
            return result

        except TimeoutException:
            logger.error("Таймаут загрузки страницы: %s", url)
            raise
        except WebDriverException as e:
            logger.error("Ошибка WebDriver при парсинге %s: %s", url, str(e))
            raise
        finally:
            self._quit_driver()

    def _save_screenshot(self, url: str) -> str:
        """Сохраняет скриншот страницы."""
        # Санитизируем имя файла из URL
        safe_name = url.replace("https://", "").replace("http://", "").replace("/", "_")
        safe_name = safe_name[:50]  # Ограничиваем длину
        filename = f"{safe_name}.png"
        filepath = SCREENSHOTS_DIR / filename

        self.driver.save_screenshot(str(filepath))
        logger.info("Скриншот сохранён: %s", filepath)
        return str(filepath)

    def _safe_get_text(self, by: By, selector: str) -> Optional[str]:
        """Безопасное получение текстового содержимого элемента."""
        try:
            element = self.driver.find_element(by, selector)
            text = element.text.strip()
            return text if text else None
        except NoSuchElementException:
            return None

    def _get_first_meaningful_paragraph(self) -> Optional[str]:
        """
        Находит первый осмысленный <p> (не пустой, не слишком короткий).
        """
        try:
            paragraphs = self.driver.find_elements(By.TAG_NAME, "p")
            for p in paragraphs:
                text = p.text.strip()
                if len(text) > 30:  # Минимальная осмысленная длина
                    return text
            return None
        except NoSuchElementException:
            return None

    def _quit_driver(self) -> None:
        """Корректно закрывает WebDriver."""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("WebDriver закрыт")
            except Exception as e:
                logger.warning("Ошибка при закрытии WebDriver: %s", str(e))
            finally:
                self.driver = None

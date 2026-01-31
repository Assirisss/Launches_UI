"""Document parser service для извлечения текста из различных форматов."""
import logging
from typing import Tuple, Optional
from io import BytesIO
import re

logger = logging.getLogger(__name__)


class DocumentParser:
    """Парсер для извлечения текста из различных форматов документов."""

    @staticmethod
    async def extract_text(content_bytes: bytes, filename: str) -> Tuple[str, str]:
        """
        Извлечь текст из файла.

        Args:
            content_bytes: Содержимое файла в байтах
            filename: Имя файла для определения типа

        Returns:
            Tuple[str, str]: (извлеченный текст, формат файла)

        Raises:
            ValueError: Если формат не поддерживается или файл не может быть обработан
        """
        # Определяем расширение файла
        file_ext = None
        if filename:
            file_ext = '.' + filename.rsplit('.', 1)[-1].lower() if '.' in filename else None

        if not file_ext:
            raise ValueError("Не удалось определить формат файла")

        logger.info(f"Extracting text from {filename} (format: {file_ext})")

        # Обработка в зависимости от формата
        if file_ext == '.txt':
            return DocumentParser._extract_from_txt(content_bytes), 'txt'
        elif file_ext == '.pdf':
            return DocumentParser._extract_from_pdf(content_bytes), 'pdf'
        elif file_ext in ['.docx']:
            return DocumentParser._extract_from_docx(content_bytes), 'docx'
        elif file_ext in ['.doc']:
            return DocumentParser._extract_from_doc(content_bytes), 'doc'
        elif file_ext == '.rtf':
            return DocumentParser._extract_from_rtf(content_bytes), 'rtf'
        else:
            raise ValueError(f"Формат {file_ext} не поддерживается")

    @staticmethod
    def _extract_from_txt(content_bytes: bytes) -> str:
        """Извлечь текст из TXT файла."""
        # Пробуем разные кодировки
        for encoding in ['utf-8', 'windows-1251', 'cp1252', 'utf-16', 'ascii']:
            try:
                content = content_bytes.decode(encoding)
                logger.info(f"Successfully decoded TXT with {encoding}")
                return content.strip()
            except UnicodeDecodeError:
                continue

        raise ValueError("Не удалось декодировать текстовый файл. Попробуйте другую кодировку.")

    @staticmethod
    def _extract_from_pdf(content_bytes: bytes) -> str:
        """Извлечь текст из PDF файла."""
        try:
            from pypdf import PdfReader

            pdf_file = BytesIO(content_bytes)
            reader = PdfReader(pdf_file)

            text_parts = []
            for page_num, page in enumerate(reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                except Exception as e:
                    logger.warning(f"Error extracting page {page_num}: {e}")
                    continue

            if not text_parts:
                raise ValueError("Не удалось извлечь текст из PDF. Возможно, это изображение или защищенный файл.")

            full_text = "\n\n".join(text_parts)
            logger.info(f"Successfully extracted {len(full_text)} chars from PDF ({len(reader.pages)} pages)")
            return full_text.strip()

        except ImportError:
            raise ValueError("Библиотека pypdf не установлена")
        except Exception as e:
            logger.error(f"Error parsing PDF: {e}")
            raise ValueError(f"Ошибка при чтении PDF: {str(e)}")

    @staticmethod
    def _extract_from_docx(content_bytes: bytes) -> str:
        """Извлечь текст из DOCX файла."""
        try:
            from docx import Document

            docx_file = BytesIO(content_bytes)
            doc = Document(docx_file)

            text_parts = []
            
            # Извлекаем текст из параграфов
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)

            # Извлекаем текст из таблиц
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            text_parts.append(cell.text)

            if not text_parts:
                raise ValueError("Документ DOCX пуст или не содержит текста")

            full_text = "\n\n".join(text_parts)
            logger.info(f"Successfully extracted {len(full_text)} chars from DOCX")
            return full_text.strip()

        except ImportError:
            raise ValueError("Библиотека python-docx не установлена")
        except Exception as e:
            logger.error(f"Error parsing DOCX: {e}")
            raise ValueError(f"Ошибка при чтении DOCX: {str(e)}")

    @staticmethod
    def _extract_from_doc(content_bytes: bytes) -> str:
        """
        Извлечь текст из старого формата DOC (.doc).
        Примечание: DOC - устаревший бинарный формат Microsoft Word.
        Для полной поддержки требуются сложные библиотеки или конвертация.
        """
        try:
            # Пробуем простую текстовую экстракцию
            # (это не идеально, но работает для некоторых .doc файлов)
            text = content_bytes.decode('utf-8', errors='ignore')
            
            # Очищаем от бинарного мусора
            text = re.sub(r'[^\x20-\x7E\n\r\t\u0400-\u04FF]', '', text)
            text = re.sub(r'\n{3,}', '\n\n', text)
            text = text.strip()

            if len(text) < 50:
                raise ValueError("Извлечено слишком мало текста из DOC файла")

            logger.info(f"Extracted {len(text)} chars from DOC (simple extraction)")
            return text

        except Exception as e:
            logger.error(f"Error parsing DOC: {e}")
            raise ValueError(
                "Не удалось прочитать DOC файл. "
                "Рекомендуем конвертировать его в DOCX формат для лучшей совместимости."
            )

    @staticmethod
    def _extract_from_rtf(content_bytes: bytes) -> str:
        """Извлечь текст из RTF файла."""
        try:
            from striprtf.striprtf import rtf_to_text

            # RTF обычно в ASCII/Latin-1
            rtf_content = content_bytes.decode('utf-8', errors='ignore')
            text = rtf_to_text(rtf_content)

            if not text or not text.strip():
                raise ValueError("RTF файл пуст или не содержит текста")

            text = text.strip()
            logger.info(f"Successfully extracted {len(text)} chars from RTF")
            return text

        except ImportError:
            raise ValueError("Библиотека striprtf не установлена")
        except Exception as e:
            logger.error(f"Error parsing RTF: {e}")
            raise ValueError(f"Ошибка при чтении RTF: {str(e)}")


# Глобальный экземпляр парсера
document_parser = DocumentParser()

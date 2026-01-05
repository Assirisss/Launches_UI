"""Transcription processor."""
import os
import tempfile
import subprocess
import shutil
import base64
import httpx
import asyncio
import uuid
from typing import List, Optional
from backend.app.models.transcription import (
    ProgressUpdate,
    TranscriptionStage,
    TranscriptionResult,
    TranscriptionError
)
from backend.app.services.transcription_manager import transcription_manager
import logging

logger = logging.getLogger(__name__)


class TranscriptionProcessor:
    """Обработчик транскрибации файлов."""

    def __init__(self, task_id: str, content: bytes, filename: str, user_id: str):
        self.task_id = task_id
        self.content = content
        self.filename = filename
        self.user_id = user_id
        self.file_ext = os.path.splitext(filename)[1].lower() if filename else ''
        self.api_key = None  # Will be set in process()

        # Определение типа файла
        self.video_exts = {'.mp4', '.webm', '.mov', '.avi', '.mkv', '.m4v', '.flv', '.wmv'}
        self.audio_exts = {'.mp3', '.wav', '.ogg', '.m4a', '.mpeg', '.mpga'}
        self.is_video = self.file_ext in self.video_exts
        self.is_audio = self.file_ext in self.audio_exts

        if not self.is_video and not self.is_audio:
            raise ValueError(f"Unsupported file format: {self.file_ext}")

    async def process(self):
        """Главный метод обработки."""
        try:
            # Get user's API key from settings
            from backend.app.services.llm_service import get_user_api_key
            self.api_key = await get_user_api_key(self.user_id)
            
            if not self.api_key:
                raise ValueError("API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ.")
            
            audio_content = self.content
            logger.info(f"[TASK {self.task_id}] Process started - is_video: {self.is_video}, is_audio: {self.is_audio}")

            # STAGE 0: Извлечение аудио из видео (только для видео)
            if self.is_video:
                logger.info(f"[TASK {self.task_id}] Starting STAGE 0: Video extraction")
                await self.send_stage_progress(
                    TranscriptionStage.STAGE_0_VIDEO_EXTRACT,
                    0,
                    "Начало извлечения аудио из видео..."
                )

                audio_content = await self.extract_audio_from_video()

                await self.send_stage_progress(
                    TranscriptionStage.STAGE_0_VIDEO_EXTRACT,
                    100,
                    "Аудио успешно извлечено из видео"
                )
                logger.info(f"[TASK {self.task_id}] STAGE 0 completed")

            # Проверка размера аудио
            audio_size_mb = len(audio_content) / 1024 / 1024
            logger.info(f"Audio size: {audio_size_mb:.2f} MB")

            # STAGE 1: Разбиение на части (если > 9MB)
            chunks = []
            if audio_size_mb > 9:
                await self.send_stage_progress(
                    TranscriptionStage.STAGE_1_SPLITTING,
                    0,
                    f"Начало разбиения файла ({audio_size_mb:.1f} MB)..."
                )

                chunks = await self.split_audio_adaptive(audio_content)

                await self.send_stage_progress(
                    TranscriptionStage.STAGE_1_SPLITTING,
                    100,
                    f"Файл разбит на {len(chunks)} частей",
                    total_chunks=len(chunks)
                )
            else:
                # Файл небольшой - не разбиваем
                chunks = [audio_content]
                logger.info("File is small enough, skipping splitting stage")

            # STAGE 2: Транскрибация частей
            await self.send_stage_progress(
                TranscriptionStage.STAGE_2_TRANSCRIBING,
                0,
                "Начало транскрибации...",
                total_chunks=len(chunks)
            )

            transcriptions = []
            for i, chunk in enumerate(chunks):
                # Проверка отмены
                if transcription_manager.is_cancelled(self.task_id):
                    raise Exception("Task cancelled by user")

                chunk_progress = int((i / len(chunks)) * 100)
                await self.send_stage_progress(
                    TranscriptionStage.STAGE_2_TRANSCRIBING,
                    chunk_progress,
                    f"Транскрибация части {i+1} из {len(chunks)}...",
                    current_chunk=i+1,
                    total_chunks=len(chunks)
                )

                text = await self.transcribe_chunk(chunk)
                transcriptions.append(text)
                logger.info(f"Chunk {i+1}/{len(chunks)} transcribed successfully")

            await self.send_stage_progress(
                TranscriptionStage.STAGE_2_TRANSCRIBING,
                100,
                "Транскрибация всех частей завершена",
                current_chunk=len(chunks),
                total_chunks=len(chunks)
            )

            # STAGE 3: Объединение результатов (простая конкатенация)
            await self.send_stage_progress(
                TranscriptionStage.STAGE_3_MERGING,
                0,
                "Объединение результатов..."
            )

            final_text = " ".join(transcriptions)

            await self.send_stage_progress(
                TranscriptionStage.STAGE_3_MERGING,
                100,
                "Результаты объединены"
            )

            # Автосохранение в Qdrant
            saved_id = await self.save_to_qdrant(final_text)

            # Отправка финального результата
            result = TranscriptionResult(
                task_id=self.task_id,
                result={
                    "text": final_text,
                    "filename": self.filename,
                    "file_size": len(self.content),
                    "chunks_processed": len(chunks),
                    "saved_id": saved_id
                }
            )

            await transcription_manager.send_result(self.task_id, result)
            logger.info(f"Task {self.task_id} completed successfully")

        except Exception as e:
            logger.error(f"Task {self.task_id} failed: {str(e)}")
            error = TranscriptionError(
                task_id=self.task_id,
                stage=TranscriptionStage.FAILED,
                progress_percent=0,
                error=str(e),
                error_code="PROCESSING_ERROR"
            )
            await transcription_manager.send_error(self.task_id, error)

    async def send_stage_progress(
        self,
        stage: TranscriptionStage,
        percent: int,
        message: str,
        current_chunk: Optional[int] = None,
        total_chunks: Optional[int] = None
    ):
        """Отправить прогресс этапа."""
        stage_names = {
            TranscriptionStage.STAGE_0_VIDEO_EXTRACT: "Удаление картинки из видео",
            TranscriptionStage.STAGE_1_SPLITTING: "Деление файла на части",
            TranscriptionStage.STAGE_2_TRANSCRIBING: "Транскрибация частей",
            TranscriptionStage.STAGE_3_MERGING: "Объединение результатов",
        }

        stage_numbers = {
            TranscriptionStage.STAGE_0_VIDEO_EXTRACT: 0,
            TranscriptionStage.STAGE_1_SPLITTING: 1,
            TranscriptionStage.STAGE_2_TRANSCRIBING: 2,
            TranscriptionStage.STAGE_3_MERGING: 3,
        }

        update = ProgressUpdate(
            task_id=self.task_id,
            stage=stage,
            stage_number=stage_numbers.get(stage, 0),
            stage_name=stage_names.get(stage, "Processing"),
            progress_percent=percent,
            current_chunk=current_chunk,
            total_chunks=total_chunks,
            message=message
        )

        logger.info(f"[TASK {self.task_id}] Sending progress: {stage.value} - {percent}% - {message}")
        await transcription_manager.send_progress(self.task_id, update)

    async def extract_audio_from_video(self) -> bytes:
        """Извлечь аудио из видео через ffmpeg."""
        temp_dir = tempfile.mkdtemp()
        try:
            video_path = os.path.join(temp_dir, f"video{self.file_ext}")
            audio_path = os.path.join(temp_dir, "audio.mp3")

            # Сохраняем видео во временный файл
            with open(video_path, 'wb') as f:
                f.write(self.content)

            # Обновляем прогресс
            await self.send_stage_progress(
                TranscriptionStage.STAGE_0_VIDEO_EXTRACT,
                30,
                "Извлечение аудиодорожки..."
            )

            # Извлекаем аудио с оптимальными параметрами
            cmd = [
                'ffmpeg',
                '-i', video_path,
                '-vn',  # Без видео
                '-acodec', 'libmp3lame',
                '-b:a', '128k',  # Битрейт 128kbps
                '-ar', '16000',  # Sample rate 16kHz
                '-ac', '1',  # Моно (для уменьшения размера)
                '-y',  # Перезаписать если существует
                audio_path
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600  # 10 минут таймаут
            )

            if result.returncode != 0:
                logger.error(f"FFmpeg error: {result.stderr}")
                raise Exception(f"Failed to extract audio: {result.stderr[:200]}")

            await self.send_stage_progress(
                TranscriptionStage.STAGE_0_VIDEO_EXTRACT,
                80,
                "Чтение извлеченного аудио..."
            )

            # Читаем результат
            with open(audio_path, 'rb') as f:
                audio_content = f.read()

            logger.info(f"Audio extracted: {len(audio_content) / 1024 / 1024:.2f} MB")
            return audio_content

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    async def split_audio_adaptive(self, audio_content: bytes) -> List[bytes]:
        """Адаптивное разбиение аудио на части."""
        temp_dir = tempfile.mkdtemp()
        try:
            input_path = os.path.join(temp_dir, "input.mp3")

            with open(input_path, 'wb') as f:
                f.write(audio_content)

            # Пробуем разные длительности (добавили более короткие)
            durations = [1800, 1200, 900, 600, 300]  # 30, 20, 15, 10, 5 минут

            final_chunks = []
            has_oversized = False

            for duration in durations:
                logger.info(f"Trying to split with duration: {duration}s ({duration//60} min)")

                await self.send_stage_progress(
                    TranscriptionStage.STAGE_1_SPLITTING,
                    30,
                    f"Разбиение с длительностью {duration//60} минут..."
                )

                chunks = await self.split_with_duration(
                    input_path,
                    duration,
                    temp_dir
                )

                # Проверяем размеры и собираем валидные
                valid_chunks = []
                has_oversized = False

                for i, chunk in enumerate(chunks):
                    chunk_size_mb = len(chunk) / 1024 / 1024

                    # Проверяем лимит 8MB
                    if chunk_size_mb > 8:
                        has_oversized = True
                        logger.warning(f"Chunk {i+1}/{len(chunks)} exceeds 8MB: {chunk_size_mb:.2f} MB")

                        # Если chunk > 25MB (жесткий лимит API), пропускаем
                        if chunk_size_mb > 25:
                            logger.error(f"Chunk {i+1} exceeds API limit (25MB), skipping")
                            continue

                    # Добавляем chunk (даже если немного > 8MB, но < 25MB)
                    valid_chunks.append(chunk)
                    logger.info(f"Chunk {i+1}/{len(chunks)}: {chunk_size_mb:.2f} MB")

                # Если нет oversized chunks - используем этот результат
                if not has_oversized and len(valid_chunks) > 0:
                    logger.info(f"All chunks under 8MB with duration {duration}s")
                    return valid_chunks

                # Сохраняем результат для последней попытки
                final_chunks = valid_chunks

                # Если это последняя длительность - используем что есть
                if duration == durations[-1]:
                    logger.warning(f"Last duration attempt, using {len(final_chunks)} chunks")
                    break

                logger.info(f"Some chunks exceed 8MB, trying smaller duration...")

            # Если не получилось создать валидные части - ошибка
            if not final_chunks:
                raise Exception(
                    f"Failed to split file into valid chunks. "
                    f"File size: {len(audio_content)/1024/1024:.2f} MB. "
                    f"Try reducing file size or duration."
                )

            return final_chunks

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    async def split_with_duration(
        self,
        input_path: str,
        duration: int,
        temp_dir: str
    ) -> List[bytes]:
        """Разбить файл с заданной длительностью."""
        output_pattern = os.path.join(temp_dir, "chunk_%03d.mp3")

        cmd = [
            'ffmpeg',
            '-i', input_path,
            '-f', 'segment',
            '-segment_time', str(duration),
            '-c', 'copy',
            '-reset_timestamps', '1',
            '-avoid_negative_ts', 'make_zero',
            '-y',
            output_pattern
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode != 0:
            raise Exception(f"FFmpeg splitting failed: {result.stderr[:200]}")

        # Собираем все части
        chunks = []
        i = 0
        while True:
            chunk_path = os.path.join(temp_dir, f"chunk_{i:03d}.mp3")
            if not os.path.exists(chunk_path):
                break

            with open(chunk_path, 'rb') as f:
                chunks.append(f.read())
            i += 1

        logger.info(f"Split into {len(chunks)} chunks")
        return chunks

    async def transcribe_chunk(self, chunk: bytes) -> str:
        """Транскрибировать часть через Polza.AI Whisper API."""
        # Use user's API key (set in process() method)
        if not self.api_key:
            raise Exception("API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ.")

        # Определяем MIME тип
        mime_type = 'audio/mpeg'  # MP3 после обработки

        # Кодируем в base64
        base64_content = base64.b64encode(chunk).decode('utf-8')
        file_data_uri = f"data:{mime_type};base64,{base64_content}"

        # Подготавливаем payload
        payload = {
            "model": "whisper-1",
            "file": file_data_uri,
            "language": "ru"
        }

        # Отправляем запрос
        timeout = httpx.Timeout(300.0, connect=30.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(3):  # 3 попытки с retry
                try:
                    response = await client.post(
                        "https://api.polza.ai/api/v1/audio/transcriptions",
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json"
                        },
                        json=payload
                    )

                    logger.info(f"[TASK {self.task_id}] Polza API response status: {response.status_code}")

                    # Проверяем любой успешный статус (2xx)
                    if 200 <= response.status_code < 300:
                        result = response.json()
                        text = result.get("text", "")
                        if not text:
                            raise Exception("Empty transcription from API")
                        logger.info(f"[TASK {self.task_id}] Transcription received: {len(text)} characters")
                        return text
                    else:
                        error_detail = response.text
                        logger.error(f"[TASK {self.task_id}] Polza API error (status {response.status_code}, attempt {attempt+1}): {error_detail[:500]}")

                        if attempt == 2:  # Последняя попытка
                            raise Exception(f"Polza API error (status {response.status_code}): {error_detail[:200]}")

                        # Ждем перед следующей попыткой
                        await asyncio.sleep(2 ** attempt)

                except httpx.TimeoutException:
                    if attempt == 2:
                        raise Exception("Polza API timeout")
                    await asyncio.sleep(2 ** attempt)

    async def save_to_qdrant(self, text: str) -> Optional[str]:
        """Сохранить результат в Qdrant."""
        try:
            # Импортируем Qdrant сервис
            from backend.app.services.qdrant_service import QdrantService

            qdrant = QdrantService(collection_name="transcriptions")
            transcription_id = str(uuid.uuid4())

            qdrant.save_transcription(
                transcription_id=transcription_id,
                text=text,
                filename=self.filename,
                file_size=len(self.content),
                user_id=self.user_id
            )
            logger.info(f"Saved to Qdrant with ID: {transcription_id}")
            return transcription_id
        except Exception as e:
            logger.error(f"Failed to save to Qdrant: {e}", exc_info=True)
            # Не критичная ошибка - продолжаем
            return None

"""Transcription processor."""
import os
import tempfile
import subprocess
import shutil
import base64
import httpx
import asyncio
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


class NoSpeechDetectedException(Exception):
    """Исключение, когда в аудио не обнаружена речь."""
    pass


class TranscriptionProcessor:
    """Обработчик транскрибации файлов."""

    def __init__(self, task_id: str, content: bytes, filename: str, user_id: str):
        self.task_id = task_id
        self.content = content
        self.filename = filename
        self.user_id = user_id
        self.file_ext = os.path.splitext(filename)[1].lower() if filename else ''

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
            # Проверяем RunPod credentials
            runpod_endpoint_id = os.getenv("RUNPOD_ENDPOINT_ID")
            runpod_api_key = os.getenv("RUNPOD_API_KEY")

            if not runpod_endpoint_id or not runpod_api_key:
                raise ValueError("RunPod credentials не настроены. Проверьте RUNPOD_ENDPOINT_ID и RUNPOD_API_KEY в переменных окружения.")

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

            # STAGE NORMALIZE: Нормализация аудио для всех файлов
            logger.info(f"[TASK {self.task_id}] Starting STAGE NORMALIZE: Audio normalization")
            await self.send_stage_progress(
                TranscriptionStage.STAGE_NORMALIZE,
                0,
                "Оптимизация аудио для транскрибации..."
            )

            audio_content = await self.normalize_audio(audio_content)
            logger.info(f"[TASK {self.task_id}] STAGE NORMALIZE completed")

            # Проверка размера аудио после нормализации
            audio_size_mb = len(audio_content) / 1024 / 1024
            logger.info(f"Audio size after normalization: {audio_size_mb:.2f} MB")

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
            empty_chunks_count = 0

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

                try:
                    text = await self.transcribe_chunk(chunk)
                    if text and text.strip():
                        transcriptions.append(text)
                        logger.info(f"Chunk {i+1}/{len(chunks)} transcribed successfully")
                    else:
                        empty_chunks_count += 1
                        logger.warning(f"Chunk {i+1}/{len(chunks)} returned empty text")
                except NoSpeechDetectedException:
                    # Один chunk без речи - это нормально (может быть пауза)
                    empty_chunks_count += 1
                    logger.warning(f"Chunk {i+1}/{len(chunks)} has no speech detected")
                    # Продолжаем обработку следующих chunks
                    continue

            # Если ВСЕ chunks без речи - выбрасываем исключение
            if empty_chunks_count == len(chunks):
                logger.error(f"All {len(chunks)} chunks have no speech detected")
                raise NoSpeechDetectedException(
                    "Речь не обнаружена ни в одной части аудио."
                )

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

            # Отправка финального результата
            result = TranscriptionResult(
                task_id=self.task_id,
                result={
                    "text": final_text,
                    "filename": self.filename,
                    "file_size": len(self.content),
                    "chunks_processed": len(chunks)
                }
            )

            await transcription_manager.send_result(self.task_id, result)
            logger.info(f"Task {self.task_id} completed successfully")

        except NoSpeechDetectedException as e:
            # Специальная обработка: речь не обнаружена
            logger.warning(f"Task {self.task_id} - no speech detected: {str(e)}")
            error = TranscriptionError(
                task_id=self.task_id,
                stage=TranscriptionStage.STAGE_2_TRANSCRIBING,
                progress_percent=0,
                error=(
                    "Речь не обнаружена в аудио.\n\n"
                    "Возможные причины:\n"
                    "- Файл слишком тихий или беззвучный\n"
                    "- Аудио содержит только музыку или фоновые шумы\n"
                    "- Низкое качество записи\n"
                    "- Речь на неподдерживаемом языке\n\n"
                    "Попробуйте:\n"
                    "- Увеличить громкость аудио перед загрузкой\n"
                    "- Проверить, что файл содержит речь\n"
                    "- Использовать другой аудиофайл"
                ),
                error_code="NO_SPEECH_DETECTED"
            )
            await transcription_manager.send_error(self.task_id, error)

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
            TranscriptionStage.STAGE_NORMALIZE: "Оптимизация аудио",
            TranscriptionStage.STAGE_1_SPLITTING: "Деление файла на части",
            TranscriptionStage.STAGE_2_TRANSCRIBING: "Транскрибация частей",
            TranscriptionStage.STAGE_3_MERGING: "Объединение результатов",
        }

        stage_numbers = {
            TranscriptionStage.STAGE_0_VIDEO_EXTRACT: 0,
            TranscriptionStage.STAGE_NORMALIZE: 1,
            TranscriptionStage.STAGE_1_SPLITTING: 2,
            TranscriptionStage.STAGE_2_TRANSCRIBING: 3,
            TranscriptionStage.STAGE_3_MERGING: 4,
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

    async def normalize_audio(self, audio_content: bytes) -> bytes:
        """
        Нормализует аудио файл к оптимальным параметрам для Whisper.

        Параметры:
        - Sample Rate: 16,000 Hz
        - Channels: 1 (Mono)
        - Bitrate: 48 kbps
        - Format: MP3

        Returns:
            bytes: Нормализованное аудио в формате MP3
        """
        temp_dir = tempfile.mkdtemp()
        try:
            # Сохраняем исходный файл
            input_path = os.path.join(temp_dir, f"input_audio{self.file_ext}")
            with open(input_path, 'wb') as f:
                f.write(audio_content)

            normalized_path = os.path.join(temp_dir, "normalized_audio.mp3")

            logger.info(f"[TASK {self.task_id}] [NORMALIZE] Starting audio normalization: {input_path}")

            await self.send_stage_progress(
                TranscriptionStage.STAGE_NORMALIZE,
                30,
                "Сжатие аудио для оптимизации..."
            )

            # Команда ffmpeg для нормализации
            cmd = [
                'ffmpeg',
                '-i', input_path,
                '-vn',                      # Без видео
                '-acodec', 'libmp3lame',    # Кодек MP3
                '-b:a', '48k',              # Битрейт 48 kbps (выбор пользователя)
                '-ar', '16000',             # Sample rate 16 кГц (оптимум для Whisper)
                '-ac', '1',                 # Моно
                '-y',                       # Перезаписать
                normalized_path
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600  # 10 минут таймаут
            )

            if result.returncode != 0:
                logger.error(f"[TASK {self.task_id}] [NORMALIZE] FFmpeg error: {result.stderr}")
                raise Exception(f"Failed to normalize audio: {result.stderr[:200]}")

            # Проверка размера и логирование
            original_size = len(audio_content) / (1024 * 1024)
            with open(normalized_path, 'rb') as f:
                normalized_content = f.read()
            normalized_size = len(normalized_content) / (1024 * 1024)
            compression_ratio = original_size / normalized_size if normalized_size > 0 else 1

            logger.info(
                f"[TASK {self.task_id}] [NORMALIZE] Completed. "
                f"Original: {original_size:.2f} MB → Normalized: {normalized_size:.2f} MB "
                f"(compression: {compression_ratio:.2f}x)"
            )

            await self.send_stage_progress(
                TranscriptionStage.STAGE_NORMALIZE,
                100,
                f"Аудио сжато в {compression_ratio:.1f}x раз"
            )

            return normalized_content

        except subprocess.TimeoutExpired:
            logger.error(f"[TASK {self.task_id}] [NORMALIZE] Timeout during normalization")
            raise Exception("Превышен таймаут при сжатии аудио")
        except Exception as e:
            logger.error(f"[TASK {self.task_id}] [NORMALIZE] Error: {str(e)}")
            raise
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
        """Транскрибировать часть через RunPod FastWhisper API (асинхронно с polling)."""
        # Получаем RunPod credentials из env
        runpod_endpoint_id = os.getenv("RUNPOD_ENDPOINT_ID")
        runpod_api_key = os.getenv("RUNPOD_API_KEY")

        if not runpod_endpoint_id or not runpod_api_key:
            raise Exception("RunPod credentials не настроены. Проверьте RUNPOD_ENDPOINT_ID и RUNPOD_API_KEY в переменных окружения.")

        # Кодируем аудио в base64
        base64_audio = base64.b64encode(chunk).decode('utf-8')

        # Подготавливаем payload для RunPod (правильный формат)
        # Начинаем с модели medium, при необходимости можем переключиться на small
        current_model = "medium"
        payload = {
            "input": {
                "audio_base64": base64_audio,  # Правильный ключ!
                "model": current_model,
                "language": "ru"
            }
        }

        # URL для асинхронного запуска job
        run_url = f"https://api.runpod.ai/v2/{runpod_endpoint_id}/run"

        timeout = httpx.Timeout(30.0, connect=30.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            # Шаг 1: Создаем job с retry логикой
            job_id = None
            max_create_retries = 3
            create_retry_delay = 2.0

            for create_attempt in range(max_create_retries):
                try:
                    logger.info(f"[TASK {self.task_id}] Creating RunPod job (attempt {create_attempt + 1}/{max_create_retries})")

                    response = await client.post(
                        run_url,
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {runpod_api_key}"
                        },
                        json=payload
                    )

                    if response.status_code != 200:
                        error_text = response.text[:500]
                        logger.warning(f"[TASK {self.task_id}] Failed to create RunPod job (attempt {create_attempt + 1}): HTTP {response.status_code} - {error_text}")

                        # Если это не последняя попытка, ждем и пробуем снова
                        if create_attempt < max_create_retries - 1:
                            await asyncio.sleep(create_retry_delay)
                            create_retry_delay *= 2  # Exponential backoff
                            continue
                        else:
                            raise Exception(f"Failed to create RunPod job after {max_create_retries} attempts: HTTP {response.status_code} - {error_text}")

                    result = response.json()
                    job_id = result.get("id")

                    if not job_id:
                        logger.warning(f"[TASK {self.task_id}] No job_id in RunPod response: {result}")

                        if create_attempt < max_create_retries - 1:
                            await asyncio.sleep(create_retry_delay)
                            create_retry_delay *= 2
                            continue
                        else:
                            raise Exception(f"No job_id in RunPod response after {max_create_retries} attempts: {result}")

                    logger.info(f"[TASK {self.task_id}] RunPod job created successfully: {job_id}")
                    break  # Успешно создали job, выходим из retry цикла

                except (httpx.ReadError, httpx.ConnectError, httpx.NetworkError) as e:
                    logger.warning(f"[TASK {self.task_id}] Network error creating RunPod job (attempt {create_attempt + 1}): {str(e)}")

                    if create_attempt < max_create_retries - 1:
                        await asyncio.sleep(create_retry_delay)
                        create_retry_delay *= 2
                        continue
                    else:
                        logger.error(f"[TASK {self.task_id}] Failed to create RunPod job after {max_create_retries} network errors")
                        raise Exception(f"Network error creating RunPod job after {max_create_retries} attempts: {str(e)}")

                except httpx.TimeoutException as e:
                    logger.warning(f"[TASK {self.task_id}] Timeout creating RunPod job (attempt {create_attempt + 1})")

                    if create_attempt < max_create_retries - 1:
                        await asyncio.sleep(create_retry_delay)
                        create_retry_delay *= 2
                        continue
                    else:
                        raise Exception(f"Timeout creating RunPod job after {max_create_retries} attempts")

            if not job_id:
                raise Exception("Failed to create RunPod job: no job_id received")

            # Шаг 2: Polling - проверяем статус job'а с exponential backoff
            status_url = f"https://api.runpod.ai/v2/{runpod_endpoint_id}/status/{job_id}"
            max_polling_attempts = 180  # Увеличили с 120 до 180 (до 15 минут для больших файлов)

            # Динамическая задержка с exponential backoff
            polling_delay = 2.0  # Начинаем с 2 секунд
            max_polling_delay = 10.0  # Максимум 10 секунд между проверками

            # Счетчик для retry при FAILED статусе (холодный старт)
            failed_retry_count = 0
            max_failed_retries = 2  # Пробуем 2 раза при FAILED (может быть холодный старт)

            for attempt in range(max_polling_attempts):
                # Проверка отмены
                if transcription_manager.is_cancelled(self.task_id):
                    raise Exception("Task cancelled by user")

                # Ждем перед следующей проверкой (с exponential backoff)
                await asyncio.sleep(polling_delay)

                # Увеличиваем задержку для следующей итерации (но не больше максимума)
                if polling_delay < max_polling_delay:
                    polling_delay = min(polling_delay * 1.3, max_polling_delay)

                try:
                    status_response = await client.get(
                        status_url,
                        headers={"Authorization": f"Bearer {runpod_api_key}"}
                    )

                    if status_response.status_code != 200:
                        logger.warning(f"[TASK {self.task_id}] Status check failed (attempt {attempt + 1}): {status_response.text[:200]}")
                        continue

                    status_result = status_response.json()
                    job_status = status_result.get("status")

                    logger.info(f"[TASK {self.task_id}] Job {job_id} status: {job_status} (attempt {attempt+1}/{max_polling_attempts}, delay: {polling_delay:.1f}s)")

                    if job_status == "COMPLETED":
                        # Получаем результат
                        output = status_result.get("output", {})

                        # Определяем текст в зависимости от типа output
                        text = ""
                        if isinstance(output, str):
                            # Если output - строка, используем её напрямую
                            text = output
                        elif isinstance(output, dict):
                            # Если словарь, пробуем разные варианты получения текста
                            text = output.get("text") or output.get("transcription") or ""
                        else:
                            logger.error(f"[TASK {self.task_id}] Unexpected output type: {type(output)}")
                            raise Exception(f"Неожиданный тип ответа от RunPod: {type(output)}")

                        # Проверяем, что текст пустой
                        if not text or not text.strip():
                            # Проверяем segments только если output - словарь
                            if isinstance(output, dict):
                                segments = output.get("segments", None)

                                # Если segments существует и пустой - Whisper обработал, но не нашел речь
                                if segments is not None and len(segments) == 0:
                                    logger.warning(
                                        f"[TASK {self.task_id}] No speech detected in audio. "
                                        f"Output: {output}"
                                    )
                                    # Выбрасываем специальное исключение
                                    raise NoSpeechDetectedException(
                                        "Речь не обнаружена в аудио. "
                                        "Файл может быть слишком тихим, содержать только музыку или шумы."
                                    )

                            # Если segments нет вообще или output не словарь - это реальная ошибка RunPod
                            logger.error(f"[TASK {self.task_id}] Empty output from RunPod. Full response: {status_result}")
                            raise Exception(
                                f"Пустой ответ от RunPod. Проверьте формат аудио.\n"
                                f"Output: {output}"
                            )

                        logger.info(f"[TASK {self.task_id}] Transcription received: {len(text)} characters")
                        return text

                    elif job_status == "FAILED":
                        error_msg = status_result.get("error", "Unknown error")
                        error_details = str(status_result)[:500]

                        # Проверяем, может ли это быть ошибка холодного старта
                        is_cold_start_error = any(keyword in error_msg.lower() for keyword in [
                            "model", "initialization", "loading", "startup", "not ready", "cold start",
                            "cuda failed", "cuda error", "gpu error", "device error", "failed to load"
                        ])

                        if is_cold_start_error and failed_retry_count < max_failed_retries:
                            failed_retry_count += 1
                            logger.warning(
                                f"[TASK {self.task_id}] Job failed with possible cold start error "
                                f"(retry {failed_retry_count}/{max_failed_retries}): {error_msg}"
                            )

                            # Пытаемся отменить проблемный job, чтобы освободить worker
                            try:
                                cancel_url = f"https://api.runpod.ai/v2/{runpod_endpoint_id}/cancel/{job_id}"
                                cancel_response = await client.post(
                                    cancel_url,
                                    headers={"Authorization": f"Bearer {runpod_api_key}"}
                                )
                                logger.info(f"[TASK {self.task_id}] Cancelled failed job {job_id}: {cancel_response.status_code}")
                            except Exception as cancel_error:
                                logger.warning(f"[TASK {self.task_id}] Could not cancel job: {cancel_error}")

                            # Ждем дольше перед повторной попыткой (даем время worker'у освободиться)
                            # Увеличиваем время ожидания с каждой попыткой
                            wait_time = 15.0 * failed_retry_count  # 15s, 30s
                            logger.info(f"[TASK {self.task_id}] Waiting {wait_time}s before retry...")
                            await asyncio.sleep(wait_time)

                            # Создаем новый job для retry
                            try:
                                # Если это последняя попытка и проблема с CUDA/GPU, пробуем легкую модель
                                retry_payload = payload.copy()
                                if failed_retry_count == max_failed_retries and any(keyword in error_msg.lower() for keyword in ["cuda", "gpu", "vram", "memory"]):
                                    current_model = "small"
                                    retry_payload = {
                                        "input": {
                                            "audio_base64": base64_audio,
                                            "model": current_model,
                                            "language": "ru"
                                        }
                                    }
                                    logger.info(f"[TASK {self.task_id}] Switching to lighter model '{current_model}' due to GPU/VRAM issues")

                                logger.info(f"[TASK {self.task_id}] Creating new RunPod job after FAILED status (retry {failed_retry_count}/{max_failed_retries}, model: {retry_payload['input']['model']})...")
                                response = await client.post(
                                    run_url,
                                    headers={
                                        "Content-Type": "application/json",
                                        "Authorization": f"Bearer {runpod_api_key}"
                                    },
                                    json=retry_payload
                                )

                                if response.status_code == 200:
                                    result = response.json()
                                    new_job_id = result.get("id")

                                    if new_job_id:
                                        logger.info(f"[TASK {self.task_id}] New RunPod job created after failed: {new_job_id}")
                                        job_id = new_job_id
                                        status_url = f"https://api.runpod.ai/v2/{runpod_endpoint_id}/status/{job_id}"
                                        polling_delay = 5.0  # Сбрасываем задержку для нового job
                                        continue
                            except Exception as retry_error:
                                logger.warning(f"[TASK {self.task_id}] Failed to create retry job: {retry_error}")

                        # Если не холодный старт или исчерпаны попытки retry
                        logger.error(f"[TASK {self.task_id}] RunPod job failed: {error_msg}")
                        raise Exception(f"RunPod job failed: {error_msg}\nDetails: {error_details}")

                    # Если статус IN_QUEUE или IN_PROGRESS - продолжаем ждать

                except httpx.TimeoutException:
                    logger.warning(f"[TASK {self.task_id}] Status check timeout (attempt {attempt + 1}), retrying...")
                    continue
                except NoSpeechDetectedException:
                    # Речь не обнаружена - пробрасываем дальше без retry
                    raise
                except Exception as e:
                    # Если это наша собственная Exception (FAILED или Empty output), пробрасываем дальше
                    if "RunPod job failed" in str(e) or "Empty transcription" in str(e):
                        raise

                    if attempt == max_polling_attempts - 1:
                        raise
                    logger.warning(f"[TASK {self.task_id}] Status check error (attempt {attempt + 1}): {e}, retrying...")
                    continue

            # Если вышли из цикла без результата
            total_time = sum([2.0 * (1.3 ** i) if 2.0 * (1.3 ** i) < 10.0 else 10.0 for i in range(max_polling_attempts)])
            raise Exception(f"RunPod job timeout after {max_polling_attempts} attempts (~{total_time/60:.1f} minutes)")

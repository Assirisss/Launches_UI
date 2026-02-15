"""Data management router."""
import base64
import os
import tempfile
import subprocess
import shutil
import logging
import uuid
import httpx
from typing import Optional
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from pydantic import BaseModel, Field

from backend.app.services import QdrantService
from backend.app.core.dependencies import get_current_user, make_quota_dependency

router = APIRouter(tags=["Data"])

logger = logging.getLogger(__name__)

# Lazy service initialization
qdrant_service = None


def get_qdrant_service() -> QdrantService:
    """Get or create Qdrant service"""
    global qdrant_service
    if qdrant_service is None:
        qdrant_service = QdrantService()
    return qdrant_service


@router.post("/transcribe/split")
async def split_audio_file(file: UploadFile = File(...), chunk_duration: int = None):
    """
    Split audio file into chunks using ffmpeg with adaptive duration.
    
    Adaptive splitting strategy:
    - First try: 30 minutes (1800 seconds)
    - If chunks > 8MB: try 20 minutes (1200 seconds)
    - If still > 8MB: try 15 minutes (900 seconds)
    
    Args:
        file: Audio file to split
        chunk_duration: Optional duration override (if not provided, uses adaptive strategy)
    
    Returns:
        List of chunk file paths
    """
    # Validate file type
    allowed_extensions = {'.mp3', '.wav', '.ogg', '.m4a', '.webm', '.mp4', '.mpeg', '.mpga'}
    file_ext = os.path.splitext(file.filename)[1].lower() if file.filename else ''
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format: {file_ext}. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Create temporary directory for chunks
    temp_dir = tempfile.mkdtemp()
    input_file = os.path.join(temp_dir, f"input{file_ext}")
    
    try:
        logger.info(f"Splitting file: {file.filename}, size: {file.size if hasattr(file, 'size') else 'unknown'}")
        
        # Save uploaded file
        content = await file.read()
        logger.info(f"File content read: {len(content)} bytes")
        with open(input_file, 'wb') as f:
            f.write(content)
        logger.info(f"Input file saved to: {input_file}")
        
        # Adaptive splitting: try different durations
        # Threshold for checking chunk size (8MB)
        size_threshold_mb = 8
        size_threshold_bytes = size_threshold_mb * 1024 * 1024
        
        # Try durations in order: 30 min, 20 min, 15 min
        durations_to_try = [1800, 1200, 900] if chunk_duration is None else [chunk_duration]
        final_chunks_data = []
        final_duration = None
        
        for duration in durations_to_try:
            logger.info(f"Trying to split with duration: {duration} seconds ({duration // 60} minutes)")
            
            # Clean up previous chunks if any
            for old_chunk in os.listdir(temp_dir):
                if old_chunk.startswith('chunk_') and old_chunk.endswith(file_ext):
                    os.remove(os.path.join(temp_dir, old_chunk))
            
            output_pattern = os.path.join(temp_dir, f"chunk_%03d{file_ext}")
            
            # Use ffmpeg to split the file
            cmd = [
                'ffmpeg',
                '-i', input_file,
                '-f', 'segment',
                '-segment_time', str(duration),
                '-c', 'copy',
                '-reset_timestamps', '1',
                '-avoid_negative_ts', 'make_zero',
                output_pattern
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode != 0:
                logger.error(f"FFmpeg stderr: {result.stderr}")
                logger.error(f"FFmpeg stdout: {result.stdout}")
                raise HTTPException(
                    status_code=500,
                    detail=f"FFmpeg error: {result.stderr[:500]}"
                )
            
            # Find all created chunks
            chunk_files = []
            chunk_index = 0
            while True:
                chunk_file = os.path.join(temp_dir, f"chunk_{chunk_index:03d}{file_ext}")
                if os.path.exists(chunk_file):
                    chunk_files.append(chunk_file)
                    chunk_index += 1
                else:
                    break
            
            if not chunk_files:
                raise HTTPException(
                    status_code=500,
                    detail="No chunks were created"
                )
            
            # Check sizes of all chunks
            chunks_data = []
            has_oversized_chunks = False
            max_chunk_size_mb = 8  # Final limit for Polza.AI: 8MB
            max_chunk_size_bytes = max_chunk_size_mb * 1024 * 1024
            
            for idx, chunk_file in enumerate(chunk_files):
                with open(chunk_file, 'rb') as f:
                    chunk_content = f.read()
                    chunk_size_mb = len(chunk_content) / 1024 / 1024
                    
                    # Check if chunk exceeds threshold (8MB) for adaptive splitting
                    if len(chunk_content) > size_threshold_bytes:
                        has_oversized_chunks = True
                        logger.warning(f"Chunk {idx + 1} exceeds threshold: {chunk_size_mb:.2f} MB (threshold: {size_threshold_mb} MB)")
                    
                    # Check final limit (8MB)
                    if len(chunk_content) > max_chunk_size_bytes:
                        logger.error(f"Chunk {idx + 1} is too large: {chunk_size_mb:.2f} MB (max: {max_chunk_size_mb} MB)")
                        logger.warning(f"Skipping chunk {idx + 1} as it exceeds the maximum size")
                        continue
                    
                    chunks_data.append({
                        "index": idx + 1,
                        "size": len(chunk_content),
                        "data": base64.b64encode(chunk_content).decode('utf-8'),
                        "extension": file_ext
                    })
            
            # If no oversized chunks, use this result
            if not has_oversized_chunks:
                logger.info(f"All chunks are under {size_threshold_mb}MB with duration {duration}s. Using this split.")
                final_chunks_data = chunks_data
                final_duration = duration
                break
            else:
                # Try next smaller duration
                logger.info(f"Some chunks exceed {size_threshold_mb}MB with duration {duration}s. Trying smaller duration...")
                if duration == durations_to_try[-1]:
                    # Last duration, use what we have
                    logger.warning(f"Using chunks from last duration ({duration}s) even though some exceed threshold")
                    final_chunks_data = chunks_data
                    final_duration = duration
                    break
        
        if not final_chunks_data:
            raise HTTPException(
                status_code=500,
                detail="Failed to create valid chunks"
            )
        
        return {
            "chunks": final_chunks_data,
            "total_chunks": len(final_chunks_data),
            "chunk_duration": final_duration
        }
    
    except subprocess.TimeoutExpired:
        logger.error("FFmpeg operation timed out")
        raise HTTPException(status_code=504, detail="FFmpeg operation timed out")
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Error splitting file: {str(e)}\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Error splitting file: {str(e)}")
    finally:
        # Cleanup
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


@router.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...), current_user: dict = Depends(make_quota_dependency("transcription", "transcribe"))):
    """
    Transcribe audio file using Whisper API via Polza.AI
    
    Supported formats: MP3, WAV, OGG, M4A, WEBM, MP4
    Maximum file size: 9MB for whole files, 8MB per chunk
    """
    # Validate file type
    allowed_extensions = {'.mp3', '.wav', '.ogg', '.m4a', '.webm', '.mp4', '.mpeg', '.mpga'}
    file_ext = os.path.splitext(file.filename)[1].lower() if file.filename else ''
    
    # If no extension in filename, try to detect from content type
    if not file_ext and hasattr(file, 'content_type') and file.content_type:
        # Map content types to extensions
        content_type_map = {
            'audio/mpeg': '.mp3',
            'audio/mp3': '.mp3',
            'audio/wav': '.wav',
            'audio/x-wav': '.wav',
            'audio/ogg': '.ogg',
            'audio/m4a': '.m4a',
            'audio/x-m4a': '.m4a',
            'audio/webm': '.webm',
            'video/mp4': '.mp4',
            'audio/mp4': '.mp4',
        }
        file_ext = content_type_map.get(file.content_type, '')
    
    # If still no extension, default to .mp3 for chunks
    if not file_ext:
        is_chunk = file.filename and ('chunk' in file.filename.lower() or 'part' in file.filename.lower())
        if is_chunk:
            file_ext = '.mp3'  # Default for chunks
            logger.warning(f"No file extension found, defaulting to .mp3 for chunk: {file.filename}")
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file format: {file_ext or 'unknown'}. Allowed: {', '.join(allowed_extensions)}. Filename: {file.filename}"
        )
    
    # Read file content
    content = await file.read()
    
    if not content or len(content) == 0:
        raise HTTPException(
            status_code=400,
            detail="Файл пустой или не может быть прочитан"
        )
    
    # Check file size 
    # Polza.AI имеет ограничение на размер файлов
    # Для целых файлов: до 15MB (с учетом base64 ~20MB data URI)
    # Для частей (chunks): до 8MB (с учетом base64 ~11MB data URI)
    file_size_mb = len(content) / 1024 / 1024
    
    # Check if this is a chunk (filename contains "chunk" or "part")
    is_chunk = file.filename and ('chunk' in file.filename.lower() or 'part' in file.filename.lower())
    # Устанавливаем лимит: 9MB для целых файлов, 8MB для частей
    max_size_mb = 8 if is_chunk else 9
    
    if len(content) > max_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=400, 
            detail=f"Файл слишком большой ({file_size_mb:.1f} MB). Максимум: {max_size_mb}MB. {'Попробуйте уменьшить длительность части при разделении.' if is_chunk else 'Попробуйте сжать аудио или использовать разбиение на части.'}"
        )
    
    try:
        # Log file info for debugging
        logger.info(f"Transcribe request - filename: {file.filename}, size: {len(content)} bytes, extension: {file_ext}, is_chunk: {is_chunk}")
        
        # Get API key from user settings
        from backend.app.services.llm_service import get_user_api_key
        api_key = await get_user_api_key(current_user["id"])
        
        if not api_key:
            logger.error(f"API key not configured for user {current_user['id']}")
            raise HTTPException(
                status_code=403,
                detail="API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ."
            )
        
        # Determine MIME type
        mime_types = {
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
            '.ogg': 'audio/ogg',
            '.m4a': 'audio/m4a',
            '.webm': 'audio/webm',
            '.mp4': 'video/mp4',
            '.mpeg': 'audio/mpeg',
            '.mpga': 'audio/mpeg',
        }
        mime_type = mime_types.get(file_ext, 'audio/mpeg')
        
        # Log request details for debugging
        logger.info(f"Transcription request: file_size={len(content)}, mime_type={mime_type}, model=whisper-1, is_chunk={is_chunk}")
        
        # Try base64 format first (as per API docs)
        base64_content = base64.b64encode(content).decode('utf-8')
        file_data_uri = f"data:{mime_type};base64,{base64_content}"
        
        data_uri_size_mb = len(file_data_uri) / 1024 / 1024
        logger.info(f"Base64 length: {len(base64_content)}, data URI length: {len(file_data_uri)} ({data_uri_size_mb:.2f} MB)")
        
        # Проверяем размер data URI
        # Base64 увеличивает размер на ~33%
        # Для целых файлов: 15MB * 1.33 ≈ 20MB data URI
        # Для частей: 8MB * 1.33 ≈ 11MB data URI
        max_data_uri_mb = 11 if is_chunk else 20
        if len(file_data_uri) > max_data_uri_mb * 1024 * 1024:
            logger.error(f"Data URI слишком большой: {data_uri_size_mb:.2f} MB (максимум: {max_data_uri_mb} MB)")
            raise HTTPException(
                status_code=400,
                detail=f"Файл слишком большой для отправки через data URI ({data_uri_size_mb:.2f} MB, максимум: {max_data_uri_mb} MB). "
                       f"Попробуйте уменьшить размер части до 8MB или меньше при разделении файла."
            )
        
        # Prepare request payload according to Polza.AI API docs
        # Try whisper-1 first (more stable), fallback to gpt-4o-mini-transcribe if needed
        payload = {
            "model": "whisper-1",  # Using whisper-1 as it's more stable
            "file": file_data_uri,
            "language": "ru",  # Russian by default
        }
        
        logger.info(f"Payload size: {len(str(payload)) / 1024 / 1024:.2f} MB (JSON serialized)")
        
        # Call Whisper API (correct URL: /api/v1/audio/transcriptions)
        # Увеличиваем таймаут для больших файлов и добавляем retry
        timeout = httpx.Timeout(300.0, connect=30.0, read=300.0, write=300.0, pool=30.0)
        async with httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)) as client:
            max_retries = 3
            retry_delay = 2.0
            
            response = None
            for attempt in range(max_retries):
                try:
                    logger.info(f"Attempting API request (attempt {attempt + 1}/{max_retries})")
                    logger.info(f"Request URL: https://api.polza.ai/api/v1/audio/transcriptions")
                    logger.info(f"Payload model: {payload['model']}, language: {payload['language']}")
                    logger.info(f"File data URI length: {len(payload['file'])} chars ({len(payload['file']) / 1024 / 1024:.2f} MB)")
                    logger.info(f"API key: {api_key[:10]}... (truncated for security)")
                    
                    response = await client.post(
                        "https://api.polza.ai/api/v1/audio/transcriptions",
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
                    logger.info(f"Request sent successfully, waiting for response...")
                    break  # Успешный запрос, выходим из цикла retry
                except (httpx.ReadError, httpx.ConnectError, httpx.NetworkError) as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"Network error on attempt {attempt + 1}: {str(e)}. Retrying in {retry_delay}s...")
                        import asyncio
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                    else:
                        logger.error(f"Network error after {max_retries} attempts: {str(e)}")
                        raise HTTPException(
                            status_code=503,
                            detail=f"Не удалось подключиться к API транскрипции после {max_retries} попыток. Возможно, файл слишком большой или проблемы с сетью."
                        )
                except httpx.TimeoutException as e:
                    logger.error(f"Timeout error: {str(e)}")
                    raise HTTPException(
                        status_code=504,
                        detail=f"Таймаут при запросе к API транскрипции. Файл может быть слишком большим ({file_size_mb:.1f} MB)."
                    )
                except httpx.HTTPStatusError as e:
                    # HTTP ошибки не требуют retry, сразу обрабатываем
                    logger.error(f"HTTP error: {e.response.status_code}, {e.response.text}")
                    try:
                        error_json = e.response.json()
                        error_message = error_json.get("error", {}).get("message", e.response.text)
                        raise HTTPException(
                            status_code=e.response.status_code,
                            detail=f"Transcription API error: {error_message}"
                        )
                    except:
                        raise HTTPException(
                            status_code=e.response.status_code,
                            detail=f"Transcription API HTTP error: {e.response.text}"
                        )
            
            if response is None:
                raise HTTPException(
                    status_code=500,
                    detail="Не удалось получить ответ от API транскрипции"
                )
            
            logger.info(f"API response status: {response.status_code}")
            
            if response.status_code not in (200, 201):
                error_detail = response.text
                logger.error(f"API error response: {error_detail}")
                
                # Try to parse error for better message
                try:
                    error_json = response.json()
                    error_message = error_json.get("error", {}).get("message", error_detail)
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Transcription API error: {error_message}"
                    )
                except:
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Transcription API error: {error_detail}"
                    )
            
            result = response.json()
            
            # Log response for debugging
            logger.info(f"Transcription API response: status={response.status_code}, has_text={'text' in result}")
            
            # Return full response with all metadata
            transcription_text = result.get("text", "")
            if not transcription_text:
                logger.warning(f"Empty transcription text in response: {result}")
                raise HTTPException(
                    status_code=500,
                    detail="Transcription API returned empty text"
                )
            
            return {
                "transcription": transcription_text,
                "language": result.get("language", "ru"),
                "duration": result.get("duration"),
                "segments": result.get("segments", []),
                "usage": result.get("usage", {}),
            }
    
    except httpx.TimeoutException:
        logger.error("Transcription request timed out")
        raise HTTPException(status_code=504, detail="Transcription request timed out")
    except httpx.ReadError as e:
        logger.error(f"Read error during transcription: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail=f"Ошибка чтения ответа от API. Файл может быть слишком большим. Попробуйте уменьшить размер части."
        )
    except httpx.ConnectError as e:
        logger.error(f"Connection error: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail="Не удалось подключиться к API транскрипции. Проверьте интернет-соединение."
        )
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Transcription error: {str(e)}\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Transcription error: {str(e)}")


@router.post("/transcribe/video")
async def transcribe_video(file: UploadFile = File(...), current_user: dict = Depends(make_quota_dependency("transcription", "transcribe/video"))):
    """
    Transcribe video file by extracting audio and using Whisper API via Polza.AI

    Process:
    1. Extract audio from video using ffmpeg
    2. Transcribe extracted audio using Whisper API

    Supported video formats: MP4, WEBM, AVI, MOV, MKV
    Maximum file size: 50MB (video)
    """
    # Validate file type
    allowed_extensions = {'.mp4', '.webm', '.avi', '.mov', '.mkv', '.m4v', '.flv'}
    file_ext = os.path.splitext(file.filename)[1].lower() if file.filename else ''

    if not file_ext and hasattr(file, 'content_type') and file.content_type:
        content_type_map = {
            'video/mp4': '.mp4',
            'video/webm': '.webm',
            'video/avi': '.avi',
            'video/quicktime': '.mov',
            'video/x-matroska': '.mkv',
        }
        file_ext = content_type_map.get(file.content_type, '')

    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video format: {file_ext or 'unknown'}. Allowed: {', '.join(allowed_extensions)}"
        )

    # Create temporary directory
    temp_dir = tempfile.mkdtemp()
    video_file = os.path.join(temp_dir, f"video{file_ext}")
    audio_file = os.path.join(temp_dir, "audio.mp3")

    try:
        logger.info(f"Video transcription request - filename: {file.filename}, extension: {file_ext}")

        # Save uploaded video file
        content = await file.read()
        video_size_mb = len(content) / 1024 / 1024

        # Check video file size (allow up to 50MB for video)
        if len(content) > 50 * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail=f"Video file too large ({video_size_mb:.1f} MB). Maximum: 50MB"
            )

        logger.info(f"Video file size: {video_size_mb:.2f} MB")

        with open(video_file, 'wb') as f:
            f.write(content)

        logger.info(f"Video saved to: {video_file}")

        # Extract audio from video using ffmpeg
        logger.info("Extracting audio from video...")
        cmd = [
            'ffmpeg',
            '-i', video_file,
            '-vn',  # No video
            '-acodec', 'libmp3lame',  # MP3 codec
            '-ar', '16000',  # 16kHz sample rate (good for speech recognition)
            '-ac', '1',  # Mono channel
            '-b:a', '64k',  # 64kbps bitrate (reduces file size)
            audio_file
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minutes timeout
        )

        if result.returncode != 0:
            logger.error(f"FFmpeg stderr: {result.stderr}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to extract audio from video: {result.stderr[:500]}"
            )

        if not os.path.exists(audio_file):
            raise HTTPException(
                status_code=500,
                detail="Audio extraction failed - no audio file created"
            )

        # Read extracted audio file
        with open(audio_file, 'rb') as f:
            audio_content = f.read()

        audio_size_mb = len(audio_content) / 1024 / 1024
        logger.info(f"Extracted audio size: {audio_size_mb:.2f} MB")

        # Check extracted audio size
        if len(audio_content) > 9 * 1024 * 1024:
            logger.warning(f"Extracted audio is large ({audio_size_mb:.1f} MB), may need splitting")
            raise HTTPException(
                status_code=400,
                detail=f"Extracted audio too large ({audio_size_mb:.1f} MB). Try shorter video or use split function."
            )

        # Transcribe audio using Polza.AI API (same logic as /transcribe endpoint)
        logger.info("Transcribing extracted audio...")

        # Get API key from user settings
        from backend.app.services.llm_service import get_user_api_key
        api_key = await get_user_api_key(current_user["id"])
        if not api_key:
            logger.error(f"API key not configured for user {current_user['id']}")
            raise HTTPException(
                status_code=403,
                detail="API ключ не настроен. Перейдите в Настройки и добавьте ваш Polza.ai API ключ."
            )

        # Prepare audio data
        base64_content = base64.b64encode(audio_content).decode('utf-8')
        file_data_uri = f"data:audio/mpeg;base64,{base64_content}"

        data_uri_size_mb = len(file_data_uri) / 1024 / 1024
        logger.info(f"Audio data URI size: {data_uri_size_mb:.2f} MB")

        if len(file_data_uri) > 20 * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail=f"Encoded audio too large ({data_uri_size_mb:.2f} MB, max: 20 MB)"
            )

        payload = {
            "model": "whisper-1",
            "file": file_data_uri,
            "language": "ru",
        }

        # Call Whisper API
        timeout = httpx.Timeout(300.0, connect=30.0, read=300.0, write=300.0, pool=30.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                "https://api.polza.ai/api/v1/audio/transcriptions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

            logger.info(f"Transcription API response status: {response.status_code}")

            if response.status_code not in (200, 201):
                error_detail = response.text
                logger.error(f"API error response: {error_detail}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Transcription API error: {error_detail[:500]}"
                )

            result = response.json()
            transcription_text = result.get("text", "")

            if not transcription_text:
                raise HTTPException(
                    status_code=500,
                    detail="Transcription API returned empty text"
                )

            return {
                "transcription": transcription_text,
                "language": result.get("language", "ru"),
                "duration": result.get("duration"),
                "segments": result.get("segments", []),
                "usage": result.get("usage", {}),
                "video_size_mb": round(video_size_mb, 2),
                "audio_size_mb": round(audio_size_mb, 2),
            }

    except subprocess.TimeoutExpired:
        logger.error("FFmpeg operation timed out")
        raise HTTPException(status_code=504, detail="Audio extraction timed out")
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Video transcription error: {str(e)}\n{error_trace}")
        raise HTTPException(status_code=500, detail=f"Video transcription error: {str(e)}")
    finally:
        # Cleanup temp files
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
            logger.info("Temporary files cleaned up")


# Transcription storage endpoints

class SaveTranscriptionRequest(BaseModel):
    text: str = Field(..., description="Transcription text")
    filename: str = Field(..., description="Original filename")
    file_size: int = Field(..., description="File size in bytes")
    title: Optional[str] = Field(None, description="Custom title for transcription")


@router.post("/transcriptions/save")
async def save_transcription(request: SaveTranscriptionRequest, current_user: dict = Depends(get_current_user)):
    """
    Save transcription to Qdrant

    Args:
        request: Transcription data
        current_user: Current authenticated user

    Returns:
        Transcription ID and success message
    """
    try:
        transcription_id = str(uuid.uuid4())
        qdrant = get_qdrant_service()
        user_id = current_user["id"]

        qdrant.save_transcription(
            transcription_id=transcription_id,
            text=request.text,
            filename=request.filename,
            file_size=request.file_size,
            user_id=user_id,
            title=request.title,
        )

        logger.info(f"Transcription saved: {transcription_id} for user {user_id}")
        return {
            "transcription_id": transcription_id,
            "message": "Transcription saved successfully"
        }
    except Exception as e:
        logger.error(f"Error saving transcription: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error saving transcription: {str(e)}")


@router.get("/transcriptions")
async def get_transcriptions(
    limit: int = 50,
    offset: int = 0,
    current_user: dict = Depends(get_current_user)
):
    """
    Get list of transcriptions from Qdrant for current user

    Args:
        limit: Maximum number of results (default: 50)
        offset: Offset for pagination (default: 0)
        current_user: Current authenticated user

    Returns:
        List of transcriptions
    """
    try:
        user_id = current_user["id"]
        qdrant = get_qdrant_service()
        transcriptions = qdrant.get_transcriptions(limit=limit, offset=offset, user_id=user_id)

        return {
            "transcriptions": transcriptions,
            "count": len(transcriptions)
        }
    except Exception as e:
        logger.error(f"Error getting transcriptions: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting transcriptions: {str(e)}")


@router.delete("/transcriptions/{transcription_id}")
async def delete_transcription(transcription_id: str):
    """
    Delete transcription from Qdrant

    Args:
        transcription_id: Transcription ID to delete

    Returns:
        Success message
    """
    try:
        qdrant = get_qdrant_service()
        deleted = qdrant.delete_transcription(transcription_id=transcription_id)

        if deleted:
            return {"message": "Transcription deleted successfully"}
        else:
            raise HTTPException(status_code=404, detail="Transcription not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting transcription: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error deleting transcription: {str(e)}")

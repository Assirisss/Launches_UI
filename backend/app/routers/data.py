"""Data management router."""
import base64
import os
import tempfile
import subprocess
import shutil
import logging
import uuid
from typing import Optional
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from pydantic import BaseModel, Field

from backend.app.services import QdrantService
from backend.app.core.dependencies import get_current_user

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
                    detail="FFmpeg processing error"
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
            max_chunk_size_mb = 8  # Final limit: 8MB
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
        logger.error(f"Error splitting file: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error splitting file")
    finally:
        # Cleanup
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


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
        logger.error(f"Error saving transcription: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error saving transcription")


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
        logger.error(f"Error getting transcriptions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error getting transcriptions")


@router.delete("/transcriptions/{transcription_id}")
async def delete_transcription(transcription_id: str, current_user: dict = Depends(get_current_user)):
    """
    Delete transcription from Qdrant (only if owned by current user)

    Args:
        transcription_id: Transcription ID to delete
        current_user: Current authenticated user

    Returns:
        Success message
    """
    try:
        qdrant = get_qdrant_service()
        user_id = current_user["id"]
        deleted = qdrant.delete_transcription(transcription_id=transcription_id, user_id=user_id)

        if deleted:
            return {"message": "Transcription deleted successfully"}
        else:
            raise HTTPException(status_code=404, detail="Transcription not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting transcription: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error deleting transcription")

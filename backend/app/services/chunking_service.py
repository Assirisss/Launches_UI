"""Service for splitting text into chunks"""

import tiktoken
from typing import List, Optional
from backend.app.models.document import Chunk


class ChunkingService:
    """Service for splitting text into chunks with token-based sizing"""

    def __init__(self, chunk_size: int = 1024, overlap: int = 50, encoding_name: str = "cl100k_base"):
        """
        Initialize chunking service

        Args:
            chunk_size: Maximum number of tokens per chunk (default: 1024)
            overlap: Number of overlapping tokens between chunks (default: 50)
            encoding_name: Tiktoken encoding name (default: cl100k_base for GPT-4)
        """
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.encoding = tiktoken.get_encoding(encoding_name)

    def chunk_text(
        self,
        text: str,
        book_id: str,
        book_title: Optional[str] = None,
        metadata: Optional[dict] = None
    ) -> List[Chunk]:
        """
        Split text into chunks

        Args:
            text: Text to chunk
            book_id: Book identifier
            book_title: Optional book title
            metadata: Optional metadata to include in chunks

        Returns:
            List of Chunk objects
        """
        # Encode text to tokens
        tokens = self.encoding.encode(text)
        total_tokens = len(tokens)

        # Prepare base metadata
        base_metadata = metadata.copy() if metadata else {}

        chunks = []
        start_token = 0
        chunk_index = 0

        while start_token < total_tokens:
            # Calculate end token position
            end_token = min(start_token + self.chunk_size, total_tokens)

            # Extract tokens for this chunk
            chunk_tokens = tokens[start_token:end_token]

            # Decode tokens back to text
            chunk_text = self.encoding.decode(chunk_tokens)

            # Merge metadata: user metadata + chunk-specific metadata
            chunk_metadata = {
                **base_metadata,
                "total_tokens": total_tokens,
                "chunk_tokens": len(chunk_tokens),
            }

            # Create chunk object
            chunk = Chunk(
                text=chunk_text,
                chunk_index=chunk_index,
                start_token=start_token,
                end_token=end_token,
                book_id=book_id,
                book_title=book_title,
                metadata=chunk_metadata
            )

            chunks.append(chunk)
            chunk_index += 1

            # Move start position with overlap
            if end_token >= total_tokens:
                break
            start_token = end_token - self.overlap

        return chunks

    def count_tokens(self, text: str) -> int:
        """
        Count tokens in text

        Args:
            text: Text to count tokens for

        Returns:
            Number of tokens
        """
        return len(self.encoding.encode(text))

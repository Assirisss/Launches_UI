"""Telegram channel parser service using Telethon."""
import asyncio
import os
import re
import stat
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

# Try to import telethon - if not available, functions will raise ImportError when called
try:
    from telethon import TelegramClient
    from telethon.errors import (
        ChannelInvalidError,
        ChannelPrivateError,
        UsernameInvalidError,
        UsernameNotOccupiedError,
        FloodWaitError,
        SessionPasswordNeededError,
    )
    from telethon.tl.types import Message, Channel
    TELETHON_AVAILABLE = True
    logger.info("Telethon library successfully imported")
except ImportError as e:
    logger.warning(f"Telethon not available: {e}. Telegram parsing will not work.")
    TELETHON_AVAILABLE = False
    TelegramClient = None
    ChannelInvalidError = Exception
    ChannelPrivateError = Exception
    UsernameInvalidError = Exception
    UsernameNotOccupiedError = Exception
    FloodWaitError = Exception
    SessionPasswordNeededError = Exception
    Message = None
    Channel = None

# Per-user client instances with lock for thread safety
_clients: Dict[str, TelegramClient] = {}
_clients_lock = asyncio.Lock()


def _get_session_path(user_id: str) -> str:
    """Get the session file path for a given user.

    Args:
        user_id: User ID

    Returns:
        Absolute path to session file (without .session extension)
    """
    session_dir = os.getenv("TELEGRAM_SESSIONS_DIR")
    if not session_dir:
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        session_dir = os.path.join(repo_root, "telegram_sessions")
    try:
        os.makedirs(session_dir, mode=0o700, exist_ok=True)
    except OSError as e:
        raise ValueError(
            f"Failed to create telegram sessions directory '{session_dir}': {e}"
        )

    # Fix permissions if directory already existed with wrong mode
    current_mode = stat.S_IMODE(os.stat(session_dir).st_mode)
    if current_mode != 0o700:
        try:
            os.chmod(session_dir, 0o700)
        except OSError as e:
            logger.warning(f"Failed to fix permissions on sessions directory '{session_dir}': {e}")

    session_name = f"telegram_session_{user_id}"
    return os.path.join(session_dir, session_name)


def _secure_session_file(session_path: str) -> None:
    """Set restrictive permissions on session file.

    Args:
        session_path: Path to session file (without .session extension)
    """
    session_file = session_path + ".session"
    if os.path.exists(session_file):
        try:
            os.chmod(session_file, 0o600)
        except OSError as e:
            logger.warning(f"Failed to set permissions on session file: {e}")


async def get_telegram_client(user_id: str) -> TelegramClient:
    """
    Get or create Telegram client instance for a specific user.

    Args:
        user_id: User ID to create isolated session for

    Returns:
        TelegramClient instance for this user
    """
    if not TELETHON_AVAILABLE:
        raise ImportError(
            "Telethon is not installed. Please install it with: pip install telethon"
        )

    async with _clients_lock:
        # Check if client already exists for this user
        if user_id not in _clients:
            api_id = os.getenv("TELEGRAM_API_ID")
            api_hash = os.getenv("TELEGRAM_API_HASH")

            if not api_id or not api_hash:
                raise ValueError(
                    "TELEGRAM_API_ID and TELEGRAM_API_HASH must be set in environment variables. "
                    "Get them from https://my.telegram.org/apps"
                )

            try:
                api_id_int = int(api_id)
            except ValueError:
                raise ValueError(f"TELEGRAM_API_ID must be a valid integer, got: {api_id}")

            session_path = _get_session_path(user_id)

            logger.info(f"Initializing Telegram client for user {user_id} with session: {session_path}")
            # Set restrictive umask so Telethon creates session file with 0o600 (no world-readable)
            old_umask = os.umask(0o177)
            try:
                _clients[user_id] = TelegramClient(session_path, api_id_int, api_hash)
            finally:
                os.umask(old_umask)
            _secure_session_file(session_path)  # also chmod any pre-existing file
            logger.info(f"Telegram client initialized for user {user_id}")

        return _clients[user_id]


async def remove_telegram_client(user_id: str):
    """Remove Telegram client from cache and delete session file."""
    async with _clients_lock:
        # Remove from in-memory cache
        client = _clients.pop(user_id, None)

    if client:
        try:
            if client.is_connected():
                await client.disconnect()
        except Exception as e:
            logger.warning(f"Error disconnecting client for user {user_id}: {e}")

    # Delete session file from disk
    session_path = _get_session_path(user_id)
    session_file = session_path + ".session"
    if os.path.exists(session_file):
        try:
            os.remove(session_file)
            logger.info(f"Deleted stale session file for user {user_id}")
        except OSError as e:
            logger.warning(f"Failed to delete session file for user {user_id}: {e}")


def extract_channel_username(telegram_url: str) -> str:
    """
    Extract channel username from various Telegram URL formats.

    Supports:
    - https://t.me/channelname
    - @channelname
    - t.me/channelname
    - channelname

    Returns:
        Channel username without @ or URL prefix

    Raises:
        ValueError: If URL is empty or username is invalid
    """
    if not telegram_url:
        raise ValueError("Telegram URL cannot be empty")

    # Remove whitespace
    telegram_url = telegram_url.strip()

    # Remove @ if present
    if telegram_url.startswith("@"):
        telegram_url = telegram_url[1:]

    # Extract from https://t.me/ or t.me/
    if "t.me/" in telegram_url:
        telegram_url = telegram_url.split("t.me/")[-1]

    # Remove query parameters if any
    if "?" in telegram_url:
        telegram_url = telegram_url.split("?")[0]

    # Remove trailing slash
    telegram_url = telegram_url.rstrip("/")

    if not telegram_url:
        raise ValueError("Could not extract channel username from the provided URL")

    # Validate: standard username or numeric ID
    if not (re.match(r"^[a-zA-Z][a-zA-Z0-9_]{4,31}$", telegram_url) or re.match(r"^\d+$", telegram_url)):
        raise ValueError(
            f"Invalid channel username: '{telegram_url}'. "
            "Must be a valid Telegram username (5-32 alphanumeric characters starting with a letter) "
            "or a numeric channel ID."
        )

    return telegram_url


async def parse_telegram_channel(
    telegram_url: str,
    user_id: str,
    days: int = 30,
    max_posts: int = 500
) -> List[Dict]:
    """
    Parse posts from a Telegram channel for the last N days.

    Args:
        telegram_url: Telegram channel URL or username
        user_id: User ID for session isolation
        days: Number of days to look back (default: 30, i.e., 1 month)
        max_posts: Maximum number of posts to fetch (default: 500)

    Returns:
        List of dictionaries with post data:
        [
            {
                "text": "Post text",
                "date": "2024-01-15T10:30:00Z",
                "id": 12345,
                "views": 1000,
                "reactions": [
                    {"emoji": "👍", "count": 50},
                    {"emoji": "❤️", "count": 30}
                ]
            },
            ...
        ]

    Raises:
        ImportError: If telethon is not installed
        ValueError: If URL is invalid or channel not found
        ChannelInvalidError: If channel is invalid
        ChannelPrivateError: If channel is private
    """
    if not TELETHON_AVAILABLE:
        raise ImportError(
            "Telethon is not installed. Please install it with: pip install telethon"
        )

    client = await get_telegram_client(user_id)

    # Extract channel username
    try:
        channel_username = extract_channel_username(telegram_url)
    except ValueError as e:
        logger.error(f"Invalid Telegram URL format: {telegram_url}, error: {e}")
        raise

    logger.info(f"Parsing channel: {channel_username} for last {days} days")

    # Connect to Telegram if not already connected
    if not client.is_connected():
        try:
            await client.connect()
            if not await client.is_user_authorized():
                logger.error("Telegram client is not authorized")
                raise ValueError(
                    "Telegram client is not authorized. "
                    "Please run the authentication script first or set up the session file. "
                    "Run: python scripts/telegram_auth.py"
                )
        except ValueError:
            # Пробрасываем ValueError как есть
            raise
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Failed to connect to Telegram: {error_msg}")

            # Улучшенная обработка ошибки "The key is not registered"
            if "key is not registered" in error_msg.lower() or "not registered" in error_msg.lower():
                raise ValueError(
                    "Telegram session is not authorized or invalid. "
                    "Please run the authentication script: python scripts/telegram_auth.py"
                )

            raise ValueError(f"Failed to connect to Telegram: {error_msg}")

    # Calculate date threshold
    date_threshold = datetime.utcnow() - timedelta(days=days)

    posts = []

    try:
        # Get channel entity with timeout
        try:
            entity = await asyncio.wait_for(
                client.get_entity(channel_username),
                timeout=30.0
            )
        except asyncio.TimeoutError:
            logger.error(f"Timeout getting entity for channel: {channel_username}")
            raise ValueError(f"Timeout accessing channel '{channel_username}'. Please try again.")
        except (UsernameInvalidError, UsernameNotOccupiedError) as e:
            logger.error(f"Channel not found: {channel_username}, error: {e}")
            raise ValueError(f"Channel '{channel_username}' not found or invalid")
        except ChannelPrivateError as e:
            logger.error(f"Channel is private: {channel_username}, error: {e}")
            raise ValueError(f"Channel '{channel_username}' is private and cannot be accessed")
        except Exception as e:
            logger.error(f"Error getting channel entity: {channel_username}, error: {e}")
            raise ValueError(f"Failed to access channel '{channel_username}': {str(e)}")

        # Fetch messages with timeout
        try:
            messages = await asyncio.wait_for(
                client.get_messages(
                    entity,
                    limit=max_posts,
                    offset_date=None  # Get recent messages
                ),
                timeout=60.0
            )
        except asyncio.TimeoutError:
            logger.error(f"Timeout fetching messages from channel: {channel_username}")
            raise ValueError(f"Timeout fetching messages from '{channel_username}'. The channel may have too many posts.")
        except FloodWaitError as e:
            logger.error(f"Flood wait error: need to wait {e.seconds} seconds")
            raise ValueError(f"Rate limit exceeded. Please wait {e.seconds} seconds before trying again")
        except Exception as e:
            logger.error(f"Error fetching messages: {e}")
            raise ValueError(f"Failed to fetch messages: {str(e)}")

        # Process messages
        for message in messages:
            # Skip if message is too old
            if message.date and message.date.replace(tzinfo=None) < date_threshold:
                continue

            # Skip if message has no text
            if not message.message or not message.message.strip():
                continue

            # Extract text (remove markdown/HTML if needed)
            text = message.message.strip()

            # Extract views
            views = message.views if hasattr(message, 'views') and message.views is not None else None

            # Extract reactions
            reactions = None
            if hasattr(message, 'reactions') and message.reactions:
                try:
                    reactions_list = []
                    # message.reactions.results contains list of ReactionCount objects
                    if hasattr(message.reactions, 'results') and message.reactions.results:
                        for reaction in message.reactions.results:
                            reaction_data = {}
                            # Get emoji from reaction
                            if hasattr(reaction, 'reaction'):
                                if hasattr(reaction.reaction, 'emoticon'):
                                    reaction_data['emoji'] = reaction.reaction.emoticon
                                elif hasattr(reaction.reaction, 'document_id'):
                                    # Custom emoji - use document_id as identifier
                                    reaction_data['emoji'] = f"custom_{reaction.reaction.document_id}"
                                else:
                                    reaction_data['emoji'] = str(reaction.reaction)
                            # Get count
                            if hasattr(reaction, 'count'):
                                reaction_data['count'] = reaction.count
                            if reaction_data:
                                reactions_list.append(reaction_data)
                    if reactions_list:
                        reactions = reactions_list
                except Exception as e:
                    logger.warning(f"Error extracting reactions from message {message.id}: {e}")
                    reactions = None

            # Create post data
            post_data = {
                "text": text,
                "date": message.date.isoformat() if message.date else datetime.utcnow().isoformat(),
                "id": message.id,
                "views": views,
                "reactions": reactions,
            }

            posts.append(post_data)

        logger.info(f"Parsed {len(posts)} posts from channel {channel_username}")

    except Exception as e:
        logger.error(f"Error parsing channel {channel_username}: {e}")
        raise

    return posts

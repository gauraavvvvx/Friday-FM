"""
Thread-safe JSON data management with file locking and atomic writes
"""
import json
import fcntl
import uuid
import shutil
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
from contextlib import contextmanager

from config import Config


class DataManagerError(Exception):
    """Base exception for data manager errors"""
    pass


class SchemaValidationError(DataManagerError):
    """Raised when data doesn't match expected schema"""
    pass


@contextmanager
def file_lock(file_path: Path, mode: str = 'r'):
    """
    Context manager for file locking (Unix/Linux/macOS)

    Args:
        file_path: Path to file to lock
        mode: File open mode ('r' or 'w')

    Yields:
        File handle with exclusive lock
    """
    file_handle = None
    try:
        file_handle = open(file_path, mode)
        # Acquire exclusive lock (LOCK_EX) - will block until available
        fcntl.flock(file_handle.fileno(), fcntl.LOCK_EX)
        yield file_handle
    finally:
        if file_handle:
            # Release lock and close file
            fcntl.flock(file_handle.fileno(), fcntl.LOCK_UN)
            file_handle.close()


def validate_shoutout(shoutout: Dict) -> bool:
    """
    Validate shoutout schema

    Required fields:
        - id: str (UUID)
        - caller: str (phone number)
        - filepath: str (path to audio file)
        - status: str (unprocessed|processed|rejected)
        - created_at: str (ISO 8601 datetime)

    Optional fields:
        - transcription: str
        - rejected_reason: str
    """
    required_fields = ['id', 'caller', 'filepath', 'status', 'created_at']
    valid_statuses = ['unprocessed', 'processed', 'rejected']

    # Check required fields
    for field in required_fields:
        if field not in shoutout:
            raise SchemaValidationError(f"Missing required field: {field}")

    # Validate status
    if shoutout['status'] not in valid_statuses:
        raise SchemaValidationError(f"Invalid status: {shoutout['status']}")

    # Validate UUID format
    try:
        uuid.UUID(shoutout['id'])
    except ValueError:
        raise SchemaValidationError(f"Invalid UUID format: {shoutout['id']}")

    return True


def validate_episode(episode: Dict) -> bool:
    """
    Validate episode schema

    Required fields:
        - id: str (UUID)
        - title: str
        - date: str (YYYY-MM-DD)
        - filepath: str (path to episode file)
        - duration_seconds: int
        - shoutout_ids: list[str]
        - transcript: str
        - created_at: str (ISO 8601 datetime)
    """
    required_fields = ['id', 'title', 'date', 'filepath', 'duration_seconds',
                      'shoutout_ids', 'transcript', 'created_at']

    # Check required fields
    for field in required_fields:
        if field not in episode:
            raise SchemaValidationError(f"Missing required field: {field}")

    # Validate UUID format
    try:
        uuid.UUID(episode['id'])
    except ValueError:
        raise SchemaValidationError(f"Invalid UUID format: {episode['id']}")

    # Validate shoutout_ids is a list
    if not isinstance(episode['shoutout_ids'], list):
        raise SchemaValidationError("shoutout_ids must be a list")

    # Validate duration is positive
    if episode['duration_seconds'] < 0:
        raise SchemaValidationError("duration_seconds must be non-negative")

    return True


def atomic_write(file_path: Path, data: List[Dict], backup: bool = True) -> None:
    """
    Atomically write data to JSON file

    Steps:
        1. Create backup if enabled
        2. Write to temporary file
        3. Rename temp file to target (atomic operation)

    Args:
        file_path: Target file path
        data: Data to write
        backup: Whether to create backup before writing
    """
    # Create backup
    if backup and file_path.exists():
        backup_path = file_path.with_suffix('.json.backup')
        shutil.copy2(file_path, backup_path)

    # Write to temporary file
    temp_path = file_path.with_suffix('.json.tmp')
    try:
        with open(temp_path, 'w') as f:
            json.dump(data, f, indent=2)

        # Atomic rename (replaces target file)
        temp_path.replace(file_path)
    except Exception as e:
        # Clean up temp file on error
        if temp_path.exists():
            temp_path.unlink()
        raise DataManagerError(f"Failed to write file: {e}")


def load_json_file(file_path: Path) -> List[Dict]:
    """
    Load JSON file with error handling

    Args:
        file_path: Path to JSON file

    Returns:
        List of dictionaries

    Raises:
        DataManagerError: If file is corrupted or unreadable
    """
    if not file_path.exists():
        return []

    try:
        with file_lock(file_path, 'r') as f:
            content = f.read()
            if not content.strip():
                return []
            return json.loads(content)
    except json.JSONDecodeError as e:
        # Try to restore from backup
        backup_path = file_path.with_suffix('.json.backup')
        if backup_path.exists():
            try:
                with open(backup_path, 'r') as f:
                    return json.load(f)
            except:
                pass
        raise DataManagerError(f"Corrupted JSON file: {file_path}. Error: {e}")
    except Exception as e:
        raise DataManagerError(f"Failed to read file: {e}")


# ============================================================================
# Shoutout Operations
# ============================================================================

def load_shoutouts() -> List[Dict]:
    """Load all shoutouts from JSON file"""
    return load_json_file(Config.SHOUTOUTS_JSON)


def save_shoutout(shoutout: Dict) -> None:
    """
    Save a new shoutout

    Args:
        shoutout: Shoutout dictionary (will validate schema)

    Raises:
        SchemaValidationError: If shoutout schema is invalid
    """
    # Validate schema
    validate_shoutout(shoutout)

    # Load existing shoutouts
    shoutouts = load_shoutouts()

    # Check for duplicate ID
    if any(s['id'] == shoutout['id'] for s in shoutouts):
        raise DataManagerError(f"Shoutout with ID {shoutout['id']} already exists")

    # Add new shoutout
    shoutouts.append(shoutout)

    # Write atomically
    atomic_write(Config.SHOUTOUTS_JSON, shoutouts)


def update_shoutout(shoutout_id: str, updates: Dict) -> None:
    """
    Update an existing shoutout

    Args:
        shoutout_id: UUID of shoutout to update
        updates: Dictionary of fields to update

    Raises:
        DataManagerError: If shoutout not found
    """
    shoutouts = load_shoutouts()

    # Find shoutout
    shoutout = None
    for s in shoutouts:
        if s['id'] == shoutout_id:
            shoutout = s
            break

    if not shoutout:
        raise DataManagerError(f"Shoutout not found: {shoutout_id}")

    # Apply updates
    shoutout.update(updates)

    # Validate updated shoutout
    validate_shoutout(shoutout)

    # Write atomically
    atomic_write(Config.SHOUTOUTS_JSON, shoutouts)


def get_shoutout(shoutout_id: str) -> Optional[Dict]:
    """Get a single shoutout by ID"""
    shoutouts = load_shoutouts()
    for s in shoutouts:
        if s['id'] == shoutout_id:
            return s
    return None


def get_shoutouts_by_status(status: str) -> List[Dict]:
    """Get all shoutouts with a specific status"""
    shoutouts = load_shoutouts()
    return [s for s in shoutouts if s['status'] == status]


# ============================================================================
# Episode Operations
# ============================================================================

def load_episodes() -> List[Dict]:
    """Load all episodes from JSON file"""
    return load_json_file(Config.EPISODES_JSON)


def save_episode(episode: Dict) -> None:
    """
    Save a new episode

    Args:
        episode: Episode dictionary (will validate schema)

    Raises:
        SchemaValidationError: If episode schema is invalid
    """
    # Validate schema
    validate_episode(episode)

    # Load existing episodes
    episodes = load_episodes()

    # Check for duplicate ID
    if any(e['id'] == episode['id'] for e in episodes):
        raise DataManagerError(f"Episode with ID {episode['id']} already exists")

    # Add new episode
    episodes.append(episode)

    # Sort by date (newest first)
    episodes.sort(key=lambda e: e['date'], reverse=True)

    # Write atomically
    atomic_write(Config.EPISODES_JSON, episodes)


def get_episode(episode_id: str) -> Optional[Dict]:
    """Get a single episode by ID"""
    episodes = load_episodes()
    for e in episodes:
        if e['id'] == episode_id:
            return e
    return None


def get_latest_episode() -> Optional[Dict]:
    """Get the most recent episode"""
    episodes = load_episodes()
    if not episodes:
        return None
    # Sort by date and return first
    episodes.sort(key=lambda e: e['date'], reverse=True)
    return episodes[0]


# ============================================================================
# Helper Functions
# ============================================================================

def generate_id() -> str:
    """Generate a new UUID"""
    return str(uuid.uuid4())


def get_current_timestamp() -> str:
    """Get current timestamp in ISO 8601 format"""
    return datetime.utcnow().isoformat() + 'Z'


def create_shoutout(caller: str, filepath: str, caller_name: str = None) -> Dict:
    """
    Create a new shoutout dictionary with defaults

    Args:
        caller: Phone number of caller
        filepath: Path to audio recording
        caller_name: Optional name of the caller

    Returns:
        Shoutout dictionary ready to save
    """
    return {
        'id': generate_id(),
        'caller': caller,
        'caller_name': caller_name or 'Anonymous',
        'filepath': filepath,
        'status': 'unprocessed',
        'created_at': get_current_timestamp(),
        'transcription': None,
        'rejected_reason': None
    }


def create_episode(title: str, date: str, filepath: str, duration_seconds: int,
                  shoutout_ids: List[str], transcript: str) -> Dict:
    """
    Create a new episode dictionary

    Args:
        title: Episode title
        date: Episode date (YYYY-MM-DD)
        filepath: Path to episode audio file
        duration_seconds: Duration in seconds
        shoutout_ids: List of shoutout UUIDs
        transcript: Full episode transcript

    Returns:
        Episode dictionary ready to save
    """
    return {
        'id': generate_id(),
        'title': title,
        'date': date,
        'filepath': filepath,
        'duration_seconds': duration_seconds,
        'shoutout_ids': shoutout_ids,
        'transcript': transcript,
        'created_at': get_current_timestamp()
    }

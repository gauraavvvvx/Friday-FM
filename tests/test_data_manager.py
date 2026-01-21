"""
Unit tests for data_manager module
"""
import pytest
import json
import tempfile
import threading
from pathlib import Path
from datetime import datetime

# Set test config before importing modules
import os
os.environ['FLASK_ENV'] = 'testing'

from src import data_manager
from src.data_manager import (
    validate_shoutout,
    validate_episode,
    save_shoutout,
    load_shoutouts,
    update_shoutout,
    get_shoutout,
    get_shoutouts_by_status,
    save_episode,
    load_episodes,
    get_episode,
    create_shoutout,
    create_episode,
    DataManagerError,
    SchemaValidationError
)
from config import Config


@pytest.fixture
def setup_test_dirs(tmp_path):
    """Set up temporary directories for testing"""
    # Override Config paths to use temp directory
    Config.DATA_DIR = tmp_path / 'data'
    Config.RECORDINGS_DIR = tmp_path / 'recordings'
    Config.TEMP_DIR = tmp_path / 'temp'

    Config.SHOUTOUTS_JSON = Config.DATA_DIR / 'shoutouts.json'
    Config.EPISODES_JSON = Config.DATA_DIR / 'episodes.json'

    # Create directories
    Config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    Config.RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    Config.TEMP_DIR.mkdir(parents=True, exist_ok=True)

    # Initialize empty JSON files
    Config.SHOUTOUTS_JSON.write_text('[]')
    Config.EPISODES_JSON.write_text('[]')

    yield tmp_path

    # Cleanup (optional, tmp_path is automatically cleaned)


# ============================================================================
# Schema Validation Tests
# ============================================================================

def test_validate_shoutout_valid():
    """Test validating a valid shoutout"""
    shoutout = {
        'id': '12345678-1234-5678-1234-567812345678',
        'caller': '+15551234567',
        'filepath': '/path/to/recording.mp3',
        'status': 'unprocessed',
        'created_at': '2026-01-21T10:30:00Z'
    }
    assert validate_shoutout(shoutout) is True


def test_validate_shoutout_missing_field():
    """Test validation fails when required field is missing"""
    shoutout = {
        'id': '12345678-1234-5678-1234-567812345678',
        'caller': '+15551234567',
        # Missing 'filepath'
        'status': 'unprocessed',
        'created_at': '2026-01-21T10:30:00Z'
    }
    with pytest.raises(SchemaValidationError, match="Missing required field"):
        validate_shoutout(shoutout)


def test_validate_shoutout_invalid_status():
    """Test validation fails for invalid status"""
    shoutout = {
        'id': '12345678-1234-5678-1234-567812345678',
        'caller': '+15551234567',
        'filepath': '/path/to/recording.mp3',
        'status': 'invalid_status',
        'created_at': '2026-01-21T10:30:00Z'
    }
    with pytest.raises(SchemaValidationError, match="Invalid status"):
        validate_shoutout(shoutout)


def test_validate_shoutout_invalid_uuid():
    """Test validation fails for invalid UUID"""
    shoutout = {
        'id': 'not-a-valid-uuid',
        'caller': '+15551234567',
        'filepath': '/path/to/recording.mp3',
        'status': 'unprocessed',
        'created_at': '2026-01-21T10:30:00Z'
    }
    with pytest.raises(SchemaValidationError, match="Invalid UUID format"):
        validate_shoutout(shoutout)


def test_validate_episode_valid():
    """Test validating a valid episode"""
    episode = {
        'id': '12345678-1234-5678-1234-567812345678',
        'title': 'Test Episode',
        'date': '2026-01-21',
        'filepath': '/path/to/episode.mp3',
        'duration_seconds': 180,
        'shoutout_ids': ['id1', 'id2'],
        'transcript': 'Full transcript here',
        'created_at': '2026-01-21T10:30:00Z'
    }
    assert validate_episode(episode) is True


def test_validate_episode_invalid_shoutout_ids():
    """Test validation fails when shoutout_ids is not a list"""
    episode = {
        'id': '12345678-1234-5678-1234-567812345678',
        'title': 'Test Episode',
        'date': '2026-01-21',
        'filepath': '/path/to/episode.mp3',
        'duration_seconds': 180,
        'shoutout_ids': 'not-a-list',
        'transcript': 'Full transcript here',
        'created_at': '2026-01-21T10:30:00Z'
    }
    with pytest.raises(SchemaValidationError, match="must be a list"):
        validate_episode(episode)


# ============================================================================
# Shoutout Operations Tests
# ============================================================================

def test_create_and_save_shoutout(setup_test_dirs):
    """Test creating and saving a new shoutout"""
    shoutout = create_shoutout('+15551234567', '/recordings/test.mp3')

    # Save shoutout
    save_shoutout(shoutout)

    # Load and verify
    shoutouts = load_shoutouts()
    assert len(shoutouts) == 1
    assert shoutouts[0]['caller'] == '+15551234567'
    assert shoutouts[0]['status'] == 'unprocessed'


def test_save_duplicate_shoutout(setup_test_dirs):
    """Test saving duplicate shoutout raises error"""
    shoutout = create_shoutout('+15551234567', '/recordings/test.mp3')
    save_shoutout(shoutout)

    # Try to save same shoutout again
    with pytest.raises(DataManagerError, match="already exists"):
        save_shoutout(shoutout)


def test_update_shoutout(setup_test_dirs):
    """Test updating an existing shoutout"""
    shoutout = create_shoutout('+15551234567', '/recordings/test.mp3')
    save_shoutout(shoutout)

    # Update status
    update_shoutout(shoutout['id'], {
        'status': 'processed',
        'transcription': 'Test transcription'
    })

    # Load and verify
    updated = get_shoutout(shoutout['id'])
    assert updated['status'] == 'processed'
    assert updated['transcription'] == 'Test transcription'


def test_update_nonexistent_shoutout(setup_test_dirs):
    """Test updating non-existent shoutout raises error"""
    with pytest.raises(DataManagerError, match="not found"):
        update_shoutout('nonexistent-id', {'status': 'processed'})


def test_get_shoutouts_by_status(setup_test_dirs):
    """Test filtering shoutouts by status"""
    # Create multiple shoutouts with different statuses
    shoutout1 = create_shoutout('+15551111111', '/recordings/test1.mp3')
    shoutout2 = create_shoutout('+15552222222', '/recordings/test2.mp3')
    shoutout3 = create_shoutout('+15553333333', '/recordings/test3.mp3')

    save_shoutout(shoutout1)
    save_shoutout(shoutout2)
    save_shoutout(shoutout3)

    # Update statuses
    update_shoutout(shoutout1['id'], {'status': 'processed'})
    update_shoutout(shoutout2['id'], {'status': 'processed'})
    # shoutout3 remains 'unprocessed'

    # Filter
    processed = get_shoutouts_by_status('processed')
    unprocessed = get_shoutouts_by_status('unprocessed')

    assert len(processed) == 2
    assert len(unprocessed) == 1
    assert unprocessed[0]['id'] == shoutout3['id']


# ============================================================================
# Episode Operations Tests
# ============================================================================

def test_create_and_save_episode(setup_test_dirs):
    """Test creating and saving a new episode"""
    episode = create_episode(
        title='Test Episode',
        date='2026-01-21',
        filepath='/episodes/test.mp3',
        duration_seconds=180,
        shoutout_ids=['id1', 'id2'],
        transcript='Full transcript'
    )

    save_episode(episode)

    # Load and verify
    episodes = load_episodes()
    assert len(episodes) == 1
    assert episodes[0]['title'] == 'Test Episode'
    assert episodes[0]['duration_seconds'] == 180


def test_get_latest_episode(setup_test_dirs):
    """Test getting the most recent episode"""
    # Create multiple episodes with different dates
    episode1 = create_episode(
        title='Episode 1',
        date='2026-01-10',
        filepath='/episodes/ep1.mp3',
        duration_seconds=120,
        shoutout_ids=[],
        transcript=''
    )
    episode2 = create_episode(
        title='Episode 2',
        date='2026-01-20',
        filepath='/episodes/ep2.mp3',
        duration_seconds=150,
        shoutout_ids=[],
        transcript=''
    )
    episode3 = create_episode(
        title='Episode 3',
        date='2026-01-15',
        filepath='/episodes/ep3.mp3',
        duration_seconds=140,
        shoutout_ids=[],
        transcript=''
    )

    save_episode(episode1)
    save_episode(episode2)
    save_episode(episode3)

    # Get latest
    latest = data_manager.get_latest_episode()
    assert latest['title'] == 'Episode 2'
    assert latest['date'] == '2026-01-20'


# ============================================================================
# Concurrent Access Tests
# ============================================================================

def test_concurrent_writes(setup_test_dirs):
    """Test thread safety with concurrent writes"""
    num_threads = 10
    threads = []
    errors = []

    def write_shoutout(thread_id):
        try:
            shoutout = create_shoutout(
                f'+155512345{thread_id:02d}',
                f'/recordings/test_{thread_id}.mp3'
            )
            save_shoutout(shoutout)
        except Exception as e:
            errors.append(e)

    # Create and start threads
    for i in range(num_threads):
        t = threading.Thread(target=write_shoutout, args=(i,))
        threads.append(t)
        t.start()

    # Wait for all threads to complete
    for t in threads:
        t.join()

    # Verify no errors occurred
    assert len(errors) == 0, f"Errors occurred: {errors}"

    # Verify all shoutouts were saved
    shoutouts = load_shoutouts()
    assert len(shoutouts) == num_threads


# ============================================================================
# Atomic Write Tests
# ============================================================================

def test_atomic_write_creates_backup(setup_test_dirs):
    """Test that atomic write creates backup before writing"""
    # Create initial shoutout
    shoutout = create_shoutout('+15551234567', '/recordings/test.mp3')
    save_shoutout(shoutout)

    # Verify backup doesn't exist yet
    backup_path = Config.SHOUTOUTS_JSON.with_suffix('.json.backup')
    initial_backup_exists = backup_path.exists()

    # Update shoutout (triggers atomic write with backup)
    update_shoutout(shoutout['id'], {'status': 'processed'})

    # Verify backup was created
    assert backup_path.exists()

    # Verify backup contains original data
    with open(backup_path, 'r') as f:
        backup_data = json.load(f)
    assert backup_data[0]['status'] == 'unprocessed'  # Original status


def test_load_from_backup_on_corruption(setup_test_dirs):
    """Test that corrupted JSON is restored from backup"""
    # Create and save a shoutout
    shoutout = create_shoutout('+15551234567', '/recordings/test.mp3')
    save_shoutout(shoutout)

    # Create backup manually
    backup_path = Config.SHOUTOUTS_JSON.with_suffix('.json.backup')
    with open(Config.SHOUTOUTS_JSON, 'r') as f:
        backup_data = f.read()
    with open(backup_path, 'w') as f:
        f.write(backup_data)

    # Corrupt the main file
    with open(Config.SHOUTOUTS_JSON, 'w') as f:
        f.write('{ invalid json')

    # Try to load - should restore from backup
    shoutouts = load_shoutouts()
    assert len(shoutouts) == 1
    assert shoutouts[0]['caller'] == '+15551234567'


# ============================================================================
# Helper Function Tests
# ============================================================================

def test_generate_id():
    """Test UUID generation"""
    id1 = data_manager.generate_id()
    id2 = data_manager.generate_id()

    # Should be different UUIDs
    assert id1 != id2

    # Should be valid UUID format
    import uuid
    uuid.UUID(id1)  # Will raise if invalid
    uuid.UUID(id2)


def test_get_current_timestamp():
    """Test timestamp generation"""
    timestamp = data_manager.get_current_timestamp()

    # Should be ISO 8601 format with Z suffix
    assert timestamp.endswith('Z')

    # Should be parseable as datetime
    datetime.fromisoformat(timestamp.replace('Z', '+00:00'))

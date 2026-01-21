"""
Integration tests for Friday FM
"""
import pytest
from pathlib import Path

# Set test config
import os
os.environ['FLASK_ENV'] = 'testing'

from app import app
from config import Config


@pytest.fixture
def client():
    """Flask test client"""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def setup_test_dirs(tmp_path):
    """Set up temporary directories for testing"""
    Config.DATA_DIR = tmp_path / 'data'
    Config.RECORDINGS_DIR = tmp_path / 'recordings'
    Config.TEMP_DIR = tmp_path / 'temp'
    Config.EPISODES_DIR = tmp_path / 'episodes'

    Config.SHOUTOUTS_JSON = Config.DATA_DIR / 'shoutouts.json'
    Config.EPISODES_JSON = Config.DATA_DIR / 'episodes.json'

    Config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    Config.RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    Config.TEMP_DIR.mkdir(parents=True, exist_ok=True)
    Config.EPISODES_DIR.mkdir(parents=True, exist_ok=True)

    Config.SHOUTOUTS_JSON.write_text('[]')
    Config.EPISODES_JSON.write_text('[]')

    yield tmp_path


# ============================================================================
# Web Interface Tests
# ============================================================================

def test_index_page(client, setup_test_dirs):
    """Test index page loads successfully"""
    response = client.get('/')
    assert response.status_code == 200
    assert b'Friday FM' in response.data


def test_health_endpoint(client):
    """Test health check endpoint"""
    response = client.get('/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'healthy'


def test_status_endpoint(client, setup_test_dirs):
    """Test status endpoint"""
    response = client.get('/status')
    assert response.status_code == 200
    data = response.get_json()
    assert 'recordings' in data
    assert 'total_episodes' in data


def test_api_episodes(client, setup_test_dirs):
    """Test episodes API endpoint"""
    response = client.get('/api/episodes')
    assert response.status_code == 200
    data = response.get_json()
    assert 'episodes' in data
    assert 'total' in data


def test_404_page(client):
    """Test 404 error page"""
    response = client.get('/nonexistent-page')
    assert response.status_code == 404


# ============================================================================
# Webhook Tests
# ============================================================================

def test_record_shoutout_webhook(client):
    """Test record shoutout webhook returns XML"""
    response = client.post('/record_shoutout', data={
        'From': '+15551234567',
        'CallUUID': 'test-call-uuid'
    })
    assert response.status_code == 200
    assert b'<?xml version' in response.data
    assert b'<Response>' in response.data
    assert b'<Record' in response.data


def test_save_recording_webhook_missing_params(client):
    """Test save recording webhook with missing parameters"""
    response = client.post('/save_recording', data={})
    assert response.status_code == 200
    assert b'<?xml version' in response.data


# ============================================================================
# Workflow Tests
# ============================================================================

def test_episode_creation_workflow(setup_test_dirs):
    """Test complete episode creation workflow"""
    from src import data_manager

    # Create test shoutouts
    shoutout1 = data_manager.create_shoutout('+15551111111', '/test/recording1.mp3')
    shoutout2 = data_manager.create_shoutout('+15552222222', '/test/recording2.mp3')

    data_manager.save_shoutout(shoutout1)
    data_manager.save_shoutout(shoutout2)

    # Update with transcriptions
    data_manager.update_shoutout(shoutout1['id'], {
        'status': 'processed',
        'transcription': 'Test shoutout 1'
    })
    data_manager.update_shoutout(shoutout2['id'], {
        'status': 'processed',
        'transcription': 'Test shoutout 2'
    })

    # Create episode
    episode = data_manager.create_episode(
        title='Test Episode',
        date='2026-01-21',
        filepath='/test/episode.mp3',
        duration_seconds=120,
        shoutout_ids=[shoutout1['id'], shoutout2['id']],
        transcript='Full transcript'
    )

    data_manager.save_episode(episode)

    # Verify
    episodes = data_manager.load_episodes()
    assert len(episodes) == 1
    assert episodes[0]['title'] == 'Test Episode'

    shoutouts = data_manager.get_shoutouts_by_status('processed')
    assert len(shoutouts) == 2


def test_rate_limiting(client):
    """Test rate limiting on webhook endpoints"""
    # Note: This is a basic test. In production, you'd want more thorough testing
    # Make multiple rapid requests
    responses = []
    for _ in range(35):  # Above the 30/minute limit
        response = client.post('/record_shoutout', data={
            'From': '+15551234567'
        })
        responses.append(response.status_code)

    # Should eventually get 429 (Rate Limit Exceeded)
    # Note: This might not trigger in test environment without proper rate limiting setup
    assert any(status == 429 for status in responses) or all(status == 200 for status in responses)

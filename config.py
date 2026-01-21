"""
Configuration management for Friday Shout-out Radio Platform
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Base directory
BASE_DIR = Path(__file__).parent.absolute()


class Config:
    """Base configuration class"""

    # Flask settings
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
    APP_URL = os.getenv('APP_URL', 'http://localhost:5000')

    # Plivo settings
    PLIVO_AUTH_ID = os.getenv('PLIVO_AUTH_ID')
    PLIVO_AUTH_TOKEN = os.getenv('PLIVO_AUTH_TOKEN')
    PLIVO_PHONE_NUMBER = os.getenv('PLIVO_PHONE_NUMBER')

    # Gemini API settings
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-1.5-flash')

    # Google Cloud TTS settings (for DJ voice)
    GOOGLE_CLOUD_TTS_KEY = os.getenv('GOOGLE_CLOUD_TTS_KEY')  # Can use same as Gemini
    TTS_VOICE_NAME = os.getenv('TTS_VOICE_NAME', 'en-US-Neural2-J')
    TTS_LANGUAGE_CODE = os.getenv('TTS_LANGUAGE_CODE', 'en-US')

    # Directory paths
    RECORDINGS_DIR = BASE_DIR / 'recordings'
    EPISODES_DIR = BASE_DIR / 'static' / 'audio'
    DATA_DIR = BASE_DIR / 'data'
    TEMP_DIR = BASE_DIR / 'temp'
    STATIC_DIR = BASE_DIR / 'static'
    TEMPLATES_DIR = BASE_DIR / 'templates'

    # File paths
    SHOUTOUTS_JSON = DATA_DIR / 'shoutouts.json'
    EPISODES_JSON = DATA_DIR / 'episodes.json'

    # Recording limits
    MAX_RECORDING_DURATION = int(os.getenv('MAX_RECORDING_DURATION', '60'))  # seconds
    MAX_FILE_SIZE_MB = int(os.getenv('MAX_FILE_SIZE_MB', '10'))
    MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

    # Audio settings
    AUDIO_FORMAT = 'mp3'
    AUDIO_SAMPLE_RATE = 44100
    AUDIO_CHANNELS = 1  # Mono
    AUDIO_BITRATE = '128k'
    TARGET_LOUDNESS_LUFS = -20.0  # Broadcast standard

    # Episode settings
    EPISODE_TITLE_FORMAT = "Friday FM - {date}"
    EPISODE_FILENAME_FORMAT = "episode_{date}.mp3"

    # Rate limiting
    WEBHOOK_RATE_LIMIT = "30/minute"

    # Logging
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FILE = BASE_DIR / 'friday-fm.log'

    @classmethod
    def validate(cls):
        """Validate that all required configuration is present"""
        errors = []

        # Check required environment variables
        if not cls.PLIVO_AUTH_ID:
            errors.append("PLIVO_AUTH_ID is required")
        if not cls.PLIVO_AUTH_TOKEN:
            errors.append("PLIVO_AUTH_TOKEN is required")
        if not cls.PLIVO_PHONE_NUMBER:
            errors.append("PLIVO_PHONE_NUMBER is required")
        if not cls.GEMINI_API_KEY:
            errors.append("GEMINI_API_KEY is required")

        # Ensure directories exist
        for dir_path in [cls.RECORDINGS_DIR, cls.EPISODES_DIR, cls.DATA_DIR, cls.TEMP_DIR]:
            dir_path.mkdir(parents=True, exist_ok=True)

        # Ensure JSON files exist
        for json_file in [cls.SHOUTOUTS_JSON, cls.EPISODES_JSON]:
            if not json_file.exists():
                json_file.write_text('[]')

        if errors:
            raise ValueError(f"Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors))

        return True

    @classmethod
    def get_env_info(cls):
        """Return environment information for debugging"""
        return {
            'debug': cls.DEBUG,
            'base_dir': str(BASE_DIR),
            'recordings_dir': str(cls.RECORDINGS_DIR),
            'episodes_dir': str(cls.EPISODES_DIR),
            'data_dir': str(cls.DATA_DIR),
            'plivo_configured': bool(cls.PLIVO_AUTH_ID and cls.PLIVO_AUTH_TOKEN),
            'gemini_configured': bool(cls.GEMINI_API_KEY),
        }


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True


class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False


class TestingConfig(Config):
    """Testing configuration"""
    DEBUG = True
    TESTING = True
    # Use separate test directories
    DATA_DIR = BASE_DIR / 'test_data'
    RECORDINGS_DIR = BASE_DIR / 'test_recordings'
    TEMP_DIR = BASE_DIR / 'test_temp'


# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}


def get_config(config_name=None):
    """Get configuration object by name"""
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')
    return config.get(config_name, config['default'])

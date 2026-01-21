# Friday FM - Shout-out Radio Platform

A Python/Flask platform for recording employee shout-outs via phone (Plivo), processing them with AI (Gemini), and serving generated radio episodes via a retro-themed web player.

## Features

- 📞 **Phone Recording**: Call a Plivo number to leave voice shout-outs
- 🤖 **AI Processing**: Automatic transcription and content moderation using Google Gemini
- 🎙️ **DJ Voice**: AI-generated DJ narration with smooth transitions
- 🎵 **Audio Mixing**: Professional audio processing with normalization and crossfading
- 📻 **Web Player**: Retro-themed web interface for listening to episodes
- 🔒 **Thread-Safe**: Robust data management with file locking
- 📊 **Episode Management**: Automatic weekly episode production

## Project Structure

```
friday-shoutout-radio/
├── app.py                      # Main Flask application
├── produce_episode.py          # Episode production script
├── config.py                   # Configuration management
├── requirements.txt            # Python dependencies
├── src/                        # Core modules
│   ├── data_manager.py         # Thread-safe JSON operations
│   ├── gemini_client.py        # Gemini AI integration
│   ├── plivo_handler.py        # Plivo webhook handlers
│   ├── audio_processor.py      # Audio mixing/normalization
│   └── episode_builder.py      # Episode assembly
├── templates/                  # Flask templates
├── static/                     # Static assets (CSS, JS, audio)
├── recordings/                 # Voice recordings from Plivo
├── data/                       # JSON data files
└── tests/                      # Unit and integration tests
```

## Quick Start

### Prerequisites

- Python 3.10+
- FFmpeg (for audio processing)
- Plivo account
- Google Cloud account (for Gemini API and TTS)

### Installation

1. **Clone and setup**:
```bash
cd friday-shoutout-radio
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. **Configure environment**:
```bash
cp .env.example .env
# Edit .env with your API keys and settings
```

3. **Validate configuration**:
```bash
python -c "from config import Config; Config.validate()"
```

4. **Run development server**:
```bash
python app.py
```

Visit http://localhost:5000 to see the web interface.

## Configuration

### Environment Variables

Create a `.env` file with the following variables:

```env
# Flask
SECRET_KEY=your-secret-key-here
DEBUG=True
FLASK_ENV=development

# Plivo
PLIVO_AUTH_ID=your-plivo-auth-id
PLIVO_AUTH_TOKEN=your-plivo-auth-token
PLIVO_PHONE_NUMBER=+15551234567

# Gemini AI
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-1.5-flash

# Google Cloud TTS
GOOGLE_CLOUD_TTS_KEY=your-google-cloud-key
TTS_VOICE_NAME=en-US-Neural2-J
TTS_LANGUAGE_CODE=en-US

# Recording Settings
MAX_RECORDING_DURATION=60
MAX_FILE_SIZE_MB=10

# Logging
LOG_LEVEL=INFO
```

### Plivo Setup

1. Sign up at https://www.plivo.com
2. Get a phone number
3. Configure webhooks:
   - Answer URL: `https://your-domain.com/record_shoutout`
   - Method: POST

## Usage

### Recording Shout-outs

1. Call the configured Plivo number
2. Follow the voice prompts
3. Record your shout-out after the beep
4. Press # when done

### Producing Episodes

**Automatic (Cron)**:
```bash
# Add to crontab (every Friday at 9 AM)
0 9 * * FRI cd /path/to/friday-shoutout-radio && ./venv/bin/python produce_episode.py
```

**Manual**:
```bash
# Produce episode for today
python produce_episode.py

# Produce episode for specific date
python produce_episode.py --date 2026-01-24

# Dry run (test without saving)
python produce_episode.py --dry-run
```

### Episode Production Workflow

1. Loads unprocessed shout-outs
2. Transcribes each audio recording
3. Moderates content for appropriateness
4. Generates DJ script connecting approved shout-outs
5. Creates TTS audio for DJ segments
6. Mixes all audio with professional processing
7. Saves episode and updates database

## Testing

### Run Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_data_manager.py

# Run integration tests
pytest tests/test_integration.py -v
```

### Test Coverage

- Unit tests for data management
- Integration tests for webhooks
- Audio processing validation
- End-to-end workflow tests

## API Endpoints

### Web Interface
- `GET /` - Radio player and episode list
- `GET /health` - Health check
- `GET /status` - System status and statistics

### Webhooks (Plivo)
- `POST /record_shoutout` - Incoming call handler
- `POST /save_recording` - Recording completion handler

### API
- `GET /api/episodes` - List all episodes
- `GET /api/episodes/<id>` - Get episode details
- `GET /api/shoutouts` - List all shout-outs (admin)

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed production deployment instructions.

### Quick Deploy Checklist

- [ ] Set up production server (Ubuntu 22.04 recommended)
- [ ] Install dependencies (Python, FFmpeg, Nginx)
- [ ] Configure environment variables
- [ ] Set up HTTPS with Let's Encrypt
- [ ] Configure Plivo webhooks
- [ ] Set up systemd service
- [ ] Configure cron job for weekly episodes
- [ ] Test phone recording workflow
- [ ] Monitor logs and errors

## Architecture

### Data Flow

```
Phone Call → Plivo → Webhook → Save Recording → Database
                                      ↓
Cron Job → Load Unprocessed → Gemini (Transcribe + Moderate)
                                      ↓
                        Generate DJ Script → TTS
                                      ↓
                        Audio Mixing → Episode File
                                      ↓
                        Web Player ← Episode List
```

### Key Design Decisions

1. **JSON Storage**: Simple, debuggable, sufficient for <1000 episodes
2. **File Locking**: Ensures thread-safe concurrent access
3. **Atomic Writes**: Prevents data corruption
4. **Gemini for All AI**: Single API integration (transcription, moderation, script, TTS)
5. **MP3 Format**: Universal support, good compression for voice
6. **Retro Theme**: Fun, engaging, workplace-appropriate

## Troubleshooting

### Common Issues

**Recordings not saving**:
- Check Plivo webhook configuration
- Verify auth credentials in `.env`
- Check logs: `tail -f friday-fm.log`

**Episode production fails**:
- Ensure Gemini API key is valid
- Check audio files are not corrupted
- Verify FFmpeg is installed: `ffmpeg -version`

**Audio quality issues**:
- Check input recordings are not clipped
- Verify normalization settings in config.py
- Test with different audio sources

**Web player not loading**:
- Check Flask is running: `curl http://localhost:5000/health`
- Verify static files are accessible
- Check browser console for errors

### Logs

- Application logs: `friday-fm.log`
- Episode production: Check stdout when running manually
- Webhook logs: Check Flask output

## Contributing

1. Fork the repository
2. Create a feature branch
3. Write tests for new features
4. Ensure all tests pass
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## Support

For issues and questions:
- Check the [Troubleshooting](#troubleshooting) section
- Review logs in `friday-fm.log`
- Create an issue on GitHub

## Credits

Built with:
- [Flask](https://flask.palletsprojects.com/) - Web framework
- [Plivo](https://www.plivo.com/) - Phone API
- [Google Gemini](https://deepmind.google/technologies/gemini/) - AI processing
- [pydub](https://github.com/jiaaro/pydub) - Audio processing

---

Made with ❤️ for creating workplace connections through shout-outs!

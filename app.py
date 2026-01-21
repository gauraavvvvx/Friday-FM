"""
Friday Shout-out Radio Platform - Main Flask Application
"""
import logging
from flask import Flask, request, Response, render_template, jsonify, send_file
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config import Config, get_config
from src import plivo_handler, data_manager


# Initialize Flask app
app = Flask(__name__)

# Load configuration
config_obj = get_config()
app.config.from_object(config_obj)

# Set up logging
logging.basicConfig(
    level=getattr(logging, Config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Set up rate limiting
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)


# ============================================================================
# Health Check & Status
# ============================================================================

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'Friday FM Radio'
    }), 200


@app.route('/status')
def status():
    """Get system status and statistics"""
    try:
        stats = plivo_handler.get_recording_stats()
        episodes = data_manager.load_episodes()

        return jsonify({
            'status': 'operational',
            'recordings': stats,
            'total_episodes': len(episodes),
            'config': Config.get_env_info()
        }), 200
    except Exception as e:
        logger.error(f"Error getting status: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Plivo Webhooks
# ============================================================================

@app.route('/plivo/answer', methods=['POST'])
@limiter.limit(Config.WEBHOOK_RATE_LIMIT)
def plivo_answer():
    """
    Plivo webhook: Incoming call
    Returns XML instructing Plivo to record a message
    """
    try:
        logger.info(f"Incoming call from: {request.form.get('From')}")

        # Generate XML response
        xml = plivo_handler.generate_record_xml()

        return Response(xml, mimetype='application/xml')

    except Exception as e:
        logger.error(f"Error in plivo_answer: {e}")
        xml = plivo_handler.generate_error_xml()
        return Response(xml, mimetype='application/xml')


@app.route('/record_shoutout', methods=['POST'])
@limiter.limit(Config.WEBHOOK_RATE_LIMIT)
def record_shoutout():
    """
    Plivo webhook: Incoming call
    Returns XML instructing Plivo to record a message
    """
    try:
        logger.info(f"Incoming call from: {request.form.get('From')}")

        # Generate XML response
        xml = plivo_handler.generate_record_xml()

        return Response(xml, mimetype='application/xml')

    except Exception as e:
        logger.error(f"Error in record_shoutout: {e}")
        xml = plivo_handler.generate_error_xml()
        return Response(xml, mimetype='application/xml')


@app.route('/save_recording', methods=['POST'])
@limiter.limit(Config.WEBHOOK_RATE_LIMIT)
def save_recording():
    """
    Plivo webhook: Recording completed
    Downloads and saves the recording, then automatically creates an episode
    """
    try:
        from datetime import datetime
        from pathlib import Path
        
        # Get full webhook URL for signature verification
        webhook_url = request.url

        # Process recording
        success, message, xml, shoutout = plivo_handler.process_recording_webhook(
            request,
            webhook_url
        )

        if success:
            logger.info(f"Recording saved successfully: {message}")
            
            # Automatically create an episode for the new recording
            try:
                if shoutout:
                    # Extract just the filename
                    filename = Path(shoutout['filepath']).name
                    
                    # Create episode
                    episode = data_manager.create_episode(
                        title=f"Friday FM - {datetime.now().strftime('%B %d, %Y')}",
                        date=datetime.now().strftime('%Y-%m-%d'),
                        filepath=f'/audio/{filename}',
                        duration_seconds=20,  # Default estimate
                        shoutout_ids=[shoutout['id']],
                        transcript="Live shout-out recording from Friday FM radio show."
                    )
                    
                    # Save episode to make it visible on website
                    data_manager.save_episode(episode)
                    logger.info(f"Episode created automatically: {episode['id']}")
            except Exception as e:
                logger.warning(f"Failed to create episode automatically: {e}")
                # Don't fail the webhook, just log the warning
        else:
            logger.warning(f"Recording processing failed: {message}")

        return Response(xml, mimetype='application/xml')

    except Exception as e:
        logger.error(f"Error in save_recording: {e}")
        xml = plivo_handler.generate_error_xml()
        return Response(xml, mimetype='application/xml')


# ============================================================================
# Web Interface
# ============================================================================

@app.route('/')
def index():
    """
    Main page: Radio player with episode list
    """
    try:
        # Load episodes (sorted by date, newest first)
        episodes = data_manager.load_episodes()
        episodes.sort(key=lambda e: e['date'], reverse=True)
        
        # Load shoutouts to get caller names
        shoutouts = data_manager.load_shoutouts()
        shoutout_map = {s['id']: s for s in shoutouts}

        return render_template('index.html', 
                             episodes=episodes,
                             shoutouts=shoutout_map,
                             plivo_number=Config.PLIVO_PHONE_NUMBER)

    except Exception as e:
        logger.error(f"Error loading index page: {e}")
        return f"Error loading page: {e}", 500


@app.route('/api/episodes')
def api_episodes():
    """
    API endpoint: Get all episodes
    """
    try:
        episodes = data_manager.load_episodes()
        episodes.sort(key=lambda e: e['date'], reverse=True)

        return jsonify({
            'episodes': episodes,
            'total': len(episodes)
        }), 200

    except Exception as e:
        logger.error(f"Error getting episodes: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/episodes/<episode_id>')
def api_episode_detail(episode_id):
    """
    API endpoint: Get specific episode details
    """
    try:
        episode = data_manager.get_episode(episode_id)

        if not episode:
            return jsonify({'error': 'Episode not found'}), 404

        return jsonify(episode), 200

    except Exception as e:
        logger.error(f"Error getting episode {episode_id}: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/audio/<filename>')
def serve_audio(filename):
    """
    Serve audio files from recordings directory
    """
    from pathlib import Path
    
    # Sanitize filename to prevent directory traversal
    filename = Path(filename).name
    file_path = Config.RECORDINGS_DIR / filename
    
    # Check if file exists
    if not file_path.exists():
        logger.warning(f"Audio file not found: {filename}")
        return jsonify({'error': 'File not found'}), 404
    
    # Serve the file
    try:
        return send_file(
            file_path,
            mimetype='audio/mpeg',
            as_attachment=False
        )
    except Exception as e:
        logger.error(f"Error serving audio file {filename}: {e}")
        return jsonify({'error': 'Error serving file'}), 500


@app.route('/api/shoutouts')
def api_shoutouts():
    """
    API endpoint: Get all shoutouts (admin only - add authentication in production)
    """
    try:
        shoutouts = data_manager.load_shoutouts()
        shoutouts.sort(key=lambda s: s['created_at'], reverse=True)

        return jsonify({
            'shoutouts': shoutouts,
            'total': len(shoutouts)
        }), 200

    except Exception as e:
        logger.error(f"Error getting shoutouts: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# Error Handlers
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Not found'}), 404
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    logger.error(f"Internal error: {error}")
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Internal server error'}), 500
    return render_template('500.html'), 500


@app.errorhandler(429)
def ratelimit_handler(error):
    """Handle rate limit exceeded"""
    return jsonify({'error': 'Rate limit exceeded. Please try again later.'}), 429


# ============================================================================
# Application Entry Point
# ============================================================================

if __name__ == '__main__':
    # Validate configuration
    try:
        Config.validate()
        logger.info("Configuration validated successfully")
        logger.info(f"Environment info: {Config.get_env_info()}")
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        exit(1)

    # Run Flask app
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=Config.DEBUG
    )

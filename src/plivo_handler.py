"""
Plivo webhook handlers and XML generation
"""
import requests
import hashlib
import hmac
from pathlib import Path
from flask import Request
from pydub import AudioSegment

from config import Config
from src import data_manager


class PlivoError(Exception):
    """Base exception for Plivo-related errors"""
    pass


class SignatureVerificationError(PlivoError):
    """Raised when webhook signature verification fails"""
    pass


def verify_signature(url: str, params: dict, signature: str) -> bool:
    """
    Verify Plivo webhook signature

    Args:
        url: The webhook URL
        params: Request parameters (form data)
        signature: X-Plivo-Signature header value

    Returns:
        True if signature is valid

    Raises:
        SignatureVerificationError: If signature is invalid
    """
    auth_token = Config.PLIVO_AUTH_TOKEN

    # Plivo signature verification:
    # 1. Concatenate URL + sorted params
    # 2. HMAC-SHA256 with auth token
    # 3. Base64 encode

    # Sort params by key
    sorted_params = sorted(params.items())

    # Concatenate URL with sorted params
    message = url
    for key, value in sorted_params:
        message += key + str(value)

    # Compute HMAC-SHA256
    computed_signature = hmac.new(
        auth_token.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).digest()

    # Base64 encode
    import base64
    computed_signature_b64 = base64.b64encode(computed_signature).decode('utf-8')

    if computed_signature_b64 != signature:
        raise SignatureVerificationError("Invalid webhook signature")

    return True


def generate_record_xml() -> str:
    """
    Generate Plivo XML for recording a shout-out

    Returns:
        XML string for Plivo response
    """
    webhook_url = f"{Config.APP_URL}/save_recording"
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Speak voice="WOMAN" language="en-US">
        Welcome to Friday F M, your weekly shout-out radio show!
        Please start by saying your name, then give your shout-out.
        For example, say: "My name is John, and I'd like to give a shout-out to Sarah for her great work this week."
        Speak after the beep and press pound when you're done.
    </Speak>
    <Record
        action="{webhook_url}"
        method="POST"
        maxLength="{Config.MAX_RECORDING_DURATION}"
        finishOnKey="#"
        format="mp3"
        redirect="true"
    />
</Response>"""
    return xml


def generate_acknowledgment_xml() -> str:
    """
    Generate Plivo XML for acknowledging recording completion

    Returns:
        XML string for Plivo response
    """
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Speak voice="WOMAN" language="en-US">
        Thank you for your shout-out! It will be included in this week's Friday F M episode.
        Have a great day!
    </Speak>
</Response>"""
    return xml


def generate_error_xml() -> str:
    """
    Generate Plivo XML for error message

    Returns:
        XML string for Plivo response
    """
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Speak voice="WOMAN" language="en-US">
        Sorry, we couldn't process your recording. Please try again later.
    </Speak>
</Response>"""
    return xml


def download_recording(record_url: str, save_path: Path) -> bool:
    """
    Download audio recording from Plivo

    Args:
        record_url: URL to download recording from
        save_path: Path to save recording to

    Returns:
        True if download successful

    Raises:
        PlivoError: If download fails
    """
    try:
        # Add Plivo authentication
        auth = (Config.PLIVO_AUTH_ID, Config.PLIVO_AUTH_TOKEN)

        # Download file
        response = requests.get(record_url, auth=auth, timeout=30)
        response.raise_for_status()

        # Check file size
        content_length = len(response.content)
        if content_length > Config.MAX_FILE_SIZE_BYTES:
            raise PlivoError(
                f"Recording too large: {content_length} bytes "
                f"(max {Config.MAX_FILE_SIZE_BYTES})"
            )

        # Save to file
        with open(save_path, 'wb') as f:
            f.write(response.content)

        return True

    except requests.RequestException as e:
        raise PlivoError(f"Failed to download recording: {e}")


def validate_and_convert_audio(input_path: Path, output_path: Path = None) -> Path:
    """
    Validate and convert audio to standard format

    Standard format:
        - Format: MP3
        - Sample rate: 44.1kHz
        - Channels: Mono
        - Bitrate: 128kbps

    Args:
        input_path: Path to input audio file
        output_path: Path to save converted file (optional, defaults to input_path)

    Returns:
        Path to validated/converted file

    Raises:
        PlivoError: If audio validation or conversion fails
    """
    if output_path is None:
        output_path = input_path

    try:
        # Load audio file
        audio = AudioSegment.from_file(input_path)

        # Validate duration (shouldn't exceed max + buffer)
        duration_seconds = len(audio) / 1000
        if duration_seconds > Config.MAX_RECORDING_DURATION + 5:  # 5s buffer
            raise PlivoError(
                f"Recording too long: {duration_seconds}s "
                f"(max {Config.MAX_RECORDING_DURATION}s)"
            )

        # Convert to standard format
        audio = audio.set_frame_rate(Config.AUDIO_SAMPLE_RATE)  # 44.1kHz
        audio = audio.set_channels(Config.AUDIO_CHANNELS)  # Mono

        # Export as MP3
        audio.export(
            output_path,
            format='mp3',
            bitrate=Config.AUDIO_BITRATE
        )

        return output_path

    except Exception as e:
        raise PlivoError(f"Failed to validate/convert audio: {e}")


def process_recording_webhook(request: Request, webhook_url: str) -> tuple:
    """
    Process Plivo recording webhook

    Args:
        request: Flask request object
        webhook_url: Full webhook URL (for signature verification)

    Returns:
        Tuple of (success: bool, message: str, xml_response: str, shoutout: dict or None)
    """
    try:
        # Extract form data
        record_url = request.form.get('RecordUrl')
        caller = request.form.get('From')
        call_uuid = request.form.get('CallUUID')

        if not record_url or not caller:
            return False, "Missing required parameters", generate_error_xml(), None

        # Verify signature (if enabled in production)
        if not Config.DEBUG:
            signature = request.headers.get('X-Plivo-Signature-V2', '')
            if signature:
                try:
                    verify_signature(webhook_url, dict(request.form), signature)
                except SignatureVerificationError as e:
                    return False, f"Signature verification failed: {e}", generate_error_xml(), None

        # Generate unique filename
        recording_id = data_manager.generate_id()
        filename = f"rec_{recording_id}.mp3"
        file_path = Config.RECORDINGS_DIR / filename

        # Download recording
        download_recording(record_url, file_path)

        # Validate and convert to standard format
        validate_and_convert_audio(file_path)

        # Create shoutout record
        shoutout = data_manager.create_shoutout(
            caller=caller,
            filepath=str(file_path)
        )

        # Save to database
        data_manager.save_shoutout(shoutout)

        return True, f"Recording saved: {recording_id}", generate_acknowledgment_xml(), shoutout

    except PlivoError as e:
        return False, f"Plivo error: {e}", generate_error_xml(), None
    except Exception as e:
        return False, f"Unexpected error: {e}", generate_error_xml(), None


def get_caller_shoutouts(phone_number: str) -> list:
    """
    Get all shoutouts from a specific caller

    Args:
        phone_number: Phone number to search for

    Returns:
        List of shoutout dictionaries
    """
    shoutouts = data_manager.load_shoutouts()
    return [s for s in shoutouts if s['caller'] == phone_number]


def get_recording_stats() -> dict:
    """
    Get statistics about recordings

    Returns:
        Dictionary with stats:
            - total: Total number of recordings
            - unprocessed: Number of unprocessed recordings
            - processed: Number of processed recordings
            - rejected: Number of rejected recordings
    """
    shoutouts = data_manager.load_shoutouts()

    stats = {
        'total': len(shoutouts),
        'unprocessed': len([s for s in shoutouts if s['status'] == 'unprocessed']),
        'processed': len([s for s in shoutouts if s['status'] == 'processed']),
        'rejected': len([s for s in shoutouts if s['status'] == 'rejected'])
    }

    return stats

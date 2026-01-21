"""
Gemini AI client for transcription, content filtering, script generation, and TTS
"""
import json
import time
import logging
from pathlib import Path
from typing import Dict, List, Optional

import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold

from config import Config


# Configure Gemini
genai.configure(api_key=Config.GEMINI_API_KEY)

logger = logging.getLogger(__name__)


class GeminiError(Exception):
    """Base exception for Gemini-related errors"""
    pass


class RateLimitError(GeminiError):
    """Raised when API rate limit is exceeded"""
    pass


def exponential_backoff_retry(func, max_retries=3, base_delay=1.0):
    """
    Retry function with exponential backoff

    Args:
        func: Function to retry
        max_retries: Maximum number of retries
        base_delay: Base delay in seconds

    Returns:
        Function result

    Raises:
        Exception: If all retries fail
    """
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if 'rate limit' in str(e).lower() or 'quota' in str(e).lower():
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    logger.warning(f"Rate limit hit, retrying in {delay}s (attempt {attempt + 1}/{max_retries})")
                    time.sleep(delay)
                else:
                    raise RateLimitError(f"Rate limit exceeded after {max_retries} retries")
            else:
                raise

    return None


# ============================================================================
# Audio Transcription
# ============================================================================

async def transcribe_audio(audio_path: str) -> Dict:
    """
    Transcribe audio file using Gemini

    Args:
        audio_path: Path to audio file

    Returns:
        Dictionary with:
            - text: Transcribed text
            - confidence: Confidence score (0-1)

    Raises:
        GeminiError: If transcription fails
    """
    try:
        logger.info(f"Transcribing audio: {audio_path}")

        # Initialize model (Gemini 1.5 Flash supports audio)
        model = genai.GenerativeModel(Config.GEMINI_MODEL)

        # Read audio file and convert to base64
        import base64
        with open(audio_path, 'rb') as f:
            audio_data = base64.standard_b64encode(f.read()).decode("utf-8")

        # Determine audio MIME type from file extension
        file_ext = Path(audio_path).suffix.lower()
        mime_types = {
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
            '.ogg': 'audio/ogg',
            '.flac': 'audio/flac',
            '.m4a': 'audio/mp4'
        }
        mime_type = mime_types.get(file_ext, 'audio/mpeg')

        # Generate transcription using inline data
        prompt = """Please transcribe this audio recording.
Provide ONLY the transcription text, without any additional commentary or formatting."""

        def _transcribe():
            response = model.generate_content([
                prompt,
                {
                    "mime_type": mime_type,
                    "data": audio_data
                }
            ])
            return response.text

        transcription = exponential_backoff_retry(_transcribe)

        logger.info(f"Transcription complete: {len(transcription)} characters")

        return {
            'text': transcription.strip(),
            'confidence': 0.95  # Gemini doesn't provide confidence scores, estimate high
        }

    except Exception as e:
        logger.error(f"Transcription error: {e}")
        raise GeminiError(f"Failed to transcribe audio: {e}")


def transcribe_audio_sync(audio_path: str) -> Dict:
    """Synchronous wrapper for transcribe_audio"""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    return loop.run_until_complete(transcribe_audio(audio_path))


# ============================================================================
# Content Moderation
# ============================================================================

async def moderate_content(transcript: str) -> Dict:
    """
    Check if content is appropriate for workplace radio

    Args:
        transcript: Text to moderate

    Returns:
        Dictionary with:
            - approved: bool (True if appropriate)
            - reason: str (explanation if rejected)

    Raises:
        GeminiError: If moderation fails
    """
    try:
        logger.info("Moderating content")

        model = genai.GenerativeModel(Config.GEMINI_MODEL)

        prompt = f"""
You are a content moderator for a workplace radio show called "Friday FM".
Your job is to determine if the following shout-out is appropriate for a professional workplace environment.

REJECT if the content contains:
- Profanity or vulgar language
- Offensive or discriminatory content
- Harassment or bullying
- Sexual content
- Violence or threats
- Spam or advertisements
- Personal information (phone numbers, addresses, etc.)
- Off-topic or nonsensical content

APPROVE if the content is:
- A genuine shout-out or appreciation message
- Professional and respectful
- Appropriate for all audiences
- Relevant to workplace relationships

Respond ONLY with valid JSON in this exact format:
{{"approved": true/false, "reason": "brief explanation"}}

Shout-out text:
{transcript}
"""

        def _moderate():
            response = model.generate_content(
                prompt,
                safety_settings={
                    HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
                }
            )
            return response.text

        result_text = exponential_backoff_retry(_moderate)

        # Parse JSON response
        # Remove markdown code blocks if present
        result_text = result_text.strip()
        if result_text.startswith('```'):
            result_text = result_text.split('```')[1]
            if result_text.startswith('json'):
                result_text = result_text[4:]
        result_text = result_text.strip()

        result = json.loads(result_text)

        logger.info(f"Moderation result: approved={result['approved']}, reason={result['reason']}")

        return result

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse moderation response: {e}")
        # Default to rejection on error
        return {
            'approved': False,
            'reason': 'Unable to verify content appropriateness'
        }
    except Exception as e:
        logger.error(f"Moderation error: {e}")
        raise GeminiError(f"Failed to moderate content: {e}")


def moderate_content_sync(transcript: str) -> Dict:
    """Synchronous wrapper for moderate_content"""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    return loop.run_until_complete(moderate_content(transcript))


# ============================================================================
# DJ Script Generation
# ============================================================================

async def generate_dj_script(shoutouts: List[Dict]) -> Dict:
    """
    Generate a cohesive radio show script

    Args:
        shoutouts: List of shoutout dictionaries with 'transcription' field

    Returns:
        Dictionary with:
            - intro: Opening segment
            - segments: List of dicts with 'transition' and 'shoutout_id'
            - outro: Closing segment

    Raises:
        GeminiError: If script generation fails
    """
    try:
        logger.info(f"Generating DJ script for {len(shoutouts)} shoutouts")

        model = genai.GenerativeModel(Config.GEMINI_MODEL)

        # Format shoutouts for prompt
        formatted_shoutouts = []
        for i, shoutout in enumerate(shoutouts, 1):
            formatted_shoutouts.append(
                f"Shout-out #{i} (ID: {shoutout['id']}):\n{shoutout['transcription']}\n"
            )

        shoutouts_text = "\n".join(formatted_shoutouts)

        prompt = f"""
You are a friendly, professional radio DJ for "Friday FM", a weekly workplace radio show featuring employee shout-outs.

Create a cohesive radio show script with:
1. An intro that welcomes listeners and explains the show
2. Smooth transitions between each shout-out that connect themes or add personality
3. An outro that wraps up the show and encourages more participation

Guidelines:
- Be upbeat, warm, and professional
- Keep transitions brief (1-2 sentences)
- Connect shout-outs thematically when possible
- Use a conversational, friendly tone
- Avoid being overly formal or cheesy

Respond ONLY with valid JSON in this exact format:
{{
  "intro": "your opening segment text",
  "segments": [
    {{"transition": "transition text", "shoutout_id": "actual-shoutout-id"}},
    ...
  ],
  "outro": "your closing segment text"
}}

Shout-outs to feature:
{shoutouts_text}
"""

        def _generate():
            response = model.generate_content(prompt)
            return response.text

        result_text = exponential_backoff_retry(_generate)

        # Parse JSON response
        result_text = result_text.strip()
        if result_text.startswith('```'):
            result_text = result_text.split('```')[1]
            if result_text.startswith('json'):
                result_text = result_text[4:]
        result_text = result_text.strip()

        script = json.loads(result_text)

        logger.info("DJ script generated successfully")

        return script

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse DJ script response: {e}")
        raise GeminiError(f"Failed to parse DJ script: {e}")
    except Exception as e:
        logger.error(f"DJ script generation error: {e}")
        raise GeminiError(f"Failed to generate DJ script: {e}")


def generate_dj_script_sync(shoutouts: List[Dict]) -> Dict:
    """Synchronous wrapper for generate_dj_script"""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    return loop.run_until_complete(generate_dj_script(shoutouts))


# ============================================================================
# Text-to-Speech
# ============================================================================

async def generate_tts(text: str, output_path: str) -> str:
    """
    Generate speech from text using Google Cloud TTS

    Args:
        text: Text to convert to speech
        output_path: Path to save audio file

    Returns:
        Path to generated audio file

    Raises:
        GeminiError: If TTS generation fails
    """
    try:
        logger.info(f"Generating TTS for {len(text)} characters")

        # Note: Google Cloud TTS requires separate setup
        # For now, we'll use a placeholder implementation
        # In production, use google-cloud-texttospeech library

        from google.cloud import texttospeech

        # Initialize TTS client
        client = texttospeech.TextToSpeechClient()

        # Configure synthesis input
        synthesis_input = texttospeech.SynthesisInput(text=text)

        # Configure voice
        voice = texttospeech.VoiceSelectionParams(
            language_code=Config.TTS_LANGUAGE_CODE,
            name=Config.TTS_VOICE_NAME
        )

        # Configure audio
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.MP3,
            speaking_rate=1.0,
            pitch=0.0
        )

        # Generate speech
        def _synthesize():
            response = client.synthesize_speech(
                input=synthesis_input,
                voice=voice,
                audio_config=audio_config
            )
            return response.audio_content

        audio_content = exponential_backoff_retry(_synthesize)

        # Save to file
        output_path = Path(output_path)
        with open(output_path, 'wb') as f:
            f.write(audio_content)

        logger.info(f"TTS generated: {output_path}")

        return str(output_path)

    except ImportError:
        logger.error("google-cloud-texttospeech not installed")
        raise GeminiError(
            "TTS not available. Install: pip install google-cloud-texttospeech"
        )
    except Exception as e:
        logger.error(f"TTS generation error: {e}")
        raise GeminiError(f"Failed to generate TTS: {e}")


def generate_tts_sync(text: str, output_path: str) -> str:
    """Synchronous wrapper for generate_tts"""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    return loop.run_until_complete(generate_tts(text, output_path))


# ============================================================================
# Usage Tracking
# ============================================================================

def track_api_usage(operation: str, tokens: Optional[int] = None):
    """
    Track API usage for cost monitoring

    Args:
        operation: Type of operation (transcribe, moderate, script, tts)
        tokens: Number of tokens used (if available)
    """
    # TODO: Implement usage tracking
    # Could log to file or database for cost analysis
    logger.info(f"API usage: {operation}, tokens: {tokens or 'unknown'}")

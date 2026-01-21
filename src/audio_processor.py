"""
Audio processing for mixing, normalization, and episode assembly
"""
import logging
from pathlib import Path
from typing import List, Dict, Optional
from pydub import AudioSegment
from pydub.effects import normalize, compress_dynamic_range
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, TIT2, TDRC, TALB, TPE1

from config import Config


logger = logging.getLogger(__name__)


class AudioProcessorError(Exception):
    """Base exception for audio processing errors"""
    pass


# ============================================================================
# Audio Normalization & Enhancement
# ============================================================================

def normalize_audio(audio: AudioSegment, target_dbfs: float = -20.0) -> AudioSegment:
    """
    Normalize audio to target loudness level

    Args:
        audio: AudioSegment to normalize
        target_dbfs: Target loudness in dBFS (default: -20.0 for broadcast)

    Returns:
        Normalized AudioSegment
    """
    try:
        # Calculate current loudness
        current_dbfs = audio.dBFS

        # Calculate gain adjustment needed
        gain_adjustment = target_dbfs - current_dbfs

        # Apply gain
        normalized = audio.apply_gain(gain_adjustment)

        logger.debug(f"Normalized audio: {current_dbfs:.2f} dBFS -> {normalized.dBFS:.2f} dBFS")

        return normalized

    except Exception as e:
        logger.error(f"Normalization error: {e}")
        return audio  # Return original on error


def remove_silence(audio: AudioSegment, silence_thresh: int = -50,
                   chunk_size: int = 10) -> AudioSegment:
    """
    Remove silence from start and end of audio

    Args:
        audio: AudioSegment to process
        silence_thresh: Silence threshold in dBFS (default: -50)
        chunk_size: Chunk size in milliseconds (default: 10)

    Returns:
        AudioSegment with silence removed
    """
    try:
        # Detect non-silent chunks
        from pydub.silence import detect_nonsilent

        nonsilent_ranges = detect_nonsilent(
            audio,
            min_silence_len=100,  # 100ms minimum silence
            silence_thresh=silence_thresh
        )

        if not nonsilent_ranges:
            return audio

        # Extract audio between first and last non-silent parts
        start = nonsilent_ranges[0][0]
        end = nonsilent_ranges[-1][1]

        trimmed = audio[start:end]

        logger.debug(f"Removed silence: {len(audio)}ms -> {len(trimmed)}ms")

        return trimmed

    except Exception as e:
        logger.error(f"Silence removal error: {e}")
        return audio


def apply_compression(audio: AudioSegment) -> AudioSegment:
    """
    Apply dynamic range compression for even volume

    Args:
        audio: AudioSegment to compress

    Returns:
        Compressed AudioSegment
    """
    try:
        # Apply gentle compression
        compressed = compress_dynamic_range(
            audio,
            threshold=-20.0,
            ratio=4.0,
            attack=5.0,
            release=50.0
        )

        return compressed

    except Exception as e:
        logger.error(f"Compression error: {e}")
        return audio


def process_audio_segment(audio: AudioSegment) -> AudioSegment:
    """
    Apply full audio processing pipeline

    Steps:
        1. Remove silence from start/end
        2. Apply compression
        3. Normalize to target level

    Args:
        audio: AudioSegment to process

    Returns:
        Processed AudioSegment
    """
    # Remove silence
    audio = remove_silence(audio)

    # Apply compression
    audio = apply_compression(audio)

    # Normalize
    audio = normalize_audio(audio, Config.TARGET_LOUDNESS_LUFS)

    return audio


# ============================================================================
# Audio Loading & Conversion
# ============================================================================

def load_audio_file(file_path: str) -> AudioSegment:
    """
    Load audio file in any format

    Args:
        file_path: Path to audio file

    Returns:
        AudioSegment

    Raises:
        AudioProcessorError: If file cannot be loaded
    """
    try:
        file_path = Path(file_path)

        if not file_path.exists():
            raise AudioProcessorError(f"Audio file not found: {file_path}")

        # Detect format from extension
        format_map = {
            '.mp3': 'mp3',
            '.wav': 'wav',
            '.m4a': 'm4a',
            '.ogg': 'ogg',
            '.flac': 'flac'
        }

        file_format = format_map.get(file_path.suffix.lower(), None)

        if file_format:
            audio = AudioSegment.from_file(file_path, format=file_format)
        else:
            # Try auto-detection
            audio = AudioSegment.from_file(file_path)

        logger.debug(f"Loaded audio: {file_path} ({len(audio)}ms)")

        return audio

    except Exception as e:
        logger.error(f"Failed to load audio file {file_path}: {e}")
        raise AudioProcessorError(f"Failed to load audio file: {e}")


def convert_to_standard_format(audio: AudioSegment) -> AudioSegment:
    """
    Convert audio to standard format

    Standard format:
        - Sample rate: 44.1kHz
        - Channels: Mono
        - Format: MP3 (handled by export)

    Args:
        audio: AudioSegment to convert

    Returns:
        Converted AudioSegment
    """
    # Set sample rate
    if audio.frame_rate != Config.AUDIO_SAMPLE_RATE:
        audio = audio.set_frame_rate(Config.AUDIO_SAMPLE_RATE)

    # Set channels
    if audio.channels != Config.AUDIO_CHANNELS:
        audio = audio.set_channels(Config.AUDIO_CHANNELS)

    return audio


# ============================================================================
# Audio Mixing & Crossfading
# ============================================================================

def crossfade_segments(audio1: AudioSegment, audio2: AudioSegment,
                       crossfade_duration: int = 500) -> AudioSegment:
    """
    Crossfade between two audio segments

    Args:
        audio1: First audio segment
        audio2: Second audio segment
        crossfade_duration: Crossfade duration in milliseconds (default: 500)

    Returns:
        Combined AudioSegment with crossfade
    """
    try:
        # Ensure crossfade duration doesn't exceed segment lengths
        crossfade_duration = min(
            crossfade_duration,
            len(audio1),
            len(audio2)
        )

        # Append with crossfade
        combined = audio1.append(audio2, crossfade=crossfade_duration)

        return combined

    except Exception as e:
        logger.error(f"Crossfade error: {e}")
        # Fallback: simple append without crossfade
        return audio1 + audio2


def mix_episode(script: Dict, shoutouts: List[Dict],
                dj_segments: Dict[str, str], output_path: str) -> Dict:
    """
    Mix complete episode from components

    Args:
        script: DJ script with intro, segments, outro
        shoutouts: List of shoutout dictionaries with 'filepath'
        dj_segments: Dictionary mapping segment keys to TTS file paths
            {
                'intro': '/path/to/intro.mp3',
                'transition_0': '/path/to/transition_0.mp3',
                ...
                'outro': '/path/to/outro.mp3'
            }
        output_path: Path to save final episode

    Returns:
        Dictionary with:
            - filepath: Path to final episode
            - duration: Duration in seconds

    Raises:
        AudioProcessorError: If mixing fails
    """
    try:
        logger.info("Starting episode mixing")

        # Track timeline for debugging
        timeline = []
        current_position = 0

        # Initialize with intro
        logger.info("Loading intro")
        episode = load_audio_file(dj_segments['intro'])
        episode = process_audio_segment(episode)
        timeline.append({
            'type': 'intro',
            'start': current_position,
            'duration': len(episode)
        })
        current_position += len(episode)

        # Add each shoutout with transitions
        for i, segment in enumerate(script['segments']):
            shoutout_id = segment['shoutout_id']

            # Find matching shoutout
            shoutout = next((s for s in shoutouts if s['id'] == shoutout_id), None)
            if not shoutout:
                logger.warning(f"Shoutout not found: {shoutout_id}, skipping")
                continue

            # Load and process shoutout audio
            logger.info(f"Loading shoutout {i + 1}/{len(script['segments'])}")
            shoutout_audio = load_audio_file(shoutout['filepath'])
            shoutout_audio = process_audio_segment(shoutout_audio)

            # Crossfade with shoutout
            episode = crossfade_segments(episode, shoutout_audio, crossfade_duration=500)
            timeline.append({
                'type': 'shoutout',
                'id': shoutout_id,
                'start': current_position,
                'duration': len(shoutout_audio)
            })
            current_position += len(shoutout_audio)

            # Load and add transition (if not the last shoutout)
            if i < len(script['segments']) - 1:
                transition_key = f'transition_{i}'
                if transition_key in dj_segments:
                    logger.info(f"Loading transition {i + 1}")
                    transition_audio = load_audio_file(dj_segments[transition_key])
                    transition_audio = process_audio_segment(transition_audio)

                    episode = crossfade_segments(episode, transition_audio, crossfade_duration=300)
                    timeline.append({
                        'type': 'transition',
                        'start': current_position,
                        'duration': len(transition_audio)
                    })
                    current_position += len(transition_audio)

        # Add outro
        logger.info("Loading outro")
        outro_audio = load_audio_file(dj_segments['outro'])
        outro_audio = process_audio_segment(outro_audio)
        episode = crossfade_segments(episode, outro_audio, crossfade_duration=500)
        timeline.append({
            'type': 'outro',
            'start': current_position,
            'duration': len(outro_audio)
        })

        # Convert to standard format
        episode = convert_to_standard_format(episode)

        # Final normalization
        episode = normalize_audio(episode, Config.TARGET_LOUDNESS_LUFS)

        # Export as MP3
        logger.info(f"Exporting episode: {output_path}")
        output_path = Path(output_path)
        episode.export(
            output_path,
            format='mp3',
            bitrate=Config.AUDIO_BITRATE,
            parameters=["-q:a", "2"]  # High quality
        )

        # Get duration
        duration_seconds = len(episode) / 1000

        logger.info(f"Episode mixed successfully: {duration_seconds:.1f}s")

        return {
            'filepath': str(output_path),
            'duration': int(duration_seconds),
            'timeline': timeline
        }

    except Exception as e:
        logger.error(f"Episode mixing error: {e}")
        raise AudioProcessorError(f"Failed to mix episode: {e}")


# ============================================================================
# Metadata & ID3 Tags
# ============================================================================

def add_id3_tags(file_path: str, title: str, date: str,
                artist: str = "Friday FM", album: str = "Friday Shout-outs"):
    """
    Add ID3 tags to MP3 file

    Args:
        file_path: Path to MP3 file
        title: Episode title
        date: Episode date (YYYY-MM-DD)
        artist: Artist name (default: "Friday FM")
        album: Album name (default: "Friday Shout-outs")
    """
    try:
        # Load or create ID3 tags
        try:
            tags = ID3(file_path)
        except:
            tags = ID3()

        # Set tags
        tags['TIT2'] = TIT2(encoding=3, text=title)  # Title
        tags['TPE1'] = TPE1(encoding=3, text=artist)  # Artist
        tags['TALB'] = TALB(encoding=3, text=album)  # Album
        tags['TDRC'] = TDRC(encoding=3, text=date)  # Date

        # Save tags
        tags.save(file_path)

        logger.info(f"Added ID3 tags to {file_path}")

    except Exception as e:
        logger.error(f"Failed to add ID3 tags: {e}")


def get_audio_duration(file_path: str) -> float:
    """
    Get duration of audio file in seconds

    Args:
        file_path: Path to audio file

    Returns:
        Duration in seconds
    """
    try:
        audio = MP3(file_path)
        return audio.info.length
    except Exception as e:
        logger.error(f"Failed to get audio duration: {e}")
        return 0.0


# ============================================================================
# Validation
# ============================================================================

def validate_audio_quality(file_path: str) -> Dict:
    """
    Validate audio quality (no clipping, appropriate levels)

    Args:
        file_path: Path to audio file

    Returns:
        Dictionary with validation results:
            - valid: bool
            - issues: List of issues found
            - peak_level: Peak level in dBFS
            - duration: Duration in seconds
    """
    try:
        audio = load_audio_file(file_path)

        issues = []

        # Check peak level (should be below 0 dBFS)
        peak_level = audio.max_dBFS
        if peak_level > -0.5:
            issues.append(f"Possible clipping: peak level {peak_level:.2f} dBFS")

        # Check if audio is too quiet
        if audio.dBFS < -30:
            issues.append(f"Audio too quiet: {audio.dBFS:.2f} dBFS")

        # Check duration
        duration = len(audio) / 1000
        if duration < 10:
            issues.append(f"Audio too short: {duration:.1f}s")

        return {
            'valid': len(issues) == 0,
            'issues': issues,
            'peak_level': peak_level,
            'duration': duration
        }

    except Exception as e:
        logger.error(f"Audio validation error: {e}")
        return {
            'valid': False,
            'issues': [f"Validation failed: {e}"],
            'peak_level': None,
            'duration': None
        }

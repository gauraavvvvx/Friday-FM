#!/usr/bin/env python3
"""
Friday FM Episode Producer - Automated episode generation script

Usage:
    python produce_episode.py                    # Use current date
    python produce_episode.py --date 2026-01-24  # Specify date
    python produce_episode.py --dry-run          # Test without saving
"""
import sys
import argparse
import logging
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from config import Config
from src import data_manager, gemini_client, audio_processor


# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class EpisodeProductionError(Exception):
    """Raised when episode production fails"""
    pass


class EpisodeProducer:
    """Orchestrates episode production workflow"""

    def __init__(self, episode_date: str = None, dry_run: bool = False):
        """
        Initialize episode producer

        Args:
            episode_date: Episode date (YYYY-MM-DD), defaults to today
            dry_run: If True, don't save episode or update shoutout statuses
        """
        self.episode_date = episode_date or datetime.now().strftime('%Y-%m-%d')
        self.dry_run = dry_run
        self.stats = {
            'total_shoutouts': 0,
            'processed': 0,
            'approved': 0,
            'rejected': 0,
            'errors': 0
        }

        logger.info(f"Initializing episode producer for {self.episode_date}")
        logger.info(f"Dry run: {self.dry_run}")

    def load_unprocessed_shoutouts(self) -> list:
        """Load all unprocessed shoutouts"""
        logger.info("Loading unprocessed shoutouts")
        shoutouts = data_manager.get_shoutouts_by_status('unprocessed')
        self.stats['total_shoutouts'] = len(shoutouts)
        logger.info(f"Found {len(shoutouts)} unprocessed shoutouts")
        return shoutouts

    def process_shoutout(self, shoutout: dict) -> bool:
        """
        Process a single shoutout (transcribe + moderate)

        Args:
            shoutout: Shoutout dictionary

        Returns:
            True if approved, False if rejected
        """
        try:
            shoutout_id = shoutout['id']
            logger.info(f"Processing shoutout {shoutout_id}")

            # Step 1: Transcribe audio
            logger.info(f"Transcribing {shoutout['filepath']}")
            transcription_result = gemini_client.transcribe_audio_sync(
                shoutout['filepath']
            )
            transcription = transcription_result['text']
            logger.info(f"Transcription: {transcription[:100]}...")

            # Step 2: Moderate content
            logger.info("Moderating content")
            moderation_result = gemini_client.moderate_content_sync(transcription)

            # Step 3: Update shoutout
            if moderation_result['approved']:
                logger.info(f"Shoutout approved: {shoutout_id}")
                if not self.dry_run:
                    data_manager.update_shoutout(shoutout_id, {
                        'status': 'processed',
                        'transcription': transcription
                    })
                self.stats['approved'] += 1
                return True
            else:
                logger.warning(f"Shoutout rejected: {moderation_result['reason']}")
                if not self.dry_run:
                    data_manager.update_shoutout(shoutout_id, {
                        'status': 'rejected',
                        'transcription': transcription,
                        'rejected_reason': moderation_result['reason']
                    })
                self.stats['rejected'] += 1
                return False

        except Exception as e:
            logger.error(f"Error processing shoutout {shoutout['id']}: {e}")
            self.stats['errors'] += 1
            return False

    def generate_dj_script(self, approved_shoutouts: list) -> dict:
        """
        Generate DJ script for approved shoutouts

        Args:
            approved_shoutouts: List of approved shoutout dictionaries

        Returns:
            DJ script dictionary
        """
        logger.info(f"Generating DJ script for {len(approved_shoutouts)} shoutouts")

        try:
            script = gemini_client.generate_dj_script_sync(approved_shoutouts)
            logger.info("DJ script generated successfully")
            return script
        except Exception as e:
            logger.error(f"Failed to generate DJ script: {e}")
            raise EpisodeProductionError(f"DJ script generation failed: {e}")

    def generate_dj_tts(self, script: dict) -> dict:
        """
        Generate TTS audio for all DJ segments

        Args:
            script: DJ script dictionary

        Returns:
            Dictionary mapping segment keys to file paths
        """
        logger.info("Generating DJ voice segments")

        dj_segments = {}

        try:
            # Generate intro
            logger.info("Generating intro TTS")
            intro_path = Config.TEMP_DIR / f'intro_{self.episode_date}.mp3'
            gemini_client.generate_tts_sync(script['intro'], str(intro_path))
            dj_segments['intro'] = str(intro_path)

            # Generate transitions
            for i, segment in enumerate(script['segments']):
                logger.info(f"Generating transition {i + 1} TTS")
                transition_path = Config.TEMP_DIR / f'transition_{i}_{self.episode_date}.mp3'
                gemini_client.generate_tts_sync(segment['transition'], str(transition_path))
                dj_segments[f'transition_{i}'] = str(transition_path)

            # Generate outro
            logger.info("Generating outro TTS")
            outro_path = Config.TEMP_DIR / f'outro_{self.episode_date}.mp3'
            gemini_client.generate_tts_sync(script['outro'], str(outro_path))
            dj_segments['outro'] = str(outro_path)

            logger.info(f"Generated {len(dj_segments)} DJ segments")
            return dj_segments

        except Exception as e:
            logger.error(f"Failed to generate TTS: {e}")
            raise EpisodeProductionError(f"TTS generation failed: {e}")

    def mix_episode(self, script: dict, shoutouts: list, dj_segments: dict) -> dict:
        """
        Mix final episode audio

        Args:
            script: DJ script dictionary
            shoutouts: List of shoutout dictionaries
            dj_segments: Dictionary of DJ TTS file paths

        Returns:
            Episode info dictionary (filepath, duration)
        """
        logger.info("Mixing episode audio")

        try:
            # Generate output path
            episode_filename = Config.EPISODE_FILENAME_FORMAT.format(
                date=self.episode_date
            )
            output_path = Config.EPISODES_DIR / episode_filename

            # Mix episode
            episode_info = audio_processor.mix_episode(
                script=script,
                shoutouts=shoutouts,
                dj_segments=dj_segments,
                output_path=str(output_path)
            )

            # Add ID3 tags
            episode_title = Config.EPISODE_TITLE_FORMAT.format(
                date=datetime.strptime(self.episode_date, '%Y-%m-%d').strftime('%B %d, %Y')
            )
            audio_processor.add_id3_tags(
                str(output_path),
                title=episode_title,
                date=self.episode_date
            )

            logger.info(f"Episode mixed successfully: {output_path}")
            return episode_info

        except Exception as e:
            logger.error(f"Failed to mix episode: {e}")
            raise EpisodeProductionError(f"Episode mixing failed: {e}")

    def save_episode_metadata(self, episode_info: dict, shoutout_ids: list,
                             full_transcript: str):
        """
        Save episode metadata to database

        Args:
            episode_info: Episode info from mixer (filepath, duration)
            shoutout_ids: List of shoutout UUIDs included
            full_transcript: Full episode transcript
        """
        logger.info("Saving episode metadata")

        try:
            episode_title = Config.EPISODE_TITLE_FORMAT.format(
                date=datetime.strptime(self.episode_date, '%Y-%m-%d').strftime('%B %d, %Y')
            )

            episode = data_manager.create_episode(
                title=episode_title,
                date=self.episode_date,
                filepath=episode_info['filepath'],
                duration_seconds=episode_info['duration'],
                shoutout_ids=shoutout_ids,
                transcript=full_transcript
            )

            if not self.dry_run:
                data_manager.save_episode(episode)
                logger.info(f"Episode metadata saved: {episode['id']}")
            else:
                logger.info("Dry run: Episode metadata not saved")

        except Exception as e:
            logger.error(f"Failed to save episode metadata: {e}")
            raise EpisodeProductionError(f"Failed to save metadata: {e}")

    def cleanup_temp_files(self, dj_segments: dict):
        """
        Clean up temporary TTS files

        Args:
            dj_segments: Dictionary of TTS file paths
        """
        logger.info("Cleaning up temporary files")

        for key, filepath in dj_segments.items():
            try:
                Path(filepath).unlink(missing_ok=True)
                logger.debug(f"Deleted: {filepath}")
            except Exception as e:
                logger.warning(f"Failed to delete {filepath}: {e}")

    def produce(self) -> dict:
        """
        Run complete episode production pipeline

        Returns:
            Production results dictionary

        Raises:
            EpisodeProductionError: If production fails
        """
        logger.info("=" * 60)
        logger.info("STARTING EPISODE PRODUCTION")
        logger.info("=" * 60)

        try:
            # Step 1: Load unprocessed shoutouts
            shoutouts = self.load_unprocessed_shoutouts()

            if not shoutouts:
                logger.warning("No unprocessed shoutouts found")
                return {
                    'success': False,
                    'message': 'No unprocessed shoutouts available',
                    'stats': self.stats
                }

            # Step 2: Process each shoutout (transcribe + moderate)
            logger.info("\n" + "=" * 60)
            logger.info("PROCESSING SHOUTOUTS")
            logger.info("=" * 60)

            approved_shoutouts = []
            for i, shoutout in enumerate(shoutouts, 1):
                logger.info(f"\nProcessing shoutout {i}/{len(shoutouts)}")
                if self.process_shoutout(shoutout):
                    # Reload shoutout to get updated transcription
                    updated_shoutout = data_manager.get_shoutout(shoutout['id'])
                    approved_shoutouts.append(updated_shoutout)
                self.stats['processed'] += 1

            if not approved_shoutouts:
                logger.warning("No approved shoutouts after moderation")
                return {
                    'success': False,
                    'message': 'No shoutouts passed content moderation',
                    'stats': self.stats
                }

            logger.info(f"\n{len(approved_shoutouts)} shoutouts approved")

            # Step 3: Generate DJ script
            logger.info("\n" + "=" * 60)
            logger.info("GENERATING DJ SCRIPT")
            logger.info("=" * 60)

            script = self.generate_dj_script(approved_shoutouts)

            # Step 4: Generate TTS for DJ segments
            logger.info("\n" + "=" * 60)
            logger.info("GENERATING DJ VOICE")
            logger.info("=" * 60)

            dj_segments = self.generate_dj_tts(script)

            # Step 5: Mix episode
            logger.info("\n" + "=" * 60)
            logger.info("MIXING EPISODE")
            logger.info("=" * 60)

            episode_info = self.mix_episode(script, approved_shoutouts, dj_segments)

            # Step 6: Build full transcript
            full_transcript = self._build_full_transcript(script, approved_shoutouts)

            # Step 7: Save episode metadata
            if not self.dry_run:
                shoutout_ids = [s['id'] for s in approved_shoutouts]
                self.save_episode_metadata(episode_info, shoutout_ids, full_transcript)

            # Step 8: Cleanup
            self.cleanup_temp_files(dj_segments)

            logger.info("\n" + "=" * 60)
            logger.info("EPISODE PRODUCTION COMPLETE")
            logger.info("=" * 60)
            logger.info(f"Episode: {episode_info['filepath']}")
            logger.info(f"Duration: {episode_info['duration']}s")
            logger.info(f"Shoutouts included: {len(approved_shoutouts)}")

            return {
                'success': True,
                'episode': episode_info,
                'stats': self.stats
            }

        except EpisodeProductionError as e:
            logger.error(f"Production failed: {e}")
            return {
                'success': False,
                'message': str(e),
                'stats': self.stats
            }
        except Exception as e:
            logger.error(f"Unexpected error: {e}", exc_info=True)
            return {
                'success': False,
                'message': f"Unexpected error: {e}",
                'stats': self.stats
            }

    def _build_full_transcript(self, script: dict, shoutouts: list) -> str:
        """Build full episode transcript"""
        lines = []

        # Intro
        lines.append("[DJ Intro]")
        lines.append(script['intro'])
        lines.append("")

        # Segments
        for i, segment in enumerate(script['segments']):
            shoutout = next((s for s in shoutouts if s['id'] == segment['shoutout_id']), None)
            if shoutout:
                lines.append(f"[DJ Transition]")
                lines.append(segment['transition'])
                lines.append("")
                lines.append(f"[Shout-out from {shoutout['caller']}]")
                lines.append(shoutout['transcription'])
                lines.append("")

        # Outro
        lines.append("[DJ Outro]")
        lines.append(script['outro'])

        return "\n".join(lines)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Produce Friday FM episode from unprocessed shoutouts'
    )
    parser.add_argument(
        '--date',
        help='Episode date (YYYY-MM-DD), defaults to today',
        default=None
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Test run without saving episode or updating statuses'
    )

    args = parser.parse_args()

    # Validate configuration
    try:
        Config.validate()
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)

    # Run production
    producer = EpisodeProducer(
        episode_date=args.date,
        dry_run=args.dry_run
    )

    result = producer.produce()

    # Print summary
    print("\n" + "=" * 60)
    print("PRODUCTION SUMMARY")
    print("=" * 60)
    print(f"Success: {result['success']}")
    if not result['success']:
        print(f"Message: {result.get('message', 'Unknown error')}")
    print(f"Total shoutouts: {result['stats']['total_shoutouts']}")
    print(f"Processed: {result['stats']['processed']}")
    print(f"Approved: {result['stats']['approved']}")
    print(f"Rejected: {result['stats']['rejected']}")
    print(f"Errors: {result['stats']['errors']}")
    print("=" * 60)

    sys.exit(0 if result['success'] else 1)


if __name__ == '__main__':
    main()

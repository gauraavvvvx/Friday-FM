/**
 * Friday FM Audio Player
 * Handles audio playback, controls, and persistence
 */

// Global state
let currentEpisode = {
    filepath: null,
    title: null,
    id: null
};

let isPlaying = false;
let isMuted = false;

// DOM elements (initialized after DOM loads)
let audioElement;
let playPauseBtn;
let playPauseIcon;
let progressBar;
let currentTimeEl;
let durationEl;
let volumeControl;
let volumeIcon;
let playerTitle;
let audioPlayer;

/**
 * Initialize player when DOM is ready
 */
document.addEventListener('DOMContentLoaded', () => {
    // Get DOM elements
    audioElement = document.getElementById('audioElement');
    playPauseBtn = document.getElementById('playPauseBtn');
    playPauseIcon = document.getElementById('playPauseIcon');
    progressBar = document.getElementById('progressBar');
    currentTimeEl = document.getElementById('currentTime');
    durationEl = document.getElementById('duration');
    volumeControl = document.getElementById('volumeControl');
    volumeIcon = document.getElementById('volumeIcon');
    playerTitle = document.getElementById('playerTitle');
    audioPlayer = document.getElementById('audioPlayer');

    // Set up event listeners
    if (audioElement) {
        audioElement.addEventListener('loadedmetadata', handleLoadedMetadata);
        audioElement.addEventListener('timeupdate', handleTimeUpdate);
        audioElement.addEventListener('ended', handleEnded);
        audioElement.addEventListener('error', handleError);
    }

    // Restore volume from localStorage
    const savedVolume = localStorage.getItem('player_volume');
    if (savedVolume && volumeControl) {
        volumeControl.value = savedVolume;
        setVolume(savedVolume);
    }

    // Keyboard shortcuts
    document.addEventListener('keydown', handleKeyboard);

    console.log('Friday FM Player initialized');
});

/**
 * Load and play an episode
 */
function loadEpisode(filepath, title, episodeId) {
    console.log(`Loading episode: ${title}`);

    // Update state
    currentEpisode.filepath = filepath;
    currentEpisode.title = title;
    currentEpisode.id = episodeId;

    // Update UI
    if (playerTitle) {
        playerTitle.textContent = title;
    }

    // Load audio
    if (audioElement) {
        audioElement.src = filepath;
        audioElement.load();

        // Try to restore saved position
        const savedPosition = localStorage.getItem(`episode_${episodeId}_position`);
        if (savedPosition) {
            audioElement.currentTime = parseFloat(savedPosition);
        }

        // Auto-play
        audioElement.play()
            .then(() => {
                isPlaying = true;
                updatePlayPauseButton();
            })
            .catch(err => {
                console.error('Playback failed:', err);
                alert('Failed to play episode. Please try again.');
            });
    }

    // Show player
    if (audioPlayer) {
        audioPlayer.style.display = 'block';
    }
}

/**
 * Toggle play/pause
 */
function togglePlayPause() {
    if (!audioElement || !currentEpisode.filepath) {
        return;
    }

    if (isPlaying) {
        audioElement.pause();
        isPlaying = false;
    } else {
        audioElement.play()
            .then(() => {
                isPlaying = true;
            })
            .catch(err => {
                console.error('Playback failed:', err);
            });
    }

    updatePlayPauseButton();
}

/**
 * Update play/pause button icon
 */
function updatePlayPauseButton() {
    if (playPauseIcon) {
        playPauseIcon.textContent = isPlaying ? '⏸️' : '▶️';
    }
}

/**
 * Seek to position
 */
function seekAudio(value) {
    if (!audioElement || !audioElement.duration) {
        return;
    }

    const time = (value / 100) * audioElement.duration;
    audioElement.currentTime = time;
}

/**
 * Set volume
 */
function setVolume(value) {
    if (!audioElement) {
        return;
    }

    const volume = value / 100;
    audioElement.volume = volume;

    // Update icon
    updateVolumeIcon(volume);

    // Save to localStorage
    localStorage.setItem('player_volume', value);
}

/**
 * Toggle mute
 */
function toggleMute() {
    if (!audioElement) {
        return;
    }

    isMuted = !isMuted;
    audioElement.muted = isMuted;

    updateVolumeIcon(isMuted ? 0 : audioElement.volume);
}

/**
 * Update volume icon based on level
 */
function updateVolumeIcon(volume) {
    if (!volumeIcon) {
        return;
    }

    if (volume === 0) {
        volumeIcon.textContent = '🔇';
    } else if (volume < 0.5) {
        volumeIcon.textContent = '🔉';
    } else {
        volumeIcon.textContent = '🔊';
    }
}

/**
 * Format time in MM:SS
 */
function formatTime(seconds) {
    if (isNaN(seconds) || seconds === Infinity) {
        return '0:00';
    }

    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

/**
 * Handle metadata loaded
 */
function handleLoadedMetadata() {
    console.log('Audio metadata loaded');

    // Update duration
    if (durationEl && audioElement) {
        durationEl.textContent = formatTime(audioElement.duration);
    }

    // Reset progress
    if (progressBar) {
        progressBar.value = 0;
    }
}

/**
 * Handle time update
 */
function handleTimeUpdate() {
    if (!audioElement || !progressBar || !currentTimeEl) {
        return;
    }

    // Update current time
    currentTimeEl.textContent = formatTime(audioElement.currentTime);

    // Update progress bar
    if (audioElement.duration) {
        const progress = (audioElement.currentTime / audioElement.duration) * 100;
        progressBar.value = progress;
    }

    // Save position periodically (every 5 seconds)
    if (currentEpisode.id && Math.floor(audioElement.currentTime) % 5 === 0) {
        localStorage.setItem(
            `episode_${currentEpisode.id}_position`,
            audioElement.currentTime
        );
    }
}

/**
 * Handle playback ended
 */
function handleEnded() {
    console.log('Episode ended');
    isPlaying = false;
    updatePlayPauseButton();

    // Clear saved position
    if (currentEpisode.id) {
        localStorage.removeItem(`episode_${currentEpisode.id}_position`);
    }

    // Reset progress
    if (progressBar) {
        progressBar.value = 0;
    }
}

/**
 * Handle playback error
 */
function handleError(event) {
    console.error('Audio error:', event);
    alert('Error playing audio. Please try again or choose a different episode.');
    isPlaying = false;
    updatePlayPauseButton();
}

/**
 * Handle keyboard shortcuts
 */
function handleKeyboard(event) {
    // Only handle if player is visible and not typing in input
    if (!audioPlayer || audioPlayer.style.display === 'none') {
        return;
    }

    if (event.target.tagName === 'INPUT' || event.target.tagName === 'TEXTAREA') {
        return;
    }

    switch(event.key) {
        case ' ':
        case 'k':
            event.preventDefault();
            togglePlayPause();
            break;

        case 'ArrowLeft':
            event.preventDefault();
            if (audioElement) {
                audioElement.currentTime = Math.max(0, audioElement.currentTime - 10);
            }
            break;

        case 'ArrowRight':
            event.preventDefault();
            if (audioElement) {
                audioElement.currentTime = Math.min(
                    audioElement.duration,
                    audioElement.currentTime + 10
                );
            }
            break;

        case 'ArrowUp':
            event.preventDefault();
            if (volumeControl) {
                const newVolume = Math.min(100, parseInt(volumeControl.value) + 10);
                volumeControl.value = newVolume;
                setVolume(newVolume);
            }
            break;

        case 'ArrowDown':
            event.preventDefault();
            if (volumeControl) {
                const newVolume = Math.max(0, parseInt(volumeControl.value) - 10);
                volumeControl.value = newVolume;
                setVolume(newVolume);
            }
            break;

        case 'm':
            event.preventDefault();
            toggleMute();
            break;

        case '0':
            event.preventDefault();
            if (audioElement) {
                audioElement.currentTime = 0;
            }
            break;
    }
}

/**
 * Save playback position before page unload
 */
window.addEventListener('beforeunload', () => {
    if (currentEpisode.id && audioElement) {
        localStorage.setItem(
            `episode_${currentEpisode.id}_position`,
            audioElement.currentTime
        );
    }
});

// Export functions for use in templates
window.loadEpisode = loadEpisode;
window.togglePlayPause = togglePlayPause;
window.seekAudio = seekAudio;
window.setVolume = setVolume;
window.toggleMute = toggleMute;

console.log('Friday FM Player script loaded');

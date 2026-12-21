import os
import random
from PyQt6.QtCore import QObject, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer


class AudioPlayer(QObject):
    position_changed = pyqtSignal(int)
    duration_changed = pyqtSignal(int)
    state_changed = pyqtSignal(bool)
    track_changed = pyqtSignal(int)
    error_occurred = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.media = QMediaPlayer()
        self.audio = QAudioOutput()
        self.media.setAudioOutput(self.audio)

        self.queue = []
        self.shuffle_order = []
        self.current_index = -1
        self.is_shuffle = False
        self.is_repeat = False

        self.media.positionChanged.connect(self.position_changed.emit)
        self.media.durationChanged.connect(self.duration_changed.emit)
        self.media.playbackStateChanged.connect(self.on_state_changed)
        self.media.mediaStatusChanged.connect(self.on_media_status_changed)

    def active_queue(self):
        return self.shuffle_order if self.is_shuffle else self.queue

    def current_track(self):
        active = self.active_queue()
        return active[self.current_index] if 0 <= self.current_index < len(active) else None

    def build_shuffle_order(self, current_track):
        rest = [t for t in self.queue if t["id"] != current_track["id"]]
        random.shuffle(rest)
        self.shuffle_order = [current_track] + rest
        self.current_index = 0

    def play_current(self):
        active = self.active_queue()
        if not active:
            return
        attempts = 0
        while attempts < len(active) and 0 <= self.current_index < len(active):
            track = active[self.current_index]
            if self.load_and_play(track["file_path"]):
                self.track_changed.emit(track["id"])
                return
            attempts += 1
            if self.current_index + 1 < len(active) and attempts < len(active):
                self.current_index += 1
            else:
                self.media.stop()
                return

    def set_queue(self, tracks, start_index=0):
        self.queue = list(tracks)
        if not self.queue:
            self.shuffle_order = []
            self.current_index = -1
            return
        start_index = max(0, min(start_index, len(self.queue) - 1))
        if self.is_shuffle:
            self.build_shuffle_order(self.queue[start_index])
        else:
            self.shuffle_order = []
            self.current_index = start_index
        self.play_current()

    def remove_track(self, track_id):
        current = self.current_track()
        removed_current = current is not None and current["id"] == track_id
        if removed_current:
            self.media.stop()
        self.queue = [t for t in self.queue if t["id"] != track_id]
        self.shuffle_order = [t for t in self.shuffle_order if t["id"] != track_id]
        if removed_current or current is None:
            self.current_index = -1
        else:
            self.current_index = next(
                (i for i, t in enumerate(self.active_queue()) if t["id"] == current["id"]),
                -1,
            )

    def play_next(self):
        if not self.queue:
            return
        active = self.active_queue()
        if self.current_index + 1 < len(active):
            self.current_index += 1
            self.play_current()
        else:
            self.media.stop()

    def play_prev(self):
        if not self.queue:
            return
        if self.current_index <= 0:
            return
        if self.media.position() > 15000:
            self.media.setPosition(0)
            self.media.play()
            return
        self.current_index -= 1
        self.play_current()

    def toggle_shuffle(self):
        current = self.current_track()
        self.is_shuffle = not self.is_shuffle
        if not self.queue:
            self.shuffle_order = []
            self.current_index = -1
            return self.is_shuffle
        if self.is_shuffle:
            self.build_shuffle_order(current if current is not None else self.queue[0])
        else:
            self.shuffle_order = []
            self.current_index = next(
                (i for i, t in enumerate(self.queue) if current and t["id"] == current["id"]),
                0,
            )
        return self.is_shuffle

    def toggle_repeat(self):
        self.is_repeat = not self.is_repeat
        return self.is_repeat

    def load_and_play(self, file_path):
        if not os.path.exists(file_path):
            self.error_occurred.emit(f"Файл не найден:\n{file_path}")
            return False
        self.media.setSource(QUrl.fromLocalFile(file_path))
        self.media.play()
        return True

    def is_playing(self):
        return self.media.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def toggle_play_pause(self):
        if not self.queue:
            return
        self.media.pause() if self.is_playing() else self.media.play()

    def set_position(self, ms):
        self.media.setPosition(ms)

    def set_volume(self, value):
        self.audio.setVolume(value / 100)

    def on_state_changed(self, state):
        self.state_changed.emit(state == QMediaPlayer.PlaybackState.PlayingState)

    def on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            if self.is_repeat:
                self.media.setPosition(0)
                self.media.play()
            else:
                self.play_next()

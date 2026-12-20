import random
from PyQt6.QtCore import QObject, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer


class AudioPlayer(QObject):
    position_changed = pyqtSignal(int)
    duration_changed = pyqtSignal(int)
    state_changed = pyqtSignal(bool)
    track_changed = pyqtSignal(int)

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
        self.media.playbackStateChanged.connect(self._on_state_changed)
        self.media.mediaStatusChanged.connect(self._on_media_status_changed)

    def active_queue(self):
        return self.shuffle_order if self.is_shuffle else self.queue

    def current_track(self):
        active = self.active_queue()
        if 0 <= self.current_index < len(active):
            return active[self.current_index]
        return None

    def _build_shuffle_order(self, current_track):
        rest = [t for t in self.queue if t["id"] != current_track["id"]]
        random.shuffle(rest)
        self.shuffle_order = [current_track] + rest
        self.current_index = 0

    def _play_current(self):
        track = self.current_track()
        if track is not None:
            self.load_and_play(track["file_path"])
            self.track_changed.emit(track["id"])

    def set_queue(self, tracks, start_index=0):
        self.queue = list(tracks)
        if not self.queue:
            self.shuffle_order = []
            self.current_index = -1
            return

        start_index = max(0, min(start_index, len(self.queue) - 1))
        if self.is_shuffle:
            self._build_shuffle_order(self.queue[start_index])
        else:
            self.shuffle_order = []
            self.current_index = start_index

        self._play_current()

    def play_next(self):
        active = self.active_queue()
        if not active:
            return

        if self.current_index + 1 < len(active):
            self.current_index += 1
            self._play_current()
        else:
            self.media.stop()

    def play_prev(self):
        active = self.active_queue()
        if not active or self.current_index <= 0:
            return

        if self.media.position() > 15_000:
            self.media.setPosition(0)
            self.media.play()
            return

        self.current_index -= 1
        self._play_current()

    def toggle_shuffle(self):
        current = self.current_track()
        self.is_shuffle = not self.is_shuffle

        if not self.queue:
            self.shuffle_order = []
            self.current_index = -1
            return self.is_shuffle

        if self.is_shuffle:
            start_track = current if current is not None else self.queue[0]
            self._build_shuffle_order(start_track)
        else:
            self.shuffle_order = []
            if current is not None:
                for i, track in enumerate(self.queue):
                    if track["id"] == current["id"]:
                        self.current_index = i
                        break
            else:
                self.current_index = 0

        return self.is_shuffle

    def toggle_repeat(self):
        self.is_repeat = not self.is_repeat
        return self.is_repeat

    def load_and_play(self, file_path):
        self.media.setSource(QUrl.fromLocalFile(file_path))
        self.media.play()

    def toggle_play_pause(self):
        if self.media.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media.pause()
        else:
            self.media.play()

    def set_position(self, ms):
        self.media.setPosition(ms)

    def set_volume(self, value):
        self.audio.setVolume(value / 100)

    def _on_state_changed(self, state):
        is_playing = (state == QMediaPlayer.PlaybackState.PlayingState)
        self.state_changed.emit(is_playing)

    def _on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            if self.is_repeat:
                self.media.setPosition(0)
                self.media.play()
            else:
                self.play_next()





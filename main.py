import sys
import os
from mutagen import File, MutagenError
from mutagen.id3 import ID3
from PyQt6 import uic
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import (QApplication, QWidget, QMainWindow, QDialog, QFileDialog, QDialogButtonBox,
                             QTableWidgetItem, QAbstractItemView, QColorDialog)
from player import AudioPlayer
from db import Database

class TrackWidget(QWidget):
    play_requested = pyqtSignal(str)
    like_requested = pyqtSignal(int)

    def __init__(self, filepath, show_controls=True, track_id=None, is_favorite=False):
        super().__init__()
        uic.loadUi("designs/track_widget.ui", self)
        self.filepath = filepath
        self.track_id = track_id
        self.like_btn.setCheckable(True)
        self.like_btn.setChecked(bool(is_favorite))
        self.get_track_metadata(filepath)
        self.event_handle()
        if not show_controls:
            self.play_btn.hide()
            self.like_btn.hide()

    def event_handle(self):
        self.play_btn.clicked.connect(self.play)
        self.like_btn.clicked.connect(self.like)

    def play(self):
        self.play_requested.emit(self.filepath)

    def like(self):
        if self.track_id is not None:
            self.like_requested.emit(self.track_id)

    def get_track_metadata(self, file_path):
        title = os.path.splitext(os.path.basename(file_path))[0]
        author = "Неизвестный исполнитель"
        cover_bytes = None

        try:
            # Название и исполнитель (работает для mp3, ogg, flac)
            audio = File(file_path, easy=True)
            if audio:
                title = audio.get("title", [title])[0]
                author = audio.get("artist", [author])[0]

            # Обложка (для mp3 с ID3-тегами)
            tags = ID3(file_path)
            for key in tags.keys():
                if key.startswith("APIC"):
                    cover_bytes = tags[key].data
                    break
        except MutagenError:
            pass

        self.title.setText(title)
        self.author.setText(author)
        if cover_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(cover_bytes):
                pixmap = pixmap.scaled(
                    self.cover_pixmap.maximumSize(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.cover_pixmap.setPixmap(pixmap)



class PlayerBar(QWidget):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/playerBar.ui", self)
        self.player = AudioPlayer()
        self.shuffle_btn.setCheckable(True)
        self.repeat_btn.setCheckable(True)
        self.event_handle()

    def event_handle(self):
        self.pause_play_btn.clicked.connect(self.player.toggle_play_pause)
        self.next_btn.clicked.connect(self.player.play_next)
        self.prev_btn.clicked.connect(self.player.play_prev)
        self.shuffle_btn.clicked.connect(self._on_shuffle_clicked)
        self.repeat_btn.clicked.connect(self._on_repeat_clicked)
        self.slider.sliderMoved.connect(self.player.set_position)
        self.player.duration_changed.connect(self.update_duration)
        self.player.position_changed.connect(self.update_position)
        self.player.track_changed.connect(self._on_track_changed)
        self.player.state_changed.connect(self._on_state_changed)

    def _on_shuffle_clicked(self):
        self.shuffle_btn.setChecked(self.player.toggle_shuffle())

    def _on_repeat_clicked(self):
        self.repeat_btn.setChecked(self.player.toggle_repeat())

    def _on_track_changed(self, _track_id):
        track = self.player.current_track()
        if track is not None:
            self.title.setText(track["title"])

    def _on_state_changed(self, is_playing):
        self.pause_play_btn.setText("||" if is_playing else "|>")

    def update_position(self, value):
        self.slider.setValue(value)

    def update_duration(self, duration):
        self.slider.setRange(0, duration)
    '''НЕ ЗАБЫТЬ СДЕЛАТЬ ПОЛЗУНОК ГРОМКОСТИ'''


class CreateAlbumDialog(QDialog):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/createAlbumDialog.ui", self)

        self.name = ""
        self.color = "black"
        self.files = []

        self.album_preview.setColumnCount(1)
        self.album_preview.setHorizontalHeaderLabels(["Название"])
        self.album_preview.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.album_preview.horizontalHeader().setStretchLastSection(True)

        self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setText("Создать")
        self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")

        self.event_handle()

    def event_handle(self):
        self.upload_tracks_btn.clicked.connect(self.upload_tracks)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        self.change_mixtape_color_btn.clicked.connect(self._change_color)

    def upload_tracks(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Выбрать треки",
            "",
            "Audio (*.mp3 *.wav *.ogg)"
        )

        for path in files:
            if path in self.files:
                continue
            self.files.append(path)

            title = os.path.basename(path)

            row = self.album_preview.rowCount()
            self.album_preview.insertRow(row)
            self.album_preview.setCellWidget(row, 0, TrackWidget(path, show_controls=False))

        self.album_preview.resizeRowsToContents()

    def _change_color(self):
       color = QColorDialog.getColor(QColor(self.color), self, "Выберите цвет")
       if color.isValid():
           self.color = color.name()



class MixtapePlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/mainWindow.ui", self)

        self.db = Database()
        self.all_tracks = []

        self.event_handle()
        self.initUI()

    def initUI(self):
        self.player_bar = PlayerBar()
        self.centralwidget.layout().addWidget(self.player_bar)
        self.player_bar.hide()

        self.all_tracks_table.setColumnCount(1)
        self.all_tracks_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.all_tracks_table.horizontalHeader().setStretchLastSection(True)
        self.all_tracks_table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.load_all_tracks()

    def load_all_tracks(self):
        self.all_tracks = self.db.get_all_tracks()
        self.all_tracks_table.setRowCount(0)
        for row, track in enumerate(self.all_tracks):
            self.all_tracks_table.insertRow(row)
            widget = TrackWidget(
                track["file_path"],
                track_id=track["id"],
                is_favorite=track["is_favorite"],
            )
            widget.play_requested.connect(
                lambda _fp, idx=row: self.player_bar.player.set_queue(self.all_tracks, idx)
            )
            widget.like_requested.connect(self.db.toggle_favorite)
            self.all_tracks_table.setCellWidget(row, 0, widget)
        self.all_tracks_table.resizeRowsToContents()


    def event_handle(self):
        self.to_albums_btn.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.load_btn.clicked.connect(self.open_create_album)
        self.to_all_tracks_btn.clicked.connect(self.open_all_tracks)
        self.to_home_btn_1.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.to_home_btn_2.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.stack.currentChanged.connect(
            lambda: self.player_bar.hide() if self.stack.currentIndex() == 0 else self.player_bar.show()
        )

    def open_all_tracks(self):
        self.load_all_tracks()
        self.stack.setCurrentIndex(2)

    def open_create_album(self):
        dialog = CreateAlbumDialog()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            name = dialog.name_le.text().strip()
            color = dialog.color
            files = dialog.files

            self.db.create_album(name, color, files)
            self.load_all_tracks()





if __name__ == "__main__":
    app = QApplication(sys.argv)
    exe = MixtapePlayer()
    exe.show()
    sys.exit(app.exec())
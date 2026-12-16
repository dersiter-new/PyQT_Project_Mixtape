import sys
import os
from PyQt6 import uic
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QApplication, QWidget, QMainWindow, QDialog, QFileDialog, QDialogButtonBox,
                             QTableWidgetItem, QAbstractItemView, QColorDialog)
from player import AudioPlayer
from db import Database


class PlayerBar(QWidget):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/playerBar.ui", self)
        self.player = AudioPlayer()
        self.player.load_and_play("Korn_-_Blind_47872776 (1).mp3")
        self.event_handle()

    def event_handle(self):
        self.pause_play_btn.clicked.connect(self.player.toggle_play_pause)
        self.slider.sliderMoved.connect(self.player.set_position)
        self.player.duration_changed.connect(self.update_duration)
        self.player.position_changed.connect(self.update_position)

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
            self.album_preview.setItem(row, 0, QTableWidgetItem(title))

    def _change_color(self):
       color = QColorDialog.getColor(QColor(self.color), self, "Выберите цвет")
       if color.isValid():
           self.color = color.name()



class MixtapePlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/mainWindow.ui", self)

        self.db = Database()

        self.event_handle()
        self.initUI()

    def initUI(self):
        self.player_bar = PlayerBar()
        self.centralwidget.layout().addWidget(self.player_bar)
        self.player_bar.hide()


    def event_handle(self):
        self.to_albums_btn.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.load_btn.clicked.connect(self.open_create_album)
        self.to_all_tracks_btn.clicked.connect(lambda: self.stack.setCurrentIndex(2))
        self.to_home_btn_1.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.to_home_btn_2.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.stack.currentChanged.connect(
            lambda: self.player_bar.hide() if self.stack.currentIndex() == 0 else self.player_bar.show()
        )

    def open_create_album(self):
        dialog = CreateAlbumDialog()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            name = dialog.name_le.text().strip()
            color = dialog.color
            files = dialog.files

            self.db.create_album(name, color, files)





if __name__ == "__main__":
    app = QApplication(sys.argv)
    exe = MixtapePlayer()
    exe.show()
    sys.exit(app.exec())
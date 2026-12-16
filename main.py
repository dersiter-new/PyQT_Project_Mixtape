import sys
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QWidget, QMainWindow
from player import AudioPlayer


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



class MixtapePlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/mainWindow.ui", self)
        self.event_handle()
        self.initUI()

    def initUI(self):
        self.player_bar = PlayerBar()
        self.centralwidget.layout().addWidget(self.player_bar)
        self.player_bar.hide()


    def event_handle(self):
        self.to_albums_btn.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.load_btn.clicked.connect(lambda: print("upload new file"))
        self.to_all_tracks_btn.clicked.connect(lambda: self.stack.setCurrentIndex(2))
        self.to_home_btn_1.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.to_home_btn_2.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.stack.currentChanged.connect(
            lambda: self.player_bar.hide() if self.stack.currentIndex() == 0 else self.player_bar.show()
        )




if __name__ == "__main__":
    app = QApplication(sys.argv)
    exe = MixtapePlayer()
    exe.show()
    sys.exit(app.exec())
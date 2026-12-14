import sys
from PyQt6 import uic
from PyQt6.QtWidgets import QApplication, QMainWindow


class MixtapePlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/mainWindow.ui", self)
        self.event_handle()

    def event_handle(self):
        self.to_albums_btn.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.load_btn.clicked.connect(lambda: print("upload new file"))
        self.to_all_tracks_btn.clicked.connect(lambda: self.stack.setCurrentIndex(2))
        self.to_home_btn_1.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.to_home_btn_2.clicked.connect(lambda: self.stack.setCurrentIndex(0))



if __name__ == "__main__":
    app = QApplication(sys.argv)
    exe = MixtapePlayer()
    exe.show()
    sys.exit(app.exec())
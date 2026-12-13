import sys
from PyQt6.QtWidgets import QApplication, QMainWindow


class MixtapePlayer(QMainWindow):
    def __init__(self):
        super().__init__()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    exe = MixtapePlayer()
    exe.show()
    sys.exit(app.exec())
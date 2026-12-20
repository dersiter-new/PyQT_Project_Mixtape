import sys
import os
from mutagen import File, MutagenError
from mutagen.id3 import ID3
from PyQt6 import uic
from PyQt6.QtCore import Qt, QEasingCurve, QPoint, QPropertyAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import (QApplication, QWidget, QMainWindow, QDialog, QFileDialog, QDialogButtonBox,
                             QListWidgetItem, QAbstractItemView, QColorDialog, QGraphicsDropShadowEffect)
from player import AudioPlayer
from db import Database

CASSETTE_W = 240
CASSETTE_H = 150
CASSETTE_STEP_Y = 118       # 32 px overlap for stacked look
CASSETTE_X_NORMAL = 28      # tucked slightly to the right
CASSETTE_X_SELECTED = 2     # slides smoothly left when selected


class CassetteWidget(QWidget):
    clicked = pyqtSignal(int)

    def __init__(self, album_id, name, color_hex, parent=None):
        super().__init__(parent)
        uic.loadUi("designs/cassette_widget.ui", self)
        self.album_id = album_id
        self.album_name = name
        self.album_color = color_hex
        self.is_selected = False
        self.is_playing = False
        self.base_y = 0

        self.render()
        self.album_title.setText(name)

        self.shadow = QGraphicsDropShadowEffect(self.cassette_card)
        self.shadow.setOffset(0, 0)
        self.shadow.setEnabled(False)
        self.cassette_card.setGraphicsEffect(self.shadow)

        self.pulse_anim = QPropertyAnimation(self.shadow, b"blurRadius", self)
        self.pulse_anim.setDuration(1400)
        self.pulse_anim.setStartValue(16)
        self.pulse_anim.setKeyValueAt(0.5, 38)
        self.pulse_anim.setEndValue(16)
        self.pulse_anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.pulse_anim.setLoopCount(-1)
        self.pulse_anim.valueChanged.connect(self.repaint_parent)

        self.slide_anim = QPropertyAnimation(self, b"pos", self)
        self.slide_anim.setDuration(220)
        self.slide_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.slide_anim.valueChanged.connect(self.repaint_parent)

        self.set_selected(False, animate=False)

    def render(self):
        sx, sy = CASSETTE_W / 160.0, CASSETTE_H / 100.0
        pixmap = QPixmap(CASSETTE_W, CASSETTE_H)
        pixmap.fill(Qt.GlobalColor.transparent)

        base_color = QColor(self.album_color) if self.album_color else QColor("#3A3D45")
        if not base_color.isValid():
            base_color = QColor("#3A3D45")

        painter = QPainter(pixmap)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(base_color)
        painter.drawRoundedRect(
            round(6 * sx), round(6 * sy),
            round(148 * sx), round(88 * sy),
            round(5 * sx), round(5 * sy),
        )
        template = QPixmap("assets/cassette_template.png")
        if not template.isNull():
            scaled = template.scaled(
                CASSETTE_W, CASSETTE_H,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            painter.drawPixmap(0, 0, scaled)
        painter.end()
        self.cassette_image.setPixmap(pixmap)

    def repaint_parent(self):
        parent = self.parentWidget()
        if parent is not None:
            parent.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.album_id)
        super().mousePressEvent(event)

    def set_base_y(self, y: int):
        self.base_y = y
        target_x = CASSETTE_X_SELECTED if self.is_selected else CASSETTE_X_NORMAL
        self.move(target_x, y)

    def set_selected(self, selected, animate=True):
        self.is_selected = bool(selected)
        target_x = CASSETTE_X_SELECTED if self.is_selected else CASSETTE_X_NORMAL
        target_pos = QPoint(target_x, self.base_y)

        if self.is_selected:
            self.raise_()

        if animate and self.pos() != target_pos:
            self.slide_anim.stop()
            self.slide_anim.setStartValue(self.pos())
            self.slide_anim.setEndValue(target_pos)
            self.slide_anim.start()
        else:
            self.slide_anim.stop()
            self.move(target_pos)

        self.update_shadow()

    def set_playing(self, playing):
        self.is_playing = bool(playing)
        self.update_shadow()

    def update_shadow(self):
        if self.is_playing:
            self.shadow.setEnabled(True)
            self.shadow.setColor(QColor(74, 158, 255, 220))
            if self.pulse_anim.state() != QPropertyAnimation.State.Running:
                self.pulse_anim.start()
        elif self.is_selected:
            self.pulse_anim.stop()
            self.shadow.setEnabled(True)
            self.shadow.setBlurRadius(20)
            self.shadow.setColor(QColor(74, 158, 255, 165))
        else:
            self.pulse_anim.stop()
            self.shadow.setEnabled(False)


class TrackWidget(QWidget):
    play_requested = pyqtSignal(str)
    like_requested = pyqtSignal(int)

    def __init__(self, filepath, show_controls=True, track_id=None, is_favorite=False):
        super().__init__()
        uic.loadUi("designs/track_widget.ui", self)
        self.filepath = filepath
        self.track_id = track_id
        self.is_playing = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.like_btn.setCheckable(True)
        self.like_btn.setChecked(bool(is_favorite))
        self.get_track_metadata(filepath)
        self.event_handle()
        if not show_controls:
            self.play_btn.hide()
            self.like_btn.hide()

    def set_playing(self, is_playing: bool):
        self.is_playing = is_playing
        if is_playing:
            self.setStyleSheet(
                "QWidget#Form {"
                "  background: rgba(74, 158, 255, 45);"
                "  border: 1px solid rgba(74, 158, 255, 130);"
                "  border-radius: 6px;"
                "}"
            )
            self.title.setStyleSheet("color: #2f80ed;")
        else:
            self.setStyleSheet("")
            self.title.setStyleSheet("")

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
        self.shuffle_btn.clicked.connect(self.on_shuffle_clicked)
        self.repeat_btn.clicked.connect(self.on_repeat_clicked)
        self.slider.sliderMoved.connect(self.player.set_position)
        self.player.duration_changed.connect(self.update_duration)
        self.player.position_changed.connect(self.update_position)
        self.player.track_changed.connect(self.on_track_changed)
        self.player.state_changed.connect(self.on_state_changed)

    def on_shuffle_clicked(self):
        self.shuffle_btn.setChecked(self.player.toggle_shuffle())

    def on_repeat_clicked(self):
        self.repeat_btn.setChecked(self.player.toggle_repeat())

    def on_track_changed(self, track_id):
        track = self.player.current_track()
        if track is not None:
            self.title.setText(track["title"])

    def on_state_changed(self, is_playing):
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

        self.album_preview.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.album_preview.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.album_preview.setSpacing(4)
        self.album_preview.setUniformItemSizes(True)

        self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setText("Создать")
        self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")

        self.event_handle()

    def event_handle(self):
        self.upload_tracks_btn.clicked.connect(self.upload_tracks)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        self.change_mixtape_color_btn.clicked.connect(self.change_color)

    def upload_tracks(self):
        files, ok = QFileDialog.getOpenFileNames(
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

            item = QListWidgetItem(self.album_preview)
            widget = TrackWidget(path, show_controls=False)
            item.setSizeHint(widget.sizeHint())
            self.album_preview.addItem(item)
            self.album_preview.setItemWidget(item, widget)

    def change_color(self):
       color = QColorDialog.getColor(QColor(self.color), self, "Выберите цвет")
       if color.isValid():
           self.color = color.name()



class MixtapePlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/mainWindow.ui", self)

        self.db = Database()
        self.all_tracks = []
        self.albums = []
        self.cassette_widgets = []
        self.selected_album_id = None
        self.album_tracks = []
        self.playing_album_id = None

        self.event_handle()
        self.initUI()

    def initUI(self):
        self.player_bar = PlayerBar()
        self.centralwidget.layout().addWidget(self.player_bar)
        self.player_bar.hide()
        self.player_bar.player.track_changed.connect(self.highlight_current_track)
        self.player_bar.player.state_changed.connect(self.update_cassette_playing_states)

        for lst in (self.all_tracks_list, self.album_tracks_list):
            lst.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            lst.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            lst.setSpacing(4)
            lst.setUniformItemSizes(True)

        self.albums_scroll.verticalScrollBar().setSingleStep(15)
        self.albums_scroll_content.setAutoFillBackground(True)

        self.load_all_tracks()
        self.load_albums()

    def populate_track_list(self, list_widget, tracks, on_play):
        list_widget.clear()
        for row, track in enumerate(tracks):
            item = QListWidgetItem(list_widget)
            widget = TrackWidget(
                track["file_path"],
                track_id=track["id"],
                is_favorite=track["is_favorite"],
            )
            widget.play_requested.connect(lambda fp, idx=row: on_play(idx))
            widget.like_requested.connect(self.db.toggle_favorite)
            item.setSizeHint(widget.sizeHint())
            list_widget.addItem(item)
            list_widget.setItemWidget(item, widget)

    def play_from_all_tracks(self, idx):
        self.playing_album_id = None
        self.player_bar.player.set_queue(self.all_tracks, idx)
        self.update_cassette_playing_states()

    def play_from_album(self, idx):
        self.playing_album_id = self.selected_album_id
        self.player_bar.player.set_queue(self.album_tracks, idx)
        self.update_cassette_playing_states()

    def update_cassette_playing_states(self, is_playing=None):
        if is_playing is None:
            from PyQt6.QtMultimedia import QMediaPlayer
            is_playing = (
                self.player_bar.player.media.playbackState() == QMediaPlayer.PlaybackState.PlayingState
            )
        for widget in self.cassette_widgets:
            active = bool(is_playing) and (widget.album_id == self.playing_album_id)
            widget.set_playing(active)

    def highlight_current_track(self, track_id=None):
        if track_id is None:
            current = self.player_bar.player.current_track()
            track_id = current["id"] if current is not None else None
        for lst in (self.all_tracks_list, self.album_tracks_list):
            for row in range(lst.count()):
                widget = lst.itemWidget(lst.item(row))
                if widget is not None:
                    widget.set_playing(track_id is not None and widget.track_id == track_id)
        self.update_cassette_playing_states()

    def load_all_tracks(self):
        self.all_tracks = self.db.get_all_tracks()
        self.populate_track_list(self.all_tracks_list, self.all_tracks, self.play_from_all_tracks)
        self.highlight_current_track()

    def load_albums(self):
        for widget in self.cassette_widgets:
            widget.deleteLater()
        self.cassette_widgets = []

        self.albums = self.db.get_all_albums()
        container = self.albums_scroll_content
        top_pad = 6
        bottom_pad = 24
        for idx, album in enumerate(self.albums):
            widget = CassetteWidget(album["id"], album["name"], album["cassette_style"], parent=container)
            widget.clicked.connect(self.select_album)
            widget.set_base_y(top_pad + idx * CASSETTE_STEP_Y)
            widget.show()
            self.cassette_widgets.append(widget)

        total_h = top_pad + bottom_pad + (
            (len(self.albums) - 1) * CASSETTE_STEP_Y + 178 if self.albums else 0
        )
        container.setFixedSize(CASSETTE_X_NORMAL + 268 + 8, max(total_h, 100))

        if self.albums:
            ids = [a["id"] for a in self.albums]
            target_id = self.selected_album_id if self.selected_album_id in ids else ids[0]
            self.select_album(target_id, animate=False)
        else:
            self.selected_album_id = None
            self.album_tracks = []
            self.album_tracks_list.clear()
            self.selected_album_title.setText("Нет альбомов")

    def select_album(self, album_id, animate: bool = True):
        self.selected_album_id = album_id
        selected_name = ""
        selected_widget = None
        for widget in self.cassette_widgets:
            is_sel = widget.album_id == album_id
            widget.set_selected(is_sel, animate=animate)
            if is_sel:
                selected_name = widget.album_name
                selected_widget = widget
        if selected_widget is not None:
            selected_widget.raise_()

        self.selected_album_title.setText(selected_name)
        self.album_tracks = self.db.get_album_tracks(album_id)
        self.populate_track_list(self.album_tracks_list, self.album_tracks, self.play_from_album)
        self.highlight_current_track()

    def event_handle(self):
        self.to_albums_btn.clicked.connect(self.open_albums)
        self.load_btn.clicked.connect(self.open_create_album)
        self.to_all_tracks_btn.clicked.connect(self.open_all_tracks)
        self.to_home_btn_1.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.to_home_btn_2.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.stack.currentChanged.connect(
            lambda: self.player_bar.hide() if self.stack.currentIndex() == 0 else self.player_bar.show()
        )

    def open_albums(self):
        self.load_albums()
        self.stack.setCurrentIndex(1)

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
            self.load_albums()





if __name__ == "__main__":
    app = QApplication(sys.argv)
    exe = MixtapePlayer()
    exe.show()
    sys.exit(app.exec())
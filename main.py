import os
import sys
from mutagen import File, MutagenError
from mutagen.id3 import ID3
from PyQt6 import uic
from PyQt6.QtCore import Qt, QRectF, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QColorDialog, QDialog,
    QDialogButtonBox, QFileDialog, QFrame, QListWidgetItem, QMainWindow,
    QMenu, QMessageBox, QPushButton, QWidget,
)
from cassette_widget import (
    ALBUMS_SCROLL_MAX_W, CASSETTE_MAX_W, CASSETTE_PAD, CassetteWidget, build_cassette_pixmap,
)
from db import Database
from player import AudioPlayer

FAVORITES_ALBUM_ID = 0
FAVORITES_ALBUM_NAME = "Любимое"
FAVORITES_ALBUM_COLOR = "#C2598A"

CASSETTE_COLORS = [
    "#262930",  # угольный
    "#B83232",  # вишнёвый
    "#D96B27",  # оранжевый
    "#D9A726",  # горчичный
    "#3B8E56",  # изумрудный
    "#2A7B7C",  # бирюзовый
    "#3465A4",  # синий
    "#6B4C9A",  # фиолетовый
    "#C2598A",  # розовый
    "#B8B0A0",  # кремовый
]


def read_track_metadata(file_path):
    title = os.path.splitext(os.path.basename(file_path))[0]
    author = "Неизвестный исполнитель"
    cover_bytes = None
    try:
        audio = File(file_path, easy=True)
        if audio:
            title = audio.get("title", [title])[0]
            author = audio.get("artist", [author])[0]
        tags = ID3(file_path)
        for key in tags.keys():
            if key.startswith("APIC"):
                cover_bytes = tags[key].data
                break
    except MutagenError:
        pass
    return title, author, cover_bytes


def format_time(ms):
    seconds = max(0, int(ms) // 1000)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def set_cover_pixmap(label, cover_bytes):
    if cover_bytes:
        pixmap = QPixmap()
        if pixmap.loadFromData(cover_bytes):
            label.setPixmap(pixmap.scaled(
                label.maximumSize(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))
            return
    label.clear()


class TrackWidget(QFrame):
    play_requested = pyqtSignal(int)
    like_requested = pyqtSignal(int)
    delete_requested = pyqtSignal(int)

    def __init__(self, filepath, show_controls=True, track_id=None, is_favorite=False, row=0):
        super().__init__()
        uic.loadUi("designs/track_widget.ui", self)
        self.filepath = filepath
        self.track_id = track_id
        self.row = row
        self.is_playing = False
        self.like_btn.setCheckable(True)
        self.like_btn.setChecked(bool(is_favorite))
        self.get_track_metadata(filepath)
        self.event_handle()
        if not show_controls:
            self.play_btn.hide()
            self.like_btn.hide()

    def set_playing(self, is_playing, is_active_audio=False):
        self.is_playing = is_playing
        self.play_btn.setText("||" if is_active_audio else "|>")
        if is_playing:
            self.setStyleSheet(
                "QFrame#Form { background: rgba(74, 158, 255, 45); "
                "border: 1px solid rgba(74, 158, 255, 130); border-radius: 6px; }"
            )
            self.title.setStyleSheet("color: #2f80ed;")
        else:
            self.setStyleSheet("")
            self.title.setStyleSheet("")

    def contextMenuEvent(self, event):
        if self.track_id is None:
            return
        menu = QMenu(self)
        delete_action = menu.addAction("Удалить трек")
        if menu.exec(event.globalPos()) == delete_action:
            self.delete_requested.emit(self.track_id)

    def event_handle(self):
        self.play_btn.clicked.connect(lambda: self.play_requested.emit(self.row))
        self.like_btn.clicked.connect(lambda: self.track_id is not None and self.like_requested.emit(self.track_id))

    def get_track_metadata(self, file_path):
        title, author, cover_bytes = read_track_metadata(file_path)
        self.title.setText(title)
        self.author.setText(author)
        set_cover_pixmap(self.cover_pixmap, cover_bytes)


class PlayerBar(QWidget):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/playerBar.ui", self)
        self.player = AudioPlayer()
        self.shuffle_btn.setCheckable(True)
        self.repeat_btn.setCheckable(True)
        self.like_btn.setCheckable(True)
        self.event_handle()

    def event_handle(self):
        self.pause_play_btn.clicked.connect(self.player.toggle_play_pause)
        self.next_btn.clicked.connect(self.player.play_next)
        self.prev_btn.clicked.connect(self.player.play_prev)
        self.shuffle_btn.clicked.connect(lambda: self.shuffle_btn.setChecked(self.player.toggle_shuffle()))
        self.repeat_btn.clicked.connect(lambda: self.repeat_btn.setChecked(self.player.toggle_repeat()))
        self.slider.sliderMoved.connect(self.player.set_position)
        self.slider.sliderMoved.connect(lambda pos: self.curr_pos.setText(format_time(pos)))
        self.player.duration_changed.connect(self.on_duration_changed)
        self.player.position_changed.connect(self.on_position_changed)
        self.player.track_changed.connect(self.on_track_changed)
        self.player.state_changed.connect(lambda playing: self.pause_play_btn.setText("||" if playing else "|>"))

    def on_duration_changed(self, dur):
        self.slider.setRange(0, dur)
        self.dur.setText(format_time(dur))

    def on_position_changed(self, pos):
        if not self.slider.isSliderDown():
            self.slider.setValue(pos)
            self.curr_pos.setText(format_time(pos))

    def on_track_changed(self, track_id):
        track = self.player.current_track()
        if track is None:
            return
        title, author, cover_bytes = read_track_metadata(track["file_path"])
        self.title.setText(title)
        self.author.setText(author)
        set_cover_pixmap(self.cover_pixmap, cover_bytes)
        self.curr_pos.setText("00:00")
        self.like_btn.setChecked(bool(track["is_favorite"]))
    '''НЕ ЗАБЫТЬ СДЕЛАТЬ ПОЛЗУНОК ГРОМКОСТИ'''


class CreateAlbumDialog(QDialog):
    def __init__(self, name="", color="#262930", files=None, title="Создать альбом", ok_text="Создать"):
        super().__init__()
        uic.loadUi("designs/createAlbumDialog.ui", self)
        self.setWindowTitle(title)
        self.color = color
        self.files = []
        self.color_buttons = []
        self.name_le.setText(name)

        self.album_preview.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.album_preview.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.album_preview.setSpacing(4)
        self.album_preview.setUniformItemSizes(True)

        self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setText(ok_text)
        self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        if files:
            self.add_track_paths(files)

        self.init_color_presets()
        self.update_cassette_preview()

        self.upload_tracks_btn.clicked.connect(self.upload_tracks)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        self.change_mixtape_color_btn.clicked.connect(self.change_color)
        self.name_le.textChanged.connect(self.update_cassette_preview)

    def init_color_presets(self):
        for idx, hex_color in enumerate(CASSETTE_COLORS):
            btn = QPushButton()
            btn.setFixedSize(36, 36)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(hex_color)
            btn.clicked.connect(lambda checked, c=hex_color: self.select_preset_color(c))
            self.color_presets_layout.addWidget(btn, idx // 5, idx % 5)
            self.color_buttons.append((btn, hex_color))
        self.update_preset_styles()

    def update_preset_styles(self):
        curr = QColor(self.color).name().lower()
        for btn, hex_color in self.color_buttons:
            is_active = QColor(hex_color).name().lower() == curr
            border = "3px solid #FFFFFF" if is_active else "1px solid rgba(0, 0, 0, 120)"
            btn.setStyleSheet(f"QPushButton {{ background: {hex_color}; border: {border}; border-radius: 6px; }}")

    def select_preset_color(self, hex_color):
        self.color = hex_color
        self.update_preset_styles()
        self.update_cassette_preview()

    def update_cassette_preview(self):
        w, h = 320, 200
        pixmap = build_cassette_pixmap(self.color, w, h)
        painter = QPainter(pixmap)
        painter.setFont(QFont("Comic Sans MS", 15, QFont.Weight.Bold))
        painter.setPen(QColor("#18181A"))
        text = self.name_le.text().strip() or "Без названия"
        painter.drawText(QRectF(44, 38, 232, 36), Qt.AlignmentFlag.AlignCenter, text)
        painter.end()
        self.mixtap_preview.setPixmap(pixmap)

    def add_track_paths(self, files):
        for path in files:
            if path in self.files:
                continue
            self.files.append(path)
            item = QListWidgetItem(self.album_preview)
            widget = TrackWidget(path, show_controls=False)
            item.setSizeHint(widget.sizeHint())
            self.album_preview.addItem(item)
            self.album_preview.setItemWidget(item, widget)

    def upload_tracks(self):
        files, ok = QFileDialog.getOpenFileNames(self, "Выбрать треки", "", "Audio (*.mp3 *.wav *.ogg)")
        self.add_track_paths(files)

    def change_color(self):
        color = QColorDialog.getColor(QColor(self.color), self, "Выберите цвет")
        if color.isValid():
            self.color = color.name()
            self.update_preset_styles()
            self.update_cassette_preview()


class MixtapePlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("designs/mainWindow.ui", self)
        self.db = Database()
        self.all_tracks = []
        self.displayed_all_tracks = []
        self.track_meta = {}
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
        self.player_bar.player.state_changed.connect(lambda playing: self.highlight_current_track(is_playing_now=playing))
        self.player_bar.player.error_occurred.connect(lambda msg: QMessageBox.warning(self, "Ошибка воспроизведения", msg))
        self.player_bar.like_btn.clicked.connect(self.on_bar_like_clicked)

        for lst in (self.all_tracks_list, self.album_tracks_list):
            lst.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            lst.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            lst.setSpacing(4)
            lst.setUniformItemSizes(True)

        self.albums_scroll.setMaximumWidth(ALBUMS_SCROLL_MAX_W)
        self.albums_scroll.verticalScrollBar().setSingleStep(15)
        self.albums_scroll.verticalScrollBar().raise_()
        self.albums_scroll_content.setAutoFillBackground(True)

        self.load_all_tracks()
        self.load_albums()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.layout_cassettes()

    def layout_cassettes(self):
        if not self.cassette_widgets:
            self.albums_scroll_content.setFixedSize(max(self.albums_scroll.viewport().width(), 100), 100)
            return
        avail_w = max(self.albums_scroll.viewport().width(), 240)
        slide_offset = max(14, round(avail_w * 0.06))
        actions_reserve = max(48, round(avail_w * 0.18))
        card_w = min(CASSETTE_MAX_W, max(190, avail_w - CASSETTE_PAD * 2 - actions_reserve - slide_offset))
        card_h = round(card_w * 100 / 160)
        step_y = round(card_h * 0.78)
        top_pad, bottom_pad = 4, 12

        for idx, widget in enumerate(self.cassette_widgets):
            widget.set_card_size(card_w, card_h)
            widget.set_layout_coords(slide_offset, 0, top_pad + idx * step_y)
            if widget.is_selected:
                widget.raise_()

        total_h = top_pad + bottom_pad + (len(self.cassette_widgets) - 1) * step_y + card_h + CASSETTE_PAD * 2
        self.albums_scroll_content.setFixedSize(avail_w, max(total_h, 100))
        self.albums_scroll.verticalScrollBar().raise_()

    def populate_track_list(self, list_widget, tracks, play_slot):
        list_widget.clear()
        for row, track in enumerate(tracks):
            item = QListWidgetItem(list_widget)
            widget = TrackWidget(track["file_path"], track_id=track["id"], is_favorite=track["is_favorite"], row=row)
            widget.play_requested.connect(play_slot)
            widget.like_requested.connect(self.toggle_track_favorite)
            widget.delete_requested.connect(self.delete_track)
            item.setSizeHint(widget.sizeHint())
            list_widget.addItem(item)
            list_widget.setItemWidget(item, widget)

    def on_bar_like_clicked(self):
        current = self.player_bar.player.current_track()
        if current is None:
            self.player_bar.like_btn.setChecked(False)
            return
        self.toggle_track_favorite(current["id"])

    def toggle_track_favorite(self, track_id):
        new_val = bool(self.db.toggle_favorite(track_id))
        current = self.player_bar.player.current_track()
        if current is not None and current["id"] == track_id:
            self.player_bar.like_btn.setChecked(new_val)
        for lst in (self.all_tracks_list, self.album_tracks_list):
            for row in range(lst.count()):
                widget = lst.itemWidget(lst.item(row))
                if widget is not None and widget.track_id == track_id:
                    widget.like_btn.setChecked(new_val)
        if self.selected_album_id == FAVORITES_ALBUM_ID:
            self.album_tracks = self.db.get_favorite_tracks()
            self.populate_track_list(self.album_tracks_list, self.album_tracks, self.play_from_album)
            self.highlight_current_track()

    def play_from_all_tracks(self, idx):
        self.playing_album_id = None
        self.player_bar.player.set_queue(self.displayed_all_tracks, idx)
        self.update_cassette_playing_states()

    def play_from_album(self, idx):
        self.playing_album_id = self.selected_album_id
        self.player_bar.player.set_queue(self.album_tracks, idx)
        self.update_cassette_playing_states()

    def update_cassette_playing_states(self, is_playing=None):
        if is_playing is None:
            is_playing = self.player_bar.player.is_playing()
        for widget in self.cassette_widgets:
            widget.set_playing(is_playing and widget.album_id == self.playing_album_id)

    def highlight_current_track(self, track_id=None, is_playing_now=None):
        if track_id is None:
            current = self.player_bar.player.current_track()
            track_id = current["id"] if current is not None else None
        if is_playing_now is None:
            is_playing_now = self.player_bar.player.is_playing()
        for lst in (self.all_tracks_list, self.album_tracks_list):
            for row in range(lst.count()):
                widget = lst.itemWidget(lst.item(row))
                if widget is not None:
                    is_curr = track_id is not None and widget.track_id == track_id
                    widget.set_playing(is_curr, is_curr and is_playing_now)
        self.update_cassette_playing_states(is_playing_now)

    def load_all_tracks(self):
        self.all_tracks = self.db.get_all_tracks()
        self.displayed_all_tracks = list(self.all_tracks)
        self.populate_track_list(self.all_tracks_list, self.all_tracks, self.play_from_all_tracks)
        self.track_meta = {}
        for row in range(self.all_tracks_list.count()):
            widget = self.all_tracks_list.itemWidget(self.all_tracks_list.item(row))
            if widget is not None:
                self.track_meta[widget.track_id] = (widget.title.text(), widget.author.text())
        if self.track_search.text().strip():
            self.filter_all_tracks()
        else:
            self.highlight_current_track()

    def filter_all_tracks(self):
        query = self.track_search.text().strip().lower()
        if not query:
            filtered = list(self.all_tracks)
        else:
            by_title = []
            by_author = []
            for track in self.all_tracks:
                meta_title, meta_author = self.track_meta.get(track["id"], (track["title"], ""))
                if query in meta_title.lower() or query in track["title"].lower():
                    by_title.append(track)
                elif query in meta_author.lower():
                    by_author.append(track)
            filtered = by_title + by_author
        self.displayed_all_tracks = filtered
        self.populate_track_list(self.all_tracks_list, filtered, self.play_from_all_tracks)
        self.highlight_current_track()

    def load_albums(self):
        for widget in self.cassette_widgets:
            widget.deleteLater()
        self.cassette_widgets = []

        self.albums = [
            {"id": FAVORITES_ALBUM_ID, "name": FAVORITES_ALBUM_NAME, "cassette_style": FAVORITES_ALBUM_COLOR}
        ] + list(self.db.get_all_albums())
        for album in self.albums:
            is_fav_album = album["id"] == FAVORITES_ALBUM_ID
            widget = CassetteWidget(
                album["id"], album["name"], album["cassette_style"],
                parent=self.albums_scroll_content, readonly=is_fav_album,
            )
            widget.clicked.connect(self.select_album)
            widget.play_requested.connect(self.play_album)
            widget.edit_requested.connect(self.edit_album)
            widget.delete_requested.connect(self.delete_album)
            widget.show()
            self.cassette_widgets.append(widget)

        self.layout_cassettes()
        ids = [a["id"] for a in self.albums]
        self.select_album(self.selected_album_id if self.selected_album_id in ids else FAVORITES_ALBUM_ID, animate=False)

    def select_album(self, album_id, animate=True):
        if animate and self.selected_album_id == album_id:
            return
        self.selected_album_id = album_id
        selected_name = ""
        selected_widget = None
        for widget in self.cassette_widgets:
            is_sel = widget.album_id == album_id
            widget.set_selected(is_sel, animate=animate)
            if is_sel:
                selected_name, selected_widget = widget.album_name, widget
        if selected_widget is not None:
            selected_widget.raise_()

        self.selected_album_title.setText(selected_name)
        if album_id == FAVORITES_ALBUM_ID:
            self.album_tracks = self.db.get_favorite_tracks()
        else:
            self.album_tracks = self.db.get_album_tracks(album_id)
        self.populate_track_list(self.album_tracks_list, self.album_tracks, self.play_from_album)
        self.highlight_current_track()

    def event_handle(self):
        self.to_albums_btn.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.to_all_tracks_btn.clicked.connect(lambda: self.stack.setCurrentIndex(2))
        self.to_home_btn_1.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.to_home_btn_2.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.load_btn.clicked.connect(self.open_create_album)
        self.track_search.textChanged.connect(self.filter_all_tracks)
        self.stack.currentChanged.connect(self.on_page_changed)

    def on_page_changed(self, index):
        self.player_bar.setVisible(index != 0)
        if index == 1:
            self.load_albums()
        elif index == 2:
            self.load_all_tracks()

    def open_albums(self):
        self.stack.setCurrentIndex(1)

    def open_all_tracks(self):
        self.stack.setCurrentIndex(2)

    def delete_track(self, track_id):
        track = next((t for t in list(self.all_tracks) + list(self.album_tracks) if t["id"] == track_id), None)
        if track is None:
            return
        answer = QMessageBox.question(
            self, "Удалить трек", f"Удалить трек «{track['title']}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.player_bar.player.remove_track(track_id)
            self.db.delete_track(track_id)
            self.load_all_tracks()
            self.load_albums()

    def play_album(self, album_id):
        if self.selected_album_id != album_id:
            self.select_album(album_id)
        if self.album_tracks:
            self.play_from_album(0)

    def edit_album(self, album_id):
        if album_id == FAVORITES_ALBUM_ID:
            return
        album = next((a for a in self.albums if a["id"] == album_id), None)
        if album is None:
            return
        files = [t["file_path"] for t in self.db.get_album_tracks(album_id)]
        dialog = CreateAlbumDialog(album["name"], album["cassette_style"], files, "Изменить альбом", "Сохранить")
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.db.update_album(album_id, dialog.name_le.text().strip(), dialog.color, dialog.files)
            self.load_all_tracks()
            self.load_albums()

    def delete_album(self, album_id):
        if album_id == FAVORITES_ALBUM_ID:
            return
        album = next((a for a in self.albums if a["id"] == album_id), None)
        if album is None:
            return
        answer = QMessageBox.warning(
            self, "Удалить альбом", f"Удалить альбом «{album['name']}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.db.delete_album(album_id)
            if self.playing_album_id == album_id:
                self.player_bar.player.media.stop()
                self.playing_album_id = None
            if self.selected_album_id == album_id:
                self.selected_album_id = None
            self.load_albums()

    def open_create_album(self):
        dialog = CreateAlbumDialog()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.db.create_album(dialog.name_le.text().strip(), dialog.color, dialog.files)
            self.load_all_tracks()
            self.load_albums()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    exe = MixtapePlayer()
    exe.show()
    sys.exit(app.exec())

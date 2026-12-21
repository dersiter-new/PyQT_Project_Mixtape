from PyQt6 import uic
from PyQt6.QtCore import Qt, QEasingCurve, QPoint, QPropertyAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QWidget, QGraphicsDropShadowEffect

CASSETTE_PAD = 10            # отступ вокруг карточки под тень
CASSETTE_ACTIONS_W = 36      # минимальный резерв справа под кнопки
CASSETTE_W = 240             # стартовая ширина карточки
CASSETTE_H = 150             # стартовая высота карточки
CASSETTE_MAX_W = 424         # потолок ширины (Full HD)
ALBUMS_SCROLL_MAX_W = 472    # потолок ширины правой колонки (Full HD)


def build_cassette_pixmap(color_hex, width, height):
    sx, sy = width / 160.0, height / 100.0
    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.GlobalColor.transparent)

    color = QColor(color_hex)
    if not color.isValid():
        color = QColor("#3A3D45")

    painter = QPainter(pixmap)
    painter.setPen(Qt.PenStyle.NoPen)  # контур уже нарисован в PNG
    painter.setBrush(color)
    painter.drawRoundedRect(round(6 * sx), round(6 * sy), round(148 * sx), round(88 * sy), round(5 * sx), round(5 * sy))
    template = QPixmap("assets/cassette_template.png")
    if not template.isNull():
        painter.drawPixmap(0, 0, template.scaled(
            width, height,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.FastTransformation,
        ))
    painter.end()
    return pixmap


class CassetteWidget(QWidget):
    clicked = pyqtSignal(int)
    play_requested = pyqtSignal(int)
    edit_requested = pyqtSignal(int)
    delete_requested = pyqtSignal(int)

    def __init__(self, album_id, name, color_hex, parent=None, readonly=False):
        super().__init__(parent)
        uic.loadUi("designs/cassette_widget.ui", self)

        self.album_id = album_id
        self.album_name = name
        self.album_color = color_hex
        self.readonly = readonly
        self.is_selected = False
        self.is_playing = False
        self.base_y = 0
        self.x_normal = 16
        self.x_selected = 0
        self.card_w = CASSETTE_W
        self.card_h = CASSETTE_H
        self.actions_hidden_pos = QPoint(0, 0)
        self.actions_shown_pos = QPoint(0, 0)

        self.album_title.setText(name)
        self.actions_panel.lower()

        self.play_album_btn.clicked.connect(lambda: self.play_requested.emit(self.album_id))
        self.edit_album_btn.clicked.connect(lambda: self.edit_requested.emit(self.album_id))
        self.delete_album_btn.clicked.connect(lambda: self.delete_requested.emit(self.album_id))
        if self.readonly:
            self.edit_album_btn.hide()
            self.delete_album_btn.hide()

        self.shadow = QGraphicsDropShadowEffect(self.cassette_card)
        self.shadow.setOffset(0, 0)
        self.shadow.setEnabled(False)
        self.cassette_card.setGraphicsEffect(self.shadow)

        # Пульсация тени: 14 -> 40 -> 14 по кругу
        self.pulse_anim = QPropertyAnimation(self.shadow, b"blurRadius", self)
        self.pulse_anim.setDuration(1400)
        self.pulse_anim.setStartValue(14)
        self.pulse_anim.setKeyValueAt(0.5, 40)
        self.pulse_anim.setEndValue(14)
        self.pulse_anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.pulse_anim.setLoopCount(-1)
        self.pulse_anim.valueChanged.connect(self.repaint_parent)

        self.slide_anim = QPropertyAnimation(self, b"pos", self)
        self.slide_anim.setDuration(220)
        self.slide_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.slide_anim.valueChanged.connect(self.repaint_parent)

        self.actions_anim = QPropertyAnimation(self.actions_panel, b"pos", self)
        self.actions_anim.setDuration(200)
        self.actions_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.actions_anim.valueChanged.connect(self.repaint_parent)
        self.actions_anim.finished.connect(lambda: None if self.is_selected else self.actions_panel.hide())

        self.set_card_size(CASSETTE_W, CASSETTE_H)
        self.set_selected(False, animate=False)

    def animate_to(self, anim, widget, target_pos, animate):
        anim.stop()
        if animate and widget.pos() != target_pos:
            anim.setStartValue(widget.pos())
            anim.setEndValue(target_pos)
            anim.start()
        else:
            widget.move(target_pos)

    def set_card_size(self, width, height):
        self.card_w, self.card_h = width, height
        sx, sy = width / 160.0, height / 100.0  # масштаб к PNG 160x100

        # Реальные границы корпуса внутри PNG: x=6..154, y=6..94
        shell_top = CASSETTE_PAD + round(6 * sy)
        shell_h = round(88 * sy)
        shell_right = CASSETTE_PAD + round(154 * sx)

        btn_spacing = max(3, round(shell_h * 0.03))
        btn_h = (shell_h - btn_spacing * 2) // 3
        rem = (shell_h - btn_spacing * 2) - btn_h * 3
        btn_w = max(30, btn_h)
        heights = [btn_h, btn_h + (rem >= 2), btn_h + (rem >= 1)]

        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(0 if self.readonly else btn_spacing)
        font_pt = max(9, round(btn_h * 0.38))
        if self.readonly:
            self.play_album_btn.setFixedSize(btn_w, shell_h)
            font = self.play_album_btn.font()
            font.setPointSize(font_pt)
            self.play_album_btn.setFont(font)
        else:
            for btn, bh in zip((self.delete_album_btn, self.edit_album_btn, self.play_album_btn), heights):
                btn.setFixedSize(btn_w, bh)
                font = btn.font()
                font.setPointSize(font_pt)
                btn.setFont(font)
        self.actions_panel.setFixedSize(btn_w, shell_h)

        self.setFixedSize(width + CASSETTE_PAD * 2 + btn_w, height + CASSETTE_PAD * 2)
        self.cassette_card.setFixedSize(width, height)
        self.cassette_card.move(CASSETTE_PAD, CASSETTE_PAD)
        self.cassette_image.setGeometry(0, 0, width, height)

        self.actions_hidden_pos = QPoint(shell_right - btn_w, shell_top)
        self.actions_shown_pos = QPoint(shell_right + 3, shell_top)
        self.actions_panel.move(self.actions_shown_pos if self.is_selected else self.actions_hidden_pos)
        self.actions_panel.lower()

        self.album_title.setGeometry(round(22 * sx), round(19 * sy), round(116 * sx), round(19 * sy))
        title_font = self.album_title.font()
        title_font.setPointSize(max(9, round(width / 20)))
        self.album_title.setFont(title_font)

        self.render()

    def render(self):
        self.cassette_image.setPixmap(build_cassette_pixmap(self.album_color, self.card_w, self.card_h))

    def repaint_parent(self):
        if self.parentWidget() is not None:
            self.parentWidget().update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.album_id)
        super().mousePressEvent(event)

    def set_layout_coords(self, x_normal, x_selected, y):
        self.x_normal, self.x_selected, self.base_y = x_normal, x_selected, y
        self.move(self.x_selected if self.is_selected else self.x_normal, y)

    def set_selected(self, selected, animate=True):
        selected = bool(selected)
        if animate and self.is_selected == selected:
            return
        self.is_selected = selected

        if self.is_selected:
            self.raise_()
            self.animate_to(self.slide_anim, self, QPoint(self.x_selected, self.base_y), animate)
            self.actions_panel.show()
            if animate:
                self.actions_panel.move(self.actions_hidden_pos)
            self.animate_to(self.actions_anim, self.actions_panel, self.actions_shown_pos, animate)
        else:
            self.animate_to(self.slide_anim, self, QPoint(self.x_normal, self.base_y), animate)
            if animate and self.actions_panel.isVisible():
                self.animate_to(self.actions_anim, self.actions_panel, self.actions_hidden_pos, True)
            else:
                self.actions_anim.stop()
                self.actions_panel.move(self.actions_hidden_pos)
                self.actions_panel.hide()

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

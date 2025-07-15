import sys
import json
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QFileDialog, QPushButton, QVBoxLayout, QWidget, QHBoxLayout
from PySide6.QtGui import QPixmap, QPainter, QPen
from PySide6.QtCore import Qt, QRect
from PySide6.QtCore import QPoint,QSize
class ROIWindow(QLabel):
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        self.start_pos = None
        self.current_rect = None
        self.rects = []
        self.history = []  # undo stack
        self.future = []   # redo stack
        self.selected_index = None
        self.drag_offset = None
        self.last_click_pos = None
        self.is_dragging = False
        self.pixmap_orig = None
        self.setStyleSheet("border: 1px solid gray; background-color: lightgray;")
    def load_image(self, path):
        self.pixmap_orig = QPixmap(path)
        label_size = self.size()
        new_width = max(1, label_size.width() - 2)
        new_height = max(1, label_size.height() - 2)
        scaled_pixmap = self.pixmap_orig.scaled(
            new_width,
            new_height,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.setPixmap(scaled_pixmap)
        self.rects = []
        self.history = []
        self.future = []
        self.update()

    def mousePressEvent(self, event):
        self.setFocus()
        pos = event.position().toPoint()
        self.last_click_pos = pos

        if event.button() == Qt.LeftButton:
            clicked_index = self.get_rect_index_at(pos)
            if clicked_index is not None:
                if self.selected_index == clicked_index:
                    rect = self.rects[clicked_index]
                    self.drag_offset = pos - rect.topLeft()
                    self.is_dragging = True
                else:
                    self.selected_index = clicked_index
                    self.start_pos = pos
                    self.current_rect = None
                    self.drag_offset = None
                    self.is_dragging = False
            else:
                self.start_pos = pos
                self.current_rect = None
                self.selected_index = None
                self.drag_offset = None
                self.is_dragging = False
                self.update()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self.start_pos:
            self.selected_index = None
            self.current_rect = QRect(self.start_pos, pos).normalized()
            self.update()
        elif self.is_dragging and self.selected_index is not None and self.drag_offset:
            rect = self.rects[self.selected_index]
            new_top_left = pos - self.drag_offset
            self.rects[self.selected_index] = QRect(new_top_left, rect.size())
            self.update()

    def mouseReleaseEvent(self, event):
        pos = event.position().toPoint()
        if self.start_pos:
            rect = QRect(self.start_pos, pos).normalized()
            if rect.width() > 5 and rect.height() > 5:
                self.history.append(list(self.rects))
                self.rects.append(rect)
                self.future.clear()
            self.start_pos = None
            self.current_rect = None
        elif self.is_dragging:
            self.history.append(list(self.rects))
            self.future.clear()
            self.drag_offset = None
            self.is_dragging = False
        self.update()

    def keyPressEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            if event.key() == Qt.Key_Z:
                self.undo()
                return
            elif event.key() == Qt.Key_Y:
                self.redo()
                return
        if event.key() == Qt.Key_Delete and self.selected_index is not None:
            self._push_history()
            del self.rects[self.selected_index]
            self.selected_index = None
            self.update()
        elif event.key() == Qt.Key_Q:
            self.cycle_selection_in_overlap()
             

        self.update()

    def _push_history(self):
        self.history.append(list(self.rects))
        self.future.clear()

    def get_rect_index_at(self, pos):
        if len(self.rects)>0 and self.selected_index:
            if self.rects[self.selected_index].contains(pos):
                return self.selected_index
        for i, rect in enumerate(self.rects):
            if rect.contains(pos):
                return i
        return None

    def cycle_selection_in_overlap(self):
        if not self.rects or self.last_click_pos is None:
            return
        overlapping = [i for i, r in enumerate(self.rects) if r.contains(self.last_click_pos)]
        if not overlapping:
            return
        if self.selected_index not in overlapping:
            self.selected_index = overlapping[0]
        else:
            idx = overlapping.index(self.selected_index)
            self.selected_index = overlapping[(idx + 1) % len(overlapping)]
        self.update()

    def save_rois(self):
        rois = [{"x": r.x(), "y": r.y(), "width": r.width(), "height": r.height()} for r in self.rects]
        path, _ = QFileDialog.getSaveFileName(self, "儲存 ROI", "rois.json", "JSON 檔案 (*.json)")
        if path:
            with open(path, 'w') as f:
                json.dump(rois, f, indent=4, ensure_ascii=False)

    def load_rois(self):
        path, _ = QFileDialog.getOpenFileName(self, "載入 ROI", "", "JSON 檔案 (*.json)")
        if path:
            with open(path, 'r') as f:
                rois = json.load(f)
                self.rects = [QRect(r["x"], r["y"], r["width"], r["height"]) for r in rois]
                self.update()

    def undo(self):
        if self.history:
            self.future.append(list(self.rects))
            self.rects = self.history.pop()
            self.update()

    def redo(self):
        if self.future:
            self.history.append(list(self.rects))
            self.rects = self.future.pop()
            self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.pixmap_orig:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        pen_normal = QPen(Qt.red, 2)
        pen_selected = QPen(Qt.green, 2, Qt.DashLine)
        pen_current = QPen(Qt.blue, 2, Qt.DashLine)

        for i, rect in enumerate(self.rects):
            
            painter.setPen(pen_selected if i == self.selected_index else pen_normal)
            painter.drawRect(rect)


            text = f"id {i+1}"
            metrics = painter.fontMetrics()
            text_width = metrics.horizontalAdvance(text) + 6
            text_height = metrics.height()
            bg_rect = QRect(rect.topLeft(), QSize(text_width, text_height))

            painter.setPen(Qt.NoPen)
            painter.setBrush(Qt.white)
            painter.drawRoundedRect(bg_rect, 4, 4)

            # 繪製 ID 文字
            painter.setPen(Qt.black)
            painter.drawText(bg_rect.adjusted(3, 0, 0, 0), Qt.AlignVCenter, text)
            painter.setBrush(Qt.NoBrush)

        if self.current_rect:
            painter.setPen(pen_current)
            painter.drawRect(self.current_rect)

# 主程式
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = QMainWindow()
    central_widget = QWidget()
    layout = QVBoxLayout()

    canvas = ROIWindow()

    # 控制列按鈕
    btn_layout = QHBoxLayout()
    btn_load_image = QPushButton("載入圖片")
    btn_load_json = QPushButton("載入 ROI")
    btn_save = QPushButton("儲存 ROI")
    btn_undo = QPushButton("Undo")
    btn_redo = QPushButton("Redo")

    btn_layout.addWidget(btn_load_image)
    btn_layout.addWidget(btn_load_json)
    btn_layout.addWidget(btn_save)
    btn_layout.addWidget(btn_undo)
    btn_layout.addWidget(btn_redo)

    btn_load_image.clicked.connect(lambda: canvas.load_image(QFileDialog.getOpenFileName(window, "選擇圖片", "", "Images (*.png *.jpg *.bmp)")[0]))
    btn_load_json.clicked.connect(canvas.load_rois)
    btn_save.clicked.connect(canvas.save_rois)
    btn_undo.clicked.connect(canvas.undo)
    btn_redo.clicked.connect(canvas.redo)

    layout.addLayout(btn_layout)
    layout.addWidget(canvas)
    central_widget.setLayout(layout)
    window.setCentralWidget(central_widget)
    window.setWindowTitle("ROI 繪圖工具")
    window.resize(1000, 700)
    window.show()
    app.exec()
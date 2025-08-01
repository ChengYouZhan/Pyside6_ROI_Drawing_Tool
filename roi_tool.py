import sys
import sys,os
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)
sys.path.append("..")
import json
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QFileDialog, QPushButton, QVBoxLayout, QWidget, QHBoxLayout
from PySide6.QtGui import QPixmap, QPainter, QPen
from PySide6.QtCore import Qt, QRect, QLine
from PySide6.QtCore import QPoint,QSize
from PySide6.QtWidgets import QDialog
from PySide6.QtGui import QPixmap, QPainter, QBrush, QColor,QImage,QFont, QPolygon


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
        self.setFixedSize(QSize(1280,720))
    def load_image(self, path):
        self.pixmap_orig = QPixmap("app_resource/emplus_logo_orange.jpg")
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
    def set_image(self, image):
        try:

            height, width, channel = image.shape
            bytes_per_line = channel * width
            q_image = QImage(image.data, width, height, bytes_per_line, QImage.Format_BGR888)
            pixmap = QPixmap.fromImage(q_image)
            self.pixmap_orig = pixmap  # 原始圖像

            # 計算縮放比例
            label_size = self.size()
            label_width = max(1, label_size.width())
            label_height = max(1, label_size.height())
            img_width = pixmap.width()
            img_height = pixmap.height()

            # 計算維持比例後實際顯示尺寸與比例
            scale_w = label_width / img_width
            scale_h = label_height / img_height
            self.scale_ratio = min(scale_w, scale_h)  # 保持長寬比的縮放因子
            self.display_size = QSize(int(img_width * self.scale_ratio), int(img_height * self.scale_ratio))

            # # 產生縮小的 pixmap 並設置
            scaled_pixmap = pixmap.scaled(self.display_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.setPixmap(scaled_pixmap)
            self.scaled_pixmap = scaled_pixmap  # 改為儲存縮小後圖像

            # 清空之前的框
            self.rects = []
            self.history = []
            self.future = []
            self.update()
            if label_height > img_height:
                self.scale_ratio =1/self.scale_ratio
            # logger.info(f"scale ratio {self.scale_ratio}")
            return self.scale_ratio
        except Exception as e:
            # logger.info(f"Failed to set image: {e}")
            pass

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
            self.current_rect = QLine(self.start_pos, pos)
            self.update()
        elif self.is_dragging and self.selected_index is not None and self.drag_offset:
            rect = self.rects[self.selected_index]
            new_top_left = pos - self.drag_offset
            self.rects[self.selected_index] = QRect(new_top_left, rect.size())
            self.current_rect = QLine(self.start_pos, pos)
            self.update()

    def mouseReleaseEvent(self, event):
        pos = event.position().toPoint()
        if self.start_pos:
            rect = QRect(self.start_pos, pos).normalized()
            self.current_rect = QLine(self.start_pos, pos)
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
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 繪製圖片在左上角
        if hasattr(self, "scaled_pixmap") and self.scaled_pixmap:
            painter.drawPixmap(0, 0, self.scaled_pixmap)
        pen_normal = QPen(Qt.red, 2)
        pen_selected = QPen(Qt.green, 2, Qt.DashLine)
        pen_current = QPen(Qt.blue, 2, Qt.DashLine)

        for i, rect in enumerate(self.rects):
            
            painter.setPen(pen_selected if i == self.selected_index else pen_normal)
            self.draw_shape(painter,rect)
            text = f"id {i+1}"
            metrics = painter.fontMetrics()
            text_width = metrics.horizontalAdvance(text) + 6
            text_height = metrics.height()
            painter.setPen(Qt.NoPen)
            painter.setBrush(Qt.white)
            bg_rect = QRect(rect.topLeft(), QSize(text_width, text_height))
            painter.drawRoundedRect(bg_rect, 4, 4)
            # 繪製 ID 文字
            painter.setPen(Qt.black)
            painter.drawText(bg_rect.adjusted(3, 0, 0, 0), Qt.AlignVCenter, text)
            painter.setBrush(Qt.NoBrush)

        if self.current_rect:
            painter.setPen(pen_current)
            self.draw_shape(painter,self.current_rect)

    def draw_shape(self,painter:QPainter,shape):
            if isinstance(shape,QRect):
                painter.drawRect(shape)
            elif isinstance(shape,QLine):
                painter.drawLine(shape)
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
    def get_rois(self)->dict:
        if not hasattr(self, "scale_ratio") or self.scale_ratio == 0:
            logger.info("尚未設定縮放比例，無法還原座標")
            return

        # 還原座標
        rois = []
        for r in self.rects:
            x = int(r.x() / self.scale_ratio)
            y = int(r.y() / self.scale_ratio)
            w = int(r.width() / self.scale_ratio)
            h = int(r.height() / self.scale_ratio)
            rois.append({"x": x, "y": y, "width": w, "height": h})
        return rois
    def save_rois(self):
        if not hasattr(self, "scale_ratio") or self.scale_ratio == 0:
            logger.info("尚未設定縮放比例，無法還原座標")
            return

        # 還原座標
        rois = []
        for r in self.rects:
            x = int(r.x() / self.scale_ratio)
            y = int(r.y() / self.scale_ratio)
            w = int(r.width() / self.scale_ratio)
            h = int(r.height() / self.scale_ratio)
            rois.append({"x": x, "y": y, "width": w, "height": h})

        path, _ = QFileDialog.getSaveFileName(self, "Save ROI", "rois.json", "JSON file (*.json)")
        if path:
            with open(path, 'w') as f:
                json.dump(rois, f, indent=4, ensure_ascii=False)

    def load_rois(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load ROI", "", "JSON file (*.json)")
        if path:
            with open(path, 'r') as f:
                rois = json.load(f)
        self.rects = [QRect(r["x"], r["y"], r["width"], r["height"]) for r in rois]
        # self.current_rect = QLine(self.start_pos, pos).normalized()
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


    def create_draw_roi_window(self)->QDialog:
        window = QDialog()
        layout = QVBoxLayout(window)  # 直接用 QDialog 作為 layout 容器

        canvas = self

        # 控制列按鈕
        btn_layout = QHBoxLayout()
        btn_load_image = QPushButton("Load Image")
        btn_load_json = QPushButton("Load ROI")
        btn_save = QPushButton("Save ROI")
        btn_undo = QPushButton("Undo")
        btn_redo = QPushButton("Redo")

        btn_layout.addWidget(btn_load_image)
        btn_layout.addWidget(btn_load_json)
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_undo)
        btn_layout.addWidget(btn_redo)

        btn_load_image.clicked.connect(lambda: canvas.load_image(QFileDialog.getOpenFileName(window, "Select Image", "", "Images (*.png *.jpg *.bmp)")[0]))
        btn_load_json.clicked.connect(canvas.load_rois)
        btn_save.clicked.connect(canvas.save_rois)
        btn_undo.clicked.connect(canvas.undo)
        btn_redo.clicked.connect(canvas.redo)

        layout.addLayout(btn_layout)
        layout.addWidget(canvas)
        window.setWindowTitle("ROI Draw Tool")
        window.resize(1000, 700)
        return window
        
# 主程式
if __name__ == "__main__":
    app = QApplication(sys.argv)
    roi_win_manager = ROIWindow()
    roi_win = roi_win_manager.create_draw_roi_window()
    roi_win.show()
    import cv2
    img = cv2.imread("data/image.jpg")
    roi_win_manager.set_image(img)
    app.exec()

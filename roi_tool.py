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
from PySide6.QtCore import QLineF, QPointF
from PySide6.QtGui import QPolygonF, QPainterPath
import math
from typing import Optional, List
from PySide6.QtGui import QIcon

class Polygon:
    def __init__(self, start: List[QPointF] = None):
        self.points = start or []

    def contains(self, point:QPoint):
        if len(self.points)<3:
            return False
        poly= QPolygonF(self.points)

        return poly.containsPoint(point,Qt.WindingFill)
    def new_point(self):
        self.points.append(self.points[self.get_last_point_index()])

    def get_last_point_index(self):
        return len(self.points)-1
    def topLeft(self):
        # return self.points[0].toPoint()
        return QPoint(self.points[0].x(),self.points[0].y())
    def width(self):
        return QLineF(self.points[0], self.points[1]).length()

    def height(self):
        return QLineF(self.points[0], self.points[1]).length()
    def paint(self, painter: QPainter):
        # 合併兩段為一個完整的多邊形
        points = self.points 

        if len(points) < 2:
            return  # 不足兩點，無法畫圖
        savepen = painter.pen()
        painter.setPen(QPen(Qt.GlobalColor.red,2))
        for i,p in enumerate(self.points):
            if i == len(self.points)-1:
                painter.setPen(savepen)
            painter.drawEllipse(p.x()-15, p.y()-15, 30, 30)
        
        poly = QPolygonF(points)

        # painter.setPen(QPen(Qt.black, 2))
        # painter.setBrush(QColor(255, 255, 100, 128))  # 淡黃色半透明
        painter.drawPolygon(poly)
    def get_roi_points(self):
        return self.points.copy()
class ShapeDirect(QLine):
    def __init__(self, start: QPointF, end: QPointF,arrow_end:QPointF=None):
        super().__init__()
        #圓形（x, y, width, height）
        self.setLine(start.x(), start.y(), end.x(), end.y())
        self.start = start
        self.end = end
        self.arrow_head = None
        linef = QLineF(start, end)
        self.line_center = linef.center()
        self.radius = linef.length() / 2+5
        diameter = self.radius * 2
        
        # 以中心點推導出圓的 (x, y, width, height)
        self.circle = (
            self.line_center.x() - self.radius,
            self.line_center.y() - self.radius,
            diameter,
            diameter
        )
        self.setLine(self.start.x(),self.start.y(),self.end.x(),self.end.y())
        
        if arrow_end != None:
            # self.arrow_line=None
            self.set_arrow(arrow_end)
    def get_roi_points(self):
        return self.start,self.end,self.arrow_line.p2(),self.arrow_line.p1()
    def set_arrow(self, arrow_end: QPointF, arrow_size=25):
        """
        建立箭頭，並限制 arrow_line 不超過圓的半徑。
        """
        center = QLineF(self.start, self.end).center()
        radius = QLineF(self.start, self.end).length() / 2 + 5

        # # 向量：center - arrow_end
        # vector = QLineF(arrow_end, center)
        # length = vector.length()
        vector = QLineF(center, arrow_end)
        if vector.length() > radius:
            vector.setLength(radius)
            arrow_end = vector.p2()
        
        self.arrow_line = QLineF(arrow_end, center)
        angle = math.radians(-self.arrow_line.angle())
        # 建立箭頭三角形
        p1 = center
        p2 = QPointF(
            center.x() - arrow_size * math.cos(angle - math.pi / 6),
            center.y() - arrow_size * math.sin(angle - math.pi / 6) 
        )
        p3 = QPointF(
            center.x() - arrow_size * math.cos(angle + math.pi / 6),
            center.y() - arrow_size * math.sin(angle + math.pi / 6)
        )

        self.arrow_head = QPolygonF([p1, p2, p3])

    def contains(self, point:QPoint):
        px = point.x()
        py = point.y()
        x, y, w, h = self.circle
        cx = x + w / 2
        cy = y + h / 2
        radius = w / 2  # 假設是圓形（寬高一致）

        dx = px - cx
        dy = py - cy

        return dx * dx + dy * dy <= radius * radius
    def topLeft(self):
        # return self.start.toPoint()
        return QPoint(self.start.x(),self.start.y())
    def width(self):
        return self.radius

    def height(self):
        return self.radius
    def paint(self,painter:QPainter):
        painter.drawLine(self)
        # 畫圓形
        # x, y, w, h = self.circle
        # painter.drawEllipse(x, y, w, h)
        if self.arrow_head != None:
            painter.drawPolygon(self.arrow_head)
            painter.drawLine(self.arrow_line)

class ROIWindow(QLabel):
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        self.start_pos = None
        self.current_shape = None
        self.shape = []
        self.history = []  # undo stack
        self.future = []   # redo stack
        self.selected_index = None
        self.drag_offset = None
        self.last_click_pos = None
        self.is_dragging = False
        self.pixmap_orig = None
        self.draw_angel = False
        self.setStyleSheet("border: 1px solid gray; background-color: lightgray;")
        self.setFixedSize(QSize(1100,720))
        self.icon_square = QIcon("icon/square.png")
        self.icon_polygon = QIcon("icon/polygon.png")
        self.icon_arrow = QIcon("icon/arrow.png")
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
        self.shape = []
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
            self.shape = []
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
    def switch_mode(self):
        if self.btn_input_mode.text() == "DIRECT":
            self.btn_input_mode.setText("POLY")
            self.btn_input_mode.setIcon(self.icon_polygon)
        elif self.btn_input_mode.text() == "POLY":
            self.btn_input_mode.setText("RECT")
            self.btn_input_mode.setIcon(self.icon_square)  # 你的圖片路徑

        else:
            self.btn_input_mode.setText("DIRECT")
            self.btn_input_mode.setIcon(self.icon_arrow)
    def mousePressEvent(self, event):

        self.setFocus()
        pos = event.position().toPoint()
        self.last_click_pos = pos
        if self.draw_angel == True:
            if self.btn_input_mode.text() == "DIRECT":
                self.setMouseTracking(False)
                return
            if self.btn_input_mode.text() == "POLY":
                self.current_shape.points.append(pos)
                return
        if event.button() == Qt.LeftButton:
            clicked_index = self.get_rect_index_at(pos)
            if clicked_index is not None:
                if self.selected_index == clicked_index:
                    rect = self.shape[clicked_index]
                    self.drag_offset = pos - rect.topLeft()
                    self.is_dragging = True
                else:
                    self.selected_index = clicked_index
                    self.start_pos = pos
                    self.current_shape = None
                    self.drag_offset = None
                    self.is_dragging = False
            else:
                self.start_pos = pos
                self.current_shape = None
                self.selected_index = None
                self.drag_offset = None
                self.is_dragging = False
                self.update()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self.draw_angel == True:
            # self.draw_angel == False
            if self.btn_input_mode.text() == "DIRECT":
                self.current_shape = self.shape[len(self.shape)-1]
                self.shape[len(self.shape)-1]
                self.current_shape.set_arrow(pos)
            elif self.btn_input_mode.text() == "POLY":
                self.current_shape = self.shape[len(self.shape)-1]
                self.current_shape:Polygon
                p = self.current_shape.get_last_point_index()
                self.current_shape.points[p] = pos
            self.update()
            return

        
        if self.start_pos:
            self.selected_index = None
            if self.btn_input_mode.text() == "DIRECT":
                self.current_shape = ShapeDirect(self.start_pos, pos)
            elif self.btn_input_mode.text() == "POLY":
                self.current_shape = Polygon([self.start_pos,pos])
            else:
                self.current_shape = QRect(self.start_pos, pos).normalized()
        
        elif self.is_dragging and self.selected_index is not None and self.drag_offset:
            pass
            # rect = self.shape[self.selected_index]
            # new_top_left = pos - self.drag_offset
            # if self.btn_input_mode.text() == "DIRECT":
            #     new_top_left = pos - self.drag_offset
            #     right = rect.end- self.drag_offset
            #     self.shape[self.selected_index] = ShapeDirect(new_top_left,right)
            # else:
            #     self.shape[self.selected_index] = QRect(new_top_left, rect.size())
            #     # self.current_shape = ShapeDirect(self.start_pos, pos)
        self.update()

    def mouseReleaseEvent(self, event):
        pos = event.position().toPoint()
        if self.draw_angel == True:
            if self.btn_input_mode.text() == "DIRECT":
                self.draw_angel = False
                self.current_shape.set_arrow(pos)
                self.current_shape=None
                self.update()
                return
            elif self.btn_input_mode.text() == "POLY":
                self.current_shape:Polygon
                # self.current_shape = Polygon([self.start_pos], [pos])
            #     self.current_shape.start.append(pos)
                
                self.update()
                return
            
        if self.start_pos:
            if self.btn_input_mode.text() == "DIRECT":
                self.current_shape = ShapeDirect(self.start_pos, pos)
            elif self.btn_input_mode.text() == "POLY":
                self.current_shape = Polygon([self.start_pos,pos])
            else:
                self.current_shape = QRect(self.start_pos, pos).normalized()

            if self.current_shape.width() > 15 and self.current_shape.height() > 15:
                if self.btn_input_mode.text() == "DIRECT":
                    self.setMouseTracking(True)
                    self.draw_angel = True
                elif self.btn_input_mode.text() == "POLY":
                    self.setMouseTracking(True)
                    self.current_shape.new_point()
                    self.draw_angel = True
                self.history.append(list(self.shape))
                self.shape.append(self.current_shape)
                self.future.clear()
            if self.draw_angel != True:
                self.start_pos = None
            self.current_shape = None
        elif self.is_dragging:
            pass
            # self.history.append(list(self.shape))
            # self.future.clear()
            # self.drag_offset = None
            # self.is_dragging = False
        self.update()
        
    def mouseDoubleClickEvent(self, event):
        pos = event.position().toPoint()
        self.last_click_pos = pos
        if self.draw_angel == True:
            self.draw_angel = False
            if self.btn_input_mode.text() == "POLY":
                self.setMouseTracking(False)
                self.start_pos = None
                self.current_shape = self.shape[len(self.shape)-1]
                self.current_shape.points.pop(-1)
                self.current_shape.points.pop(-1)
        return super().mouseDoubleClickEvent(event)
    
    def keyPressEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            if event.key() == Qt.Key.Key_Z:
                self.undo()
                return
            elif event.key() == Qt.Key.Key_Y:
                self.redo()
                return
        if event.key() == Qt.Key_Delete and self.selected_index is not None:
            self._push_history()
            del self.shape[self.selected_index]
            self.selected_index = None
            self.update()
        elif event.key() == Qt.Key_Q:
            self.cycle_selection_in_overlap()
             
        if event.key() == Qt.Key.Key_Escape and self.draw_angel== True:
                print("press esc")
                self.draw_angel= False
                self.setMouseTracking(False)
                self.shape.remove(self.shape[len(self.shape)-1])
                self.current_shape = None
                self.start_pos = None
        if event.key() == Qt.Key.Key_Backspace and self.draw_angel== True and self.btn_input_mode.text() == "POLY":
            self.current_shape = self.shape[len(self.shape)-1]
            if len(self.current_shape.points)>4:
                self.current_shape.points.pop(-1)
            # else:
            #     self.draw_angel= False
            #     self.setMouseTracking(False)
            #     self.shape.remove(self.shape[len(self.shape)-1])
            #     self.current_shape = None
            #     self.start_pos = None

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

        for i, rect in enumerate(self.shape):            
            painter.setPen(pen_selected if i == self.selected_index else pen_normal)
            text = f"id {i+1}"
            if self.current_shape is rect :
                continue
            self.draw_shape(painter,rect,text)

        if self.current_shape:
            painter.setPen(pen_current)

            self.draw_shape(painter,self.current_shape)

    def draw_shape(self,painter:QPainter,shape,text="id ?"):

        if isinstance(shape,QRect):
            painter.drawRect(shape)
        elif isinstance(shape,ShapeDirect):
            shape.paint(painter)
        elif isinstance(shape,Polygon):
            shape.paint(painter)

        now_pen = painter.pen()
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(text) + 6
        text_height = metrics.height()
        painter.setPen(Qt.NoPen)
        painter.setBrush(Qt.white)
        bg_rect = QRect(shape.topLeft(), QSize(text_width, text_height))
        painter.drawRoundedRect(bg_rect, 4, 4)
        # 繪製 ID 文字
        painter.setPen(Qt.black)
        painter.drawText(bg_rect.adjusted(3, 0, 0, 0), Qt.AlignVCenter, text)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(now_pen)


    def _push_history(self):
        self.history.append(list(self.shape))
        self.future.clear()

    def get_rect_index_at(self, pos):
        if len(self.shape)>0 and self.selected_index:
            if self.shape[self.selected_index].contains(pos):
                return self.selected_index
        for i, rect in enumerate(reversed(self.shape)):
            if rect.contains(pos):
                return len(self.shape) - 1 - i
        return None

    def cycle_selection_in_overlap(self):
        if not self.shape or self.last_click_pos is None:
            return
        overlapping = [i for i, r in enumerate(self.shape) if r.contains(self.last_click_pos)]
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
            # logger.info("尚未設定縮放比例，無法還原座標")
            return

        # 還原座標
        rois = []
        for i,r in enumerate(self.shape):
            if isinstance(r,QRect):
                x1= int(r.x() / self.scale_ratio)
                y1 = int(r.y() / self.scale_ratio)
                x2 = int(r.right() / self.scale_ratio)
                y2 = int(r.bottom() / self.scale_ratio)
                
                rois.append({"roi_id":f"RECT-{i}","x1": x1, "y1": y1, "x2": x2, "y2": y2})
            elif isinstance(r, ShapeDirect):
                p1, p2, p3, p4 = r.get_roi_points()
                rois.append({
                    "roi_id": f"DIRECT-{i}",
                    "x1": int(p1.x() / self.scale_ratio), "y1": int(p1.y() / self.scale_ratio),
                    "x2": int(p2.x() / self.scale_ratio), "y2": int(p2.y() / self.scale_ratio),
                    "x3": int(p3.x() / self.scale_ratio), "y3": int(p3.y() / self.scale_ratio),
                    "x4": int(p4.x() / self.scale_ratio), "y4": int(p4.y() / self.scale_ratio)
                })

            elif isinstance(r, Polygon):
                points = r.get_roi_points()
                scaled_points = [
                    {"x": int(pt.x() / self.scale_ratio), "y": int(pt.y() / self.scale_ratio)}
                    for pt in points
                ]
                rois.append({
                    "roi_id": f"POLYGON{i}",
                    "points": scaled_points
                })
        return rois
    def save_rois(self):
        if not hasattr(self, "scale_ratio") or self.scale_ratio == 0:
            # logger.info("尚未設定縮放比例，無法還原座標")
            return

        # 還原座標
        rois = self.get_rois()       

        path, _ = QFileDialog.getSaveFileName(self, "Save ROI", "rois.json", "JSON file (*.json)")
        if path:
            with open(path, 'w') as f:
                json.dump(rois, f, indent=4, ensure_ascii=False)
    def set_rois(self,rois):
        self.shape = []

        for r in rois:
            shape_type = r.get("roi_id", "")

            if shape_type.startswith("RECT"):
                try:
                    x1 = int(r["x1"] * self.scale_ratio)
                    y1 = int(r["y1"] * self.scale_ratio)
                    x2 = int(r["x2"] * self.scale_ratio)
                    y2 = int(r["y2"] * self.scale_ratio)
                    rect = QRect(QPoint(x1,y1),QPoint(x2,y2))
                    self.shape.append(rect)
                except KeyError:
                    print("Invalid RECT shape format.")

            elif shape_type.startswith("DIRECT"):
                try:
                    p1 = QPointF(r["x1"] * self.scale_ratio, r["y1"] * self.scale_ratio)
                    p2 = QPointF(r["x2"] * self.scale_ratio, r["y2"] * self.scale_ratio)
                    p3 = QPointF(r["x3"] * self.scale_ratio, r["y3"] * self.scale_ratio)
                    p4 = QPointF(r["x4"] * self.scale_ratio, r["y4"] * self.scale_ratio)
                    direct = ShapeDirect(p1, p2)
                    direct.set_arrow(p4)
                    self.shape.append(direct)
                except KeyError:
                    print("Invalid DIRECT shape format.")

            elif shape_type.startswith("POLYGON"):
                try:
                    points = [
                        QPointF(pt["x"] * self.scale_ratio, pt["y"] * self.scale_ratio)
                        for pt in r["points"]
                    ]
                    polygon = Polygon(points)
                    self.shape.append(polygon)
                except (KeyError, TypeError):
                    print("Invalid POLYGON shape format.")

            else:
                print(f"Unknown shape type: {shape_type},may old version.")
                try:
                    self.shape.append(QRect(r["left"], r["top"], r["width"], r["height"]))
                except KeyError:
                    print(f"Unsupport JSON format: {r}")
    def load_rois(self):

        path, _ = QFileDialog.getOpenFileName(self, "Load ROI", "", "JSON file (*.json)")
        if not path:
            return

        with open(path, 'r') as f:
            rois = json.load(f)
        self.set_rois(rois)


        self.update()

    def undo(self):
        if self.history:
            self.future.append(list(self.shape))
            self.shape = self.history.pop()
            self.update()

    def redo(self):
        if self.future:
            self.history.append(list(self.shape))
            self.shape = self.future.pop()
            self.update()


    def create_draw_roi_window(self)->QDialog:
        window = QDialog()
        layout = QHBoxLayout(window)  # 直接用 QDialog 作為 layout 容器

        canvas = self
        window.setWindowIcon(self.icon_polygon)
        # 控制列按鈕
        layout_control =QVBoxLayout()
        btn_layout = QVBoxLayout()
        lbl = QLabel("Drawing Mode:")
        from PySide6.QtGui import QFontMetrics
        font_metrics =  QFontMetrics(lbl.font())
        lbl.setFixedHeight(font_metrics.height())
        btn_layout.addWidget(lbl)
        self.btn_input_mode = QPushButton("DIRECT")
        btn_layout.addWidget(self.btn_input_mode)

        

        lbl = QLabel("Tool:")
        lbl.setFixedHeight(font_metrics.height())
        btn_layout.addWidget(lbl)
        # btn_load_image = QPushButton("Load Image")
        btn_load_json = QPushButton("Load ROI")
        btn_save = QPushButton("Save ROI")
        btn_undo = QPushButton("Undo")
        btn_redo = QPushButton("Redo")
        label_layout = QVBoxLayout()
        help_text = (
    "<b>Usage Instructions:</b><br><br>"
    "• Click the <span style='color:blue; font-weight:bold;'>'Drawing Mode'</span> button to switch drawing modes.<br>"
    "• Click and drag your mouse to start drawing.<br>"
    "• Click on a shape to select an existing shape.<br>"
    "• The selected shape will be highlighted in "
    "<span style='color:green; font-weight:bold;'>green</span>.<br><br>"
    "<b>Keyboard Shortcuts:</b><br><br>"
    "<b>Q</b>- Cycle through overlapping shapes.<br>"
    '<span style="color:#999;">——————————————————</span><br>'
    "<b>Delete</b> - Delete the selected shape.<br>"
    '<span style="color:#999;">——————————————————</span><br>'
    "<b>Ctrl + Z</b> - Undo the last action.<br>"
    '<span style="color:#999;">——————————————————</span><br>'
    "<b>Ctrl + Y</b> - Redo the previously undone action."
    '<span style="color:#999;">——————————————————</span><br>'
    '<b>Esc</b> - to stop drawing.<br><br>'
    '<span style="color:#999;">—————Polygon Mode——————</span><br>'
    '<b>Double-click</b> - to finish polygon drawing.<br>'
    '<span style="color:#999;">——————————————————</span><br>'
    '<b>Backspace</b>  - while drawing a polygon to remove the last point.<br>'
        )
        lbl_manual = QLabel(help_text)
        lbl_manual.setTextFormat(Qt.RichText)  # ✅ 啟用 HTML 格式
        lbl_manual.setAlignment(Qt.AlignmentFlag.AlignTop)
        lbl_manual.setFixedWidth(350)
        lbl_manual.setWordWrap(True)
        label_layout.addWidget(lbl_manual)
        
        # btn_layout.addWidget(btn_load_image)
        btn_layout.addWidget(btn_load_json)
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_undo)
        btn_layout.addWidget(btn_redo)
        self.btn_input_mode.clicked.connect(self.switch_mode)
        self.btn_input_mode.setIcon(self.icon_arrow)
        self.btn_input_mode.setIconSize(QSize(24, 24))        # 設定圖示大小（預設可能太小）
        # btn_load_image.clicked.connect(lambda: canvas.load_image(QFileDialog.getOpenFileName(window, "Select Image", "", "Images (*.png *.jpg *.bmp)")[0]))
        btn_load_json.clicked.connect(canvas.load_rois)
        btn_save.clicked.connect(canvas.save_rois)
        btn_undo.clicked.connect(canvas.undo)
        btn_redo.clicked.connect(canvas.redo)

        layout_control.addLayout(btn_layout)
        layout_control.addLayout(label_layout)
        layout.addLayout(layout_control)
        layout.addWidget(canvas)
        window.setWindowTitle("ROI Draw Tool")
        window.resize(1350, 700)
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
    print(roi_win_manager.get_rois())

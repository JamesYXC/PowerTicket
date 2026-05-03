import sys
from datetime import datetime
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QGraphicsScene, QGraphicsView, QGraphicsItem,
    QGraphicsRectItem, QGraphicsTextItem, QTableWidget, QTableWidgetItem,
    QHeaderView, QSplitter, QLabel
)
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QBrush, QColor, QPen, QFont

# 设备类型颜色映射
DEVICE_COLORS = {
    "断路器": ("#4CAF50", "#F44336"),  # 合-绿，分-红
    "刀闸":   ("#4CAF50", "#F44336"),
    "压板":   ("#4CAF50", "#F44336")
}

class DeviceItem(QGraphicsRectItem):
    """可拖动的设备图元，双击切换状态"""
    state_changed = Signal(str, str, str)  # 设备名, 旧状态, 新状态

    def __init__(self, device_type, x, y):
        super().__init__(0, 0, 80, 50)
        self.device_type = device_type
        self.name = f"{device_type}{id(self)}"  # 简单命名
        self.state = "分" if device_type != "压板" else "退出"
        self.setPos(x, y)
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.setBrush(QColor("#F44336"))  # 默认分/退出
        self.setPen(QPen(QColor("#333333"), 2))

        # 显示文字
        self.text_item = QGraphicsTextItem(self.name, self)
        self.text_item.setDefaultTextColor(Qt.white)
        self.text_item.setFont(QFont("Arial", 8))
        self.text_item.setPos(5, 15)

        self.state_label = QGraphicsTextItem(self.state, self)
        self.state_label.setDefaultTextColor(Qt.white)
        self.state_label.setFont(QFont("Arial", 10, QFont.Bold))
        self.state_label.setPos(25, 5)

    def mouseDoubleClickEvent(self, event):
        """双击切换状态"""
        old_state = self.state
        if self.device_type == "压板":
            self.state = "投入" if self.state == "退出" else "退出"
        else:
            self.state = "合" if self.state == "分" else "分"

        # 更新外观
        color = DEVICE_COLORS[self.device_type][0] if self.state in ("合", "投入") else DEVICE_COLORS[self.device_type][1]
        self.setBrush(QColor(color))
        self.state_label.setPlainText(self.state)

        # 通知操作票记录
        self.state_changed.emit(self.name, old_state, self.state)
        event.accept()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("电力操作票辅助工具 - 组态原型")
        self.setGeometry(100, 100, 1200, 700)

        # 主分割器（左中右）
        splitter = QSplitter(Qt.Horizontal)

        # ---- 左侧：元件库 ----
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.addWidget(QLabel("设备元件库"))
        left_layout.addStretch()

        self.add_mode = None  # 当前添加类型

        for dtype in ["断路器", "刀闸", "压板"]:
            btn = QPushButton(dtype)
            btn.clicked.connect(lambda checked, t=dtype: self.enter_add_mode(t))
            left_layout.addWidget(btn)
        left_layout.addStretch()

        splitter.addWidget(left_panel)

        # ---- 中间：图形画布 ----
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setMouseTracking(True)
        self.view.setRenderHint(self.view.renderHints())

        # 重写视图的鼠标点击事件，用于添加图元
        self.view.mousePressEvent = self.view_mouse_press_event
        splitter.addWidget(self.view)

        # ---- 右侧：操作票记录 ----
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.addWidget(QLabel("操作票记录"))

        self.ticket_table = QTableWidget(0, 3)
        self.ticket_table.setHorizontalHeaderLabels(["时间", "设备", "操作描述"])
        self.ticket_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        right_layout.addWidget(self.ticket_table)

        splitter.addWidget(right_panel)

        # 设置分割器初始比例
        splitter.setSizes([180, 600, 300])
        self.setCentralWidget(splitter)

        # 状态栏
        self.statusBar().showMessage("就绪 | 点击左侧按钮，再点击画布放置设备 | 双击设备切换状态")

    def enter_add_mode(self, device_type):
        """进入添加模式"""
        self.add_mode = device_type
        self.statusBar().showMessage(f"添加模式：{device_type} —— 点击画布放置")

    def view_mouse_press_event(self, event):
        """在画布上点击：如果是添加模式则放置设备"""
        if self.add_mode and event.button() == Qt.LeftButton:
            # 获取场景坐标
            scene_pos = self.view.mapToScene(event.pos())
            x, y = scene_pos.x(), scene_pos.y()

            # 创建设备图元
            device_item = DeviceItem(self.add_mode, x, y)
            # 连接状态改变信号到操作票更新
            device_item.state_changed.connect(self.record_operation)
            self.scene.addItem(device_item)

            # 退出添加模式，可以连续添加的话注释掉下面一行
            # self.add_mode = None
            self.statusBar().showMessage(f"已放置 {self.add_mode}，可继续放置或双击设备切换状态")
        else:
            # 正常行为（如选择、拖动）
            QGraphicsView.mousePressEvent(self.view, event)

    def record_operation(self, device_name, old_state, new_state):
        """将操作记录到操作票表格"""
        row = self.ticket_table.rowCount()
        self.ticket_table.insertRow(row)
        now = datetime.now().strftime("%H:%M:%S")
        self.ticket_table.setItem(row, 0, QTableWidgetItem(now))
        self.ticket_table.setItem(row, 1, QTableWidgetItem(device_name))
        op_desc = f"由 {old_state} 转为 {new_state}"
        self.ticket_table.setItem(row, 2, QTableWidgetItem(op_desc))
        self.ticket_table.scrollToBottom()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
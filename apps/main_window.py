#!/usr/bin/env python3
"""
掌纹身份识别系统 - 简洁三部分布局
"""

import sys
import cv2
from pathlib import Path
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.append(str(Path(__file__).parent.parent))

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QMessageBox,
    QFrame, QGraphicsDropShadowEffect, QDialog
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QPixmap, QImage, QColor

from apps.image_processor import ImageProcessor, ProcessResult
from apps.settings import AppSettings


class ProcessingThread(QThread):
    """处理线程"""
    
    progress_signal = pyqtSignal(int, str)
    result_signal = pyqtSignal(ProcessResult)
    error_signal = pyqtSignal(str)
    
    def __init__(self, image_path, config):
        super().__init__()
        self.image_path = image_path
        self.config = config
        self.processor = ImageProcessor(config)
    
    def run(self):
        try:
            self.progress_signal.emit(10, "正在初始化...")
            if not self.processor.load_model():
                self.error_signal.emit("系统初始化失败")
                return
            
            self.progress_signal.emit(30, "正在识别...")
            result = self.processor.process_image(self.image_path)
            
            self.progress_signal.emit(90, "正在验证...")
            self.result_signal.emit(result)
            self.progress_signal.emit(100, "完成")
            
        except Exception as e:
            self.error_signal.emit(str(e))


class ModernButton(QPushButton):
    """现代风格按钮 - 白绿主题"""
    
    def __init__(self, text, parent=None, style_type="primary"):
        super().__init__(text, parent)
        self.style_type = style_type
        self.setCursor(Qt.PointingHandCursor)
        self.setup_style()
    
    def setup_style(self):
        if self.style_type == "primary":
            self.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #2ecc71, stop:1 #27ae60);
                    color: white;
                    border: none;
                    border-radius: 25px;
                    padding: 15px 45px;
                    font-size: 18px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #27ae60, stop:1 #1e8449);
                }
                QPushButton:disabled {
                    background: #bdc3c7;
                    color: #7f8c8d;
                }
            """)
        elif self.style_type == "secondary":
            self.setStyleSheet("""
                QPushButton {
                    background: white;
                    color: #2ecc71;
                    border: 2px solid #2ecc71;
                    border-radius: 25px;
                    padding: 13px 43px;
                    font-size: 17px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background: #ecf9f0;
                }
            """)


class MainWindow(QMainWindow):
    """主窗口 - 简洁三部分布局"""
    
    def __init__(self):
        super().__init__()
        self.settings = AppSettings()
        self.current_image_path = None
        self.current_result = None
        
        self.setup_ui()
        self.setup_connections()
        
        self.setWindowTitle("掌纹身份识别系统")
        
        self.setMinimumSize(800, 1000)
        self.resize(800, 1000)
        
        self.apply_white_green_theme()
        self.load_settings()
    
    def apply_white_green_theme(self):
        """应用白绿主题"""
        self.setStyleSheet("""
            QMainWindow {
                background: #f0f8f4;
            }
            QLabel {
                color: #2c3e50;
            }
        """)
    
    def setup_ui(self):
        """设置UI界面"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(40, 30, 40, 30)
        main_layout.setSpacing(20)
        
        header_layout = QHBoxLayout()
        
        self.logo_label = QLabel("🖐️ 掌纹身份识别")
        self.logo_label.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
            color: #27ae60;
        """)
        header_layout.addWidget(self.logo_label)
        
        header_layout.addStretch()
        
        self.time_label = QLabel()
        self.time_label.setStyleSheet("font-size: 16px; color: #7f8c8d;")
        header_layout.addWidget(self.time_label)
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_time)
        self.timer.start(1000)
        self.update_time()
        
        main_layout.addLayout(header_layout)
        
        main_layout.addWidget(self.create_image_panel(), 4)
        main_layout.addWidget(self.create_result_panel(), 2)
        main_layout.addWidget(self.create_button_panel(), 1)
    
    def create_image_panel(self):
        """创建图片区域（正方形）"""
        panel = QFrame()
        panel.setStyleSheet("""
            QFrame {
                background: white;
                border-radius: 20px;
            }
        """)
        
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 100, 0, 25))
        shadow.setOffset(0, 3)
        panel.setGraphicsEffect(shadow)
        
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 20, 20, 20)
        
        self.image_display = QLabel()
        self.image_display.setAlignment(Qt.AlignCenter)
        self.image_display.setScaledContents(False)
        self.image_display.setStyleSheet("""
            QLabel {
                background: #f8faf9;
                border-radius: 15px;
                color: #95a5a6;
                font-size: 16px;
            }
        """)
        self.image_display.setText("请 上 传 掌 纹 图 片")
        layout.addWidget(self.image_display, 1)
        
        return panel
    
    def create_result_panel(self):
        """创建结果区域"""
        panel = QFrame()
        panel.setStyleSheet("""
            QFrame {
                background: white;
                border-radius: 20px;
            }
        """)
        
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 100, 0, 25))
        shadow.setOffset(0, 3)
        panel.setGraphicsEffect(shadow)
        
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)
        
        self.subject_id_label = QLabel("等待识别")
        self.subject_id_label.setAlignment(Qt.AlignCenter)
        self.subject_id_label.setStyleSheet("""
            font-size: 36px;
            font-weight: bold;
            color: #95a5a6;
            padding: 8px;
        """)
        layout.addWidget(self.subject_id_label)
        
        self.message_label = QLabel()
        self.message_label.setAlignment(Qt.AlignCenter)
        self.message_label.setStyleSheet("""
            font-size: 20px;
            color: #95a5a6;
            padding: 5px;
        """)
        layout.addWidget(self.message_label)
        
        self.payment_label_1 = QLabel()
        self.payment_label_1.setAlignment(Qt.AlignCenter)
        self.payment_label_1.setStyleSheet("""
            font-size: 20px;
            color: #7f8c8d;
            padding: 5px;
        """)
        layout.addWidget(self.payment_label_1)
        
        self.payment_label_2 = QLabel()
        self.payment_label_2.setAlignment(Qt.AlignCenter)
        self.payment_label_2.setStyleSheet("""
            font-size: 20px;
            color: #7f8c8d;
            padding: 5px;
        """)
        layout.addWidget(self.payment_label_2)
        
        return panel
    
    def create_button_panel(self):
        """创建按键区域"""
        panel = QFrame()
        
        layout = QHBoxLayout(panel)
        layout.setSpacing(15)
        
        self.select_btn = ModernButton("📷 选择图片", style_type="secondary")
        self.select_btn.clicked.connect(self.select_image)
        layout.addWidget(self.select_btn)
        
        self.capture_btn = ModernButton("🔍 开始识别", style_type="primary")
        self.capture_btn.clicked.connect(self.start_processing)
        self.capture_btn.setEnabled(False)
        layout.addWidget(self.capture_btn)
        
        self.new_scan_btn = ModernButton("🔄 重新识别", style_type="secondary")
        self.new_scan_btn.clicked.connect(self.reset_scan)
        self.new_scan_btn.setVisible(False)
        layout.addWidget(self.new_scan_btn)
        
        self.register_btn = ModernButton("📝 注册新用户", style_type="secondary")
        self.register_btn.clicked.connect(self.register_new_user)
        self.register_btn.setEnabled(False)
        layout.addWidget(self.register_btn)
        
        return panel
    
    def setup_connections(self):
        """设置信号连接"""
        self.processing_thread = None
    
    def update_time(self):
        """更新时间显示"""
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.time_label.setText(current_time)
    
    def select_image(self):
        """选择图片"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择掌纹图片",
            "", "图片文件 (*.jpg *.jpeg *.png *.bmp)"
        )
        
        if file_path:
            self.load_image(file_path)
    
    def load_image(self, file_path):
        """加载图片"""
        self.current_image_path = file_path
        
        pixmap = QPixmap(file_path)
        if not pixmap.isNull():
            label_size = self.image_display.size()
            scaled_pixmap = pixmap.scaled(
                label_size,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            self.image_display.setPixmap(scaled_pixmap)
            self.image_display.setText("")
            
            self.capture_btn.setEnabled(True)
            self.register_btn.setEnabled(True)
            
            self.reset_result()
    
    def start_processing(self):
        """开始身份识别"""
        if not self.current_image_path:
            QMessageBox.warning(self, "提示", "请先选择掌纹图片")
            return
        
        self.select_btn.setEnabled(False)
        self.capture_btn.setEnabled(False)
        self.new_scan_btn.setVisible(False)
        
        self.subject_id_label.setText("识别中...")
        self.subject_id_label.setStyleSheet("""
            font-size: 38px;
            font-weight: bold;
            color: #f39c12;
            padding: 8px;
        """)
        self.message_label.setText("请稍候...")
        
        config = {
            'model_type': 'unet',
            'confidence_threshold': 0.3,
            'line_width': 3,
            'use_gpu': True
        }
        
        self.processing_thread = ProcessingThread(self.current_image_path, config)
        self.processing_thread.progress_signal.connect(self.update_progress)
        self.processing_thread.result_signal.connect(self.process_result)
        self.processing_thread.error_signal.connect(self.process_error)
        self.processing_thread.finished.connect(self.processing_finished)
        
        self.processing_thread.start()
    
    def update_progress(self, value, message):
        """更新进度"""
        pass
    
    def process_result(self, result):
        """处理结果"""
        self.current_result = result
        
        if result.success:
            display_image = None
            
            if hasattr(result, 'result_data') and result.result_data is not None:
                overlay_data = result.result_data.get('overlay')
                if overlay_data is not None and len(overlay_data.shape) == 3 and overlay_data.shape[2] == 3:
                    display_image = cv2.cvtColor(overlay_data, cv2.COLOR_BGR2RGB)
            elif hasattr(result, 'overlay_image') and result.overlay_image is not None:
                if len(result.overlay_image.shape) == 3 and result.overlay_image.shape[2] == 3:
                    display_image = result.overlay_image
            
            if display_image is not None:
                height, width, channel = display_image.shape
                bytes_per_line = 3 * width
                q_img = QImage(display_image.tobytes(), width, height, bytes_per_line, QImage.Format_RGB888)
                pixmap = QPixmap.fromImage(q_img)
                label_size = self.image_display.size()
                scaled_pixmap = pixmap.scaled(
                    label_size,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                self.image_display.setPixmap(scaled_pixmap)
            
            subject_id = result.subject_id if hasattr(result, 'subject_id') else "未知"
            confidence = result.confidences.get('total', 0) if result.confidences else 0
            identity_confidence = result.confidences.get('identity', 0) if result.confidences else 0
            is_unknown = (subject_id == "未知")
            
            if not is_unknown:
                payment_info = result.payment_info if hasattr(result, 'payment_info') else None

                if payment_info and payment_info.get('success'):
                    member_tag = " [会员]" if payment_info.get('is_member', False) else ""
                    self.subject_id_label.setText(f"{subject_id}{member_tag}")
                    self.subject_id_label.setStyleSheet("""
                        font-size: 38px;
                        font-weight: bold;
                        color: #27ae60;
                        padding: 8px;
                    """)
                    self.message_label.setText("支付成功")
                    self.message_label.setStyleSheet("font-size: 22px; color: #27ae60; font-weight: bold;")
                    self.payment_label_1.setText(f"扣款: ¥{payment_info.get('discount_amount', 0):.2f} | 余额: ¥{payment_info.get('new_balance', 0):.2f}")
                    self.payment_label_1.setStyleSheet("font-size: 20px; color: #27ae60;")
                    if payment_info.get('is_member', False):
                        self.payment_label_2.setText(f"获得积分: +{payment_info.get('points_earned', 0)} | 变更后积分: {payment_info.get('new_points', 0)}")
                        self.payment_label_2.setStyleSheet("font-size: 20px; color: #27ae60;")
                    else:
                        self.payment_label_2.setText("")
                elif payment_info and not payment_info.get('success'):
                    self.subject_id_label.setText(subject_id)
                    self.subject_id_label.setStyleSheet("""
                        font-size: 38px;
                        font-weight: bold;
                        color: #e74c3c;
                        padding: 8px;
                    """)
                    self.message_label.setText("余额不足")
                    self.message_label.setStyleSheet("font-size: 22px; color: #e74c3c; font-weight: bold;")
                    self.payment_label_1.setText(f"当前余额: ¥{payment_info.get('balance', 0):.2f}")
                    self.payment_label_1.setStyleSheet("font-size: 20px; color: #e74c3c;")
                    self.payment_label_2.setText(f"待支付金额: ¥{payment_info.get('required', 0):.2f}")
                    self.payment_label_2.setStyleSheet("font-size: 20px; color: #e74c3c;")
                else:
                    self.subject_id_label.setText(subject_id)
                    self.subject_id_label.setStyleSheet("""
                        font-size: 38px;
                        font-weight: bold;
                        color: #27ae60;
                        padding: 8px;
                    """)
                    self.message_label.setText("身份验证成功")
                    self.message_label.setStyleSheet("font-size: 22px; color: #27ae60; font-weight: bold;")
                    self.payment_label_1.setText(f"置信度: {identity_confidence:.0%}")
                    self.payment_label_1.setStyleSheet("font-size: 20px; color: #27ae60;")
                    self.payment_label_2.setText("")
            elif is_unknown:
                # 检查身份识别置信度，如果很低说明没有检测到掌纹
                if identity_confidence < 0.1:
                    self.subject_id_label.setText("未检测到手掌")
                    self.subject_id_label.setStyleSheet("""
                        font-size: 38px;
                        font-weight: bold;
                        color: #f39c12;
                        padding: 8px;
                    """)
                    self.message_label.setText("请调整拍摄角度")
                    self.message_label.setStyleSheet("font-size: 22px; color: #f39c12; font-weight: bold;")
                    self.payment_label_1.setText(f"置信度: {identity_confidence:.0%}")
                    self.payment_label_1.setStyleSheet("font-size: 20px; color: #f39c12;")
                    self.payment_label_2.setText("建议：确保手掌完整、光线充足、背景清晰")
                    self.payment_label_2.setStyleSheet("font-size: 16px; color: #f39c12;")
                else:
                    self.subject_id_label.setText("用户未注册")
                    self.subject_id_label.setStyleSheet("""
                        font-size: 38px;
                        font-weight: bold;
                        color: #e74c3c;
                        padding: 8px;
                    """)
                    self.message_label.setText("请先注册")
                    self.message_label.setStyleSheet("font-size: 22px; color: #e74c3c; font-weight: bold;")
                    self.payment_label_1.setText("")
                    self.payment_label_2.setText("")
            else:
                self.subject_id_label.setText("未检测到手掌")
                self.subject_id_label.setStyleSheet("""
                    font-size: 38px;
                    font-weight: bold;
                    color: #f39c12;
                    padding: 8px;
                """)
                self.message_label.setText("请调整拍摄角度")
                self.message_label.setStyleSheet("font-size: 22px; color: #f39c12; font-weight: bold;")
                self.payment_label_1.setText(f"置信度: {identity_confidence:.0%}")
                self.payment_label_1.setStyleSheet("font-size: 20px; color: #f39c12;")
                self.payment_label_2.setText("建议：确保手掌完整、光线充足、背景清晰")
                self.payment_label_2.setStyleSheet("font-size: 16px; color: #f39c12;")
            
            self.new_scan_btn.setVisible(True)
        else:
            self.process_error(result.error_message or "识别失败")
    
    def process_error(self, error_message):
        """处理错误"""
        self.subject_id_label.setText("识别失败")
        self.subject_id_label.setStyleSheet("""
            font-size: 38px;
            font-weight: bold;
            color: #e74c3c;
            padding: 8px;
        """)
        self.message_label.setText("请重新尝试")
        self.message_label.setStyleSheet("font-size: 22px; color: #e74c3c; font-weight: bold;")
        self.payment_label_1.setText(f"错误: {error_message}")
        self.payment_label_1.setStyleSheet("font-size: 20px; color: #e74c3c;")
        self.payment_label_2.setText("")
        
        self.new_scan_btn.setVisible(True)
    
    def processing_finished(self):
        """处理完成"""
        self.select_btn.setEnabled(True)
        self.capture_btn.setEnabled(True)
    
    def reset_scan(self):
        """重置扫描"""
        self.reset_result()
        self.image_display.clear()
        self.image_display.setText("请 上 传 掌 纹 图 片")
        self.current_image_path = None
        self.current_result = None
        self.capture_btn.setEnabled(False)
        self.register_btn.setEnabled(False)
        self.new_scan_btn.setVisible(False)
    
    def reset_result(self):
        """重置结果显示"""
        self.subject_id_label.setText("等待识别")
        self.subject_id_label.setStyleSheet("""
            font-size: 38px;
            font-weight: bold;
            color: #95a5a6;
            padding: 8px;
        """)
        self.message_label.setText("")
        self.payment_label_1.setText("")
        self.payment_label_2.setText("")
    
    def load_settings(self):
        """加载设置"""
        pass
    
    def save_settings(self):
        """保存设置"""
        pass
    
    def register_new_user(self):
        """处理注册"""
        if not self.current_image_path:
            self.subject_id_label.setText("请先选择掌纹图片")
            self.subject_id_label.setStyleSheet("""
                font-size: 32px;
                font-weight: bold;
                color: #f39c12;
                padding: 8px;
            """)
            self.message_label.setText("")
            self.payment_label_1.setText("")
            self.payment_label_2.setText("")
            return
        
        try:
            from apps.register_service import register_palm
            success, message, overlay_image = register_palm(self.current_image_path)
            
            if success:
                # 显示标注后的图像
                if overlay_image is not None and len(overlay_image.shape) == 3 and overlay_image.shape[2] == 3:
                    display_image = cv2.cvtColor(overlay_image, cv2.COLOR_BGR2RGB)
                    height, width, channel = display_image.shape
                    bytes_per_line = 3 * width
                    q_img = QImage(display_image.tobytes(), width, height, bytes_per_line, QImage.Format_RGB888)
                    pixmap = QPixmap.fromImage(q_img)
                    label_size = self.image_display.size()
                    scaled_pixmap = pixmap.scaled(
                        label_size,
                        Qt.KeepAspectRatio,
                        Qt.SmoothTransformation
                    )
                    self.image_display.setPixmap(scaled_pixmap)
                
                self.subject_id_label.setText("注册成功")
                self.subject_id_label.setStyleSheet("""
                    font-size: 38px;
                    font-weight: bold;
                    color: #27ae60;
                    padding: 8px;
                """)
                import re
                subject_match = re.search(r'手掌编号:\s*(\S+)', message)
                balance_match = re.search(r'初始余额:\s*([\d.]+)', message)
                subject_id = subject_match.group(1) if subject_match else "未知"
                balance = balance_match.group(1) if balance_match else "0.00"
                self.message_label.setText(f"用户名: {subject_id}")
                self.message_label.setStyleSheet("font-size: 20px; color: #27ae60; font-weight: bold;")
                self.payment_label_1.setText(f"余额: ¥{balance}元")
                self.payment_label_1.setStyleSheet("font-size: 20px; color: #27ae60; font-weight: bold;")
                self.payment_label_2.setText("")
            else:
                self.subject_id_label.setText("注册失败")
                self.subject_id_label.setStyleSheet("""
                    font-size: 38px;
                    font-weight: bold;
                    color: #e74c3c;
                    padding: 8px;
                """)
                self.message_label.setText(message)
                self.message_label.setStyleSheet("font-size: 18px; color: #e74c3c; font-weight: bold;")
                self.payment_label_1.setText("")
                self.payment_label_2.setText("")
                
        except Exception as e:
            self.subject_id_label.setText("注册出错")
            self.subject_id_label.setStyleSheet("""
                font-size: 38px;
                font-weight: bold;
                color: #e74c3c;
                padding: 8px;
            """)
            self.message_label.setText(str(e))
            self.message_label.setStyleSheet("font-size: 18px; color: #e74c3c; font-weight: bold;")
            self.payment_label_1.setText("")
            self.payment_label_2.setText("")
    
    def resizeEvent(self, event):
        """窗口大小改变时，重新缩放图片保持原比例"""
        if self.current_image_path and not self.image_display.text():
            if hasattr(self, 'current_result') and self.current_result and hasattr(self.current_result, 'overlay_image') and self.current_result.overlay_image is not None:
                height, width, channel = self.current_result.overlay_image.shape
                bytes_per_line = 3 * width
                q_img = QImage(self.current_result.overlay_image.data, width, height, bytes_per_line, QImage.Format_RGB888)
                pixmap = QPixmap.fromImage(q_img)
            else:
                pixmap = QPixmap(self.current_image_path)
            
            if not pixmap.isNull():
                label_size = self.image_display.size()
                scaled_pixmap = pixmap.scaled(
                    label_size,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                self.image_display.setPixmap(scaled_pixmap)
        
        super().resizeEvent(event)
    
    def closeEvent(self, event):
        """关闭事件"""
        self.save_settings()
        event.accept()
    
    def show_payment_success_dialog(self, payment_info):
        """显示支付成功对话框（5秒后自动关闭）"""
        dialog = QDialog(self)
        dialog.setWindowTitle("支付成功")
        dialog.setFixedSize(400, 300)
        
        layout = QVBoxLayout(dialog)
        
        title_label = QLabel("💰 支付成功")
        title_label.setStyleSheet("""
            font-size: 24px;
            font-weight: bold;
            color: #27ae60;
            padding: 10px;
        """)
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)
        
        transaction = payment_info.get('transaction', {})
        
        info_text = f"""
        <table style="margin: 10px; font-size: 14px;">
            <tr><td><b>交易类型:</b></td><td>识别服务</td></tr>
            <tr><td><b>扣款金额:</b></td><td>¥{payment_info.get('discount_amount', 0):.2f}</td></tr>
            <tr><td><b>获得积分:</b></td><td>+{payment_info.get('points_earned', 0)}</td></tr>
            <tr><td><b>当前余额:</b></td><td>¥{payment_info.get('new_balance', 0):.2f}</td></tr>
            <tr><td><b>当前积分:</b></td><td>{payment_info.get('new_points', 0)}</td></tr>
        </table>
        """
        
        info_label = QLabel(info_text)
        info_label.setTextFormat(Qt.RichText)
        info_label.setAlignment(Qt.AlignLeft)
        layout.addWidget(info_label)
        
        layout.addStretch()
        
        countdown_label = QLabel("5秒后自动关闭...")
        countdown_label.setStyleSheet("""
            font-size: 12px;
            color: #7f8c8d;
            padding: 5px;
        """)
        countdown_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(countdown_label)
        
        countdown = 5
        timer = QTimer(dialog)
        
        def update_countdown():
            nonlocal countdown
            countdown -= 1
            if countdown > 0:
                countdown_label.setText(f"{countdown}秒后自动关闭...")
            else:
                dialog.accept()
        
        timer.timeout.connect(update_countdown)
        timer.start(1000)
        
        dialog.exec_()
    
    def show_insufficient_balance_dialog(self, payment_info):
        """显示余额不足对话框"""
        QMessageBox.critical(
            self,
            "余额不足",
            f"余额不足\n"
            f"当前余额：¥{payment_info.get('balance', 0):.2f}\n"
            f"待支付金额：¥{payment_info.get('required', 0):.2f}"
        )


def main():
    """主函数"""
    from PyQt5.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    app.setApplicationName("掌纹身份识别系统")
    app.setOrganizationName("PalmIdentityRecognition")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()

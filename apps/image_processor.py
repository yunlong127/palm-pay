#!/usr/bin/env python3
"""
图像处理器 - 封装深度学习模型的预测功能和身份识别
"""

import os
import sys
import time
import cv2
import numpy as np
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional, Any

sys.path.append(str(Path(__file__).parent.parent))

BASE_DIR = Path(__file__).parent.parent


try:
    from scripts.predict_final import PalmLinePredictor
    MODEL_AVAILABLE = True
except ImportError:
    MODEL_AVAILABLE = False
    print("警告: 无法导入预测模块，请确保模型已训练")


@dataclass
class ProcessResult:
    """处理结果"""
    success: bool
    overlay_image: Optional[np.ndarray] = None
    lines_data: Optional[List[Dict]] = None
    confidences: Optional[Dict] = None
    subject_id: Optional[str] = None
    payment_info: Optional[Dict] = None
    error_message: Optional[str] = None
    result_data: Optional[Dict] = None


class PalmIdentityRecognizer:
    """掌纹身份识别器"""

    def __init__(self, database_path = None, features_file = None):
        if database_path is None:
            database_path = BASE_DIR / "PLSU" / "img"
        if features_file is None:
            features_file = BASE_DIR / "data" / "palm_features.pkl"
        self.database_path = Path(database_path) if not isinstance(database_path, Path) else database_path
        self.features_file = Path(features_file) if not isinstance(features_file, Path) else features_file
        self.database_features = {}
        self.features_data = []
        self.database_loaded = False
        
    def load_database(self):
        """加载数据库中的掌纹特征"""
        if self.features_file.exists():
            print(f"加载预处理特征文件: {self.features_file}")
            try:
                import pickle
                with open(self.features_file, 'rb') as f:
                    data = pickle.load(f)
                
                self.features_data = data.get('features', [])
                self.database_features = data.get('subjects', {})
                self.database_loaded = True
                
                print(f"预处理特征加载完成: {len(self.features_data)} 个特征, {len(self.database_features)} 个测试者")
                return True
            except Exception as e:
                print(f"加载预处理特征失败: {e}")
        
        print(f"预处理特征文件不存在，将从头加载图片...")
        return self.load_database_from_images()
    
    def load_database_from_images(self):
        """从图片加载数据库（备用方法）"""
        if not self.database_path.exists():
            print(f"警告: 数据库路径不存在: {self.database_path}")
            return False
        
        image_extensions = {'.jpg', '.jpeg', '.png', '.bmp'}
        image_files = []
        
        for ext in image_extensions:
            image_files.extend(list(self.database_path.glob(f'*{ext}')))
            image_files.extend(list(self.database_path.glob(f'*{ext.upper()}')))
        
        if not image_files:
            print(f"警告: 数据库中没有找到图片文件")
            return False
        
        print(f"加载数据库: 找到 {len(image_files)} 张图片")
        
        for img_path in image_files:
            subject_id = self.extract_subject_id(img_path.name)
            if subject_id:
                if subject_id not in self.database_features:
                    self.database_features[subject_id] = []
                self.database_features[subject_id].append(str(img_path))
        
        self.database_loaded = True
        print(f"数据库加载完成: {len(self.database_features)} 个测试者")
        return True
    
    def extract_subject_id(self, filename):
        """从文件名提取测试者编号"""
        name = Path(filename).stem
        
        import re
        patterns = [
            r'^(\d+)',
            r'^([A-Za-z]+\d+)',
            r'^([A-Za-z]+_\d+)',
            r'^([A-Za-z]+\d+_\d+)',
        ]
        
        for pattern in patterns:
            match = re.match(pattern, name)
            if match:
                return match.group(1)
        
        return name

    def _get_mask_area(self, image_path, predictor):
        """获取图片的 mask 非零像素数量"""
        try:
            results = predictor.predict_single_image(image_path)
            pred_mask = results.get('full_prediction')
            if pred_mask is not None:
                return int(np.count_nonzero(pred_mask))
            return 0
        except Exception as e:
            print(f"获取mask面积失败: {e}")
            return 0

    def identify(self, query_image_path, predictor):
        """识别掌纹身份"""
        if not self.database_loaded:
            self.load_database()

        if not self.database_features:
            return "未知", 0.0

        query_features = self.extract_features(query_image_path, predictor)
        if query_features is None:
            return "未知", 0.0

        # 获取查询图片的 mask 面积
        query_mask_area = self._get_mask_area(query_image_path, predictor)

        if self.features_data:
            return self._identify_from_precomputed(query_features, query_mask_area, query_image_path, predictor)
        else:
            return self._identify_from_images(query_features, predictor)
    
    def _identify_from_precomputed(self, query_features, query_mask_area=None, query_image_path=None, predictor=None):
        """使用预处理特征进行快速匹配"""
        best_match = "未知"
        best_score = 0.0
        best_db_image_path = ''

        for feature_entry in self.features_data:
            db_features = np.array(feature_entry['features'])

            if query_features.shape != db_features.shape:
                continue

            score = self._compute_similarity(query_features, db_features)

            if score > best_score:
                best_score = score
                best_match = feature_entry['subject_id']
                best_db_image_path = feature_entry.get('image_path', '')

        # 找到最佳匹配后，检查面积差异
        if query_mask_area is not None and query_mask_area > 0 and best_db_image_path and predictor is not None:
            db_mask_area = self._get_mask_area(best_db_image_path, predictor)
            if db_mask_area > 0:
                area_ratio = query_mask_area / db_mask_area
                # 如果面积差异超过1.3倍或小于0.77倍，大幅降低置信度
                if area_ratio < 0.77 or area_ratio > 1.3:
                    best_score = best_score * 0.1

        if best_score < 0.9:
            return "未知", best_score
        
        return best_match, best_score
    
    def _identify_from_images(self, query_features, predictor):
        """从图片进行匹配（备用方法）"""
        best_match = "未知"
        best_score = 0.0
        
        for subject_id, image_paths in self.database_features.items():
            max_score_for_subject = 0.0
            
            for img_path in image_paths:
                score = self.compare_features(query_features, img_path, predictor)
                max_score_for_subject = max(max_score_for_subject, score)
            
            if max_score_for_subject > best_score:
                best_score = max_score_for_subject
                best_match = subject_id
        
        if best_score < 0.85:
            return "未知", best_score
        
        return best_match, best_score
    
    def _compute_similarity(self, features1, features2):
        """计算两个特征向量的相似度"""
        dot_product = np.dot(features1, features2)
        norm1 = np.linalg.norm(features1)
        norm2 = np.linalg.norm(features2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        similarity = dot_product / (norm1 * norm2)
        return max(0, min(1, (similarity + 1) / 2))
    
    def extract_features(self, image_path, predictor):
        """提取掌纹特征"""
        try:
            results = predictor.predict_single_image(image_path)
            pred_mask = results.get('full_prediction')
            
            if pred_mask is None:
                return None
            
            features = self.compute_mask_features(pred_mask)
            return features
            
        except Exception as e:
            print(f"提取特征失败: {e}")
            return None
    
    def compute_mask_features(self, mask):
        """计算掩码特征向量"""
        resized_mask = cv2.resize(mask, (128, 128))
        
        normalized = resized_mask.astype(np.float32) / 255.0
        
        features = []
        
        hist = cv2.calcHist([normalized.astype(np.uint8)], [0], None, [16], [0, 256])
        features.extend(hist.flatten())
        
        moments = cv2.moments(normalized)
        for key in ['m00', 'm10', 'm01', 'm20', 'm11', 'm02']:
            features.append(moments.get(key, 0))
        
        hu_moments = cv2.HuMoments(moments)
        features.extend(hu_moments.flatten()[:5])
        
        contours, _ = cv2.findContours(normalized.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)
            perimeter = cv2.arcLength(largest_contour, True)
            features.append(area)
            features.append(perimeter)
        else:
            features.extend([0, 0])
        
        return np.array(features)
    
    def compare_features(self, query_features, 
                        database_image_path, predictor):
        """比较特征相似度"""
        try:
            db_features = self.extract_features(database_image_path, predictor)
            
            if db_features is None:
                return 0.0
            
            if query_features.shape != db_features.shape:
                return 0.0
            
            return self._compute_similarity(query_features, db_features)
            
        except Exception as e:
            print(f"比较特征失败: {e}")
            return 0.0


class ImageProcessor:
    """图像处理器"""
    
    def __init__(self, config):
        self.config = config
        self.predictor = None
        self.model_loaded = False
        self.identity_recognizer = PalmIdentityRecognizer()
        
        self.model_paths = {
            'unet': str(BASE_DIR / 'checkpoints' / 'checkpoint_epoch_50.pth'),
            'resunet': str(BASE_DIR / 'checkpoints' / 'checkpoint_epoch_50.pth')
        }
    
    def load_model(self):
        """加载模型"""
        if not MODEL_AVAILABLE:
            return False
        
        try:
            model_type = self.config.get('model_type', 'unet')
            model_path = self.model_paths.get(model_type)
            
            if not os.path.exists(model_path):
                print(f"警告: {model_type} 模型文件不存在: {model_path}")
                
                # 尝试回退到U-Net模型
                if model_type != 'unet':
                    unet_path = self.model_paths.get('unet')
                    if os.path.exists(unet_path):
                        print(f"自动回退到U-Net模型: {unet_path}")
                        model_path = unet_path
                    else:
                        # 尝试其他可能的位置
                        alt_path = BASE_DIR / "checkpoints" / "best_model.pth"
                        if alt_path.exists():
                            model_path = str(alt_path)
                        else:
                            print("错误: 没有找到可用的模型文件")
                            return False
                else:
                    # U-Net模型不存在，尝试其他位置
                    alt_path = BASE_DIR / "checkpoints" / "best_model.pth"
                    if alt_path.exists():
                        model_path = str(alt_path)
                    else:
                        print("错误: 没有找到可用的模型文件")
                        return False
            
            device = 'cuda' if self.config.get('use_gpu', True) else 'cpu'
            self.predictor = PalmLinePredictor(model_path, device)
            self.model_loaded = True
            print(f"模型加载成功: {model_path}")
            return True
            
        except Exception as e:
            print(f"模型加载失败: {e}")
            return False
    
    def process_image(self, image_path):
        """处理单张图片"""
        if not self.model_loaded:
            if not self.load_model():
                return ProcessResult(
                    success=False,
                    error_message="模型加载失败，请检查模型文件是否存在"
                )
        
        try:
            start_time = time.time()
            
            results = self.predictor.predict_single_image(image_path)
            
            lines_data = self._analyze_lines(results)
            
            total_confidence = self.calculate_total_confidence(lines_data)
            
            subject_id, identity_confidence = self.identity_recognizer.identify(image_path, self.predictor)
            
            payment_info = None
            if subject_id != "未知" and identity_confidence >= 0.7:
                payment_info = self.process_payment(subject_id)
            
            overlay_image = results.get('overlay')
            if overlay_image is None:
                overlay_image = self._create_overlay(results, lines_data)
            
            processing_time = time.time() - start_time
            print(f"图像处理完成，耗时: {processing_time:.2f}秒")
            
            confidences = {
                'total': total_confidence,
                'identity': identity_confidence
            }
            
            return ProcessResult(
                success=True,
                overlay_image=overlay_image,
                lines_data=lines_data,
                confidences=confidences,
                subject_id=subject_id,
                payment_info=payment_info,
                result_data=results
            )
            
        except Exception as e:
            print(f"图像处理失败: {e}")
            import traceback
            traceback.print_exc()
            return ProcessResult(
                success=False,
                error_message=f"处理失败: {str(e)}"
            )
    
    def _analyze_lines(self, results):
        """分析掌纹线"""
        lines_info = {
            'heart': {'confidence': 0, 'points': 0, 'length': 0, 'note': ''},
            'head': {'confidence': 0, 'points': 0, 'length': 0, 'note': ''},
            'life': {'confidence': 0, 'points': 0, 'length': 0, 'note': ''}
        }
        
        pred_mask = results.get('full_prediction')
        if pred_mask is None:
            return [{'name': k, 'confidence': 0, 'points': 0, 'length': 0, 'note': '未检测到'} 
                    for k in ['heart', 'head', 'life']]
        
        _, binary = cv2.threshold(pred_mask, 127, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if contours:
            contours = sorted(contours, key=cv2.contourArea, reverse=True)[:3]
            line_names = ['heart', 'head', 'life']
            
            for i, (contour, line_name) in enumerate(zip(contours, line_names)):
                epsilon = 0.001 * cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, epsilon, True)
                
                points = approx.squeeze().tolist()
                if isinstance(points[0], float):
                    points = [points]
                
                lines_info[line_name]['confidence'] = 0.8 - i * 0.1
                lines_info[line_name]['points'] = len(points)
                lines_info[line_name]['length'] = len(points)
        
        total_confidence = self.calculate_area_ratio_confidence(results)
        recognized_count = sum(1 for line in lines_info.values() if line['confidence'] > 0)
        recognized_sum = sum(line['confidence'] for line in lines_info.values() if line['confidence'] > 0)
        
        if recognized_count == 1:
            for line in lines_info.values():
                if line['confidence'] == 0:
                    line['confidence'] = max(0, min(1, total_confidence * 3 - recognized_sum))
                    line['points'] = int(round(line['confidence'] * 60))
                    line['length'] = line['points']
                    line['note'] = '智能推算'
        elif recognized_count == 2:
            unrecognized_count = sum(1 for line in lines_info.values() if line['confidence'] == 0)
            if unrecognized_count > 0:
                remaining_confidence = max(0, min(1, total_confidence * 3 - recognized_sum))
                for line in lines_info.values():
                    if line['confidence'] == 0:
                        line['confidence'] = max(0, min(1, remaining_confidence / unrecognized_count))
                        line['points'] = int(round(line['confidence'] * 60))
                        line['length'] = line['points']
                        line['note'] = '智能推算'
        elif recognized_count == 0:
            for line in lines_info.values():
                line['confidence'] = max(0, min(1, total_confidence))
                line['points'] = int(round(line['confidence'] * 60))
                line['length'] = line['points']
                line['note'] = '智能推算'
        
        lines_data = []
        for line_key, line_info in lines_info.items():
            lines_data.append({
                'name': line_key,
                'confidence': line_info['confidence'],
                'points': line_info['points'],
                'length': line_info['length'],
                'note': line_info['note']
            })
        
        return lines_data
    
    def get_error_suggestions(self, error):
        """根据错误类型生成建议"""
        error_msg = str(error).lower()
        
        if 'cuda' in error_msg or 'gpu' in error_msg:
            return [
                "GPU内存不足，尝试使用CPU模式",
                "关闭其他占用GPU的程序",
                "尝试处理更小的图片"
            ]
        elif 'memory' in error_msg:
            return [
                "内存不足，尝试关闭其他程序",
                "尝试处理更小的图片",
                "重启应用程序"
            ]
        elif 'file' in error_msg or 'path' in error_msg:
            return [
                "检查文件路径是否正确",
                "确保文件没有被移动或删除",
                "尝试使用绝对路径"
            ]
        else:
            return [
                "请重新拍摄清晰的手掌照片",
                "确保手掌完全在画面中",
                "调整光照条件，避免过暗或过亮",
                "联系技术支持"
            ]
    
    def process_payment(self, username):
        """处理支付"""
        try:
            from apps.database_service import DatabaseService
            
            db = DatabaseService()
            if db.connect():
                user = db.get_user(username)
                if user:
                    is_member = bool(user['is_member'])
                    success, message, result = db.process_payment(
                        username,
                        10.0,
                        is_member=user['is_member']
                    )
                    
                    if success:
                        return {
                            'success': True,
                            'message': message,
                            'transaction': result['transaction'],
                            'new_balance': result['new_balance'],
                            'new_points': result['new_points'],
                            'discount_amount': result['discount_amount'],
                            'points_earned': result['points_earned'],
                            'is_member': result.get('is_member', False)
                        }
                    else:
                        return {
                            'success': False,
                            'message': message,
                            'required': 10.0 if not is_member else 8.0,
                            'balance': float(user['balance'])
                        }
                else:
                    return {'success': False, 'message': '用户不存在', 'required': 10.0, 'balance': 0}
            else:
                return {'success': False, 'message': '数据库连接失败', 'required': 10.0, 'balance': 0}
        except Exception as e:
            print(f"支付处理失败: {e}")
            return {'success': False, 'message': f'支付错误: {str(e)}', 'required': 10.0, 'balance': 0}
    
    def calculate_area_ratio_confidence(self, results):
        """基于手掌面积比例计算置信度"""
        try:
            pred_mask = results.get('full_prediction')
            if pred_mask is None:
                return 0.3
            
            palm_area = np.sum(pred_mask > 127)
            total_area = pred_mask.size
            ratio = palm_area / total_area
            
            if ratio > 0.5:
                return 0.9
            elif ratio > 0.3:
                return 0.7
            elif ratio > 0.15:
                return 0.5
            else:
                return 0.3
        except:
            return 0.3
    
    def calculate_total_confidence(self, lines_data):
        """计算总置信度"""
        if not lines_data:
            return 0.3
        
        avg_conf = np.mean([line['confidence'] for line in lines_data])
        return max(0.3, min(1.0, avg_conf))
    
    def _create_overlay(self, results, lines_data):
        """创建叠加图像"""
        pred_mask = results.get('full_prediction')
        if pred_mask is None:
            return None
        
        overlay = cv2.cvtColor(pred_mask, cv2.COLOR_GRAY2RGB)
        
        return overlay

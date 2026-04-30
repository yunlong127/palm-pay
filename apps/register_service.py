#!/usr/bin/env python3
"""
注册服务 - 处理新用户掌纹注册
"""

import os
import sys
import pickle
import json
import cv2
import numpy as np
from pathlib import Path
from datetime import datetime
import random

from PyQt5.QtWidgets import QApplication


BASE_DIR = Path(__file__).parent.parent
PLSU_DIR = BASE_DIR / "PLSU" / "img"
FEATURES_FILE = BASE_DIR / "data" / "palm_features.pkl"


class RegisterService:
    """注册服务类"""
    
    def __init__(self):
        self.predictor = None
        self.model_loaded = False
    
    def load_model(self):
        """加载模型"""
        if self.model_loaded:
            return True
        
        try:
            sys.path.append(str(BASE_DIR))
            from scripts.predict_final import PalmLinePredictor
            
            model_path = BASE_DIR / "checkpoints" / "checkpoint_epoch_50.pth"
            if not model_path.exists():
                alt_path = BASE_DIR / "checkpoints" / "best_model.pth"
                if alt_path.exists():
                    model_path = alt_path
                else:
                    return False, "模型文件不存在"
            
            self.predictor = PalmLinePredictor(str(model_path), device='cuda')
            self.model_loaded = True
            return True, "模型加载成功"
            
        except Exception as e:
            return False, f"模型加载失败: {str(e)}"
    
    def compute_mask_features(self, mask: np.ndarray) -> np.ndarray:
        """计算掩码特征向量"""
        resized_mask = cv2.resize(mask, (128, 128))
        normalized = resized_mask.astype(np.float32) / 255.0
        
        features = []
        
        hist = cv2.calcHist([normalized.astype(np.uint8)], [0], None, [16], [0, 256])
        features.extend(hist.flatten().tolist())
        
        moments = cv2.moments(normalized)
        for key in ['m00', 'm10', 'm01', 'm20', 'm11', 'm02']:
            features.append(float(moments.get(key, 0)))
        
        hu_moments = cv2.HuMoments(moments)
        features.extend(hu_moments.flatten().tolist())
        
        return np.array(features)
    
    def extract_features(self, image_path: str):
        """从图片提取特征"""
        try:
            results = self.predictor.predict_single_image(image_path)
            pred_mask = results.get('full_prediction')
            
            if pred_mask is None:
                return None
            
            features = self.compute_mask_features(pred_mask)
            overlay_image = results.get('overlay')
            return {
                'features': features.tolist(),
                'image_size': pred_mask.shape,
                'overlay_image': overlay_image
            }
            
        except Exception as e:
            print(f"提取特征失败: {e}")
            return None
    
    def save_image(self, source_path: str, subject_id: str) -> str:
        """保存图片到 PLSU/img 目录"""
        PLSU_DIR.mkdir(parents=True, exist_ok=True)
        
        ext = Path(source_path).suffix
        dest_filename = f"{subject_id}{ext}"
        dest_path = PLSU_DIR / dest_filename
        
        counter = 1
        while dest_path.exists():
            dest_filename = f"{subject_id}_{counter}{ext}"
            dest_path = PLSU_DIR / dest_filename
            counter += 1
        
        import shutil
        shutil.copy2(source_path, dest_path)
        
        return str(dest_path)
    
    def load_features_database(self):
        """加载特征数据库"""
        if FEATURES_FILE.exists():
            try:
                with open(FEATURES_FILE, 'rb') as f:
                    return pickle.load(f)
            except Exception as e:
                print(f"加载特征数据库失败: {e}")
        
        return {
            'metadata': {
                'created_at': datetime.now().isoformat(),
                'database_path': str(PLSU_DIR),
                'total_images': 0,
                'model_path': str(BASE_DIR / "checkpoints" / "checkpoint_epoch_50.pth")
            },
            'subjects': {},
            'features': []
        }
    
    def save_features_database(self, database):
        """保存特征数据库"""
        FEATURES_FILE.parent.mkdir(parents=True, exist_ok=True)
        
        with open(FEATURES_FILE, 'wb') as f:
            pickle.dump(database, f)
        
        json_path = FEATURES_FILE.with_suffix('.json')
        metadata = {
            'metadata': database['metadata'],
            'subjects_count': len(database['subjects']),
            'features_count': len(database['features'])
        }
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    def get_next_subject_id(self):
        """获取下一个可用的手掌编号"""
        existing_ids = set()
        
        if PLSU_DIR.exists():
            image_extensions = {'.jpg', '.jpeg', '.png', '.bmp'}
            for ext in image_extensions:
                for img_path in PLSU_DIR.glob(f'*{ext}'):
                    subject_id = self.extract_subject_id(img_path.name)
                    if subject_id and subject_id.isdigit():
                        existing_ids.add(int(subject_id))
                for img_path in PLSU_DIR.glob(f'*{ext.upper()}'):
                    subject_id = self.extract_subject_id(img_path.name)
                    if subject_id and subject_id.isdigit():
                        existing_ids.add(int(subject_id))
        
        if existing_ids:
            next_id = max(existing_ids) + 1
        else:
            next_id = 1
        
        return str(next_id)
    
    def extract_subject_id(self, filename: str) -> str:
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
    
    def register(self, image_path: str, subject_id: str = None):
        """注册新用户"""
        success, msg = self.load_model()
        if not success:
            return False, msg, None
        
        if subject_id is None:
            subject_id = self.get_next_subject_id()
        
        saved_path = self.save_image(image_path, subject_id)
        
        feature_data = self.extract_features(saved_path)
        if feature_data is None:
            return False, "特征提取失败", None
        
        # 获取标注后的图像
        overlay_image = feature_data.get('overlay_image')
        
        database = self.load_features_database()
        
        feature_entry = {
            'subject_id': subject_id,
            'image_path': saved_path,
            'image_name': Path(saved_path).name,
            'features': feature_data['features'],
            'image_size': feature_data['image_size']
        }
        database['features'].append(feature_entry)
        
        if subject_id not in database['subjects']:
            database['subjects'][subject_id] = []
        database['subjects'][subject_id].append(len(database['features']) - 1)
        
        database['metadata']['total_images'] = len(database['features'])
        database['metadata']['updated_at'] = datetime.now().isoformat()
        
        self.save_features_database(database)
        
        initial_balance = round(random.uniform(10.00, 200.00), 2)
        
        try:
            from apps.database_service import DatabaseService
            db_service = DatabaseService()
            db_success, db_msg = db_service.create_user(
                username=subject_id,
                balance=initial_balance,
                points=0,
                is_member=False
            )
            db_service.disconnect()
            
            if db_success:
                return True, f"注册成功!\n手掌编号: {subject_id}\n图片已保存至: {saved_path}\n初始余额: {initial_balance:.2f}元\n共 {len(database['features'])} 条特征记录", overlay_image
            else:
                return True, f"注册成功!\n手掌编号: {subject_id}\n图片已保存至: {saved_path}\n初始余额: {initial_balance:.2f}元\n共 {len(database['features'])} 条特征记录\n(数据库用户创建失败: {db_msg})", overlay_image
        except Exception as e:
            return True, f"注册成功!\n手掌编号: {subject_id}\n图片已保存至: {saved_path}\n初始余额: {initial_balance:.2f}元\n共 {len(database['features'])} 条特征记录\n(数据库连接失败: {str(e)})", overlay_image


def register_palm(image_path: str, subject_id: str = None):
    """注册掌纹（对外接口）"""
    service = RegisterService()
    success, message, overlay = service.register(image_path, subject_id)
    return success, message, overlay


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 3:
        print("用法: python register_service.py <图片路径> <手掌编号>")
        sys.exit(1)
    
    image_path = sys.argv[1]
    subject_id = sys.argv[2]
    
    success, message = register_palm(image_path, subject_id)
    print(message)

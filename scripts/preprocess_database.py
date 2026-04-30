#!/usr/bin/env python3
"""
PLSU数据集预处理脚本 - 提取所有图片特征并保存
"""

import os
import sys
import json
import pickle
import time
import numpy as np
from pathlib import Path
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent))

try:
    import cv2
    from scripts.predict_final import PalmLinePredictor
    MODEL_AVAILABLE = True
except ImportError as e:
    MODEL_AVAILABLE = False
    print(f"导入错误: {e}")


class FeatureExtractor:
    """特征提取器"""
    
    def __init__(self, model_path: str = "checkpoints/checkpoint_epoch_50.pth"):
        self.predictor = None
        self.model_path = model_path
        
    def load_model(self):
        """加载模型"""
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"模型文件不存在: {self.model_path}")
        
        print(f"加载模型: {self.model_path}")
        self.predictor = PalmLinePredictor(self.model_path, device='cuda')
        print("模型加载完成")
        return True
    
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
    
    def extract_features_from_image(self, image_path: str) -> dict:
        """从单张图片提取特征"""
        try:
            results = self.predictor.predict_single_image(image_path)
            pred_mask = results.get('full_prediction')
            
            if pred_mask is None:
                return None
            
            features = self.compute_mask_features(pred_mask)
            
            return {
                'features': features.tolist(),
                'image_size': pred_mask.shape
            }
        except Exception as e:
            print(f"提取特征失败 {image_path}: {e}")
            return None
    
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


def preprocess_database(database_path: str = "PLSU/img", 
                        output_path: str = "data/palm_features.pkl",
                        model_path: str = "checkpoints/checkpoint_epoch_50.pth"):
    """预处理数据库"""
    
    print("=" * 60)
    print("PLSU数据集预处理")
    print("=" * 60)
    
    database_path = Path(database_path)
    if not database_path.exists():
        print(f"错误: 数据库路径不存在: {database_path}")
        return False
    
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    extractor = FeatureExtractor(model_path)
    try:
        extractor.load_model()
    except Exception as e:
        print(f"模型加载失败: {e}")
        return False
    
    image_extensions = {'.jpg', '.jpeg', '.png', '.bmp'}
    image_files = []
    
    for ext in image_extensions:
        image_files.extend(list(database_path.glob(f'*{ext}')))
        image_files.extend(list(database_path.glob(f'*{ext.upper()}')))
    
    print(f"\n找到 {len(image_files)} 张图片")
    
    features_database = {
        'metadata': {
            'created_at': datetime.now().isoformat(),
            'database_path': str(database_path),
            'total_images': len(image_files),
            'model_path': model_path
        },
        'subjects': {},
        'features': []
    }
    
    start_time = time.time()
    processed = 0
    failed = 0
    
    for i, img_path in enumerate(image_files):
        try:
            subject_id = extractor.extract_subject_id(img_path.name)
            
            feature_data = extractor.extract_features_from_image(str(img_path))
            
            if feature_data is not None:
                feature_entry = {
                    'subject_id': subject_id,
                    'image_path': str(img_path),
                    'image_name': img_path.name,
                    'features': feature_data['features'],
                    'image_size': feature_data['image_size']
                }
                features_database['features'].append(feature_entry)
                
                if subject_id not in features_database['subjects']:
                    features_database['subjects'][subject_id] = []
                features_database['subjects'][subject_id].append(len(features_database['features']) - 1)
                
                processed += 1
            else:
                failed += 1
            
            if (i + 1) % 100 == 0:
                elapsed = time.time() - start_time
                eta = elapsed / (i + 1) * (len(image_files) - i - 1)
                print(f"进度: {i+1}/{len(image_files)} ({(i+1)/len(image_files)*100:.1f}%) - "
                      f"已处理: {processed}, 失败: {failed} - "
                      f"预计剩余时间: {eta/60:.1f}分钟")
        
        except Exception as e:
            print(f"处理失败 {img_path.name}: {e}")
            failed += 1
    
    total_time = time.time() - start_time
    
    print(f"\n处理完成!")
    print(f"总耗时: {total_time/60:.2f} 分钟")
    print(f"成功处理: {processed} 张图片")
    print(f"处理失败: {failed} 张图片")
    print(f"测试者数量: {len(features_database['subjects'])}")
    
    print(f"\n保存特征数据库到: {output_path}")
    with open(output_path, 'wb') as f:
        pickle.dump(features_database, f)
    
    json_path = output_path.with_suffix('.json')
    print(f"保存元数据到: {json_path}")
    metadata = {
        'metadata': features_database['metadata'],
        'subjects_count': len(features_database['subjects']),
        'features_count': len(features_database['features'])
    }
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    print("\n预处理完成!")
    return True


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='PLSU数据集预处理')
    parser.add_argument('--database', type=str, default='PLSU/img',
                       help='数据库图片目录')
    parser.add_argument('--output', type=str, default='data/palm_features.pkl',
                       help='输出特征文件路径')
    parser.add_argument('--model', type=str, default='checkpoints/checkpoint_epoch_50.pth',
                       help='模型文件路径')
    
    args = parser.parse_args()
    
    preprocess_database(args.database, args.output, args.model)

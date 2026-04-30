#!/usr/bin/env python3
"""
删除特征文件中指定图片的特征
"""

import pickle
import os
from pathlib import Path

# 特征文件路径
BASE_DIR = Path(__file__).parent
FEATURES_FILE = BASE_DIR / "data" / "palm_features.pkl"


def remove_feature(image_name):
    """删除指定图片的特征"""
    if not FEATURES_FILE.exists():
        print(f"特征文件不存在: {FEATURES_FILE}")
        return False
    
    try:
        # 加载特征文件
        with open(FEATURES_FILE, 'rb') as f:
            database = pickle.load(f)
        
        print(f"原始特征数量: {len(database['features'])}")
        print(f"原始subjects数量: {len(database['subjects'])}")
        
        # 找到要删除的特征索引
        to_remove = []
        for i, feature in enumerate(database['features']):
            if feature['image_name'] == image_name:
                to_remove.append(i)
                print(f"找到特征: {feature['image_name']} at index {i}")
        
        if not to_remove:
            print(f"未找到特征: {image_name}")
            return False
        
        # 从后往前删除，避免索引混乱
        for i in sorted(to_remove, reverse=True):
            feature = database['features'][i]
            subject_id = feature['subject_id']
            
            # 从features列表中删除
            del database['features'][i]
            
            # 从subjects字典中删除
            if subject_id in database['subjects']:
                if i in database['subjects'][subject_id]:
                    database['subjects'][subject_id].remove(i)
                # 如果该subject没有特征了，删除整个条目
                if not database['subjects'][subject_id]:
                    del database['subjects'][subject_id]
        
        # 更新metadata
        database['metadata']['total_images'] = len(database['features'])
        
        # 保存更新后的特征文件
        with open(FEATURES_FILE, 'wb') as f:
            pickle.dump(database, f)
        
        print(f"删除完成！")
        print(f"剩余特征数量: {len(database['features'])}")
        print(f"剩余subjects数量: {len(database['subjects'])}")
        
        return True
        
    except Exception as e:
        print(f"删除特征时出错: {e}")
        return False


if __name__ == "__main__":
    # 删除1.jpg的特征
    remove_feature("1.jpg")

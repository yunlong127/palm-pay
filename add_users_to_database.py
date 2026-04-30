#!/usr/bin/env python3
"""
将PLSU目录中的所有用户添加到数据库，为每个用户生成随机初始数据
"""

import os
import random
import mysql.connector
from pathlib import Path

# 数据库配置
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'wxl127.yl',
    'database': 'palm_payment_system'
}

# PLSU目录路径
PLSU_IMG_DIR = Path(__file__).parent / "PLSU" / "img"


def get_all_users():
    """获取PLSU目录中的所有用户"""
    users = []
    if PLSU_IMG_DIR.exists():
        for file_name in os.listdir(PLSU_IMG_DIR):
            if file_name.endswith('.jpg'):
                username = file_name.replace('.jpg', '')
                users.append(username)
    return users

def generate_random_data():
    """生成随机用户数据"""
    # 余额：10-200元
    balance = round(random.uniform(10, 200), 2)
    # 积分：0-100
    points = random.randint(0, 100)
    # 是否会员：20%概率为会员
    is_member = random.random() < 0.2
    return balance, points, is_member

def add_users_to_database(users):
    """将用户添加到数据库"""
    try:
        # 连接数据库
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 禁用外键约束
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        
        # 清空现有数据
        cursor.execute("TRUNCATE TABLE transactions")
        cursor.execute("TRUNCATE TABLE users")
        
        # 启用外键约束
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        
        added_count = 0
        for username in users:
            balance, points, is_member = generate_random_data()
            
            # 插入用户
            cursor.execute(
                "INSERT INTO users (username, balance, points, is_member) VALUES (%s, %s, %s, %s)",
                (username, balance, points, is_member)
            )
            
            # 获取用户ID
            user_id = cursor.lastrowid
            
            # 插入初始交易记录
            cursor.execute(
                "INSERT INTO transactions (user_id, balance_change, points_change, balance_after, points_after, transaction_type, description) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (user_id, 0.00, 0, balance, points, '注册', f'用户注册，初始余额: {balance}，初始积分: {points}')
            )
            
            added_count += 1
            print(f"添加用户: {username} - 余额: {balance}，积分: {points}，会员: {is_member}")
        
        # 提交事务
        conn.commit()
        
        print(f"\n完成！共添加 {added_count} 个用户到数据库")
        
        # 验证数据
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM transactions")
        transaction_count = cursor.fetchone()[0]
        
        print(f"数据库中用户数量: {user_count}")
        print(f"数据库中交易记录数量: {transaction_count}")
        
        # 关闭连接
        cursor.close()
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"添加用户到数据库时出错: {e}")
        return False


if __name__ == "__main__":
    print("开始将PLSU用户添加到数据库...")
    users = get_all_users()
    print(f"找到 {len(users)} 个用户")
    
    if users:
        add_users_to_database(users)
    else:
        print("未找到用户")

#!/usr/bin/env python3
"""
数据库服务 - 处理支付系统的数据库操作
"""

import mysql.connector
from mysql.connector import Error
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import random


class DatabaseService:
    """数据库服务类"""
    
    def __init__(self, host='localhost', database='palm_payment_system',
                 user='root', password='wxl127.yl'):
        self.host = host
        self.database = database
        self.user = user
        self.password = password
        self.connection = None
    
    def connect(self):
        """连接数据库"""
        try:
            self.connection = mysql.connector.connect(
                host=self.host,
                database=self.database,
                user=self.user,
                password=self.password
            )
            print("数据库连接成功")
            return True
        except Error as e:
            print(f"数据库连接失败: {e}")
            return False
    
    def disconnect(self):
        """断开数据库连接"""
        if self.connection and self.connection.is_connected():
            self.connection.close()
            print("数据库连接已关闭")
    
    def create_user(self, username: str, balance: float = None, 
                    points: int = 0, is_member: bool = False) -> Tuple[bool, str]:
        """创建新用户"""
        if not self.connection or not self.connection.is_connected():
            if not self.connect():
                return False, "数据库连接失败"
        
        try:
            cursor = self.connection.cursor()
            
            if balance is None:
                balance = round(random.uniform(10.00, 200.00), 2)
            
            query = """
                INSERT INTO users (username, balance, points, is_member)
                VALUES (%s, %s, %s, %s)
            """
            cursor.execute(query, (username, balance, points, is_member))
            self.connection.commit()
            
            user_id = cursor.lastrowid
            
            query = """
                INSERT INTO transactions (user_id, balance_change, points_change, 
                                       balance_after, points_after, transaction_type, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(query, (
                user_id, 0.00, 0, balance, points, '注册',
                f'用户注册，初始余额: {balance:.2f}，初始积分: {points}'
            ))
            self.connection.commit()
            
            cursor.close()
            return True, f"用户创建成功，初始余额: {balance:.2f}"
            
        except Error as e:
            if self.connection:
                self.connection.rollback()
            return False, f"创建用户失败: {str(e)}"
    
    def get_user(self, username: str) -> Optional[Dict]:
        """获取用户信息"""
        if not self.connection or not self.connection.is_connected():
            if not self.connect():
                return None
        
        try:
            cursor = self.connection.cursor(dictionary=True)
            
            query = "SELECT * FROM users WHERE username = %s"
            cursor.execute(query, (username,))
            user = cursor.fetchone()
            
            cursor.close()
            return user
            
        except Error as e:
            print(f"获取用户信息失败: {e}")
            return None
    
    def process_payment(self, username: str, amount: float,
                       is_member: bool = False) -> Tuple[bool, str, Optional[Dict]]:
        """处理支付"""
        if not self.connection or not self.connection.is_connected():
            if not self.connect():
                return False, "数据库连接失败", None

        try:
            cursor = self.connection.cursor(dictionary=True)

            query = "SELECT * FROM users WHERE username = %s FOR UPDATE"
            cursor.execute(query, (username,))
            user = cursor.fetchone()

            if not user:
                cursor.close()
                return False, "用户不存在", None

            user_balance = float(user['balance'])
            user_points = int(user['points'])

            if is_member:
                discount_amount = amount * 0.8
                points_earned = int(amount * 0.1)
            else:
                discount_amount = amount
                points_earned = 0

            if user_balance < discount_amount:
                cursor.close()
                return False, "余额不足", {
                    'required': discount_amount,
                    'balance': user_balance
                }

            new_balance = user_balance - discount_amount
            new_points = user_points + points_earned

            update_query = """
                UPDATE users
                SET balance = %s, points = %s
                WHERE username = %s
            """
            cursor.execute(update_query, (new_balance, new_points, username))

            transaction_query = """
                INSERT INTO transactions (user_id, balance_change, points_change,
                                       balance_after, points_after, transaction_type, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(transaction_query, (
                user['id'],
                -discount_amount,
                points_earned,
                new_balance,
                new_points,
                '识别支付',
                f'识别服务，扣款: {discount_amount:.2f}，获得积分: {points_earned}'
            ))

            transaction_id = cursor.lastrowid

            self.connection.commit()

            transaction_query = """
                SELECT * FROM transactions WHERE id = %s
            """
            cursor.execute(transaction_query, (transaction_id,))
            transaction = cursor.fetchone()

            cursor.close()

            return True, "支付成功", {
                'transaction': transaction,
                'new_balance': new_balance,
                'new_points': new_points,
                'discount_amount': discount_amount,
                'points_earned': points_earned,
                'is_member': is_member
            }
            
        except Error as e:
            if self.connection:
                self.connection.rollback()
            return False, f"支付处理失败: {str(e)}", None
    
    def get_user_transactions(self, username: str, limit: int = 10) -> List[Dict]:
        """获取用户交易记录"""
        if not self.connection or not self.connection.is_connected():
            if not self.connect():
                return []
        
        try:
            cursor = self.connection.cursor(dictionary=True)
            
            query = """
                SELECT t.* 
                FROM transactions t
                JOIN users u ON t.user_id = u.id
                WHERE u.username = %s
                ORDER BY t.created_at DESC
                LIMIT %s
            """
            cursor.execute(query, (username, limit))
            transactions = cursor.fetchall()
            
            cursor.close()
            return transactions
            
        except Error as e:
            print(f"获取交易记录失败: {e}")
            return []
    
    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.disconnect()

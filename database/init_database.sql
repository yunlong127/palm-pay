-- 掌纹身份识别系统 - 支付系统数据库初始化脚本

-- 创建数据库（如果不存在）
CREATE DATABASE IF NOT EXISTS palm_payment_system DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE palm_payment_system;

-- 创建用户表
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    balance DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    points INT NOT NULL DEFAULT 0,
    is_member BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 创建交易记录表
CREATE TABLE IF NOT EXISTS transactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    balance_change DECIMAL(10, 2) NOT NULL,
    points_change INT NOT NULL,
    balance_after DECIMAL(10, 2) NOT NULL,
    points_after INT NOT NULL,
    transaction_type VARCHAR(50) NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 清空现有数据
TRUNCATE TABLE transactions;
TRUNCATE TABLE users;

-- 创建初始数据（使用PLSU/img目录中的实际图片名）
INSERT INTO users (username, balance, points, is_member) VALUES
('image97', 150.00, 30, TRUE),
('image818', 100.00, 20, FALSE),
('image819', 80.00, 15, FALSE),
('image824', 120.00, 25, TRUE),
('image830', 90.00, 18, FALSE),
('image845', 110.00, 22, TRUE),
('image849', 70.00, 14, FALSE),
('image861', 130.00, 26, TRUE),
('image868', 85.00, 17, FALSE),
('image875', 115.00, 23, TRUE),
('image879', 95.00, 19, FALSE),
('image881', 125.00, 27, TRUE),
('image883', 88.00, 17, FALSE),
('image885', 118.00, 24, TRUE),
('image886', 92.00, 18, FALSE),
('image890', 122.00, 25, TRUE),
('image895', 89.00, 17, FALSE),
('image901', 119.00, 24, TRUE),
('image908', 91.00, 18, FALSE),
('image925', 121.00, 25, TRUE),
('image936', 93.00, 19, FALSE),
('image945', 123.00, 26, TRUE),
('image950', 94.00, 19, FALSE),
('image951', 124.00, 26, TRUE),
('image959', 96.00, 19, FALSE),
('image962', 126.00, 27, TRUE),
('image963', 97.00, 19, FALSE),
('image965', 127.00, 27, TRUE),
('image979', 99.00, 20, FALSE),
('image986', 129.00, 28, TRUE),
('image987', 100.00, 20, FALSE),
('image989', 130.00, 28, TRUE),
('image992', 102.00, 20, FALSE),
('image993', 132.00, 29, TRUE)
ON DUPLICATE KEY UPDATE username=username;

-- 为所有用户创建交易记录
INSERT INTO transactions (user_id, balance_change, points_change, balance_after, points_after, transaction_type, description)
SELECT 
    id,
    0.00,
    0,
    balance,
    points,
    '注册',
    CONCAT('用户注册，初始余额: ', balance, '，初始积分: ', points)
FROM users
ON DUPLICATE KEY UPDATE user_id=user_id;

-- 显示创建结果
SELECT '数据库初始化完成！' AS message;
SELECT COUNT(*) AS user_count FROM users;
SELECT COUNT(*) AS transaction_count FROM transactions;

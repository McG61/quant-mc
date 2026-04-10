#!/usr/bin/env python3
"""
Signal 表迁移脚本 - 添加新字段
"""
import sqlite3
from app.config import settings

def migrate():
    # 从 database_url 提取数据库路径
    db_path = settings.database_url.replace("sqlite:///", "")
    print(f"📦 数据库路径: {db_path}")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 检查现有字段
    cursor.execute("PRAGMA table_info(signals)")
    existing_columns = {row[1] for row in cursor.fetchall()}
    print(f"📋 现有字段: {existing_columns}")
    
    # 需要添加的字段
    new_columns = {
        "direction": "VARCHAR(20)",
        "strength": "FLOAT DEFAULT 0",
        "details": "TEXT",
        "is_read": "BOOLEAN DEFAULT 0"
    }
    
    # 添加缺失字段
    for col_name, col_type in new_columns.items():
        if col_name not in existing_columns:
            try:
                sql = f"ALTER TABLE signals ADD COLUMN {col_name} {col_type}"
                cursor.execute(sql)
                print(f"✅ 添加字段: {col_name}")
            except sqlite3.OperationalError as e:
                if "duplicate column name" in str(e).lower():
                    print(f"⏭️  字段已存在: {col_name}")
                else:
                    print(f"❌ 添加失败 {col_name}: {e}")
        else:
            print(f"⏭️  字段已存在: {col_name}")
    
    # 对于现有数据，设置 direction 默认值为 signal_type
    cursor.execute("""
        UPDATE signals 
        SET direction = signal_type 
        WHERE direction IS NULL OR direction = ''
    """)
    updated = cursor.rowcount
    print(f"📝 更新了 {updated} 条记录的 direction 字段")
    
    conn.commit()
    conn.close()
    print("✅ 迁移完成！")

if __name__ == "__main__":
    migrate()

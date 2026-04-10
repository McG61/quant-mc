"""初始化数据库表"""
from app.database import engine, Base
from app.models import *  # 导入所有模型

print("创建数据库表...")
Base.metadata.create_all(bind=engine)
print("✅ 数据库表创建完成")

if __name__ == "__main__":
    # 显示所有表
    from sqlalchemy import inspect
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"数据库表: {tables}")

#!/usr/bin/env python3
"""
数据库迁移脚本 - 添加计算器功能
用于更新现有数据库以支持计算器功能
"""

import asyncio
import aiosqlite
import logging
import os
from datetime import datetime

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def migrate_database(db_path: str = "accounting_bot.db"):
    """迁移数据库，添加计算器功能支持"""
    
    if not os.path.exists(db_path):
        logger.info(f"数据库文件 {db_path} 不存在，无需迁移")
        return
    
    # 备份原数据库
    backup_path = f"{db_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    logger.info(f"正在备份数据库到: {backup_path}")
    
    try:
        # 复制文件进行备份
        import shutil
        shutil.copy2(db_path, backup_path)
        logger.info("✅ 数据库备份完成")
        
        # 执行迁移
        async with aiosqlite.connect(db_path) as db:
            logger.info("正在检查数据库结构...")
            
            # 检查 calculator_enabled 字段是否存在
            try:
                await db.execute('SELECT calculator_enabled FROM groups LIMIT 1')
                logger.info("✅ calculator_enabled 字段已存在，无需迁移")
                return
            except Exception:
                logger.info("🔧 添加 calculator_enabled 字段到 groups 表")
                await db.execute('ALTER TABLE groups ADD COLUMN calculator_enabled BOOLEAN DEFAULT 0')
                await db.commit()
                logger.info("✅ 数据库迁移完成！")
                
                # 验证迁移
                cursor = await db.execute('SELECT calculator_enabled FROM groups LIMIT 1')
                logger.info("✅ 迁移验证成功")
                
    except Exception as e:
        logger.error(f"❌ 迁移失败: {e}")
        # 如果迁移失败，恢复备份
        if os.path.exists(backup_path):
            import shutil
            shutil.copy2(backup_path, db_path)
            logger.info("🔄 已恢复原数据库")
        raise

async def main():
    """主函数"""
    print("=== 记账机器人数据库迁移工具 ===")
    print("本工具将为您的数据库添加计算器功能支持")
    print()
    
    db_path = "accounting_bot.db"
    
    if os.path.exists(db_path):
        print(f"📁 发现数据库文件: {db_path}")
        response = input("是否继续迁移？(y/N): ").strip().lower()
        if response != 'y':
            print("取消迁移")
            return
    else:
        print(f"📁 数据库文件不存在: {db_path}")
        print("当您启动机器人时会自动创建新数据库")
        return
    
    try:
        await migrate_database(db_path)
        print()
        print("🎉 迁移完成！您现在可以使用计算器功能了")
        print()
        print("计算器功能使用说明：")
        print("1. 在群组中发送 [开启计算器] 开启功能")
        print("2. 直接发送数学表达式进行计算，如：100+10")
        print("3. 发送 [关闭计算器] 关闭功能")
        
    except Exception as e:
        print(f"❌ 迁移失败: {e}")
        print("请检查数据库文件权限或联系技术支持")

if __name__ == "__main__":
    asyncio.run(main()) 
#!/usr/bin/env python3
"""
配置测试脚本
用于验证机器人配置是否正确
"""

import asyncio
import sys
from telegram import Bot
from config import Config

async def test_config():
    """测试配置"""
    print("🔧 测试机器人配置...")
    
    try:
        # 验证配置
        Config.validate()
        print("✅ 基本配置验证通过")
        
        # 测试Bot Token
        print("🤖 测试Bot连接...")
        bot = Bot(Config.BOT_TOKEN)
        
        # 获取机器人信息
        bot_info = await bot.get_me()
        print(f"✅ 机器人连接成功：@{bot_info.username} (ID: {bot_info.id})")
        
        # 测试管理员用户
        if Config.ADMIN_USER_ID:
            try:
                admin_chat = await bot.get_chat(Config.ADMIN_USER_ID)
                admin_name = admin_chat.first_name or admin_chat.username or str(Config.ADMIN_USER_ID)
                print(f"✅ 管理员用户验证成功：{admin_name}")
            except Exception as e:
                print(f"⚠️  管理员用户验证失败：{e}")
        else:
            print("⚠️  未配置管理员用户ID")
        
        print("\n🎉 配置测试完成！机器人可以正常启动。")
        return True
        
    except ValueError as e:
        print(f"❌ 配置错误：{e}")
        return False
    except Exception as e:
        print(f"❌ 测试失败：{e}")
        return False

def main():
    """主函数"""
    print("=" * 50)
    print("Telegram 记账机器人 - 配置测试")
    print("=" * 50)
    
    try:
        success = asyncio.run(test_config())
        if success:
            print("\n✅ 所有测试通过，可以启动机器人！")
            sys.exit(0)
        else:
            print("\n❌ 测试失败，请检查配置后重试。")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n⚠️  测试被中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 测试异常：{e}")
        sys.exit(1)

if __name__ == '__main__':
    main() 
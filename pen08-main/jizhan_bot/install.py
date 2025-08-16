#!/usr/bin/env python3
"""
Telegram 记账机器人 - 交互式安装配置脚本
"""

import os
import sys
import subprocess
import re

def print_header():
    """打印标题"""
    print("=" * 60)
    print("🤖 Telegram 记账机器人 - 交互式安装向导")
    print("=" * 60)

def check_python():
    """检查Python版本"""
    print("🔍 检查Python环境...")
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print(f"❌ Python版本过低：{version.major}.{version.minor}")
        print("   需要Python 3.8或更高版本")
        return False
    print(f"✅ Python版本检查通过：{version.major}.{version.minor}.{version.micro}")
    return True

def install_dependencies():
    """安装依赖"""
    print("\n📦 安装依赖包...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ 依赖安装完成")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ 依赖安装失败：{e}")
        return False

def get_bot_token():
    """获取Bot Token"""
    print("\n🤖 配置Telegram Bot")
    print("1. 在Telegram中找到 @BotFather")
    print("2. 发送 /newbot 创建新机器人")
    print("3. 按提示设置机器人名称和用户名")
    print("4. 复制获得的Bot Token")
    print()
    
    while True:
        token = input("请输入Bot Token: ").strip()
        if re.match(r'^\d+:[A-Za-z0-9_-]+$', token):
            return token
        print("❌ Token格式不正确，请重新输入")

def get_admin_user_id():
    """获取管理员用户ID"""
    print("\n👤 配置管理员用户")
    print("1. 在Telegram中找到 @userinfobot")
    print("2. 发送任意消息获取您的用户ID")
    print("3. 复制数字ID（不是用户名）")
    print()
    
    while True:
        try:
            user_id = input("请输入管理员用户ID: ").strip()
            user_id = int(user_id)
            if user_id > 0:
                return user_id
            print("❌ 用户ID必须是正整数")
        except ValueError:
            print("❌ 请输入有效的数字ID")

def configure_optional_apis():
    """配置可选API"""
    print("\n🔧 配置可选API（可跳过）")
    config = {}
    
    # OKX API
    print("\n📈 OKX API配置（用于汇率查询）")
    if input("是否配置OKX API？(y/n): ").lower().startswith('y'):
        config['OKX_API_KEY'] = input("OKX API Key: ").strip()
        config['OKX_SECRET_KEY'] = input("OKX Secret Key: ").strip()
        config['OKX_PASSPHRASE'] = input("OKX Passphrase: ").strip()
    
    # CoinGecko API
    print("\n🦎 CoinGecko API配置（用于汇率查询）")
    if input("是否配置CoinGecko API？(y/n): ").lower().startswith('y'):
        config['COINGECKO_API_KEY'] = input("CoinGecko API Key: ").strip()
    
    # TronGrid API
    print("\n🔗 TronGrid API配置（用于TRON地址查询）")
    if input("是否配置TronGrid API？(y/n): ").lower().startswith('y'):
        config['TRON_GRID_API_KEY'] = input("TronGrid API Key: ").strip()
    
    return config

def create_config_file(bot_token, admin_user_id, optional_configs):
    """创建配置文件"""
    print("\n📝 生成配置文件...")
    
    config_content = f"""# Telegram Bot配置
BOT_TOKEN={bot_token}
ADMIN_USER_ID={admin_user_id}

# 数据库配置
DATABASE_URL=sqlite:///accounting_bot.db

# API配置
"""
    
    # 添加可选配置
    for key, value in optional_configs.items():
        if value:
            config_content += f"{key}={value}\n"
    
    config_content += """
# 其他配置
DEBUG=True
LOG_LEVEL=INFO
"""
    
    # 写入文件
    with open('config.env', 'w', encoding='utf-8') as f:
        f.write(config_content)
    
    print("✅ 配置文件已创建：config.env")

def test_configuration():
    """测试配置"""
    print("\n🧪 测试配置...")
    try:
        import asyncio
        from telegram import Bot
        from config import Config
        
        async def test():
            bot = Bot(Config.BOT_TOKEN)
            bot_info = await bot.get_me()
            return bot_info
        
        bot_info = asyncio.run(test())
        print(f"✅ 机器人连接成功：@{bot_info.username}")
        return True
    except Exception as e:
        print(f"❌ 配置测试失败：{e}")
        return False

def main():
    """主函数"""
    print_header()
    
    # 检查Python版本
    if not check_python():
        sys.exit(1)
    
    # 安装依赖
    if not install_dependencies():
        print("\n❌ 安装失败，请手动运行：pip install -r requirements.txt")
        sys.exit(1)
    
    # 获取配置
    bot_token = get_bot_token()
    admin_user_id = get_admin_user_id()
    optional_configs = configure_optional_apis()
    
    # 创建配置文件
    create_config_file(bot_token, admin_user_id, optional_configs)
    
    # 测试配置
    if test_configuration():
        print("\n🎉 安装配置完成！")
        print("\n📋 下一步：")
        print("1. 运行机器人：python bot.py")
        print("2. 或使用启动脚本：")
        if os.name == 'nt':
            print("   Windows: start.bat")
        else:
            print("   Linux/Mac: ./start.sh")
        print("3. 在Telegram中找到您的机器人并发送 /start")
    else:
        print("\n❌ 配置测试失败，请检查Token是否正确")
        print("可以手动编辑 config.env 文件修正配置")

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ 安装被中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 安装异常：{e}")
        sys.exit(1) 
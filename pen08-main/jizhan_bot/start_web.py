#!/usr/bin/env python3
"""
启动脚本 - 同时运行机器人和Web服务器
"""

import asyncio
import threading
import time
import os
import sys
from multiprocessing import Process

def run_bot():
    """运行Telegram机器人"""
    print("🤖 正在启动Telegram机器人...")
    os.system("python bot.py")

def run_web_server():
    """运行Web服务器"""
    print("🌐 正在启动Web服务器...")
    time.sleep(2)  # 等待一下确保机器人先启动
    os.system("python web_server.py")

def main():
    """主函数"""
    print("=" * 50)
    print("🚀 记账机器人完整服务启动中...")
    print("=" * 50)
    
    try:
        # 创建进程
        bot_process = Process(target=run_bot)
        web_process = Process(target=run_web_server)
        
        # 启动进程
        bot_process.start()
        web_process.start()
        
        print("\n✅ 服务启动成功!")
        print("🤖 Telegram机器人: 运行中")
        print("🌐 Web账单服务: http://localhost:5000")
        print("\n按 Ctrl+C 停止所有服务")
        
        # 等待进程
        try:
            bot_process.join()
            web_process.join()
        except KeyboardInterrupt:
            print("\n⏹️  正在停止服务...")
            bot_process.terminate()
            web_process.terminate()
            bot_process.join()
            web_process.join()
            print("✅ 所有服务已停止")
            
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 
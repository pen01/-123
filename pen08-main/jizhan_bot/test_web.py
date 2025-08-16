#!/usr/bin/env python3
"""
Web服务器测试脚本
"""

import subprocess
import time
import webbrowser
import sys

def test_web_server():
    """测试Web服务器"""
    print("🌐 启动Web服务器测试...")
    
    try:
        # 启动Flask服务器
        print("正在启动Flask服务器...")
        process = subprocess.Popen([sys.executable, "web_server.py"], 
                                 stdout=subprocess.PIPE, 
                                 stderr=subprocess.PIPE)
        
        # 等待服务器启动
        time.sleep(3)
        
        print("✅ Web服务器启动成功!")
        print("🌐 访问地址: http://localhost:5000")
        print("📋 示例账单: http://localhost:5000/bill/-1002811295854")
        
        # 自动打开浏览器
        try:
            webbrowser.open("http://localhost:5000")
            print("🌍 浏览器已自动打开")
        except:
            print("⚠️ 无法自动打开浏览器，请手动访问上述地址")
        
        print("\n按 Ctrl+C 停止服务器")
        
        # 等待用户停止
        try:
            process.wait()
        except KeyboardInterrupt:
            print("\n⏹️ 正在停止服务器...")
            process.terminate()
            process.wait()
            print("✅ 服务器已停止")
            
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    test_web_server() 
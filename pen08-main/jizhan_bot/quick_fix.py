#!/usr/bin/env python3
"""
快速修复和测试Web服务器
"""

import urllib.request
import urllib.error
import json

def test_server():
    print("🔍 测试Web服务器功能...")
    
    # 测试首页
    try:
        with urllib.request.urlopen("http://localhost:5000/") as response:
            print(f"✅ 首页访问成功: {response.status}")
    except Exception as e:
        print(f"❌ 首页访问失败: {e}")
        return False
    
    # 测试账单页面
    try:
        with urllib.request.urlopen("http://localhost:5000/bill/-1002811295854") as response:
            print(f"✅ 账单页面访问成功: {response.status}")
            return True
    except urllib.error.HTTPError as e:
        print(f"❌ 账单页面HTTP错误: {e.code}")
        return False
    except Exception as e:
        print(f"❌ 账单页面访问失败: {e}")
        return False

if __name__ == "__main__":
    success = test_server()
    if success:
        print("\n🎉 Web服务器运行正常！")
        print("🌐 访问地址:")
        print("   首页: http://localhost:5000")
        print("   账单: http://localhost:5000/bill/-1002811295854")
        print("   API: http://localhost:5000/api/bill/-1002811295854")
    else:
        print("\n❌ Web服务器有问题，请检查日志") 
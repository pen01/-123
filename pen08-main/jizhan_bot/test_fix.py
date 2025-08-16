#!/usr/bin/env python3
import requests
import time

def test_web_server():
    base_url = "http://localhost:5000"
    
    print("🔍 测试Web服务器...")
    
    # 测试首页
    try:
        response = requests.get(f"{base_url}/")
        print(f"✅ 首页: {response.status_code}")
    except Exception as e:
        print(f"❌ 首页错误: {e}")
        return
    
    # 测试账单页面（负数ID）
    try:
        response = requests.get(f"{base_url}/bill/-1002811295854")
        print(f"✅ 账单页面: {response.status_code}")
        if response.status_code == 200:
            print("📄 账单页面正常显示")
        else:
            print(f"⚠️  状态码: {response.status_code}")
    except Exception as e:
        print(f"❌ 账单页面错误: {e}")
    
    # 测试API接口
    try:
        response = requests.get(f"{base_url}/api/bill/-1002811295854")
        print(f"✅ API接口: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"📊 数据返回正常，净额: {data['statistics']['net_amount']} USDT")
    except Exception as e:
        print(f"❌ API接口错误: {e}")

if __name__ == "__main__":
    test_web_server() 
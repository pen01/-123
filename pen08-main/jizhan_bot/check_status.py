#!/usr/bin/env python3
import socket
import sys

def check_port(host, port):
    """检查端口是否开放"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception:
        return False

def main():
    print("🔍 检查Web服务器状态...")
    
    # 检查5000端口
    if check_port('localhost', 5000):
        print("✅ 端口5000已开放 - 原演示服务器")
    else:
        print("❌ 端口5000未开放")
    
    # 检查5001端口
    if check_port('localhost', 5001):
        print("✅ 端口5001已开放 - 修复版演示服务器")
        print("\n🌐 访问地址:")
        print("   首页: http://localhost:5001")
        print("   账单: http://localhost:5001/bill/-1002811295854")
        print("   API: http://localhost:5001/api/bill/-1002811295854")
    else:
        print("❌ 端口5001未开放")

if __name__ == "__main__":
    main() 
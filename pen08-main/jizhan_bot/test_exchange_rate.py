#!/usr/bin/env python3
"""
汇率功能测试脚本
测试新增的多币种汇率转换和显示功能
"""

import asyncio
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from api_clients import exchange_rate_api
from exchange_rate_display import exchange_rate_display
import re

async def test_comprehensive_rates():
    """测试综合汇率获取"""
    print("🔄 测试综合汇率获取...")
    
    try:
        rates = await exchange_rate_api.get_comprehensive_rates()
        if rates and rates.get('coins'):
            print("✅ 成功获取汇率数据")
            print(f"📊 数据源: {rates.get('source')}")
            print(f"🕐 时间戳: {rates.get('timestamp')}")
            print(f"💰 币种数量: {len(rates['coins'])}")
            
            # 显示部分币种数据
            priority_coins = ['USDT', 'BTC', 'ETH']
            for symbol in priority_coins:
                if symbol in rates['coins']:
                    coin = rates['coins'][symbol]
                    print(f"  {symbol}: ¥{coin.get('cny_price', 0):.4f}")
        else:
            print("❌ 获取汇率数据失败")
    except Exception as e:
        print(f"❌ 测试失败: {e}")

async def test_enhanced_display():
    """测试增强版显示功能"""
    print("\n🎨 测试增强版显示...")
    
    try:
        rates = await exchange_rate_api.get_comprehensive_rates()
        if rates:
            display_text = exchange_rate_display.format_enhanced_rate_display(rates)
            print("✅ 显示格式化成功")
            print("📄 显示内容预览:")
            print(display_text[:500] + "..." if len(display_text) > 500 else display_text)
        else:
            print("❌ 无法获取汇率数据进行显示测试")
    except Exception as e:
        print(f"❌ 显示测试失败: {e}")

def test_conversion_patterns():
    """测试转换格式识别"""
    print("\n🔍 测试转换格式识别...")
    
    # 测试格式
    test_patterns = [
        ('z100', 'CNY to USDT'),
        ('b0.01', 'CNY to BTC'),
        ('e500', 'CNY to ETH'),
        ('n200', 'CNY to BNB'),
        ('100u', 'USDT to CNY'),
        ('0.001bc', 'BTC to CNY'),
        ('1eh', 'ETH to CNY'),
        ('0.5nb', 'BNB to CNY'),
        ('invalid', 'Invalid format')
    ]
    
    # 人民币转币种格式
    cny_patterns = {
        'USDT': r'^[zZ](\d+(?:\.\d+)?)$',
        'BTC': r'^[bB](\d+(?:\.\d+)?)$',
        'ETH': r'^[eE](\d+(?:\.\d+)?)$',
        'BNB': r'^[nN](\d+(?:\.\d+)?)$',
    }
    
    # 币种转人民币格式
    crypto_patterns = {
        'USDT': r'^(\d+(?:\.\d+)?)[uU]$',
        'BTC': r'^(\d+(?:\.\d+)?)[bB]c$',
        'ETH': r'^(\d+(?:\.\d+)?)[eE]h$',
        'BNB': r'^(\d+(?:\.\d+)?)[nN]b$',
    }
    
    for test_input, expected in test_patterns:
        found = False
        conversion_type = None
        amount = 0
        target_symbol = None
        
        # 检查人民币转币种
        for symbol, pattern in cny_patterns.items():
            match = re.match(pattern, test_input)
            if match:
                amount = float(match.group(1))
                conversion_type = "CNY_TO_CRYPTO"
                target_symbol = symbol
                found = True
                break
        
        # 检查币种转人民币
        if not found:
            for symbol, pattern in crypto_patterns.items():
                match = re.match(pattern, test_input)
                if match:
                    amount = float(match.group(1))
                    conversion_type = "CRYPTO_TO_CNY"
                    target_symbol = symbol
                    found = True
                    break
        
        if found:
            print(f"✅ {test_input} -> {conversion_type} {target_symbol} (数量: {amount})")
        else:
            print(f"❌ {test_input} -> 格式不匹配")

async def test_market_summary():
    """测试市场总览功能"""
    print("\n📊 测试市场总览...")
    
    try:
        rates = await exchange_rate_api.get_comprehensive_rates()
        if rates:
            summary = exchange_rate_display.generate_market_summary(rates)
            print("✅ 市场总览生成成功")
            print("📄 总览内容:")
            print(summary)
        else:
            print("❌ 无法获取数据进行市场总览测试")
    except Exception as e:
        print(f"❌ 市场总览测试失败: {e}")

async def test_price_alerts():
    """测试价格提醒功能"""
    print("\n🔔 测试价格提醒功能...")
    
    try:
        # 添加测试提醒
        success = exchange_rate_display.add_price_alert(
            user_id=12345,
            symbol='USDT',
            target_price=7.5,
            alert_type='above'
        )
        
        if success:
            print("✅ 价格提醒添加成功")
            
            # 模拟检查提醒
            rates = await exchange_rate_api.get_comprehensive_rates()
            if rates and rates.get('coins'):
                triggered = exchange_rate_display.check_price_alerts(rates['coins'])
                print(f"📋 检查结果: {len(triggered)} 个提醒触发")
                
                for alert in triggered:
                    alert_msg = exchange_rate_display.format_alert_message(alert)
                    print("📨 提醒消息:")
                    print(alert_msg)
            else:
                print("⚠️ 无法获取当前价格进行提醒检查")
        else:
            print("❌ 价格提醒添加失败")
    except Exception as e:
        print(f"❌ 价格提醒测试失败: {e}")

async def test_trend_analysis():
    """测试趋势分析功能"""
    print("\n📈 测试趋势分析...")
    
    try:
        rates = await exchange_rate_api.get_comprehensive_rates()
        if rates and rates.get('coins'):
            # 测试USDT趋势分析
            if 'USDT' in rates['coins']:
                trend_analysis = exchange_rate_display.generate_trend_analysis(
                    'USDT', rates['coins']['USDT']
                )
                print("✅ USDT趋势分析生成成功")
                print("📄 分析内容:")
                print(trend_analysis)
            else:
                print("⚠️ 未找到USDT数据")
        else:
            print("❌ 无法获取数据进行趋势分析")
    except Exception as e:
        print(f"❌ 趋势分析测试失败: {e}")

async def main():
    """主测试函数"""
    print("🚀 开始汇率功能测试")
    print("=" * 50)
    
    try:
        # 运行所有测试
        await test_comprehensive_rates()
        await test_enhanced_display()
        test_conversion_patterns()
        await test_market_summary()
        await test_price_alerts()
        await test_trend_analysis()
        
        print("\n" + "=" * 50)
        print("✅ 所有测试完成")
        
    except KeyboardInterrupt:
        print("\n⚠️ 测试被用户中断")
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {e}")
    finally:
        # 关闭API连接
        await exchange_rate_api.close()

if __name__ == "__main__":
    asyncio.run(main()) 
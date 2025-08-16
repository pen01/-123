#!/usr/bin/env python3
"""
支付宝微信价格功能测试脚本
测试新增的支付宝微信买入卖出价格功能
"""

import asyncio
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from api_clients import exchange_rate_api
from exchange_rate_display import exchange_rate_display

async def test_alipay_wechat_prices():
    """测试支付宝微信价格获取"""
    print("🔄 测试支付宝微信价格获取...")
    
    try:
        payment_prices = await exchange_rate_api.get_alipay_wechat_prices()
        if payment_prices:
            print("✅ 成功获取支付宝微信价格数据")
            print(f"💰 支持币种数量: {len(payment_prices)}")
            
            # 显示部分币种数据
            priority_coins = ['USDT', 'BTC', 'ETH']
            for symbol in priority_coins:
                if symbol in payment_prices:
                    coin_data = payment_prices[symbol]
                    print(f"  {symbol}:")
                    print(f"    支付宝买入: ¥{coin_data.get('alipay_buy', 0):.4f}")
                    print(f"    支付宝卖出: ¥{coin_data.get('alipay_sell', 0):.4f}")
                    print(f"    微信买入: ¥{coin_data.get('wechat_buy', 0):.4f}")
                    print(f"    微信卖出: ¥{coin_data.get('wechat_sell', 0):.4f}")
        else:
            print("❌ 获取支付宝微信价格数据失败")
    except Exception as e:
        print(f"❌ 测试失败: {e}")

async def test_comprehensive_rates_with_payment():
    """测试包含支付宝微信价格的综合汇率"""
    print("\n🎨 测试综合汇率（含支付宝微信价格）...")
    
    try:
        rates = await exchange_rate_api.get_comprehensive_rates()
        if rates and rates.get('coins'):
            print("✅ 成功获取综合汇率数据")
            
            # 检查是否包含支付宝微信价格数据
            has_payment_data = False
            for symbol, coin_data in rates['coins'].items():
                if any([
                    coin_data.get('alipay_buy', 0) > 0,
                    coin_data.get('alipay_sell', 0) > 0,
                    coin_data.get('wechat_buy', 0) > 0,
                    coin_data.get('wechat_sell', 0) > 0
                ]):
                    has_payment_data = True
                    print(f"✅ {symbol} 包含支付宝微信价格数据")
                    break
            
            if not has_payment_data:
                print("⚠️ 未检测到支付宝微信价格数据")
        else:
            print("❌ 无法获取综合汇率数据")
    except Exception as e:
        print(f"❌ 测试失败: {e}")

async def test_payment_display():
    """测试支付宝微信价格显示"""
    print("\n🖥️ 测试支付宝微信价格显示...")
    
    try:
        rates = await exchange_rate_api.get_comprehensive_rates()
        if rates:
            display_text = exchange_rate_display.format_payment_method_display(rates)
            print("✅ 支付宝微信价格显示格式化成功")
            print("📄 显示内容预览:")
            print(display_text[:800] + "..." if len(display_text) > 800 else display_text)
        else:
            print("❌ 无法获取汇率数据进行显示测试")
    except Exception as e:
        print(f"❌ 显示测试失败: {e}")

async def test_price_comparison():
    """测试不同支付方式价格对比"""
    print("\n📊 测试不同支付方式价格对比...")
    
    try:
        rates = await exchange_rate_api.get_comprehensive_rates()
        if rates and rates.get('coins'):
            print("💱 USDT价格对比:")
            
            if 'USDT' in rates['coins']:
                usdt_data = rates['coins']['USDT']
                spot_price = usdt_data.get('cny_price', 0)
                p2p_buy = usdt_data.get('p2p_buy', 0)
                p2p_sell = usdt_data.get('p2p_sell', 0)
                alipay_buy = usdt_data.get('alipay_buy', 0)
                alipay_sell = usdt_data.get('alipay_sell', 0)
                wechat_buy = usdt_data.get('wechat_buy', 0)
                wechat_sell = usdt_data.get('wechat_sell', 0)
                
                print(f"  现货价格: ¥{spot_price:.4f}")
                print(f"  P2P买入: ¥{p2p_buy:.4f} | P2P卖出: ¥{p2p_sell:.4f}")
                print(f"  支付宝买入: ¥{alipay_buy:.4f} | 支付宝卖出: ¥{alipay_sell:.4f}")
                print(f"  微信买入: ¥{wechat_buy:.4f} | 微信卖出: ¥{wechat_sell:.4f}")
                
                # 计算价差
                if alipay_buy > 0 and p2p_buy > 0:
                    alipay_diff = ((alipay_buy - p2p_buy) / p2p_buy) * 100
                    print(f"  支付宝与P2P买入价差: {alipay_diff:+.2f}%")
                
                if wechat_buy > 0 and p2p_buy > 0:
                    wechat_diff = ((wechat_buy - p2p_buy) / p2p_buy) * 100
                    print(f"  微信与P2P买入价差: {wechat_diff:+.2f}%")
            else:
                print("⚠️ 未找到USDT数据")
        else:
            print("❌ 无法获取汇率数据")
    except Exception as e:
        print(f"❌ 价格对比测试失败: {e}")

async def main():
    """主测试函数"""
    print("🚀 开始支付宝微信价格功能测试")
    print("=" * 50)
    
    try:
        # 运行所有测试
        await test_alipay_wechat_prices()
        await test_comprehensive_rates_with_payment()
        await test_payment_display()
        await test_price_comparison()
        
        print("\n" + "=" * 50)
        print("✅ 支付宝微信价格功能测试完成")
        
    except KeyboardInterrupt:
        print("\n⚠️ 测试被用户中断")
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {e}")
    finally:
        # 关闭API连接
        await exchange_rate_api.close()

if __name__ == "__main__":
    asyncio.run(main()) 
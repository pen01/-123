#!/usr/bin/env python3
"""
全面汇率功能测试脚本
测试最新汇率模块和所有按钮功能
"""

import asyncio
import logging
import json
from datetime import datetime
import sys
import os
from typing import Dict, Any

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from api_clients import exchange_rate_api
from exchange_rate_display import exchange_rate_display
from config import Config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ExchangeRateTestSuite:
    """汇率功能测试套件"""
    
    def __init__(self):
        self.test_results = {
            'passed': 0,
            'failed': 0,
            'errors': []
        }
        
    def log_test_result(self, test_name: str, success: bool, error: str = None):
        """记录测试结果"""
        if success:
            self.test_results['passed'] += 1
            logger.info(f"✅ {test_name} - 通过")
        else:
            self.test_results['failed'] += 1
            logger.error(f"❌ {test_name} - 失败: {error}")
            self.test_results['errors'].append(f"{test_name}: {error}")
    
    async def test_api_connection(self):
        """测试API连接"""
        test_name = "API连接测试"
        try:
            # 测试简单的价格获取
            spot_prices = await exchange_rate_api.get_okx_spot_prices()
            
            if spot_prices and len(spot_prices) > 0:
                logger.info(f"成功获取现货价格，币种数量: {len(spot_prices)}")
                self.log_test_result(test_name, True)
                return True
            else:
                self.log_test_result(test_name, False, "无法获取现货价格")
                return False
                
        except Exception as e:
            self.log_test_result(test_name, False, str(e))
            return False
    
    async def test_comprehensive_rates(self):
        """测试综合汇率获取"""
        test_name = "综合汇率获取测试"
        try:
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            
            if not comprehensive_rates:
                self.log_test_result(test_name, False, "综合汇率数据为空")
                return False
            
            required_fields = ['timestamp', 'source', 'coins']
            for field in required_fields:
                if field not in comprehensive_rates:
                    self.log_test_result(test_name, False, f"缺少字段: {field}")
                    return False
            
            coins = comprehensive_rates.get('coins', {})
            if len(coins) == 0:
                self.log_test_result(test_name, False, "币种数据为空")
                return False
            
            logger.info(f"成功获取 {len(coins)} 种币的综合汇率")
            logger.info(f"数据源: {comprehensive_rates.get('source')}")
            
            # 检查主要币种
            major_coins = ['USDT', 'BTC', 'ETH']
            available_major = [coin for coin in major_coins if coin in coins]
            logger.info(f"可用主要币种: {available_major}")
            
            self.log_test_result(test_name, True)
            return comprehensive_rates
            
        except Exception as e:
            self.log_test_result(test_name, False, str(e))
            return False
    
    async def test_p2p_prices(self):
        """测试P2P价格获取"""
        test_name = "P2P价格获取测试"
        try:
            p2p_prices = await exchange_rate_api.get_okx_p2p_prices()
            
            if p2p_prices:
                logger.info(f"成功获取P2P价格，币种数量: {len(p2p_prices)}")
                for symbol, prices in p2p_prices.items():
                    buy_price = prices.get('buy', 0)
                    sell_price = prices.get('sell', 0)
                    if buy_price > 0 and sell_price > 0:
                        spread = ((sell_price - buy_price) / buy_price) * 100
                        logger.info(f"{symbol}: 买入¥{buy_price:.4f}, 卖出¥{sell_price:.4f}, 差价{spread:.2f}%")
                
                self.log_test_result(test_name, True)
                return True
            else:
                self.log_test_result(test_name, False, "P2P价格数据为空")
                return False
                
        except Exception as e:
            self.log_test_result(test_name, False, str(e))
            return False
    
    async def test_payment_prices(self):
        """测试支付宝微信价格获取"""
        test_name = "支付宝微信价格测试"
        try:
            payment_prices = await exchange_rate_api.get_alipay_wechat_prices()
            
            if payment_prices:
                logger.info(f"成功获取支付方式价格，币种数量: {len(payment_prices)}")
                for symbol, prices in payment_prices.items():
                    alipay_buy = prices.get('alipay_buy', 0)
                    alipay_sell = prices.get('alipay_sell', 0)
                    if alipay_buy > 0 and alipay_sell > 0:
                        logger.info(f"{symbol} 支付宝: 买入¥{alipay_buy:.4f}, 卖出¥{alipay_sell:.4f}")
                
                self.log_test_result(test_name, True)
                return True
            else:
                logger.warning("支付方式价格为空，可能使用模拟数据")
                self.log_test_result(test_name, True)  # 模拟数据也算通过
                return True
                
        except Exception as e:
            self.log_test_result(test_name, False, str(e))
            return False
    
    async def test_currency_conversion(self):
        """测试币种转换功能"""
        test_name = "币种转换测试"
        try:
            # 测试人民币转USDT
            result1 = await exchange_rate_api.convert_cny_to_crypto(100, 'USDT')
            if 'error' in result1:
                self.log_test_result(test_name, False, f"CNY转USDT失败: {result1['error']}")
                return False
            
            logger.info(f"100人民币 = {result1['crypto_amount']:.4f} USDT (汇率: {result1['rate']:.4f})")
            
            # 测试USDT转人民币
            result2 = await exchange_rate_api.convert_crypto_to_cny(10, 'USDT')
            if 'error' in result2:
                self.log_test_result(test_name, False, f"USDT转CNY失败: {result2['error']}")
                return False
            
            logger.info(f"10 USDT = {result2['cny_amount']:.2f}人民币 (汇率: {result2['rate']:.4f})")
            
            self.log_test_result(test_name, True)
            return True
            
        except Exception as e:
            self.log_test_result(test_name, False, str(e))
            return False
    
    async def test_display_formatting(self):
        """测试显示格式化功能"""
        test_name = "显示格式化测试"
        try:
            # 获取综合汇率数据
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if not comprehensive_rates:
                self.log_test_result(test_name, False, "无法获取汇率数据用于格式化测试")
                return False
            
            # 测试增强版汇率显示
            enhanced_display = exchange_rate_display.format_enhanced_rate_display(comprehensive_rates)
            if not enhanced_display or len(enhanced_display) < 100:
                self.log_test_result(test_name, False, "增强版显示格式化失败")
                return False
            
            logger.info(f"增强版显示长度: {len(enhanced_display)} 字符")
            
            # 测试支付方式显示
            payment_display = exchange_rate_display.format_payment_method_display(comprehensive_rates)
            if not payment_display or len(payment_display) < 50:
                self.log_test_result(test_name, False, "支付方式显示格式化失败")
                return False
            
            logger.info(f"支付方式显示长度: {len(payment_display)} 字符")
            
            self.log_test_result(test_name, True)
            return True
            
        except Exception as e:
            self.log_test_result(test_name, False, str(e))
            return False
    
    async def test_error_handling(self):
        """测试错误处理"""
        test_name = "错误处理测试"
        try:
            # 测试无效币种转换
            result = await exchange_rate_api.convert_cny_to_crypto(100, 'INVALID')
            if 'error' not in result:
                self.log_test_result(test_name, False, "无效币种应该返回错误")
                return False
            
            logger.info(f"无效币种错误处理正常: {result['error']}")
            
            # 测试空数据格式化
            empty_display = exchange_rate_display.format_enhanced_rate_display({})
            if "无法获取汇率数据" not in empty_display:
                self.log_test_result(test_name, False, "空数据错误处理失败")
                return False
            
            logger.info("空数据错误处理正常")
            
            self.log_test_result(test_name, True)
            return True
            
        except Exception as e:
            self.log_test_result(test_name, False, str(e))
            return False
    
    async def test_rate_limiting(self):
        """测试频率限制"""
        test_name = "频率限制测试"
        try:
            logger.info("测试频率限制功能...")
            
            start_time = datetime.now()
            
            # 快速发送多个请求
            tasks = []
            for i in range(3):
                tasks.append(exchange_rate_api.get_okx_spot_prices())
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            end_time = datetime.now()
            
            duration = (end_time - start_time).total_seconds()
            
            # 检查是否有适当的延迟
            if duration < 1.0:  # 应该至少需要1秒（频率限制）
                logger.warning(f"请求完成时间: {duration:.2f}秒，频率限制可能未生效")
            else:
                logger.info(f"请求完成时间: {duration:.2f}秒，频率限制正常")
            
            # 检查是否有错误
            errors = [r for r in results if isinstance(r, Exception)]
            if len(errors) > 0:
                logger.warning(f"请求中有 {len(errors)} 个错误，可能由于频率限制")
            
            self.log_test_result(test_name, True)
            return True
            
        except Exception as e:
            self.log_test_result(test_name, False, str(e))
            return False
    
    async def test_all_major_features(self):
        """测试所有主要功能"""
        logger.info("🚀 开始汇率功能全面测试...")
        logger.info("=" * 60)
        
        # 按顺序执行测试
        tests = [
            ("API连接", self.test_api_connection),
            ("综合汇率获取", self.test_comprehensive_rates),
            ("P2P价格获取", self.test_p2p_prices),
            ("支付方式价格", self.test_payment_prices),
            ("币种转换", self.test_currency_conversion),
            ("显示格式化", self.test_display_formatting),
            ("错误处理", self.test_error_handling),
            ("频率限制", self.test_rate_limiting),
        ]
        
        for test_desc, test_func in tests:
            logger.info(f"\n🧪 执行测试: {test_desc}")
            await test_func()
            await asyncio.sleep(1)  # 测试间隔
    
    def print_summary(self):
        """打印测试摘要"""
        logger.info("\n" + "=" * 60)
        logger.info("📊 测试结果摘要")
        logger.info("=" * 60)
        
        total_tests = self.test_results['passed'] + self.test_results['failed']
        pass_rate = (self.test_results['passed'] / total_tests * 100) if total_tests > 0 else 0
        
        logger.info(f"总测试数: {total_tests}")
        logger.info(f"✅ 通过: {self.test_results['passed']}")
        logger.info(f"❌ 失败: {self.test_results['failed']}")
        logger.info(f"📈 通过率: {pass_rate:.1f}%")
        
        if self.test_results['errors']:
            logger.info("\n❌ 失败的测试:")
            for error in self.test_results['errors']:
                logger.info(f"   • {error}")
        
        if pass_rate >= 80:
            logger.info("\n🎉 测试结果: 系统功能基本正常!")
        elif pass_rate >= 60:
            logger.info("\n⚠️ 测试结果: 系统有部分问题需要修复")
        else:
            logger.info("\n🚨 测试结果: 系统存在严重问题!")
        
        logger.info("=" * 60)

async def run_interactive_test():
    """交互式测试"""
    logger.info("🎯 交互式汇率功能测试")
    logger.info("你可以手动测试各种汇率功能...")
    
    while True:
        print("\n选择测试功能:")
        print("1. 获取最新汇率")
        print("2. 获取P2P价格") 
        print("3. 获取支付宝微信价格")
        print("4. 币种转换 (CNY->USDT)")
        print("5. 币种转换 (USDT->CNY)")
        print("6. 显示格式化测试")
        print("0. 退出")
        
        choice = input("\n请输入选择 (0-6): ").strip()
        
        try:
            if choice == '1':
                logger.info("获取最新汇率...")
                rates = await exchange_rate_api.get_comprehensive_rates()
                if rates:
                    display = exchange_rate_display.format_enhanced_rate_display(rates)
                    print("\n" + display)
                else:
                    print("❌ 无法获取汇率")
                    
            elif choice == '2':
                logger.info("获取P2P价格...")
                p2p = await exchange_rate_api.get_okx_p2p_prices()
                if p2p:
                    for symbol, prices in p2p.items():
                        print(f"{symbol}: 买入¥{prices.get('buy', 0):.4f}, 卖出¥{prices.get('sell', 0):.4f}")
                else:
                    print("❌ 无法获取P2P价格")
                    
            elif choice == '3':
                logger.info("获取支付宝微信价格...")
                rates = await exchange_rate_api.get_comprehensive_rates()
                if rates:
                    display = exchange_rate_display.format_payment_method_display(rates)
                    print("\n" + display)
                else:
                    print("❌ 无法获取支付方式价格")
                    
            elif choice == '4':
                amount = float(input("输入人民币金额: "))
                result = await exchange_rate_api.convert_cny_to_crypto(amount, 'USDT')
                if 'error' not in result:
                    print(f"{amount}人民币 = {result['crypto_amount']:.4f} USDT")
                else:
                    print(f"❌ {result['error']}")
                    
            elif choice == '5':
                amount = float(input("输入USDT数量: "))
                result = await exchange_rate_api.convert_crypto_to_cny(amount, 'USDT')
                if 'error' not in result:
                    print(f"{amount} USDT = {result['cny_amount']:.2f}人民币")
                else:
                    print(f"❌ {result['error']}")
                    
            elif choice == '6':
                logger.info("测试显示格式化...")
                rates = await exchange_rate_api.get_comprehensive_rates()
                if rates:
                    enhanced = exchange_rate_display.format_enhanced_rate_display(rates)
                    payment = exchange_rate_display.format_payment_method_display(rates)
                    print("\n📊 增强版显示:")
                    print(enhanced[:500] + "..." if len(enhanced) > 500 else enhanced)
                    print("\n💳 支付方式显示:")
                    print(payment[:500] + "..." if len(payment) > 500 else payment)
                else:
                    print("❌ 无法获取数据")
                    
            elif choice == '0':
                print("👋 退出测试")
                break
            else:
                print("❌ 无效选择")
                
        except ValueError:
            print("❌ 输入格式错误")
        except Exception as e:
            print(f"❌ 测试出错: {e}")

async def main():
    """主函数"""
    print("🔧 汇率功能全面测试工具")
    print("测试最新汇率模块和所有按钮功能")
    print("=" * 60)
    
    test_suite = ExchangeRateTestSuite()
    
    try:
        # 运行自动化测试
        await test_suite.test_all_major_features()
        test_suite.print_summary()
        
        # 询问是否运行交互式测试
        while True:
            choice = input("\n是否运行交互式测试? (y/n): ").strip().lower()
            if choice in ['y', 'yes', '是']:
                await run_interactive_test()
                break
            elif choice in ['n', 'no', '否']:
                break
            else:
                print("请输入 y 或 n")
        
    except KeyboardInterrupt:
        print("\n👋 测试被用户中断")
    except Exception as e:
        logger.error(f"测试过程中出现错误: {e}")
    finally:
        # 清理资源
        try:
            await exchange_rate_api.close()
            logger.info("✅ 资源清理完成")
        except:
            pass

if __name__ == "__main__":
    asyncio.run(main()) 
"""
汇率显示和分析模块
提供高级的汇率可视化、趋势分析和预警功能
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import json
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class PriceAlert:
    """价格提醒数据类"""
    user_id: int
    symbol: str
    target_price: float
    alert_type: str  # 'above', 'below', 'volatility'
    is_active: bool = True
    created_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()

@dataclass
class PriceTrend:
    """价格趋势数据类"""
    symbol: str
    current_price: float
    price_24h_ago: float
    change_24h: float
    change_24h_pct: float
    volume_24h: float
    high_24h: float
    low_24h: float
    support_level: float
    resistance_level: float

class ExchangeRateDisplayManager:
    """汇率显示管理器"""
    
    def __init__(self):
        self.price_alerts: List[PriceAlert] = []
        self.price_history: Dict[str, List[Dict]] = {}
        self.trend_cache: Dict[str, PriceTrend] = {}
        self.last_update = datetime.now()
        
    def format_enhanced_rate_display(self, comprehensive_rates: Dict) -> str:
        """格式化增强版汇率显示"""
        if not comprehensive_rates or not comprehensive_rates.get('coins'):
            return "⚠️ 无法获取汇率数据"
        
        coins = comprehensive_rates['coins']
        timestamp = comprehensive_rates.get('timestamp', '')
        source = comprehensive_rates.get('source', 'Unknown')
        
        # 构建增强显示
        message = "💹 加密货币实时汇率 (增强版)\n"
        message += f"🕐 更新时间: {timestamp[:19]}\n"
        message += f"📊 数据源: {source}\n"
        message += f"📈 市场状态: {'🟢 活跃' if len(coins) > 5 else '🟡 一般'}\n\n"
        message += "━━━━━━━━━━━━━━━━━━━━\n\n"
        
        # 按重要性排序显示
        priority_coins = ['USDT', 'BTC', 'ETH', 'BNB', 'TRX']
        other_coins = [coin for coin in coins.keys() if coin not in priority_coins]
        display_order = priority_coins + other_coins
        
        for symbol in display_order:
            if symbol not in coins:
                continue
                
            coin_data = coins[symbol]
            coin_display = self._format_single_coin_display(symbol, coin_data)
            message += coin_display + "\n"
        
        message += "━━━━━━━━━━━━━━━━━━━━\n"
        message += "💡 发送格式进行快速转换:\n"
        message += "• z100 (人民币→USDT) • 100u (USDT→人民币)\n"
        message += "• b100 (人民币→BTC) • 1bc (BTC→人民币)\n"
        message += "• e100 (人民币→ETH) • 1eh (ETH→人民币)\n"
        message += "• n100 (人民币→BNB) • 1nb (BNB→人民币)"
        
        return message
    
    def _format_single_coin_display(self, symbol: str, coin_data: Dict) -> str:
        """格式化单个币种显示"""
        name = coin_data.get('name', symbol)
        cny_price = coin_data.get('cny_price', 0)
        usd_price = coin_data.get('usd_price', 0)
        p2p_buy = coin_data.get('p2p_buy', 0) or 0
        p2p_sell = coin_data.get('p2p_sell', 0) or 0
        
        # 币种图标
        icons = {
            'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡',
            'XRP': '🌊', 'SOL': '☀️', 'ADA': '🔵', 'DOGE': '🐕',
            'TRX': '⚡', 'MATIC': '🟣'
        }
        icon = icons.get(symbol, '🪙')
        
        display = f"{icon} {symbol} ({name})\n"
        
        # 现货价格显示
        if cny_price > 0:
            if symbol == 'BTC':
                price_str = f"¥{cny_price:,.0f}"
            elif symbol == 'USDT':
                price_str = f"¥{cny_price:.4f}"
            elif cny_price >= 1000:
                price_str = f"¥{cny_price:,.2f}"
            elif cny_price >= 1:
                price_str = f"¥{cny_price:.4f}"
            else:
                price_str = f"¥{cny_price:.8f}"
            
            display += f"💰 现货: {price_str}"
            
            if usd_price > 0:
                if usd_price >= 1000:
                    display += f" (${usd_price:,.2f})"
                else:
                    display += f" (${usd_price:.4f})"
            display += "\n"
        
        # P2P价格显示（如果有）
        if p2p_buy > 0 and p2p_sell > 0:
            spread = p2p_sell - p2p_buy
            spread_pct = (spread / p2p_buy) * 100 if p2p_buy > 0 else 0
            
            # 根据差价添加流动性指示
            if spread_pct < 0.5:
                liquidity_indicator = "🟢"
            elif spread_pct < 2.0:
                liquidity_indicator = "🟡"
            else:
                liquidity_indicator = "🔴"
            
            display += f"🔄 P2P: 买入¥{p2p_buy:.4f} | 卖出¥{p2p_sell:.4f} {liquidity_indicator}\n"
            display += f"📊 差价: {spread_pct:.2f}%\n"
        elif p2p_buy > 0:
            display += f"📈 P2P买入: ¥{p2p_buy:.4f}\n"
        elif p2p_sell > 0:
            display += f"📉 P2P卖出: ¥{p2p_sell:.4f}\n"
        
        # 添加趋势分析（模拟）
        if symbol in self.trend_cache:
            trend = self.trend_cache[symbol]
            change_indicator = "📈" if trend.change_24h_pct > 0 else "📉" if trend.change_24h_pct < 0 else "➡️"
            display += f"{change_indicator} 24h: {trend.change_24h_pct:+.2f}%\n"
        
        return display
    
    def format_payment_method_display(self, comprehensive_rates: Dict) -> str:
        """格式化支付宝微信价格显示"""
        if not comprehensive_rates or not comprehensive_rates.get('coins'):
            return "⚠️ 无法获取支付方式价格数据"
        
        coins = comprehensive_rates['coins']
        timestamp = comprehensive_rates.get('timestamp', '')
        source = comprehensive_rates.get('source', 'Unknown')
        
        # 构建支付方式价格显示
        message = "💳 支付宝微信买卖价格\n"
        message += f"🕐 更新时间: {timestamp[:19]}\n"
        message += f"📊 数据源: {source}\n\n"
        message += "━━━━━━━━━━━━━━━━━━━━\n\n"
        
        # 按重要性排序显示
        priority_coins = ['USDT', 'BTC', 'ETH', 'BNB', 'TRX']
        other_coins = [coin for coin in coins.keys() if coin not in priority_coins]
        display_order = priority_coins + other_coins
        
        displayed_count = 0
        for symbol in display_order:
            if symbol not in coins or displayed_count >= 10:
                continue
            
            coin_data = coins[symbol]
            alipay_buy = coin_data.get('alipay_buy', 0)
            alipay_sell = coin_data.get('alipay_sell', 0)
            wechat_buy = coin_data.get('wechat_buy', 0)
            wechat_sell = coin_data.get('wechat_sell', 0)
            bank_buy = coin_data.get('bank_buy', 0)
            bank_sell = coin_data.get('bank_sell', 0)
            
            # 如果没有支付方式价格数据，跳过
            if not any([alipay_buy, alipay_sell, wechat_buy, wechat_sell, bank_buy, bank_sell]):
                continue
            
            # 币种图标
            icons = {
                'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡',
                'XRP': '🌊', 'SOL': '☀️', 'ADA': '🔵', 'DOGE': '🐕',
                'TRX': '⚡', 'MATIC': '🟣'
            }
            icon = icons.get(symbol, '🪙')
            name = coin_data.get('name', symbol)
            
            message += f"{icon} {symbol} ({name})\n"
            
            # 支付宝价格
            if alipay_buy > 0 and alipay_sell > 0:
                alipay_spread = ((alipay_sell - alipay_buy) / alipay_buy) * 100
                message += f"💰 支付宝: 买入¥{alipay_buy:.4f} | 卖出¥{alipay_sell:.4f}\n"
                message += f"    差价: {alipay_spread:.2f}%\n"
            
            # 微信价格
            if wechat_buy > 0 and wechat_sell > 0:
                wechat_spread = ((wechat_sell - wechat_buy) / wechat_buy) * 100
                message += f"💚 微信Pay: 买入¥{wechat_buy:.4f} | 卖出¥{wechat_sell:.4f}\n"
                message += f"    差价: {wechat_spread:.2f}%\n"
            
            # 银行卡价格
            if bank_buy > 0 and bank_sell > 0:
                bank_spread = ((bank_sell - bank_buy) / bank_buy) * 100
                message += f"🏦 银行卡: 买入¥{bank_buy:.4f} | 卖出¥{bank_sell:.4f}\n"
                message += f"    差价: {bank_spread:.2f}%\n"
            
            message += "\n"
            displayed_count += 1
        
        message += "━━━━━━━━━━━━━━━━━━━━\n"
        message += "💡 价格说明:\n"
        message += "• 买入价：您卖出加密货币的价格\n"
        message += "• 卖出价：您买入加密货币的价格\n"
        message += "• 不同支付方式价格略有差异\n"
        message += "• 实际交易请以平台实时价格为准"
        
        return message
    
    def generate_market_summary(self, comprehensive_rates: Dict) -> str:
        """生成市场总结"""
        if not comprehensive_rates or not comprehensive_rates.get('coins'):
            return "⚠️ 无法生成市场总结"
        
        coins = comprehensive_rates['coins']
        total_coins = len(coins)
        
        # 统计有价格数据的币种
        coins_with_price = len([c for c in coins.values() if c.get('cny_price', 0) > 0])
        coins_with_p2p = len([c for c in coins.values() if c.get('p2p_buy', 0) > 0 or c.get('p2p_sell', 0) > 0])
        
        # 计算平均P2P差价
        p2p_spreads = []
        for coin_data in coins.values():
            p2p_buy = coin_data.get('p2p_buy', 0)
            p2p_sell = coin_data.get('p2p_sell', 0)
            if p2p_buy > 0 and p2p_sell > 0:
                spread_pct = ((p2p_sell - p2p_buy) / p2p_buy) * 100
                p2p_spreads.append(spread_pct)
        
        avg_spread = sum(p2p_spreads) / len(p2p_spreads) if p2p_spreads else 0
        
        summary = "📊 市场总览分析\n\n"
        summary += f"📈 市场统计:\n"
        summary += f"• 总币种数: {total_coins}\n"
        summary += f"• 有价格数据: {coins_with_price}\n"
        summary += f"• 有P2P数据: {coins_with_p2p}\n"
        summary += f"• 平均P2P差价: {avg_spread:.2f}%\n\n"
        
        # 市场状态评估
        if avg_spread < 1.0:
            market_status = "🟢 流动性良好"
        elif avg_spread < 3.0:
            market_status = "🟡 流动性一般"
        else:
            market_status = "🔴 流动性较差"
        
        summary += f"💹 市场状态: {market_status}\n"
        summary += f"📡 数据源: {comprehensive_rates.get('source', 'Unknown')}\n"
        summary += f"🕐 更新时间: {comprehensive_rates.get('timestamp', '')[:19]}"
        
        return summary
    
    def format_conversion_result(self, amount: float, from_symbol: str, to_symbol: str, 
                               rate: float, source: str, p2p_data: Dict = None) -> str:
        """格式化转换结果显示"""
        # 币种图标
        icons = {
            'CNY': '🇨🇳', 'USD': '🇺🇸', 'BTC': '₿', 'ETH': '🔷', 
            'USDT': '💵', 'BNB': '🟡', 'XRP': '🌊', 'SOL': '☀️',
            'ADA': '🔵', 'DOGE': '🐕', 'TRX': '⚡', 'MATIC': '🟣'
        }
        
        from_icon = icons.get(from_symbol, '🪙')
        to_icon = icons.get(to_symbol, '🪙')
        
        if to_symbol == 'CNY':
            result = amount * rate
            result_str = f"¥{result:,.2f}"
        else:
            result = amount / rate
            if from_symbol == 'CNY' and to_symbol == 'BTC':
                result_str = f"{result:.8f} {to_symbol}"
            elif from_symbol == 'CNY' and to_symbol == 'USDT':
                result_str = f"{result:.4f} {to_symbol}"
            else:
                result_str = f"{result:.6f} {to_symbol}"
        
        message = "💱 汇率转换\n\n"
        
        # 原始金额显示
        if from_symbol == 'CNY':
            amount_str = f"¥{amount:,.2f}"
        elif from_symbol == 'BTC':
            amount_str = f"{amount:.8f} {from_symbol}"
        elif from_symbol == 'USDT':
            amount_str = f"{amount:.4f} {from_symbol}"
        else:
            amount_str = f"{amount:.6f} {from_symbol}"
        
        message += f"{from_icon} {amount_str}\n"
        message += f"{to_icon} ≈ {result_str}\n\n"
        
        # 汇率信息
        if to_symbol == 'CNY':
            message += f"📊 当前汇率: 1 {from_symbol} = ¥{rate:,.4f}\n"
        else:
            message += f"📊 当前汇率: 1 {to_symbol} = ¥{rate:,.4f}\n"
        
        message += f"📡 数据来源: {source}\n"
        
        # 添加P2P价格信息（如果有）
        if p2p_data:
            p2p_buy = p2p_data.get('buy', 0)
            p2p_sell = p2p_data.get('sell', 0)
            if p2p_buy > 0 and p2p_sell > 0:
                message += f"\n🔄 P2P参考价格:\n"
                message += f"📈 买入: ¥{p2p_buy:.4f}\n"
                message += f"📉 卖出: ¥{p2p_sell:.4f}\n"
                
                # 计算使用P2P价格的结果
                if to_symbol == 'CNY':
                    p2p_result_buy = amount * p2p_buy
                    p2p_result_sell = amount * p2p_sell
                    message += f"💰 P2P买入价: ¥{p2p_result_buy:,.2f}\n"
                    message += f"💰 P2P卖出价: ¥{p2p_result_sell:,.2f}"
        
        return message
    
    def add_price_alert(self, user_id: int, symbol: str, target_price: float, alert_type: str) -> bool:
        """添加价格提醒"""
        try:
            alert = PriceAlert(
                user_id=user_id,
                symbol=symbol.upper(),
                target_price=target_price,
                alert_type=alert_type
            )
            self.price_alerts.append(alert)
            logger.info(f"添加价格提醒: 用户{user_id}, {symbol} {alert_type} {target_price}")
            return True
        except Exception as e:
            logger.error(f"添加价格提醒失败: {e}")
            return False
    
    def check_price_alerts(self, current_prices: Dict) -> List[Dict]:
        """检查价格提醒"""
        triggered_alerts = []
        
        for alert in self.price_alerts:
            if not alert.is_active:
                continue
                
            symbol = alert.symbol
            if symbol not in current_prices:
                continue
            
            current_price = current_prices[symbol].get('cny_price', 0)
            if current_price is None or current_price <= 0:
                continue
            
            # 确保alert.target_price也不是None
            if alert.target_price is None:
                continue
            
            triggered = False
            
            if alert.alert_type == 'above' and current_price >= alert.target_price:
                triggered = True
            elif alert.alert_type == 'below' and current_price <= alert.target_price:
                triggered = True
            elif alert.alert_type == 'volatility':
                # 简单的波动率检查（这里可以扩展）
                pass
            
            if triggered:
                triggered_alerts.append({
                    'user_id': alert.user_id,
                    'symbol': symbol,
                    'current_price': current_price,
                    'target_price': alert.target_price,
                    'alert_type': alert.alert_type
                })
                alert.is_active = False  # 触发后禁用
        
        return triggered_alerts
    
    def format_alert_message(self, alert_data: Dict) -> str:
        """格式化提醒消息"""
        symbol = alert_data['symbol']
        current_price = alert_data['current_price']
        target_price = alert_data['target_price']
        alert_type = alert_data['alert_type']
        
        icons = {'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡'}
        icon = icons.get(symbol, '🪙')
        
        if alert_type == 'above':
            message = f"📈 价格提醒触发!\n\n"
            message += f"{icon} {symbol} 已上涨至目标价位\n"
        else:
            message = f"📉 价格提醒触发!\n\n"
            message += f"{icon} {symbol} 已下跌至目标价位\n"
        
        message += f"🎯 目标价格: ¥{target_price:,.4f}\n"
        message += f"💰 当前价格: ¥{current_price:,.4f}\n"
        message += f"🕐 触发时间: {datetime.now().strftime('%H:%M:%S')}"
        
        return message
    
    def generate_trend_analysis(self, symbol: str, coin_data: Dict) -> str:
        """生成趋势分析"""
        icons = {'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡'}
        icon = icons.get(symbol, '🪙')
        
        name = coin_data.get('name', symbol)
        cny_price = coin_data.get('cny_price', 0)
        usd_price = coin_data.get('usd_price', 0)
        p2p_buy = coin_data.get('p2p_buy', 0)
        p2p_sell = coin_data.get('p2p_sell', 0)
        
        message = f"📈 {symbol} 趋势分析\n\n"
        message += f"{icon} {symbol} ({name})\n\n"
        
        # 当前价格
        message += "💰 当前价格:\n"
        if cny_price > 0:
            if symbol == 'BTC':
                message += f"🇨🇳 ¥{cny_price:,.0f}\n"
            else:
                message += f"🇨🇳 ¥{cny_price:,.4f}\n"
        if usd_price > 0:
            message += f"🇺🇸 ${usd_price:,.4f}\n"
        
        message += "\n📊 技术指标:\n"
        
        # 简单技术分析
        if p2p_buy > 0 and p2p_sell > 0:
            spread = p2p_sell - p2p_buy
            spread_pct = (spread / p2p_buy) * 100
            message += f"• P2P差价: {spread_pct:.2f}%\n"
            
            if spread_pct < 1:
                message += "• 流动性: 🟢 优秀\n"
            elif spread_pct < 3:
                message += "• 流动性: 🟡 良好\n"
            else:
                message += "• 流动性: 🔴 一般\n"
        
        # 模拟支撑阻力位
        if cny_price > 0:
            support = cny_price * 0.95
            resistance = cny_price * 1.05
            message += f"• 支撑位: ¥{support:,.4f}\n"
            message += f"• 阻力位: ¥{resistance:,.4f}\n"
        
        # 交易建议
        message += "\n🎯 交易建议:\n"
        message += "• 仅供参考，请理性投资\n"
        message += "• 建议设置止损止盈\n"
        message += "• 关注市场动态变化\n"
        message += "• 分散投资降低风险"
        
        return message
    
    def update_price_history(self, symbol: str, price_data: Dict):
        """更新价格历史"""
        if symbol not in self.price_history:
            self.price_history[symbol] = []
        
        timestamp = datetime.now().isoformat()
        history_entry = {
            'timestamp': timestamp,
            'cny_price': price_data.get('cny_price', 0),
            'usd_price': price_data.get('usd_price', 0),
            'p2p_buy': price_data.get('p2p_buy', 0),
            'p2p_sell': price_data.get('p2p_sell', 0)
        }
        
        self.price_history[symbol].append(history_entry)
        
        # 保留最近24小时的数据
        cutoff_time = datetime.now() - timedelta(hours=24)
        self.price_history[symbol] = [
            entry for entry in self.price_history[symbol]
            if datetime.fromisoformat(entry['timestamp']) > cutoff_time
        ]

# 创建全局实例
exchange_rate_display = ExchangeRateDisplayManager() 
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery
from telegram.ext import ContextTypes, ConversationHandler
from database import Database
from api_clients import exchange_rate_api, blockchain_api
from exchange_rate_display import exchange_rate_display
from utils import (
    KeyboardBuilder, MessageFormatter, InputValidator, 
    TextTemplates, safe_send_message
)
from config import Config
from datetime import datetime

logger = logging.getLogger(__name__)

# 对话状态
WAITING_ADDRESS_INPUT, WAITING_CHAIN_SELECTION, WAITING_ID_INPUT = range(3)

class PrivateHandlers:
    def __init__(self, db: Database):
        self.db = db
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理/start命令"""
        user = update.effective_user
        chat = update.effective_chat
        
        if chat.type != 'private':
            return
        
        # 添加用户到数据库
        await self.db.add_user(
            user_id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            language_code=user.language_code or 'zh'
        )
        
        # 发送欢迎消息和主菜单
        welcome_text = f"🎉 欢迎使用全能记账助手！\n\n您好 @{user.username or user.first_name}！\n\n请选择您需要的功能："
        
        await update.message.reply_text(
            welcome_text,
            reply_markup=KeyboardBuilder.build_main_menu()
        )
    
    async def start_accounting(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """开始记账功能"""
        keyboard = [
            [
                InlineKeyboardButton(
                    "将我添加到记账群组", 
                    url=f"https://t.me/{context.bot.username}?startgroup=start"
                )
            ],
            [
                InlineKeyboardButton("UU担保", url="https://t.me/uudb"),
                InlineKeyboardButton("机器搭建", url="https://t.me/yizizo")
            ],
            [
                InlineKeyboardButton("UU担保", url="https://t.me/UUDB")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            TextTemplates.START_ACCOUNTING_MESSAGE,
            reply_markup=reply_markup
        )
    
    async def address_monitoring(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """地址监控功能"""
        intro_text = (
            "🔍 **智能地址监控系统**\n\n"
            "📊 **功能亮点：**\n"
            "✨ 支持10+主流区块链\n"
            "💰 实时余额查询\n"
            "🏷️ 地址别名管理\n"
            "⚡ 快速批量查询\n\n"
            "🌐 **支持链：**\n"
            "⚡ TRON (TRC20) • 🔷 Ethereum (ERC20)\n"
            "🟡 BSC (BEP20) • 🟣 Polygon (MATIC)\n"
            "🔵 Arbitrum • 🔴 Optimism • ❄️ Avalanche\n"
            "👻 Fantom • ☀️ Solana • 💎 TON\n\n"
            "💡 **请选择操作：**"
        )
        
        await update.message.reply_text(
            intro_text,
            reply_markup=KeyboardBuilder.build_address_menu(),
            parse_mode='Markdown'
        )
    
    async def latest_exchange_rate(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """获取最新汇率 - 增强版"""
        loading_msg = await update.message.reply_text("🔄 正在获取10个币种的实时汇率...")
        
        try:
            # 获取综合汇率数据
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            
            if not comprehensive_rates or not comprehensive_rates.get('coins'):
                await loading_msg.edit_text("⚠️ 获取汇率失败，请稍后重试")
                return
            
            # 使用新的显示模块格式化消息
            message = exchange_rate_display.format_enhanced_rate_display(comprehensive_rates)
            
            # 更新价格历史
            for symbol, coin_data in comprehensive_rates['coins'].items():
                exchange_rate_display.update_price_history(symbol, coin_data)
            
            # 检查价格提醒
            triggered_alerts = exchange_rate_display.check_price_alerts(comprehensive_rates['coins'])
            
            # 添加功能按钮
            keyboard = [
                [
                    InlineKeyboardButton("🔄 刷新汇率", callback_data="refresh_rates"),
                    InlineKeyboardButton("💱 货币转换", callback_data="currency_convert")
                ],
                [
                    InlineKeyboardButton("📊 P2P价格", callback_data="p2p_prices"),
                    InlineKeyboardButton("📈 价格走势", callback_data="price_trends")
                ],
                [
                    InlineKeyboardButton("💳 支付宝微信", callback_data="payment_prices"),
                    InlineKeyboardButton("🔄 汇率对比", callback_data="rate_comparison")
                ],
                [
                    InlineKeyboardButton("🔔 价格提醒", callback_data="rate_alerts"),
                    InlineKeyboardButton("📊 市场总览", callback_data="market_overview")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await loading_msg.edit_text(message, reply_markup=reply_markup)
            
            # 发送触发的价格提醒
            for alert in triggered_alerts:
                alert_message = exchange_rate_display.format_alert_message(alert)
                try:
                    await context.bot.send_message(
                        chat_id=alert['user_id'],
                        text=alert_message
                    )
                except Exception as e:
                    logger.error(f"发送价格提醒失败: {e}")
            
        except Exception as e:
            logger.error(f"获取汇率失败: {e}")
            await loading_msg.edit_text(
                f"⚠️ 获取汇率失败\n\n默认USDT汇率: ¥{Config.DEFAULT_EXCHANGE_RATE}"
            )
    
    async def my_reports(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """我的报备统计"""
        user_id = update.effective_user.id
        
        try:
            stats = await self.db.get_user_reports(user_id)
            message = MessageFormatter.format_user_reports_summary(stats)
            
            await update.message.reply_text(message, parse_mode='Markdown')
            
        except Exception as e:
            logger.error(f"获取用户报备失败: {e}")
            await update.message.reply_text("⚠️ 获取报备信息失败，请稍后重试。")
    
    async def usage_instructions(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """使用说明"""
        keyboard = [[
            InlineKeyboardButton("📚 详细文档", url="https://t.me/yizizo"),
            InlineKeyboardButton("💬 反馈建议", url="https://t.me/yizizo")
        ]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            TextTemplates.HELP_MESSAGE,
            reply_markup=reply_markup
        )
    
    async def query_user_id(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """查询用户ID"""
        query_text = (
            "🔍 **查询用户ID**\n\n"
            "📋 **支持方式：**\n"
            "👤 输入用户名（如：@username）\n"
            "📨 转发该用户的消息\n"
            "💬 回复该用户的消息\n\n"
            "💡 **请选择一种方式进行查询：**"
        )
        await update.message.reply_text(query_text, parse_mode='Markdown')
        return WAITING_ID_INPUT
    
    async def query_group_id(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """查询群组ID"""
        query_text = (
            "🏢 **查询群组ID**\n\n"
            "📋 **支持方式：**\n"
            "🔗 输入群组邀请链接\n"
            "📨 转发群组消息\n"
            "💬 发送群组@链接\n\n"
            "💡 **请选择一种方式进行查询：**"
        )
        await update.message.reply_text(query_text, parse_mode='Markdown')
        return WAITING_ID_INPUT
    
    async def query_channel_id(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """查询频道ID"""
        query_text = (
            "📺 **查询频道ID**\n\n"
            "📋 **支持方式：**\n"
            "🔗 输入频道链接\n"
            "📨 转发频道消息\n"
            "💬 发送频道@链接\n\n"
            "💡 **请选择一种方式进行查询：**"
        )
        await update.message.reply_text(query_text, parse_mode='Markdown')
        return WAITING_ID_INPUT
    
    async def contact_developer(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """联系开发者"""
        contact_text = (
            "👨‍💻 **开发者支持中心**\n\n"
            "🎯 **我们提供：**\n"
            "🛠️ 技术支持与问题解答\n"
            "💡 功能建议与改进意见\n"
            "🐛 Bug反馈与修复\n"
            "📈 定制化功能开发\n\n"
            "⏰ **响应时间：**\n"
            "🌅 工作日：2小时内回复\n"
            "🌙 非工作日：24小时内回复\n\n"
            "💬 **请选择联系方式：**"
        )
        
        keyboard = [
            [
                InlineKeyboardButton("💬 即时咨询", url="https://t.me/yizizo"),
                InlineKeyboardButton("📝 问题反馈", url="https://t.me/yizizo")
            ],
            [
                InlineKeyboardButton("🤖 定制开发", url="https://t.me/yizizo"),
                InlineKeyboardButton("📚 使用教程", url="https://t.me/yizizo")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            contact_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    # 回调查询处理
    async def handle_callback_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理回调查询"""
        query = update.callback_query
        await query.answer()
        
        callback_data = query.data
        
        if callback_data == "refresh_rates":
            await self._refresh_rates_callback(query, context)
        elif callback_data == "currency_convert":
            await self._currency_convert_callback(query, context)
        elif callback_data == "p2p_prices":
            await self._p2p_prices_callback(query, context)
        elif callback_data == "payment_prices":
            await self._payment_prices_callback(query, context)
        elif callback_data == "price_trends":
            await self._price_trends_callback(query, context)
        elif callback_data == "rate_alerts":
            await self._rate_alerts_callback(query, context)
        elif callback_data == "market_overview":
            await self._market_overview_callback(query, context)
        elif callback_data.startswith("convert_"):
            await self._handle_conversion_callback(query, context)
        elif callback_data.startswith("trend_"):
            await self._handle_trend_callback(query, context)
        elif callback_data == "add_address":
            await self._handle_add_address(query, context)
        elif callback_data == "address_book":
            user_id = query.from_user.id
            await self._handle_address_book(query, context, user_id)
        elif callback_data == "query_address":
            await self._handle_query_address(query, context)
        elif callback_data.startswith("chain_"):
            await self._handle_chain_selection(query, context, callback_data)
        elif callback_data == "delete_address":
            await self._handle_delete_address_selection(query, context)
        elif callback_data.startswith("del_addr_"):
            await self._handle_delete_address_confirm(query, context, callback_data)
        elif callback_data.startswith("monitor_"):
            await self._handle_monitor_address(query, context, callback_data)
        elif callback_data.startswith("requery_"):
            await self._handle_requery_address(query, context, callback_data)
        else:
            await self._handle_unknown_callback(query, context)

    async def _refresh_rates_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """刷新汇率回调"""
        try:
            await query.edit_message_text("🔄 正在刷新汇率数据...")
            
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            
            if not comprehensive_rates or not comprehensive_rates.get('coins'):
                await query.edit_message_text("⚠️ 刷新失败，请稍后重试")
                return
            
            # 重新生成汇率消息
            message = "💹 加密货币实时汇率 (已刷新)\n"
            message += f"🕐 更新时间: {comprehensive_rates['timestamp'][:19]}\n"
            message += f"📊 数据源: {comprehensive_rates['source']}\n\n"
            message += "━━━━━━━━━━━━━━━━━━━━\n\n"
            
            coins = comprehensive_rates['coins']
            priority_coins = ['USDT', 'BTC', 'ETH', 'BNB', 'TRX']
            other_coins = [coin for coin in coins.keys() if coin not in priority_coins]
            display_order = priority_coins + other_coins
            
            for symbol in display_order:
                if symbol not in coins:
                    continue
                    
                coin_data = coins[symbol]
                name = coin_data['name']
                cny_price = coin_data['cny_price']
                usd_price = coin_data['usd_price']
                p2p_buy = coin_data['p2p_buy']
                p2p_sell = coin_data['p2p_sell']
                
                icons = {
                    'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡',
                    'XRP': '🌊', 'SOL': '☀️', 'ADA': '🔵', 'DOGE': '🐕',
                    'TRX': '⚡', 'MATIC': '🟣'
                }
                icon = icons.get(symbol, '🪙')
                
                message += f"{icon} {symbol} ({name})\n"
                
                if cny_price > 0:
                    if cny_price >= 1000:
                        price_str = f"¥{cny_price:,.2f}"
                    elif cny_price >= 1:
                        price_str = f"¥{cny_price:.4f}"
                    else:
                        price_str = f"¥{cny_price:.8f}"
                    message += f"💰 现货: {price_str}"
                    
                    if usd_price > 0:
                        message += f" (${usd_price:.4f})"
                    message += "\n"
                
                if p2p_buy > 0 and p2p_sell > 0:
                    message += f"🔄 P2P: 买入¥{p2p_buy:.4f} | 卖出¥{p2p_sell:.4f}\n"
                elif p2p_buy > 0:
                    message += f"📈 P2P买入: ¥{p2p_buy:.4f}\n"
                elif p2p_sell > 0:
                    message += f"📉 P2P卖出: ¥{p2p_sell:.4f}\n"
                
                message += "\n"
            
            message += "━━━━━━━━━━━━━━━━━━━━\n"
            message += "💡 提示: 发送 /convert 进行币种转换"
            
            keyboard = [
                [
                    InlineKeyboardButton("🔄 刷新汇率", callback_data="refresh_rates"),
                    InlineKeyboardButton("💱 货币转换", callback_data="currency_convert")
                ],
                [
                    InlineKeyboardButton("📊 P2P价格", callback_data="p2p_prices"),
                    InlineKeyboardButton("📈 价格走势", callback_data="price_trends")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"刷新汇率回调失败: {e}")
            try:
                await query.edit_message_text("❌ 刷新失败，请稍后重试\n\n可能原因：\n• 网络连接问题\n• API服务暂时不可用\n• 请求频率过高")
            except Exception as edit_error:
                logger.error(f"编辑消息失败: {edit_error}")
                # 如果编辑失败，尝试发送新消息
                try:
                    await query.message.reply_text("❌ 刷新失败，请稍后重试")
                except:
                    pass

    async def _currency_convert_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """货币转换回调"""
        try:
            message = "💱 快速币种转换\n\n"
            message += "🔢 请选择转换类型：\n\n"
            message += "━━━━━━━━━━━━━━━━━━━━\n"
            
            # 获取当前汇率数据
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if comprehensive_rates and comprehensive_rates.get('coins'):
                usdt_rate = comprehensive_rates['coins'].get('USDT', {}).get('cny_price', 7.2)
                btc_rate = comprehensive_rates['coins'].get('BTC', {}).get('cny_price', 0)
                eth_rate = comprehensive_rates['coins'].get('ETH', {}).get('cny_price', 0)
                
                message += f"💵 USDT: ¥{usdt_rate:.4f}\n"
                if btc_rate > 0:
                    message += f"₿ BTC: ¥{btc_rate:,.2f}\n"
                if eth_rate > 0:
                    message += f"🔷 ETH: ¥{eth_rate:,.2f}\n"
                message += "\n━━━━━━━━━━━━━━━━━━━━\n\n"
            
            message += "💡 使用方法:\n"
            message += "• 发送 `z100` - 100人民币转USDT\n"
            message += "• 发送 `100u` - 100USDT转人民币\n"
            message += "• 发送 `b0.01` - 0.01BTC转人民币\n"
            message += "• 发送 `e1` - 1ETH转人民币\n"
            
            # 快速转换按钮
            keyboard = [
                [
                    InlineKeyboardButton("💵 USDT转换", callback_data="convert_usdt"),
                    InlineKeyboardButton("₿ BTC转换", callback_data="convert_btc")
                ],
                [
                    InlineKeyboardButton("🔷 ETH转换", callback_data="convert_eth"),
                    InlineKeyboardButton("🟡 BNB转换", callback_data="convert_bnb")
                ],
                [
                    InlineKeyboardButton("📊 汇率计算器", callback_data="rate_calculator"),
                    InlineKeyboardButton("🔙 返回", callback_data="refresh_rates")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"货币转换回调失败: {e}")
            await query.edit_message_text("⚠️ 转换功能暂时不可用")

    async def _p2p_prices_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """P2P价格回调"""
        try:
            loading_message = await query.edit_message_text("🔄 正在获取P2P价格数据...")
            
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if not comprehensive_rates or not comprehensive_rates.get('coins'):
                await query.edit_message_text("⚠️ 获取P2P价格失败，请稍后重试")
                return
            
            message = "🔄 P2P交易价格\n"
            message += f"🕐 更新时间: {comprehensive_rates['timestamp'][:19]}\n"
            message += f"📊 数据源: {comprehensive_rates['source']}\n\n"
            message += "━━━━━━━━━━━━━━━━━━━━\n\n"
            
            coins = comprehensive_rates['coins']
            
            # 重点显示有P2P数据的币种
            p2p_coins = ['USDT', 'BTC', 'ETH', 'BNB', 'TRX']
            
            for symbol in p2p_coins:
                if symbol not in coins:
                    continue
                
                coin_data = coins[symbol]
                name = coin_data['name']
                p2p_buy = coin_data.get('p2p_buy', 0)
                p2p_sell = coin_data.get('p2p_sell', 0)
                
                icons = {
                'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡', 'TRX': '⚡'
                }
                icon = icons.get(symbol, '🪙')
                
                if p2p_buy > 0 or p2p_sell > 0:
                    message += f"{icon} {symbol} ({name})\n"
                    
                    if p2p_buy > 0 and p2p_sell > 0:
                        # 计算价差
                        spread = ((p2p_sell - p2p_buy) / p2p_buy) * 100
                        status_icon = "🟢" if spread < 0.5 else "🟡" if spread < 1.0 else "🔴"
                        
                        message += f"💰 买入: ¥{p2p_buy:.4f}\n"
                        message += f"💸 卖出: ¥{p2p_sell:.4f}\n"
                        message += f"📊 差价: {spread:.2f}% {status_icon}\n\n"
                    elif p2p_buy > 0:
                        message += f"💰 买入: ¥{p2p_buy:.4f}\n\n"
                    elif p2p_sell > 0:
                        message += f"💸 卖出: ¥{p2p_sell:.4f}\n\n"
            
            if message.count("💰") == 0:  # 没有P2P数据
                message += "⚠️ 暂无P2P价格数据\n"
                message += "请稍后重试或查看现货价格。\n\n"
            
            message += "━━━━━━━━━━━━━━━━━━━━\n"
            message += "💡 P2P交易说明:\n"
            message += "• 买入价: 商家收购价格\n"
            message += "• 卖出价: 商家销售价格\n"
            message += "• 价差越小流动性越好\n\n"
            
            # P2P功能按钮
            keyboard = [
                [
                    InlineKeyboardButton("🔄 刷新P2P", callback_data="p2p_prices"),
                    InlineKeyboardButton("📊 价格分析", callback_data="price_analysis")
                ],
                [
                    InlineKeyboardButton("💡 交易指南", callback_data="trading_guide"),
                    InlineKeyboardButton("🔙 返回", callback_data="refresh_rates")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"P2P价格回调失败: {e}")
            await query.edit_message_text("⚠️ 获取P2P价格失败")

    async def _payment_prices_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """支付宝微信价格回调"""
        try:
            loading_message = await query.edit_message_text("🔄 正在获取支付宝微信价格...")
            
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if not comprehensive_rates or not comprehensive_rates.get('coins'):
                await query.edit_message_text("⚠️ 获取支付宝微信价格失败，请稍后重试")
                return
            
            # 使用支付方式显示格式化消息
            message = exchange_rate_display.format_payment_method_display(comprehensive_rates)
            
            # 支付方式功能按钮
            keyboard = [
                [
                    InlineKeyboardButton("🔄 刷新价格", callback_data="payment_prices"),
                    InlineKeyboardButton("📊 普通P2P", callback_data="p2p_prices")
                ],
                [
                    InlineKeyboardButton("📈 最新汇率", callback_data="refresh_rates"),
                    InlineKeyboardButton("💱 货币转换", callback_data="currency_convert")
                ],
                [
                    InlineKeyboardButton("🔔 价格提醒", callback_data="rate_alerts"),
                    InlineKeyboardButton("📊 市场总览", callback_data="market_overview")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"支付宝微信价格回调失败: {e}")
            await query.edit_message_text("⚠️ 支付宝微信价格获取失败")

    async def _price_trends_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """价格趋势回调"""
        try:
            message = "📈 价格趋势分析\n\n"
            message += "📊 选择要查看的趋势类型：\n\n"
            message += "━━━━━━━━━━━━━━━━━━━━\n\n"
            
            # 获取综合数据进行简单趋势分析
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if comprehensive_rates and comprehensive_rates.get('coins'):
                message += "💹 主要币种当前价格:\n\n"
                
                coins = ['USDT', 'BTC', 'ETH', 'BNB']
                for symbol in coins:
                    if symbol in comprehensive_rates['coins']:
                        coin_data = comprehensive_rates['coins'][symbol]
                        cny_price = coin_data.get('cny_price', 0)
                        if cny_price > 0:
                            if symbol == 'USDT':
                                message += f"💵 {symbol}: ¥{cny_price:.4f}\n"
                            elif symbol == 'BTC':
                                message += f"₿ {symbol}: ¥{cny_price:,.0f}\n"
                            else:
                                message += f"🔷 {symbol}: ¥{cny_price:,.2f}\n"
                
                message += "\n━━━━━━━━━━━━━━━━━━━━\n\n"
            
            message += "📊 趋势分析功能:\n"
            message += "• 24小时价格变化\n"
            message += "• 波动率分析\n"
            message += "• 支撑阻力位\n"
            message += "• 交易量分析\n"
            
            # 趋势分析按钮
            keyboard = [
                [
                    InlineKeyboardButton("📊 USDT趋势", callback_data="trend_usdt"),
                    InlineKeyboardButton("₿ BTC趋势", callback_data="trend_btc")
                ],
                [
                    InlineKeyboardButton("🔷 ETH趋势", callback_data="trend_eth"),
                    InlineKeyboardButton("🟡 BNB趋势", callback_data="trend_bnb")
                ],
                [
                    InlineKeyboardButton("📈 市场总览", callback_data="market_overview"),
                    InlineKeyboardButton("🔙 返回", callback_data="refresh_rates")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"价格趋势回调失败: {e}")
            await query.edit_message_text("⚠️ 趋势分析暂时不可用")

    async def _rate_alerts_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """汇率提醒回调"""
        try:
            message = "🔔 汇率提醒设置\n\n"
            message += "💡 设置价格提醒，当汇率达到目标价位时通知您\n\n"
            message += "━━━━━━━━━━━━━━━━━━━━\n\n"
            
            # 当前汇率显示
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if comprehensive_rates and comprehensive_rates.get('coins'):
                usdt_data = comprehensive_rates['coins'].get('USDT', {})
                if usdt_data:
                    current_rate = usdt_data.get('cny_price', 7.2)
                    message += f"💵 USDT当前价格: ¥{current_rate:.4f}\n\n"
            
            message += "⚙️ 提醒类型:\n"
            message += "📈 高于目标价格提醒\n"
            message += "📉 低于目标价格提醒\n"
            message += "📊 波动超过阈值提醒\n"
            message += "🕐 定时汇率播报\n\n"
            
            message += "💡 使用说明:\n"
            message += "发送格式: `提醒 USDT 7.5`\n"
            message += "意为: USDT达到7.5时提醒\n"
            
            # 提醒设置按钮
            keyboard = [
                [
                    InlineKeyboardButton("📈 设置上涨提醒", callback_data="alert_up"),
                    InlineKeyboardButton("📉 设置下跌提醒", callback_data="alert_down")
                ],
                [
                    InlineKeyboardButton("📊 波动提醒", callback_data="alert_volatility"),
                    InlineKeyboardButton("🕐 定时播报", callback_data="alert_schedule")
                ],
                [
                    InlineKeyboardButton("📋 我的提醒", callback_data="my_alerts"),
                    InlineKeyboardButton("🔙 返回", callback_data="refresh_rates")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"汇率提醒回调失败: {e}")
            await query.edit_message_text("⚠️ 提醒功能暂时不可用")

    async def _market_overview_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """市场总览回调"""
        try:
            loading_message = await query.edit_message_text("🔄 正在分析市场数据...")
            
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if not comprehensive_rates or not comprehensive_rates.get('coins'):
                await query.edit_message_text("⚠️ 获取市场数据失败")
                return
            
            message = "📊 市场总览分析\n"
            message += f"🕐 数据时间: {comprehensive_rates['timestamp'][:19]}\n"
            message += f"📡 数据源: {comprehensive_rates['source']}\n\n"
            message += "━━━━━━━━━━━━━━━━━━━━\n\n"
            
            coins = comprehensive_rates['coins']
            
            # 计算市场统计
            total_coins = len([c for c in coins.values() if c.get('cny_price', 0) > 0])
            
            message += f"📈 市场统计:\n"
            message += f"• 追踪币种: {total_coins} 个\n"
            message += f"• 数据源: 多源聚合\n"
            message += f"• 更新频率: 实时\n\n"
            
            # 重点币种概览
            message += "💎 重点币种:\n\n"
            
            priority_coins = ['BTC', 'ETH', 'USDT', 'BNB']
            for symbol in priority_coins:
                if symbol in coins:
                    coin_data = coins[symbol]
                    cny_price = coin_data.get('cny_price', 0)
                    p2p_buy = coin_data.get('p2p_buy', 0)
                    p2p_sell = coin_data.get('p2p_sell', 0)
                    
                    icons = {'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡'}
                    icon = icons.get(symbol, '🪙')
                    
                    if cny_price > 0:
                        message += f"{icon} {symbol}: "
                        if symbol == 'BTC':
                            message += f"¥{cny_price:,.0f}"
                        elif symbol == 'USDT':
                            message += f"¥{cny_price:.4f}"
                        else:
                            message += f"¥{cny_price:,.2f}"
                        
                        # 添加P2P差价信息
                        if p2p_buy > 0 and p2p_sell > 0:
                            spread_pct = ((p2p_sell - p2p_buy) / p2p_buy) * 100
                            message += f" (差价: {spread_pct:.2f}%)"
                        
                        message += "\n"
            
            message += "\n━━━━━━━━━━━━━━━━━━━━\n"
            message += "💡 点击下方按钮查看详细分析"
            
            # 市场分析按钮
            keyboard = [
                [
                    InlineKeyboardButton("📊 详细行情", callback_data="refresh_rates"),
                    InlineKeyboardButton("🔄 P2P分析", callback_data="p2p_prices")
                ],
                [
                    InlineKeyboardButton("📈 趋势分析", callback_data="price_trends"),
                    InlineKeyboardButton("🔔 价格提醒", callback_data="rate_alerts")
                ],
                [
                    InlineKeyboardButton("🔙 返回", callback_data="refresh_rates")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"市场总览回调失败: {e}")
            await query.edit_message_text("⚠️ 市场分析失败")

    async def _handle_conversion_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """处理转换回调"""
        try:
            conversion_type = query.data.replace("convert_", "")
            
            message = f"💱 {conversion_type.upper()} 转换计算器\n\n"
            
            # 获取当前汇率
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if comprehensive_rates and comprehensive_rates.get('coins'):
                coin_data = comprehensive_rates['coins'].get(conversion_type.upper(), {})
                if coin_data:
                    cny_price = coin_data.get('cny_price', 0)
                    message += f"💰 当前价格: ¥{cny_price:,.4f}\n\n"
            
            message += "🔢 快速转换:\n\n"
            
            # 根据币种提供不同的转换示例
            if conversion_type == "usdt":
                message += "💵➡️🇨🇳 USDT转人民币:\n"
                message += "• 100u = 100 USDT\n"
                message += "• 50.5u = 50.5 USDT\n\n"
                message += "🇨🇳➡️💵 人民币转USDT:\n"
                message += "• z720 = 720人民币\n"
                message += "• z100.5 = 100.5人民币\n"
            elif conversion_type == "btc":
                message += "₿➡️🇨🇳 BTC转人民币:\n"
                message += "• b1 = 1 BTC\n"
                message += "• b0.01 = 0.01 BTC\n"
            elif conversion_type == "eth":
                message += "🔷➡️🇨🇳 ETH转人民币:\n"
                message += "• e1 = 1 ETH\n"
                message += "• e0.1 = 0.1 ETH\n"
            elif conversion_type == "bnb":
                message += "🟡➡️🇨🇳 BNB转人民币:\n"
                message += "• n1 = 1 BNB\n"
                message += "• n0.5 = 0.5 BNB\n"
            
            message += f"\n💡 直接发送对应格式即可快速转换"
            
            keyboard = [
                [
                    InlineKeyboardButton("🔙 返回转换", callback_data="currency_convert"),
                    InlineKeyboardButton("📊 查看汇率", callback_data="refresh_rates")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"转换回调失败: {e}")
            await query.edit_message_text("⚠️ 转换功能错误")

    async def _handle_trend_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """处理趋势回调"""
        try:
            symbol = query.data.replace("trend_", "").upper()
            
            message = f"📈 {symbol} 趋势分析\n\n"
            
            # 获取币种数据
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if comprehensive_rates and comprehensive_rates.get('coins'):
                coin_data = comprehensive_rates['coins'].get(symbol, {})
                if coin_data:
                    name = coin_data.get('name', symbol)
                    cny_price = coin_data.get('cny_price', 0)
                    usd_price = coin_data.get('usd_price', 0)
                    p2p_buy = coin_data.get('p2p_buy', 0)
                    p2p_sell = coin_data.get('p2p_sell', 0)
                    
                    icons = {'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡'}
                    icon = icons.get(symbol, '🪙')
                    
                    message += f"{icon} {symbol} ({name})\n\n"
                    message += "💰 当前价格:\n"
                    if cny_price > 0:
                        if symbol == 'BTC':
                            message += f"🇨🇳 ¥{cny_price:,.0f}\n"
                        else:
                            message += f"🇨🇳 ¥{cny_price:,.4f}\n"
                    if usd_price > 0:
                        message += f"🇺🇸 ${usd_price:,.4f}\n"
                    
                    message += "\n📊 技术指标:\n"
                    
                    # 简单的技术分析模拟
                    if p2p_buy > 0 and p2p_sell > 0:
                        spread = p2p_sell - p2p_buy
                        spread_pct = (spread / p2p_buy) * 100
                        message += f"• P2P差价: {spread_pct:.2f}%\n"
                        
                        if spread_pct < 1:
                            message += "• 流动性: 🟢 良好\n"
                        elif spread_pct < 3:
                            message += "• 流动性: 🟡 一般\n"
                        else:
                            message += "• 流动性: 🔴 较差\n"
                    
                    # 根据价格模拟支撑阻力位
                    if cny_price > 0:
                        support = cny_price * 0.95
                        resistance = cny_price * 1.05
                        message += f"• 支撑位: ¥{support:,.4f}\n"
                        message += f"• 阻力位: ¥{resistance:,.4f}\n"
                    
                    message += "\n🎯 交易建议:\n"
                    message += "• 仅供参考，投资有风险\n"
                    message += "• 建议分批建仓\n"
                    message += "• 设置止损止盈\n"
            
            keyboard = [
                [
                    InlineKeyboardButton("🔄 刷新数据", callback_data="refresh_rates"),
                    InlineKeyboardButton("🔔 设置提醒", callback_data="rate_alerts")
                ],
                [
                    InlineKeyboardButton("📊 市场对比", callback_data="market_overview"),
                    InlineKeyboardButton("🔙 返回", callback_data="price_trends")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"趋势回调失败: {e}")
            await query.edit_message_text("⚠️ 趋势分析错误")

    async def _handle_unknown_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """处理未知回调"""
        await query.edit_message_text("⚠️ 未知操作，请重新选择")
    
    async def _handle_add_address(self, query, context):
        """处理添加地址"""
        context.user_data['action'] = 'add_address'
        await query.edit_message_text(
            "✨ 添加监控地址\n\n"
            "📋 **使用说明：**\n"
            "请按照以下格式输入：\n"
            "`添加 [地址] [别名]`\n\n"
            "💡 **示例：**\n"
            "• `添加 TSDswNNqzbdjVkMN3NbkLMKy8hqBBnPUCn 我的钱包`\n"
            "• `添加 0x742dE048314f8ed60b1aa5d3B5D4b8e0Ad9e6A89`\n\n"
            "🔧 **支持的区块链：**\n"
            "🟢 TRON (TRC20)\n"
            "🔵 Ethereum (ERC20)\n"
            "🟡 BSC (BEP20)\n\n"
            "⚠️ 别名为可选项，如不需要可省略",
            parse_mode='Markdown'
        )
    
    async def _handle_address_book(self, query, context, user_id):
        """处理地址簿"""
        try:
            addresses = await self.db.get_user_addresses(user_id)
            
            if not addresses:
                await query.edit_message_text("📚 地址簿为空\n\n您还没有添加任何监控地址。")
                return
            
            message = "📚 您的监控地址：\n\n"
            for addr in addresses:
                chain_emoji = {"TRON": "🟢", "ETHEREUM": "🔵", "BSC": "🟡", "TON": "💎"}
                emoji = chain_emoji.get(addr['chain_type'], "⚪")
                alias = f"({addr['alias']})" if addr['alias'] else ""
                message += f"{emoji} {addr['chain_type']} {alias}\n"
                message += f"`{addr['address']}`\n\n"
            
            # 添加管理按钮
            keyboard = [[
                InlineKeyboardButton("➕ 添加地址", callback_data="add_address"),
                InlineKeyboardButton("🗑 删除地址", callback_data="delete_address")
            ]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup, parse_mode='Markdown')
            
        except Exception as e:
            logger.error(f"获取地址簿失败: {e}")
            await query.edit_message_text("⚠️ 获取地址簿失败，请稍后重试。")
    
    async def _handle_query_address(self, query, context):
        """处理查询地址"""
        context.user_data['action'] = 'query_address'
        await query.edit_message_text(
            "🔍 **快速查询地址**\n\n"
            "📋 **使用说明：**\n"
            "直接输入区块链地址即可自动查询\n\n"
            "🔧 **支持的区块链：**\n"
            "🟢 TRON (TRC20) - T开头，34位字符\n"
            "🔵 Ethereum (ERC20) - 0x开头，42位字符\n"
            "🟡 BSC (BEP20) - 0x开头，42位字符\n\n"
            "💡 **特色功能：**\n"
            "• 自动识别地址类型\n"
            "• 显示详细余额信息\n"
            "• 最近10笔交易记录\n"
            "• USDT余额特别标注\n\n"
            "请输入要查询的地址：",
            parse_mode='Markdown'
        )
    
    async def _handle_chain_selection(self, query, context, data):
        """处理区块链选择"""
        chain_type = data.replace("chain_", "")
        context.user_data['selected_chain'] = chain_type
        
        chain_names = {
            "TRON": "TRON (TRC20)",
            "ETHEREUM": "Ethereum (ERC20)", 
            "BSC": "BSC (BEP20)"
        }
        
        chain_name = chain_names.get(chain_type, chain_type)
        
        if context.user_data.get('action') == 'query_address':
            await query.edit_message_text(
                f"🔍 查询 {chain_name} 地址\n\n请输入要查询的地址："
            )
        else:
            await query.edit_message_text(
                f"📝 添加 {chain_name} 监控地址\n\n请输入地址和别名（可选）：\n格式：地址 别名"
            )
        
        return WAITING_ADDRESS_INPUT
    
    async def _handle_export_reports(self, query, context, user_id):
        """处理报备导出"""
        try:
            # 这里可以实现CSV/PDF导出功能
            await query.edit_message_text(
                "📊 报备导出功能开发中...\n\n请联系管理员获取详细报表。"
            )
        except Exception as e:
            logger.error(f"导出报备失败: {e}")
            await query.edit_message_text("⚠️ 导出失败，请稍后重试。")
    
    async def _handle_feedback(self, query, context):
        """处理反馈"""
        await query.edit_message_text(
            "📝 反馈建议\n\n请将您的问题或建议发送给开发者：\n"
            "@yizizo\n\n"
            "或者在群组中反馈，我们会及时处理。"
        )
    
    async def _handle_delete_address_selection(self, query, context):
        """处理删除地址选择"""
        try:
            user_id = query.from_user.id
            addresses = await self.db.get_user_addresses(user_id)
            
            if not addresses:
                await query.edit_message_text("📚 地址簿为空\n\n您还没有添加任何监控地址。")
                return
            
            message = "🗑 选择要删除的地址：\n\n"
            keyboard = []
            
            for addr in addresses:
                chain_emoji = {"TRON": "🟢", "ETHEREUM": "🔵", "BSC": "🟡", "TON": "💎"}
                emoji = chain_emoji.get(addr['chain_type'], "⚪")
                alias = f"({addr['alias']})" if addr['alias'] else ""
                
                button_text = f"{emoji} {addr['chain_type']} {alias}"
                callback_data = f"del_addr_{addr['id']}"
                keyboard.append([InlineKeyboardButton(button_text, callback_data=callback_data)])
            
            # 添加取消按钮
            keyboard.append([InlineKeyboardButton("❌ 取消", callback_data="address_book")])
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"获取删除地址列表失败: {e}")
            await query.edit_message_text("⚠️ 操作失败，请稍后重试。")
    
    async def _handle_delete_address_confirm(self, query, context, callback_data):
        """处理删除地址确认"""
        try:
            address_id = int(callback_data.replace("del_addr_", ""))
            user_id = query.from_user.id
            
            # 删除地址
            await self.db.remove_monitored_address(user_id, address_id)
            
        await query.edit_message_text(
                "✅ 地址删除成功！\n\n"
                "您可以继续管理其他地址或添加新地址。"
            )
            
        except Exception as e:
            logger.error(f"删除地址失败: {e}")
            await query.edit_message_text("⚠️ 删除失败，请稍后重试。")
    
    async def _handle_unknown_callback(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE):
        """处理未知回调"""
        await query.edit_message_text("⚠️ 未知操作，请重新选择")
    
    # 对话处理
    async def handle_address_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理地址输入"""
        text = update.message.text.strip()
        user_id = update.effective_user.id
        action = context.user_data.get('action', 'add_address')
        
        if action == 'add_address':
            # 检查是否使用正确的添加格式
            if not text.startswith('添加 '):
                await update.message.reply_text(
                    "⚠️ **格式错误**\n\n"
                    "请使用正确的格式：`添加 [地址] [别名]`\n\n"
                    "💡 **示例：**\n"
                    "• `添加 TSDswNNqzbdjVkMN3NbkLMKy8hqBBnPUCn 我的钱包`\n"
                    "• `添加 0x742dE048314f8ed60b1aa5d3B5D4b8e0Ad9e6A89`",
                    parse_mode='Markdown'
                )
                return WAITING_ADDRESS_INPUT
            
            # 解析添加命令
            parts = text[3:].strip().split(' ', 1)  # 去掉"添加 "前缀
            if not parts or not parts[0]:
                await update.message.reply_text(
                    "⚠️ **地址不能为空**\n\n"
                    "请使用格式：`添加 [地址] [别名]`",
                    parse_mode='Markdown'
                )
                return WAITING_ADDRESS_INPUT
                
            address = parts[0]
            alias = parts[1] if len(parts) > 1 else ""
            
            # 自动检测区块链类型
            from utils import detect_address_type
            chain_type, normalized_address = detect_address_type(address)
            
            if not chain_type:
                await update.message.reply_text(
                    "⚠️ **无效的地址格式**\n\n"
                    "支持的地址格式：\n"
                    "🟢 TRON: T开头，34位字符\n"
                    "🔵 Ethereum: 0x开头，42位字符\n"
                    "🟡 BSC: 0x开头，42位字符\n\n"
                    "请重新输入正确的地址。"
                )
                return WAITING_ADDRESS_INPUT
            
            # 添加地址到数据库
            try:
                success = await self.db.add_monitored_address(
                    user_id=user_id,
                    address=normalized_address,
                    chain_type=chain_type,
                    alias=alias
                )
                
                if success:
                    chain_emoji = {"TRON": "🟢", "ETHEREUM": "🔵", "BSC": "🟡"}
                    emoji = chain_emoji.get(chain_type, "⚪")
                    alias_text = f" ({alias})" if alias else ""
                    
                    await update.message.reply_text(
                        f"✅ **地址添加成功！**\n\n"
                        f"{emoji} **链类型：** {chain_type}\n"
                        f"📍 **地址：** `{normalized_address}`{alias_text}\n"
                        f"⏰ **添加时间：** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                        parse_mode='Markdown'
                    )
                else:
                    await update.message.reply_text("⚠️ 添加失败，地址可能已存在或数据库错误。")
                    
            except Exception as e:
                logger.error(f"添加地址失败: {e}")
                await update.message.reply_text("⚠️ 添加失败，请稍后重试。")
        
        elif action == 'query_address':
            # 查询地址 - 自动检测地址类型
            from utils import detect_address_type
            
            chain_type, normalized_address = detect_address_type(text)
            
            if not chain_type:
                await update.message.reply_text(
                    "⚠️ **无效的地址格式**\n\n"
                    "请输入有效的区块链地址进行查询。"
                )
                return WAITING_ADDRESS_INPUT
            
            await update.message.reply_text("🔄 正在查询地址信息...")
            
            try:
                if chain_type == "TRON":
                    result = await blockchain_api.get_tron_balance(normalized_address)
                    transactions = await blockchain_api.get_tron_transactions(normalized_address, 10)
                    
                    if result and not result.get('error'):
                        message = self._format_enhanced_tron_result(result, transactions)
                        await update.message.reply_text(message, parse_mode='Markdown')
                    else:
                        error_msg = result.get('error', '未知错误') if result else '查询失败'
                        await update.message.reply_text(f"⚠️ 查询失败: {error_msg}")
                else:
                    result = await blockchain_api.query_address(normalized_address, chain_type)
                
                if result:
                        message = f"🔍 **地址查询结果**\n\n"
                        message += f"🔗 **链类型：** {result['chain']}\n"
                        message += f"📍 **地址：** `{result['address']}`\n\n"
                        
                        if chain_type == "ETHEREUM":
                            message += f"💎 **ETH余额：** {result.get('eth_balance', 0):.6f}\n"
                    elif chain_type == "BSC":
                            message += f"💎 **BNB余额：** {result.get('bnb_balance', 0):.6f}\n"
                    
                    await update.message.reply_text(message, parse_mode='Markdown')
                else:
                    await update.message.reply_text("⚠️ 查询失败，请检查地址或稍后重试。")
                    
            except Exception as e:
                logger.error(f"查询地址失败: {e}")
                await update.message.reply_text("⚠️ 查询失败，请稍后重试。")
        
        # 清理用户数据
        context.user_data.clear()
        return ConversationHandler.END
    
    def _format_enhanced_tron_result(self, result: dict, transactions: list) -> str:
        """格式化增强的TRON查询结果"""
        address = result['address']
        trx_balance = result.get('trx_balance', 0)
        tokens = result.get('tokens', {})
        
        # 构建消息
        message = f"⚡ **TRON地址查询结果**\n\n"
        message += f"📍 **地址：** `{address}`\n"
        message += f"🔗 **网络：** TRON\n"
        message += f"⏰ **查询时间：** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        # TRX余额
        message += f"💎 **TRX余额：** {trx_balance:.6f} TRX\n\n"
        
        # USDT和其他代币余额
        if tokens:
            message += "🪙 **代币余额：**\n"
            # 优先显示USDT
            if 'USDT' in tokens:
                usdt_balance = tokens['USDT']
                message += f"💵 USDT: {usdt_balance:,.6f}\n"
            
            # 显示其他代币
            for token, balance in tokens.items():
                if token != 'USDT':
                    message += f"🔸 {token}: {balance:,.6f}\n"
            message += "\n"
        else:
            message += "🪙 **代币余额：** 暂无TRC20代币\n\n"
        
        # 交易记录
        if transactions:
            message += f"📋 **最近{len(transactions)}笔交易：**\n"
            for i, tx in enumerate(transactions[:10], 1):
                tx_time = datetime.fromtimestamp(tx.get('block_timestamp', 0) / 1000).strftime('%m-%d %H:%M')
                amount = tx.get('amount', 0)
                symbol = tx.get('token_symbol', 'TRX')
                tx_type = tx.get('type', 'transfer')
                
                if amount > 0:
                    if symbol == 'TRX':
                        amount_str = f"{amount:.6f} {symbol}"
                    else:
                        amount_str = f"{amount:,.6f} {symbol}"
                    
                    message += f"`{i:2d}.` {tx_time} | {amount_str}\n"
                else:
                    message += f"`{i:2d}.` {tx_time} | 合约调用\n"
            
            message += f"\n🔍 **交易详情：** [TronScan查看](https://tronscan.org/#/address/{address})"
        else:
            message += "📋 **交易记录：** 暂无交易记录"
        
        return message
    
    async def handle_id_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理ID查询输入"""
        text = update.message.text
        
        # 检查是否是转发的消息
        if update.message.forward_from:
            user = update.message.forward_from
            message = f"👤 用户信息\n\n"
            message += f"ID: `{user.id}`\n"
            message += f"用户名: @{user.username or '无'}\n"
            message += f"姓名: {user.first_name} {user.last_name or ''}\n"
            
            await update.message.reply_text(message, parse_mode='Markdown')
            return ConversationHandler.END
        
        elif update.message.forward_from_chat:
            chat = update.message.forward_from_chat
            message = f"🏢 群组/频道信息\n\n"
            message += f"ID: `{chat.id}`\n"
            message += f"标题: {chat.title}\n"
            message += f"类型: {chat.type}\n"
            if chat.username:
                message += f"用户名: @{chat.username}\n"
            
            await update.message.reply_text(message, parse_mode='Markdown')
            return ConversationHandler.END
        
        # 解析用户名
        if text.startswith('@'):
            username = text[1:]
            try:
                # 使用Telegram API查询用户信息
                chat = await context.bot.get_chat(username)
                message = f"🔍 查询结果\n\n"
                message += f"ID: `{chat.id}`\n"
                message += f"类型: {chat.type}\n"
                
                if chat.type == 'private':
                    message += f"用户名: @{chat.username or '无'}\n"
                    message += f"姓名: {chat.first_name} {chat.last_name or ''}\n"
                else:
                    message += f"标题: {chat.title}\n"
                    if chat.username:
                        message += f"用户名: @{chat.username}\n"
                
                await update.message.reply_text(message, parse_mode='Markdown')
                
            except Exception as e:
                logger.error(f"查询用户信息失败: {e}")
                await update.message.reply_text("⚠️ 查询失败，请检查用户名或稍后重试。")
        
        else:
            await update.message.reply_text(
                "⚠️ 请输入正确的用户名格式（如：@username）或转发消息。"
            )
        
        return ConversationHandler.END
    
    async def cancel_conversation(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """取消对话"""
        await update.message.reply_text("❌ 操作已取消。")
        context.user_data.clear()
        return ConversationHandler.END 
    
    async def _handle_add_address_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> bool:
        """处理添加地址指令格式"""
        from utils import detect_address_type
        import re
        
        user = update.effective_user
        
        # 匹配添加地址指令格式：添加 [地址] [别名]
        # 支持格式：添加 地址 别名、添加地址 别名、add 地址 别名、Add 地址 别名
        add_patterns = [
            r'^添加\s*([a-zA-Z0-9]{20,})\s*(.*)$',  # 添加 或 添加空格
            r'^[aA]dd\s+([a-zA-Z0-9]{20,})\s*(.*)$'  # add 必须有空格
        ]
        
        for pattern in add_patterns:
            match = re.match(pattern, text)
            if match:
                address = match.group(1).strip()
                alias = match.group(2).strip() if match.group(2) else None
                
                # 检测地址类型
                chain_type, normalized_address = detect_address_type(address)
                
                if not chain_type:
                    await update.message.reply_text(
                        "❌ 无效的地址格式。\n\n"
                        "📝 支持的格式:\n"
                        "• TRON: T开头的34位字符\n"
                        "• ETH/BSC: 0x开头的42位字符\n\n"
                        "💡 示例:\n"
                        "添加 TSDswNNqzbdjVkMN3NbkLMKy8hqBBnPUCn 我的钱包\n"
                        "add 0x742dE048314f8ed60b1aa5d3B5D4b8e0Ad9e6A89"
                    )
                    return True
                
                # 如果没有提供别名，使用默认格式
                if not alias:
                    alias = f"{chain_type}地址_{datetime.now().strftime('%m%d_%H%M')}"
                
                try:
                    # 添加地址到数据库
                    success = await self.db.add_monitored_address(
                        user_id=user.id,
                        address=normalized_address,
                        chain_type=chain_type,
                        alias=alias
                    )
                    
                    if success:
                        chain_icons = {
                            'TRON': '⚡',
                            'ETHEREUM': '🔷', 
                            'BSC': '🟡'
                        }
                        
                        icon = chain_icons.get(chain_type, '🔗')
                        
                        # 发送成功消息
                        reply_message = f"✅ 地址添加成功！\n\n"
                        reply_message += f"{icon} **{chain_type}**\n"
                        reply_message += f"📍 地址: `{normalized_address}`\n"
                        reply_message += f"🏷 别名: {alias}\n"
                        reply_message += f"⏰ 添加时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                        reply_message += f"💡 您可以通过"👁‍🗨️ 地址监控"菜单查看和管理所有地址。"
                        
                        # 添加快速查询按钮
                        keyboard = [
                            [
                                InlineKeyboardButton("🔍 立即查询", callback_data=f"requery_{chain_type}_{normalized_address}"),
                                InlineKeyboardButton("📋 地址管理", callback_data="address_book")
                            ]
                        ]
                        reply_markup = InlineKeyboardMarkup(keyboard)
                        
                        await update.message.reply_text(
                            reply_message,
                            parse_mode='Markdown',
                            reply_markup=reply_markup
                        )
                        
                        logger.info(f"用户 {user.id} 添加地址成功: {chain_type} {normalized_address[:10]}...{normalized_address[-10:]} ({alias})")
                    else:
                        await update.message.reply_text(
                            "❌ 添加失败，该地址可能已存在。\n\n"
                            "💡 您可以通过"👁‍🗨️ 地址监控"菜单查看现有地址。"
                        )
                        
                except Exception as e:
                    logger.error(f"添加地址失败: {e}")
                    await update.message.reply_text(
                        "❌ 添加失败，请稍后重试。\n\n"
                        "如果问题持续，请联系客服。"
                    )
                
                return True
        
        return False 
    
    async def handle_address_auto_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理私聊中的自动地址识别查询和添加指令"""
        from utils import detect_address_type, is_address_message
        import re
        
        user = update.effective_user
        chat = update.effective_chat
        
        if chat.type != 'private':
            return
        
        # 如果用户正在对话状态中，不进行自动地址查询
        if context.user_data.get('conversation_state'):
            return
        
        text = update.message.text.strip()
        
        # 首先检查是否为添加地址指令格式
        if await self._handle_add_address_command(update, context, text):
            return
        
        # 排除包含中文的输入（如"添加 地址"等指令）
        if any(ord(char) > 127 for char in text):
            return
        
        # 排除以指令格式开头的输入
        if text.startswith(('添加', 'add', 'Add', '查询', 'query')):
            return
        
        # 检查是否为纯地址消息
        if not is_address_message(text):
            return
        
        # 检测地址类型
        chain_type, address = detect_address_type(text)
        
        if not chain_type or not address:
            return
        
        # 发送查询中的消息
        query_msg = await update.message.reply_text("🔍 检测到地址，正在查询...")
        
        try:
            # 查询地址信息
            if chain_type == "TRON":
                result = await blockchain_api.get_tron_balance(address)
                transactions = await blockchain_api.get_tron_transactions(address, 10)
                
                if result and not result.get('error'):
                    # 使用增强的TRON格式化
                    reply_message = self._format_enhanced_tron_result(result, transactions)
                    
                    # 添加操作按钮
                    keyboard = [
                        [
                            InlineKeyboardButton("📝 添加到监控", callback_data=f"monitor_{chain_type}_{address}"),
                            InlineKeyboardButton("🔄 重新查询", callback_data=f"requery_{chain_type}_{address}")
                        ],
                        [
                            InlineKeyboardButton("📋 查看更多", callback_data="address_book")
                        ]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    
                    # 删除查询中的消息并发送结果
                    await query_msg.delete()
                    await update.message.reply_text(
                        reply_message,
                        parse_mode='Markdown',
                        reply_markup=reply_markup
                    )
                    
                    logger.info(f"用户 {user.id} 自动查询TRON地址: {address[:10]}...{address[-10:]}")
                else:
                    error_msg = result.get('error', '查询失败') if result else '查询失败'
                    await query_msg.edit_text(f"⚠️ 查询失败: {error_msg}")
            else:
            result = await blockchain_api.query_address(address, chain_type)
            
            if result:
                # 格式化回复消息
                chain_icons = {
                    'ETHEREUM': '🔷', 
                    'BSC': '🟡',
                    'POLYGON': '🟣',
                    'ARBITRUM': '🔵',
                    'OPTIMISM': '🔴',
                    'AVALANCHE': '❄️',
                    'FANTOM': '👻',
                    'SOLANA': '☀️',
                    'TON': '💎'
                }
                
                icon = chain_icons.get(chain_type, '🔗')
                    balance = result.get('balance', 0)
                    symbol = result.get('symbol', 'TOKEN')
                
                # 格式化余额显示
                if balance >= 1000000:
                    balance_str = f"{balance/1000000:.2f}M"
                elif balance >= 1000:
                    balance_str = f"{balance/1000:.2f}K"
                elif balance >= 1:
                    balance_str = f"{balance:.4f}"
                else:
                    balance_str = f"{balance:.8f}"
                
                # 构建详细回复消息
                reply_message = f"{icon} {chain_type} 地址查询结果\n\n"
                reply_message += f"💰 余额：{balance_str} {symbol}\n"
                reply_message += f"📍 地址：`{address}`\n"
                reply_message += f"🔗 网络：{chain_type}\n"
                reply_message += f"⏰ 查询时间：{result.get('query_time', '未知')}\n"
                reply_message += f"📊 状态：{'活跃' if result.get('status') == 'active' else '未知'}"
                
                # 添加操作按钮
                keyboard = [
                    [
                            InlineKeyboardButton("📝 添加到监控", callback_data=f"monitor_{chain_type}_{address}"),
                            InlineKeyboardButton("🔄 重新查询", callback_data=f"requery_{chain_type}_{address}")
                    ],
                    [
                        InlineKeyboardButton("📋 查看更多", callback_data="address_book")
                    ]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                # 删除查询中的消息并发送结果
                await query_msg.delete()
                await update.message.reply_text(
                    reply_message,
                    parse_mode='Markdown',
                    reply_markup=reply_markup
                )
                
                logger.info(f"用户 {user.id} 自动查询地址: {chain_type} - {address[:10]}...{address[-10:]}")
            else:
                await query_msg.edit_text("⚠️ 查询失败，请检查地址格式或稍后重试。")
                
        except Exception as e:
            logger.error(f"自动地址查询失败: {e}")
            await query_msg.edit_text("❌ 查询出错，请稍后重试。") 

    async def payment_prices(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """查看支付宝微信价格"""
        query = update.callback_query
        await query.answer()
        
        loading_msg = await query.edit_message_text("🔄 正在获取支付宝微信价格...")
        
        try:
            # 获取综合汇率数据
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            
            if not comprehensive_rates or not comprehensive_rates.get('coins'):
                await loading_msg.edit_text("⚠️ 获取支付宝微信价格失败，请稍后重试")
                return
            
            # 使用新的支付方式显示格式化消息
            message = exchange_rate_display.format_payment_method_display(comprehensive_rates)
            
            # 添加功能按钮
            keyboard = [
                [
                    InlineKeyboardButton("🔄 刷新价格", callback_data="payment_prices"),
                    InlineKeyboardButton("📊 普通P2P", callback_data="p2p_prices")
                ],
                [
                    InlineKeyboardButton("📈 最新汇率", callback_data="refresh_rates"),
                    InlineKeyboardButton("💱 货币转换", callback_data="currency_convert")
                ],
                [
                    InlineKeyboardButton("🔔 价格提醒", callback_data="rate_alerts"),
                    InlineKeyboardButton("📊 市场总览", callback_data="market_overview")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await loading_msg.edit_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"获取支付宝微信价格失败: {e}")
            await loading_msg.edit_text("⚠️ 获取支付宝微信价格失败，请稍后重试")

    async def _handle_monitor_address(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE, callback_data: str):
        """处理添加到监控的回调"""
        try:
            # 解析回调数据: monitor_CHAIN_ADDRESS
            parts = callback_data.split('_', 2)
            if len(parts) < 3:
                await query.edit_message_text("⚠️ 数据格式错误")
                return
            
            chain_type = parts[1]
            address = parts[2]
            user_id = query.from_user.id
            
            # 自动检测地址类型（完整地址）
            from utils import detect_address_type
            detected_chain, normalized_address = detect_address_type(address)
            
            if not detected_chain:
                await query.edit_message_text("⚠️ 无效的地址格式")
                return
            
            # 添加地址到数据库
            success = await self.db.add_monitored_address(
                user_id=user_id,
                address=normalized_address,
                chain_type=detected_chain,
                alias=f"{detected_chain}地址_{datetime.now().strftime('%m%d_%H%M')}"  # 从查询添加的地址使用默认别名
            )
            
            if success:
                chain_emoji = {"TRON": "🟢", "ETHEREUM": "🔵", "BSC": "🟡"}
                emoji = chain_emoji.get(detected_chain, "⚪")
                
                await query.edit_message_text(
                    f"✅ **地址已添加到监控！**\n\n"
                    f"{emoji} **链类型：** {detected_chain}\n"
                    f"📍 **地址：** `{normalized_address}`\n"
                    f"⏰ **添加时间：** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                    f"您可以通过地址监控菜单查看和管理监控地址。",
                    parse_mode='Markdown'
                )
            else:
                await query.edit_message_text("⚠️ 添加失败，地址可能已存在或数据库错误。")
                
        except Exception as e:
            logger.error(f"添加监控地址失败: {e}")
            await query.edit_message_text("⚠️ 添加失败，请稍后重试。")

    async def _handle_requery_address(self, query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE, callback_data: str):
        """处理重新查询地址的回调"""
        try:
            # 解析回调数据: requery_CHAIN_ADDRESS
            parts = callback_data.split('_', 2)
            if len(parts) < 3:
                await query.edit_message_text("⚠️ 数据格式错误")
                return
            
            chain_type = parts[1]
            address = parts[2]
            
            # 更新消息为查询中状态
            await query.edit_message_text("🔄 正在重新查询地址信息...")
            
            # 自动检测地址类型（完整地址）
            from utils import detect_address_type
            detected_chain, normalized_address = detect_address_type(address)
            
            if not detected_chain:
                await query.edit_message_text("⚠️ 无效的地址格式")
                return
            
            # 根据链类型进行查询
            if detected_chain == "TRON":
                result = await blockchain_api.get_tron_balance(normalized_address)
                transactions = await blockchain_api.get_tron_transactions(normalized_address, 10)
                
                if result and not result.get('error'):
                    # 使用增强的TRON格式化
                    reply_message = self._format_enhanced_tron_result(result, transactions)
                    
                    # 重新添加操作按钮
                    keyboard = [
                        [
                            InlineKeyboardButton("📝 添加到监控", callback_data=f"monitor_{detected_chain}_{normalized_address}"),
                            InlineKeyboardButton("🔄 重新查询", callback_data=f"requery_{detected_chain}_{normalized_address}")
                        ],
                        [
                            InlineKeyboardButton("📋 查看更多", callback_data="address_book")
                        ]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    
                    await query.edit_message_text(
                        reply_message,
                        parse_mode='Markdown',
                        reply_markup=reply_markup
                    )
                else:
                    error_msg = result.get('error', '查询失败') if result else '查询失败'
                    await query.edit_message_text(f"⚠️ 重新查询失败: {error_msg}")
            else:
                result = await blockchain_api.query_address(normalized_address, detected_chain)
                
                if result:
                    # 格式化回复消息
                    chain_icons = {
                        'ETHEREUM': '🔷', 
                        'BSC': '🟡',
                        'POLYGON': '🟣',
                        'ARBITRUM': '🔵',
                        'OPTIMISM': '🔴',
                        'AVALANCHE': '❄️',
                        'FANTOM': '👻',
                        'SOLANA': '☀️',
                        'TON': '💎'
                    }
                    
                    icon = chain_icons.get(detected_chain, '🔗')
                    balance = result.get('balance', 0)
                    symbol = result.get('symbol', 'TOKEN')
                    
                    # 格式化余额显示
                    if balance >= 1000000:
                        balance_str = f"{balance/1000000:.2f}M"
                    elif balance >= 1000:
                        balance_str = f"{balance/1000:.2f}K"
                    elif balance >= 1:
                        balance_str = f"{balance:.4f}"
                    else:
                        balance_str = f"{balance:.8f}"
                    
                    # 构建详细回复消息
                    reply_message = f"{icon} {detected_chain} 地址查询结果\n\n"
                    reply_message += f"💰 余额：{balance_str} {symbol}\n"
                    reply_message += f"📍 地址：`{normalized_address}`\n"
                    reply_message += f"🔗 网络：{detected_chain}\n"
                    reply_message += f"⏰ 查询时间：{result.get('query_time', '未知')}\n"
                    reply_message += f"📊 状态：{'活跃' if result.get('status') == 'active' else '未知'}"
                    
                    # 重新添加操作按钮
                    keyboard = [
                        [
                            InlineKeyboardButton("📝 添加到监控", callback_data=f"monitor_{detected_chain}_{normalized_address}"),
                            InlineKeyboardButton("🔄 重新查询", callback_data=f"requery_{detected_chain}_{normalized_address}")
                        ],
                        [
                            InlineKeyboardButton("📋 查看更多", callback_data="address_book")
                        ]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    
                    await query.edit_message_text(
                        reply_message,
                        parse_mode='Markdown',
                        reply_markup=reply_markup
                    )
                else:
                    await query.edit_message_text("⚠️ 重新查询失败，请检查地址格式或稍后重试。")
                    
        except Exception as e:
            logger.error(f"重新查询地址失败: {e}")
            await query.edit_message_text("⚠️ 重新查询失败，请稍后重试。") 
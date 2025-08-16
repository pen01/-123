import re
import random
import string
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from config import Config
import time
from telegram import Update, Message
from telegram.ext import ContextTypes
from telegram.error import RetryAfter, TimedOut, NetworkError

logger = logging.getLogger(__name__)

class MessageFormatter:
    """消息格式化工具"""
    
    @staticmethod
    def format_accounting_report(records: List[Dict], group_info: Dict, mode: str) -> str:
        """格式化记账报告"""
        mode_names = {
            'GENERAL': '💼 通用记账',
            'GAME': '🎮 游戏记账', 
            'RMB': '💰 人民币记账',
            'USDT': '🪙 USDT记账'
        }
        
        mode_name = mode_names.get(mode, '💼 通用记账')
        current_date = datetime.now().strftime('%Y-%m-%d')
        
        # 分类统计
        deposits = [r for r in records if r['record_type'] == 'deposit']
        withdraws = [r for r in records if r['record_type'] == 'withdraw']
        corrections = [r for r in records if r['record_type'] == 'correction']
        
        # 获取汇率和费率
        current_rate = group_info.get('exchange_rate', Config.DEFAULT_EXCHANGE_RATE)
        fee_rate = group_info.get('fee_rate', 0.0)
        
        # 计算总额（应用汇率和费率）
        def calculate_final_amount(amount: float, rate: float, fee_rate: float) -> float:
            """计算最终金额：原金额 * 汇率 * (1 - 费率/100)"""
            converted_amount = amount * rate
            if fee_rate > 0:
                converted_amount = converted_amount * (1 - fee_rate / 100)
            return converted_amount
        
        # 计算各类别的最终总额
        total_deposit_amount = sum(calculate_final_amount(r['amount'], current_rate, fee_rate) for r in deposits)
        total_withdraw_amount = sum(calculate_final_amount(r['amount'], current_rate, fee_rate) for r in withdraws)
        
        # 构建报告
        report = f"✨ 【{mode_name}模式】{current_date}\n"
        report += "═" * 32 + "\n"
        
        # 入款部分
        if mode == 'GAME':
            report += f"📈 上分：{len(deposits)} 笔 🔧 修正：{len([r for r in corrections if r['amount'] > 0])} 笔\n"
        else:
            report += f"📥 入款：{len(deposits)} 笔 🔧 修正：{len([r for r in corrections if r['amount'] > 0])} 笔\n"
        
        for record in deposits[-5:]:  # 显示最近5笔
            time_str = datetime.fromisoformat(record['created_at']).strftime('%H:%M')
            operator_name = record.get('username') or record.get('first_name') or '未知用户'
            
            # 显示计算过程
            original_amount = record['amount']
            final_amount = calculate_final_amount(original_amount, current_rate, fee_rate)
            
            if fee_rate > 0:
                report += f"⏰ {time_str} 💵 {original_amount}×{current_rate}×{(1-fee_rate/100):.3f}={final_amount:.3f} 👤 @{operator_name}\n"
            else:
                report += f"⏰ {time_str} 💵 {original_amount}×{current_rate}={final_amount:.3f} 👤 @{operator_name}\n"
        
        report += "─" * 32 + "\n"
        
        # 下发部分
        if mode == 'GAME':
            report += f"📉 下分：{len(withdraws)} 笔 🔧 修正：{len([r for r in corrections if r['amount'] < 0])} 笔\n"
        else:
            report += f"📤 下发：{len(withdraws)} 笔 🔧 修正：{len([r for r in corrections if r['amount'] < 0])} 笔\n"
        
        for record in withdraws[-5:]:  # 显示最近5笔
            time_str = datetime.fromisoformat(record['created_at']).strftime('%H:%M')
            operator_name = record.get('username') or record.get('first_name') or '未知用户'
            
            # 显示计算过程
            original_amount = record['amount']
            final_amount = calculate_final_amount(original_amount, current_rate, fee_rate)
            
            if fee_rate > 0:
                report += f"⏰ {time_str} 💵 {original_amount}×{current_rate}×{(1-fee_rate/100):.3f}={final_amount:.3f} 👤 @{operator_name}\n"
            else:
                report += f"⏰ {time_str} 💵 {original_amount}×{current_rate}={final_amount:.3f} 👤 @{operator_name}\n"
        
        report += "─" * 32 + "\n"
        
        # 汇率信息
        report += "💱 汇率信息\n"
        report += f"📊 实时汇率：{current_rate:.3f}\n"
        report += f"🔧 汇率微调：0.000\n"
        report += f"📈 上笔汇率：{current_rate:.3f}\n"
        report += f"📊 此笔汇率：{current_rate:.3f}\n"
        report += f"💸 手续费率：{fee_rate:.1f}%\n"
        
        report += "─" * 32 + "\n"
        
        # 统计信息
        if mode == 'GAME':
            report += "🎯 游戏统计\n"
            report += f"🟢 已上分：{total_deposit_amount:.3f}\n"
            report += f"🔴 已下分：{total_withdraw_amount:.3f}\n"
            profit = total_deposit_amount - total_withdraw_amount
            profit_emoji = "📈" if profit >= 0 else "📉"
            report += f"{profit_emoji} 总盈利：{profit:.3f}\n"
        elif mode == 'RMB':
            report += "💰 人民币统计\n"
            should_withdraw = total_deposit_amount
            report += f"📥 已入款(RMB)：{total_deposit_amount:.3f}\n"
            report += f"📊 应下发(RMB)：{should_withdraw:.3f}\n"
            report += f"📤 已下发(RMB)：{total_withdraw_amount:.3f}\n"
            remaining = should_withdraw - total_withdraw_amount
            remaining_emoji = "⚠️" if remaining > 0 else "✅"
            report += f"{remaining_emoji} 未下发(RMB)：{remaining:.3f}\n"
        elif mode == 'USDT':
            report += "🪙 USDT统计\n"
            should_withdraw = total_deposit_amount
            report += f"📥 已入款(U)：{total_deposit_amount:.3f}\n"
            report += f"📊 应下发(U)：{should_withdraw:.3f}\n"
            report += f"📤 已下发(U)：{total_withdraw_amount:.3f}\n"
            remaining = should_withdraw - total_withdraw_amount
            remaining_emoji = "⚠️" if remaining > 0 else "✅"
            report += f"{remaining_emoji} 未下发(U)：{remaining:.3f}\n"
            # 换算人民币
            rmb_total = total_deposit_amount
            report += f"💹 换算人民币：{rmb_total:.2f}\n"
        else:  # GENERAL
            report += "💼 通用统计\n"
            # GENERAL模式：入款应用汇率转换为人民币，下发直接使用USDT
            deposit_cny = sum(calculate_final_amount(r['amount'], current_rate, fee_rate) for r in deposits)
            should_withdraw_usdt = sum(r['amount'] for r in deposits)  # 原始USDT金额，不应用汇率
            actual_withdraw_usdt = sum(r['amount'] for r in withdraws)  # 实际下发的USDT
            
            report += f"📥 已入款(CNY)：{deposit_cny:.3f}\n"
            report += f"📊 应下发(U)：{should_withdraw_usdt:.3f}\n"
            report += f"📤 已下发(U)：{actual_withdraw_usdt:.3f}\n"
            remaining = should_withdraw_usdt - actual_withdraw_usdt
            remaining_emoji = "⚠️" if remaining > 0 else "✅"
            report += f"{remaining_emoji} 未下发(U)：{remaining:.3f}\n"
        
        # 操作员信息
        operator_username = group_info.get('operator_username', '未知')
        report += "\n👤 操作员：@" + operator_username
        
        return report
    
    @staticmethod
    def format_report_details(report: Dict, group_name: str = "") -> str:
        """格式化报备详情"""
        created_time = datetime.fromisoformat(report['created_at'])
        date_str = created_time.strftime('%m/%d/%Y')
        
        status_map = {
            'PENDING': '待确认',
            'CONFIRMED': '已确认', 
            'COMPLETED': '已完成',
            'CANCELLED': '已取消'
        }
        
        status = status_map.get(report['status'], '未知')
        
        message = f"⏰呼叫 {report['trader_id']}\n"
        message += f"☑️确认 {report['amount']} {report['currency']} 报备订单\n\n"
        message += f"公群名称：{group_name}\n"
        message += f"报备编号：{report['report_id']}\n"
        message += f"报备日期：{date_str}\n"
        message += f"报备金额：{report['amount']}\n"
        message += f"交易内容：{report['content']}\n"
        message += f"交易规则：{report['rules']}\n"
        message += f"做单人ID：{report['trader_id']}\n"
        message += f"对接管理：@{report['manager_username']}\n"
        message += f"状态：{status}"
        
        return message
    
    @staticmethod
    def format_user_reports_summary(stats: Dict) -> str:
        """格式化用户报备汇总"""
        if stats['completed_count'] == 0 and stats['pending_count'] == 0:
            return (
                "📋 **我的报备中心**\n\n"
                "💡 **暂无报备记录**\n"
                "🎯 开始您的第一笔报备吧！\n\n"
                "📊 **功能说明：**\n"
                "✅ 自动记录报备历史\n"
                "📈 实时统计数据\n"
                "🔔 状态变更提醒\n"
                "🧾 完整的交易记录"
            )
        
        total_amount = stats.get('completed_amount', 0) + stats.get('pending_amount', 0)
        
        message = "📋 **我的报备中心**\n\n"
        message += "📊 **统计概览：**\n"
        message += f"✅ 已完成：{stats['completed_count']} 单 | {stats['completed_amount']:.2f} USDT\n"
        message += f"⏳ 进行中：{stats['pending_count']} 单 | {stats['pending_amount']:.2f} USDT\n"
        message += f"💰 累计金额：{total_amount:.2f} USDT\n\n"
        
        if stats.get('latest_report_id'):
            message += f"🆔 **最新报备：**{stats['latest_report_id']}\n\n"
        
        # 添加成功率和活跃度
        if stats['completed_count'] > 0:
            success_rate = (stats['completed_count'] / (stats['completed_count'] + stats['pending_count'])) * 100
            message += f"📈 **完成率：**{success_rate:.1f}%\n"
        
        message += "\n💡 **提示：**在群组中发送报备模板即可创建新的报备记录"
        
        return message
    
    @staticmethod
    def format_exchange_rate(rate_info: Dict) -> str:
        """格式化汇率信息"""
        rate = rate_info['rate']
        source = rate_info['source']
        
        message = f"[{source}实时汇率]\n"
        message += f"1 USDT = {rate:.2f} RMB（来自{source}市场）\n"
        
        # 如果有多个汇率源，显示对比
        if len(rate_info['all_rates']) > 1:
            message += "\n其他来源对比：\n"
            for src, r in rate_info['all_rates'].items():
                if src.lower() != source.lower():
                    message += f"{src}: {r:.2f} RMB\n"
        
        timestamp = datetime.fromisoformat(rate_info['timestamp'])
        message += f"\n更新时间：{timestamp.strftime('%H:%M:%S')}"
        
        return message

class KeyboardBuilder:
    """键盘构建器"""
    
    @staticmethod
    def build_main_menu() -> ReplyKeyboardMarkup:
        """构建私聊主菜单"""
        keyboard = [
            [KeyboardButton("📊 开始记账"), KeyboardButton("👁‍🗨️ 地址监控")],
            [KeyboardButton("💹 最新汇率"), KeyboardButton("📋 我的报备")],
            [KeyboardButton("📚 使用说明"), KeyboardButton("🔍 查他人ID")],
            [KeyboardButton("🏢 查群组ID"), KeyboardButton("📺 查频道ID")],
            [KeyboardButton("💬 联系开发者")]
        ]
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
    
    @staticmethod
    def build_accounting_mode_menu() -> InlineKeyboardMarkup:
        """构建记账模式选择菜单"""
        keyboard = [
            [InlineKeyboardButton("🌐 通用记账", callback_data="mode_GENERAL")],
            [InlineKeyboardButton("🎮 游戏记账", callback_data="mode_GAME")],
            [InlineKeyboardButton("💴 人民币记账", callback_data="mode_RMB")],
            [InlineKeyboardButton("🪙 USDT记账", callback_data="mode_USDT")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def build_address_menu() -> InlineKeyboardMarkup:
        """构建地址监控菜单"""
        keyboard = [
            [InlineKeyboardButton("✨ 新增地址监控", callback_data="add_address")],
            [InlineKeyboardButton("📋 我的地址簿", callback_data="address_book")],
            [InlineKeyboardButton("🔍 快速查询地址", callback_data="query_address")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def build_chain_selection() -> InlineKeyboardMarkup:
        """构建区块链选择菜单"""
        keyboard = [
            # 主流网络
            [InlineKeyboardButton("⚡ TRON (TRC20)", callback_data="chain_TRON")],
            [InlineKeyboardButton("🔷 Ethereum (ERC20)", callback_data="chain_ETHEREUM")],
            [InlineKeyboardButton("🟡 BSC (BEP20)", callback_data="chain_BSC")],
            # Layer 2 & 侧链
            [InlineKeyboardButton("🟣 Polygon (MATIC)", callback_data="chain_POLYGON")],
            [InlineKeyboardButton("🔵 Arbitrum (ARB)", callback_data="chain_ARBITRUM")],
            [InlineKeyboardButton("🔴 Optimism (OP)", callback_data="chain_OPTIMISM")],
            # 其他链
            [InlineKeyboardButton("❄️ Avalanche (AVAX)", callback_data="chain_AVALANCHE")],
            [InlineKeyboardButton("👻 Fantom (FTM)", callback_data="chain_FANTOM")],
            [InlineKeyboardButton("☀️ Solana (SPL)", callback_data="chain_SOLANA")],
            [InlineKeyboardButton("💎 TON (Jetton)", callback_data="chain_TON")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def build_report_confirm_keyboard(report_id: str, trader_id: int, is_manager: bool = False) -> InlineKeyboardMarkup:
        """构建报备确认键盘"""
        keyboard = []
        
        # 成员确认按钮（只有做单人可以点击）
        keyboard.append([InlineKeyboardButton("✅ 成员确认", callback_data=f"confirm_report_{report_id}_{trader_id}")])
        
        # 管理员操作按钮
        if is_manager:
            keyboard.append([InlineKeyboardButton("❌ 管理员撤销", callback_data=f"cancel_report_{report_id}")])
            keyboard.append([InlineKeyboardButton("🧾 结算订单", callback_data=f"complete_report_{report_id}")])
        
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def build_group_reports_keyboard(reports: List[Dict]) -> InlineKeyboardMarkup:
        """构建群组报备列表键盘"""
        keyboard = []
        
        for report in reports[:10]:  # 最多显示10个
            button_text = f"📋 单号 {report['report_id']} - 💰 {report['amount']} {report['currency']}"
            keyboard.append([InlineKeyboardButton(button_text, callback_data=f"view_report_{report['report_id']}")])
        
        return InlineKeyboardMarkup(keyboard)

class InputValidator:
    """输入验证器"""
    
    @staticmethod
    def validate_amount(text: str) -> Tuple[bool, float]:
        """验证金额输入"""
        try:
            # 移除可能的符号
            clean_text = text.replace('+', '').replace('-', '').strip()
            
            # 检查是否包含汇率 (amount/rate格式)
            if '/' in clean_text:
                parts = clean_text.split('/')
                if len(parts) == 2:
                    amount = float(parts[0])
                    rate = float(parts[1])
                    if rate > 0:
                        return True, amount
            else:
                amount = float(clean_text)
                if amount > 0:
                    return True, amount
            
            return False, 0.0
        except ValueError:
            return False, 0.0
    
    @staticmethod
    def validate_exchange_rate(text: str) -> Tuple[bool, float]:
        """验证汇率输入"""
        try:
            rate = float(text)
            if rate >= Config.MIN_EXCHANGE_RATE:  # 只检查下限，无上限
                return True, rate
            return False, 0.0
        except ValueError:
            return False, 0.0
    
    @staticmethod
    def parse_accounting_command(text: str) -> Optional[Dict[str, Any]]:
        """解析记账命令"""
        text = text.strip()
        
        # 入款命令: +100 或 +100/7.2
        deposit_pattern = r'^\+(\d+(?:\.\d+)?)\s*(?:/(\d+(?:\.\d+)?))?$'
        match = re.match(deposit_pattern, text)
        if match:
            amount = float(match.group(1))
            rate = float(match.group(2)) if match.group(2) else None
            return {
                'type': 'deposit',
                'amount': amount,
                'exchange_rate': rate
            }
        
        # 下发命令: -50 或 -50/7.2
        withdraw_pattern = r'^-(\d+(?:\.\d+)?)\s*(?:/(\d+(?:\.\d+)?))?$'
        match = re.match(withdraw_pattern, text)
        if match:
            amount = float(match.group(1))
            rate = float(match.group(2)) if match.group(2) else None
            return {
                'type': 'withdraw',
                'amount': amount,
                'exchange_rate': rate
            }
        
        # USDT命令: +100u 或 -50u
        usdt_pattern = r'^([+-])(\d+(?:\.\d+)?)u\s*(?:/(\d+(?:\.\d+)?))?$'
        match = re.match(usdt_pattern, text, re.IGNORECASE)
        if match:
            sign = match.group(1)
            amount = float(match.group(2))
            rate = float(match.group(3)) if match.group(3) else None
            return {
                'type': 'deposit' if sign == '+' else 'withdraw',
                'amount': amount,
                'exchange_rate': rate,
                'currency': 'USDT'
            }
        
        return None
    
    @staticmethod
    def parse_report_template(text: str) -> Optional[Dict[str, Any]]:
        """解析报备模板"""
        lines = text.strip().split('\n')
        report_data = {}
        
        for line in lines:
            line = line.strip()
            if '：' in line:
                key, value = line.split('：', 1)
                key = key.strip()
                value = value.strip()
                
                if key == '报备金额':
                    try:
                        report_data['amount'] = float(value)
                    except ValueError:
                        return None
                elif key == '交易内容':
                    report_data['content'] = value
                elif key == '交易规则':
                    report_data['rules'] = value
                elif key == '做单人id':
                    try:
                        report_data['trader_id'] = int(value)
                    except ValueError:
                        return None
        
        # 验证必要字段
        required_fields = ['amount', 'content', 'rules', 'trader_id']
        if all(field in report_data for field in required_fields):
            return report_data
        
        return None

class IDGenerator:
    """ID生成器"""
    
    @staticmethod
    def generate_report_id() -> str:
        """生成报备编号"""
        # 使用时间戳+随机数生成唯一ID
        timestamp = datetime.now().strftime('%m%d%H%M')
        random_part = ''.join(random.choices(string.digits, k=4))
        return timestamp + random_part
    
    @staticmethod
    def generate_session_id() -> str:
        """生成会话ID"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        random_part = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
        return f"{timestamp}_{random_part}"

class PermissionChecker:
    """权限检查器"""
    
    @staticmethod
    def is_super_admin(user_id: int, group_info: Dict) -> bool:
        """检查是否为超级管理员"""
        return user_id == group_info.get('super_admin_id')
    
    @staticmethod
    def is_operator(user_id: int, group_info: Dict) -> bool:
        """检查是否为操作员"""
        operators = group_info.get('operators', [])
        return user_id in operators or PermissionChecker.is_super_admin(user_id, group_info)
    
    @staticmethod
    def can_manage_reports(user_id: int, group_info: Dict) -> bool:
        """检查是否可以管理报备"""
        return PermissionChecker.is_operator(user_id, group_info)

class TextTemplates:
    """文本模板"""
    
    WELCOME_MESSAGE = """🤝 @{username}
欢迎使用全能记账助手！
输入 模式 指令开始记账操作。
您目前拥有最高权限，可使用 设置操作人/移除操作人 调整本群操作人员。
了解更多功能请输入 帮助。"""
    
    HELP_MESSAGE = """📖 使用说明手册

🎯 私聊功能：
📊 开始记账 - 引导添加到群组
👁 地址监控 - 监控区块链地址
📈 最新汇率 - 查询实时汇率
📋 我的报备 - 查看报备统计
🔍 查询ID - 查询用户/群组/频道ID
🪙 自动地址识别 - 直接发送地址即可查询

💼 群组功能：
🎛 模式 - 选择记账模式
▶️ 开始记账 - 开始记账会话
📋 账单 - 查看当前账单
📝 报备模版 - 获取报备模板
📊 全部报备 - 查看群组报备
🧮 开启计算器 - 开启计算器功能
🔒 关闭计算器 - 关闭计算器功能
⚡ 开启波场 - 开启地址查询服务
🔴 关闭波场 - 关闭地址查询服务

💰 记账命令：
➕ +金额 - 入款/上分
➖ -金额 - 下发/下分
🔄 撤回入款/撤回下发 - 撤销操作

📋 报备流程：
1️⃣ 按模板填写报备信息
2️⃣ 做单人确认订单
3️⃣ 管理员结算订单

🧮 计算器功能：
开启后直接输入数学表达式即可计算
支持：100+10、190-50、100*3、100/4

⚡ 地址查询功能：
• 私聊：直接发送任意地址即可自动识别查询
• 群组：管理员开启波场后，成员发送地址即可查询
• 支持：TRON、ETH、BSC、Polygon、Arbitrum等10条链

💬 如需更多帮助，请联系开发者。"""
    
    REPORT_TEMPLATE = """📝 报备模板

💰 报备金额：务必纯数字
📋 交易内容：群置顶业务
📖 交易规则：群置顶规则
👤 做单人id：做单人ID

报备销单流程
1️⃣ 管理输入 全部报备
2️⃣ 选择要销单的订单点击 🧾 结算按钮
3️⃣ 确认后点击 ✅ 销单结算按钮

报备注意事项
1. 做单人id务必填写正确
2. 不要改动模板格式
3. 及时结算，避免超压
4. 做单人可点击"我的报备"查询订单状态

📋 可复制模板：
```
报备金额：
交易内容：
交易规则：
做单人id：
```"""
    
    START_ACCOUNTING_MESSAGE = """🎉 欢迎使用记账机器人！

请将我添加到您的记账群组并设为管理员，然后就可以开始使用各种记账功能了。

主要功能：
多种记账模式（通用/游戏/人民币/USDT）
实时汇率查询和设置
完整的报备管理系统
区块链地址监控
详细的操作日志

点击下方按钮将我添加到群组："""

def escape_markdown(text: str) -> str:
    """转义Markdown特殊字符"""
    escape_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    for char in escape_chars:
        text = text.replace(char, f'\\{char}')
    return text

def truncate_text(text: str, max_length: int = 4000) -> str:
    """截断过长的文本"""
    if len(text) <= max_length:
        return text
    return text[:max_length-3] + "..."

class TelegramRateLimiter:
    """Telegram API频率限制器"""
    
    def __init__(self):
        self.last_send_times = {}  # chat_id -> timestamp
        self.min_interval = 1.0  # 最小发送间隔（秒）
        self.flood_wait_times = {}  # chat_id -> wait_until_time
        
    async def can_send_message(self, chat_id: int) -> tuple[bool, float]:
        """检查是否可以发送消息，返回(可以发送, 需要等待的秒数)"""
        now = time.time()
        
        # 检查是否在洪水等待期
        if chat_id in self.flood_wait_times:
            wait_until = self.flood_wait_times[chat_id]
            if now < wait_until:
                return False, wait_until - now
            else:
                del self.flood_wait_times[chat_id]
        
        # 检查普通频率限制
        if chat_id in self.last_send_times:
            time_since_last = now - self.last_send_times[chat_id]
            if time_since_last < self.min_interval:
                return False, self.min_interval - time_since_last
        
        return True, 0
    
    def record_send(self, chat_id: int):
        """记录发送时间"""
        self.last_send_times[chat_id] = time.time()
    
    def record_flood_error(self, chat_id: int, retry_after: int):
        """记录洪水错误，设置等待时间"""
        wait_until = time.time() + retry_after + 1  # 额外等待1秒
        self.flood_wait_times[chat_id] = wait_until
        logger.warning(f"Chat {chat_id} 触发洪水限制，等待 {retry_after + 1} 秒")

# 全局频率限制器实例
telegram_rate_limiter = TelegramRateLimiter()

async def safe_send_message(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    text: str,
    reply_to_message_id: Optional[int] = None,
    reply_markup=None,
    parse_mode: Optional[str] = None,
    max_retries: int = 3
) -> Optional[Message]:
    """安全发送消息，带频率限制和重试机制"""
    
    for attempt in range(max_retries):
        try:
            # 检查频率限制
            can_send, wait_time = await telegram_rate_limiter.can_send_message(chat_id)
            if not can_send:
                logger.info(f"频率限制：等待 {wait_time:.1f} 秒后发送消息到 chat {chat_id}")
                await asyncio.sleep(wait_time)
            
            # 发送消息
            message = await context.bot.send_message(
                chat_id=chat_id,
                text=text,
                reply_to_message_id=reply_to_message_id,
                reply_markup=reply_markup,
                parse_mode=parse_mode
            )
            
            # 记录成功发送
            telegram_rate_limiter.record_send(chat_id)
            return message
            
        except RetryAfter as e:
            # Telegram API 频率限制
            retry_after = e.retry_after
            telegram_rate_limiter.record_flood_error(chat_id, retry_after)
            
            if attempt < max_retries - 1:
                logger.warning(f"发送消息遇到频率限制，等待 {retry_after} 秒后重试 (尝试 {attempt + 1}/{max_retries})")
                await asyncio.sleep(retry_after)
            else:
                logger.error(f"发送消息失败，已达最大重试次数: {e}")
                return None
                
        except (TimedOut, NetworkError) as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # 指数退避
                logger.warning(f"网络错误，等待 {wait_time} 秒后重试: {e}")
                await asyncio.sleep(wait_time)
            else:
                logger.error(f"网络错误，已达最大重试次数: {e}")
                return None
                
        except Exception as e:
            logger.error(f"发送消息时出现未知错误: {e}")
            return None
    
    return None

async def safe_edit_message(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup=None,
    parse_mode: Optional[str] = None,
    max_retries: int = 3
) -> bool:
    """安全编辑消息"""
    
    for attempt in range(max_retries):
        try:
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode
            )
            return True
            
        except RetryAfter as e:
            if attempt < max_retries - 1:
                logger.warning(f"编辑消息遇到频率限制，等待 {e.retry_after} 秒后重试")
                await asyncio.sleep(e.retry_after)
            else:
                logger.error(f"编辑消息失败: {e}")
                return False
                
        except Exception as e:
            logger.error(f"编辑消息时出现错误: {e}")
            return False
    
    return False

def format_number(num: float, decimals: int = 3) -> str:
    """格式化数字显示"""
    if num == int(num):
        return str(int(num))
    return f"{num:.{decimals}f}".rstrip('0').rstrip('.')

def get_current_beijing_time() -> datetime:
    """获取北京时间"""
    from datetime import timezone, timedelta
    beijing_tz = timezone(timedelta(hours=8))
    return datetime.now(beijing_tz)

def calculate_fee(amount: float, fee_rate: float) -> float:
    """计算手续费"""
    return amount * fee_rate / 100 

def detect_address_type(text: str) -> tuple[str, str]:
    """
    自动检测地址类型
    返回 (chain_type, address) 或 (None, None) 如果未检测到地址
    """
    if not text:
        return (None, None)
    
    # 清理文本，移除多余空格和换行
    text = text.strip()
    
    # TRON地址检测 (T开头，34字符)
    tron_pattern = r'\bT[A-Za-z0-9]{33}\b'
    tron_match = re.search(tron_pattern, text)
    if tron_match:
        return ("TRON", tron_match.group())
    
    # EVM兼容链地址检测 (0x开头，42字符)
    evm_pattern = r'\b0x[a-fA-F0-9]{40}\b'
    evm_match = re.search(evm_pattern, text)
    if evm_match:
        # 默认返回TRON，因为USDT在TRON网络使用最多
        # 如果需要更精确识别，可以根据上下文或用户设置来判断
        return ("TRON", evm_match.group())
    
    # Solana地址检测 (Base58编码，32-44字符)
    solana_pattern = r'\b[1-9A-HJ-NP-Za-km-z]{32,44}\b'
    solana_match = re.search(solana_pattern, text)
    if solana_match:
        address = solana_match.group()
        # 排除明显的TRON地址
        if not address.startswith('T') and len(address) >= 32:
            return ("SOLANA", address)
    
    # TON地址检测 (EQ或UQ开头，48字符)
    ton_pattern = r'\b[EU]Q[A-Za-z0-9_-]{46}\b'
    ton_match = re.search(ton_pattern, text)
    if ton_match:
        return ("TON", ton_match.group())
    
    return (None, None)

def is_address_message(text: str) -> bool:
    """
    判断消息是否为纯地址（用于自动查询）
    """
    if not text:
        return False
    
    text = text.strip()
    
    # 消息长度检查
    if len(text) > 200 or len(text) < 20:  # 地址通常在20-200字符之间
        return False
    
    # 包含多个单词的消息通常不是纯地址
    words = text.split()
    if len(words) > 3:  # 超过3个单词的消息不太可能是纯地址
        return False
    
    # 包含中文字符的消息不是纯地址
    if any(ord(char) > 127 for char in text):
        return False
    
    # 包含常见英文单词的消息不是纯地址
    common_words = {
        'hello', 'world', 'test', 'please', 'thanks', 'good', 'bad',
        'yes', 'no', 'ok', 'okay', 'check', 'verify', 'confirm',
        'address', 'wallet', 'balance', 'transaction', 'transfer'
    }
    
    text_lower = text.lower()
    for word in common_words:
        if word in text_lower:
            return False
    
    # 检测是否包含有效地址
    chain_type, address = detect_address_type(text)
    if not chain_type:
        return False
    
    # 纯地址消息应该主要由检测到的地址组成
    # 允许少量空格、换行等分隔符
    cleaned_text = re.sub(r'\s+', '', text)
    cleaned_address = re.sub(r'\s+', '', address)
    
    # 地址应该占据消息的大部分内容
    address_ratio = len(cleaned_address) / len(cleaned_text)
    
    return address_ratio >= 0.8  # 地址至少占80%的内容 
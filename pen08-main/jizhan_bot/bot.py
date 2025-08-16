#!/usr/bin/env python3
"""
Telegram 记账机器人
功能完整的记账和报备管理系统
"""

import asyncio
import logging
import signal
import sys
from datetime import datetime
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, filters
)

from config import Config
from database import Database
from handlers import PrivateHandlers, GroupHandlers
from handlers.private_handlers import WAITING_ADDRESS_INPUT, WAITING_ID_INPUT
from api_clients import cleanup_apis
from utils import safe_send_message

# 配置日志
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=getattr(logging, Config.LOG_LEVEL.upper()),
    handlers=[
        logging.FileHandler('bot.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class AccountingBot:
    def __init__(self):
        """初始化机器人"""
        self.db = Database()
        self.private_handlers = PrivateHandlers(self.db)
        self.group_handlers = GroupHandlers(self.db)
        self.application = None
        self._shutdown_event = asyncio.Event()
    
    async def initialize(self):
        """初始化机器人和数据库"""
        try:
            # 验证配置
            Config.validate()
            
            # 初始化数据库
            await self.db.init_db()
            
            # 创建Telegram应用
            self.application = Application.builder().token(Config.BOT_TOKEN).build()
            
            # 注册处理器
            self._register_handlers()
            
            logger.info("机器人初始化完成")
            
        except Exception as e:
            logger.error(f"初始化失败: {e}")
            raise
    
    def _register_handlers(self):
        """注册所有处理器"""
        app = self.application
        
        # ===== 私聊处理器 =====
        
        # /start 命令
        app.add_handler(CommandHandler("start", self.private_handlers.start_command))
        
        # 私聊对话处理器
        address_conversation = ConversationHandler(
            entry_points=[
                CallbackQueryHandler(
                    self.private_handlers.handle_callback_query,
                    pattern="^(add_address|query_address|chain_)"
                )
            ],
            states={
                WAITING_ADDRESS_INPUT: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.private_handlers.handle_address_input)
                ]
            },
            fallbacks=[
                CommandHandler("cancel", self.private_handlers.cancel_conversation)
            ]
        )
        app.add_handler(address_conversation)
        
        # ID查询对话处理器
        id_query_conversation = ConversationHandler(
            entry_points=[
                MessageHandler(filters.Regex("^🔍 查他人ID$"), self.private_handlers.query_user_id),
                MessageHandler(filters.Regex("^🏢 查群组ID$"), self.private_handlers.query_group_id),
                MessageHandler(filters.Regex("^📺 查频道ID$"), self.private_handlers.query_channel_id),
            ],
            states={
                WAITING_ID_INPUT: [
                    MessageHandler(
                        (filters.TEXT | filters.FORWARDED) & ~filters.COMMAND, 
                        self.private_handlers.handle_id_input
                    )
                ]
            },
            fallbacks=[
                CommandHandler("cancel", self.private_handlers.cancel_conversation)
            ]
        )
        app.add_handler(id_query_conversation)
        
        # 私聊按钮处理器
        private_button_handlers = [
            (filters.Regex("^📊 开始记账$"), self.private_handlers.start_accounting),
            (filters.Regex("^👁‍🗨️ 地址监控$"), self.private_handlers.address_monitoring),
            (filters.Regex("^💹 最新汇率$"), self.private_handlers.latest_exchange_rate),
            (filters.Regex("^📋 我的报备$"), self.private_handlers.my_reports),
            (filters.Regex("^📚 使用说明$"), self.private_handlers.usage_instructions),
            (filters.Regex("^💬 联系开发者$"), self.private_handlers.contact_developer),
        ]
        
        for pattern, handler in private_button_handlers:
            app.add_handler(MessageHandler(pattern & filters.ChatType.PRIVATE, handler))
        
        # 私聊自动地址识别处理器（需要在按钮处理器之前）
        app.add_handler(MessageHandler(
            filters.TEXT & filters.ChatType.PRIVATE & ~filters.COMMAND & ~filters.Regex("^(📊 开始记账|👁‍🗨️ 地址监控|💹 最新汇率|📋 我的报备|📚 使用说明|💬 联系开发者|🔍 查他人ID|🏢 查群组ID|📺 查频道ID)$"),
            self.private_handlers.handle_address_auto_query
        ))
        
        # 私聊回调查询处理器
        app.add_handler(CallbackQueryHandler(
            self.private_handlers.handle_callback_query,
            pattern="^(refresh_rates|currency_convert|p2p_prices|payment_prices|price_trends|rate_alerts|market_overview|convert_|trend_|add_address|address_book|query_address|chain_|delete_address|del_addr_|feedback|monitor_|requery_)"
        ))
        
        # ===== 群组处理器 =====
        
        # 机器人被添加到群组
        app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, self.group_handlers.handle_new_chat_member))
        
        # 群组命令处理器
        group_commands = [
            ("help", self.group_handlers.help_command),
        ]
        
        for cmd, handler in group_commands:
            app.add_handler(CommandHandler(cmd, handler))
        
        # 群组帮助指令（文本形式）
        app.add_handler(MessageHandler(
            filters.Regex(r"^帮助$|^help$") & filters.ChatType.GROUPS,
            self.group_handlers.help_command
        ))
        
        # 群组文本命令处理器
        group_text_handlers = [
            # 带方括号的正式指令
            (r"^\[模式\]$", self.group_handlers.mode_command),
            (r"^\[开始记账\]$|^\[开始营业\]$", self.group_handlers.start_accounting_command),
            (r"^\[暂停记账\]$|^\[暂停营业\]$", self.group_handlers.pause_accounting_command),
            (r"^\[重新记账\]$|^\[重新营业\]$", self.group_handlers.reset_accounting_command),
            (r"^\[设置汇率\s+\d+(?:\.\d+)?\]$", self.group_handlers.set_exchange_rate_command),
            (r"^\[设置操作人\]", self.group_handlers.set_operator_command),
            (r"^\[移除操作人\]", self.group_handlers.remove_operator_command),
            (r"^\[账单\]$", self.group_handlers.accounting_bill_command),
            (r"^\[报备模版\]$|^\[报备模板\]$", self.group_handlers.report_template_command),
            (r"^\[全部报备\]$", self.group_handlers.all_reports_command),
            (r"^\[撤回入款\]$|^\[撤回上分\]$|^\[撤回下发\]$|^\[撤回下分\]$", self.group_handlers.handle_undo_commands),
            (r"^\[删除账单\]$", self.group_handlers.delete_bill_command),
            
            # 简化指令（不带方括号）
            (r"^模式$", self.group_handlers.mode_command),
            (r"^开始记账$|^开始营业$|^开始$", self.group_handlers.start_accounting_command),
            (r"^暂停记账$|^暂停营业$|^暂停$", self.group_handlers.pause_accounting_command),
            (r"^重新记账$|^重新营业$|^重新开始$", self.group_handlers.reset_accounting_command),
            (r"^设置汇率\s*\d+(?:\.\d+)?$", self.group_handlers.set_exchange_rate_command),
            (r"^设置操作人", self.group_handlers.set_operator_command),
            (r"^移除操作人", self.group_handlers.remove_operator_command),
            (r"^账单$", self.group_handlers.accounting_bill_command),
            (r"^报备模版$|^报备模板$", self.group_handlers.report_template_command),
            (r"^全部报备$|^所有报备$", self.group_handlers.all_reports_command),
            (r"^撤回入款$|^撤回上分$|^撤回下发$|^撤回下分$", self.group_handlers.handle_undo_commands),
            (r"^删除账单$", self.group_handlers.delete_bill_command),
            (r"^开启计算器$", self.group_handlers.calculator_enable_command),
            (r"^关闭计算器$", self.group_handlers.calculator_disable_command),
            (r"^开启波场$|^\[开启波场\]$", self.group_handlers.toggle_address_query_command),
            (r"^关闭波场$|^\[关闭波场\]$", self.group_handlers.toggle_address_query_command),
        ]
        
        for pattern, handler in group_text_handlers:
            app.add_handler(MessageHandler(
                filters.Regex(pattern) & filters.ChatType.GROUPS, 
                handler
            ))
        
        # 记账输入处理器（+金额、-金额等）
        app.add_handler(MessageHandler(
            filters.Regex(r"^[+-]\d+(?:\.\d+)?(?:u|U)?(?:/\d+(?:\.\d+)?)?$") & filters.ChatType.GROUPS,
            self.group_handlers.handle_accounting_input
        ))
        
        # 报备提交处理器
        app.add_handler(MessageHandler(
            filters.Regex(r"报备金额：.*\n交易内容：.*\n交易规则：.*\n做单人id：") & filters.ChatType.GROUPS,
            self.group_handlers.handle_report_submission
        ))
        
        # 群组回调查询处理器
        app.add_handler(CallbackQueryHandler(
            self.group_handlers.handle_callback_query,
            pattern="^(mode_|confirm_report_|cancel_report_|complete_report_|view_report_)"
        ))
        
        # 汇率查询处理器（群组和私聊通用）
        app.add_handler(MessageHandler(
            filters.Regex("^(最新汇率|实时汇率|USDT汇率|BTC汇率)$"),
            self.private_handlers.latest_exchange_rate
        ))
        
        # 汇率转换查询处理器（群组）- 支持多币种格式
        app.add_handler(MessageHandler(
            filters.Regex(r"^[zZ]\d+(?:\.\d+)?$|^\d+(?:\.\d+)?[uU]$|^[bBeEnN]\d+(?:\.\d+)?$|^\d+(?:\.\d+)?[bBeEnN][ch]?$") & filters.ChatType.GROUPS,
            self.group_handlers.handle_exchange_rate_query
        ))
        
        # 地址查询处理器（群组）- 优先级高于计算器
        app.add_handler(MessageHandler(
            filters.TEXT & filters.ChatType.GROUPS & ~filters.COMMAND,
            self.group_handlers.handle_address_query
        ))
        
        # 计算器输入处理器（群组）
        app.add_handler(MessageHandler(
            filters.TEXT & filters.ChatType.GROUPS & ~filters.COMMAND,
            self.group_handlers.handle_calculator_input
        ))
        
        # 错误处理器
        app.add_error_handler(self._error_handler)
        
        logger.info("所有处理器注册完成")
    
    async def _error_handler(self, update: Update, context):
        """全局错误处理器"""
        logger.error(f"更新 {update} 引发错误：{context.error}")
        
        # 尝试向用户发送错误消息
        if update and update.effective_chat:
            try:
                await safe_send_message(
                    context,
                    update.effective_chat.id,
                    "⚠️ 处理请求时发生错误，请稍后重试。"
                )
            except:
                pass
    
    async def start(self):
        """启动机器人"""
        try:
            logger.info("正在启动机器人...")
            
            # 初始化机器人
            await self.initialize()
            
            # 启动轮询
            await self.application.initialize()
            await self.application.start()
            
            # 获取机器人信息
            bot = self.application.bot
            bot_info = await bot.get_me()
            logger.info(f"机器人 @{bot_info.username} 启动成功！")
            
            # 发送启动通知给管理员
            if Config.ADMIN_USER_ID:
                try:
                    await bot.send_message(
                        Config.ADMIN_USER_ID,
                        f"🤖 记账机器人已启动\n\n"
                        f"时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                        f"用户名：@{bot_info.username}\n"
                        f"ID：{bot_info.id}"
                    )
                except Exception as e:
                    logger.warning(f"发送启动通知失败: {e}")
            
            # 开始轮询
            await self.application.updater.start_polling(
                poll_interval=1.0,
                timeout=10,
                bootstrap_retries=-1,
                read_timeout=30,
                write_timeout=30,
                connect_timeout=30,
                pool_timeout=30
            )
            
            # 等待停止信号
            await self._shutdown_event.wait()
            
        except Exception as e:
            logger.error(f"启动机器人失败: {e}")
            raise
        finally:
            await self.stop()
    
    async def stop(self):
        """停止机器人"""
        logger.info("正在停止机器人...")
        
        try:
            # 发送停止通知给管理员
            if Config.ADMIN_USER_ID and self.application:
                try:
                    await self.application.bot.send_message(
                        Config.ADMIN_USER_ID,
                        f"🤖 记账机器人已停止\n\n"
                        f"时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                    )
                except:
                    pass
            
            # 停止应用
            if self.application:
                await self.application.updater.stop()
                await self.application.stop()
                await self.application.shutdown()
            
            # 清理API客户端
            await cleanup_apis()
            
            logger.info("机器人已停止")
            
        except Exception as e:
            logger.error(f"停止机器人时发生错误: {e}")
    
    def shutdown(self):
        """触发优雅关闭"""
        logger.info("收到关闭信号...")
        self._shutdown_event.set()

def signal_handler(signum, frame):
    """信号处理器"""
    logger.info(f"收到信号 {signum}")
    if hasattr(signal_handler, 'bot'):
        signal_handler.bot.shutdown()

async def main():
    """主函数"""
    # 创建机器人实例
    bot = AccountingBot()
    
    # 设置信号处理器
    signal_handler.bot = bot
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # 启动机器人
        await bot.start()
    except KeyboardInterrupt:
        logger.info("收到键盘中断信号")
    except Exception as e:
        logger.error(f"运行出错: {e}")
        sys.exit(1)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
    except Exception as e:
        logger.error(f"程序异常退出: {e}")
        sys.exit(1) 
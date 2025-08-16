import logging
import re
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatMember
from telegram.ext import ContextTypes
from database import Database
from api_clients import exchange_rate_api
from utils import (
    KeyboardBuilder, MessageFormatter, InputValidator, 
    TextTemplates, PermissionChecker, IDGenerator, safe_send_message
)
from config import Config

logger = logging.getLogger(__name__)

class GroupHandlers:
    def __init__(self, db: Database):
        self.db = db
        self.active_sessions = {}  # 存储活跃的记账会话
    
    async def handle_new_chat_member(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理机器人被添加到群组"""
        if not update.message.new_chat_members:
            return
        
        bot_user = context.bot
        for new_member in update.message.new_chat_members:
            if new_member.id == bot_user.id:
                # 机器人被添加到群组
                chat = update.effective_chat
                user = update.effective_user
                
                # 记录群组信息
                await self.db.add_group(
                    group_id=chat.id,
                    group_name=chat.title or "Unknown Group",
                    group_type=chat.type,
                    super_admin_id=user.id
                )
                
                # 发送欢迎消息
                welcome_message = TextTemplates.WELCOME_MESSAGE.format(
                    username=user.username or user.first_name
                )
                
                await update.message.reply_text(welcome_message)
                
                logger.info(f"机器人被添加到群组 {chat.title} (ID: {chat.id})，超级管理员: {user.username} (ID: {user.id})")
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理帮助命令"""
        if update.effective_chat.type == 'private':
            return
        
        await safe_send_message(
            context,
            update.effective_chat.id,
            TextTemplates.HELP_MESSAGE,
            reply_to_message_id=update.message.message_id
        )
    
    async def mode_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理模式选择命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        await update.message.reply_text(
            "🔄 请选择记账模式：",
            reply_markup=KeyboardBuilder.build_accounting_mode_menu()
        )
    
    async def start_accounting_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """开始记账命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        # 生成新的会话ID
        session_id = IDGenerator.generate_session_id()
        self.active_sessions[chat.id] = {
            'session_id': session_id,
            'operator_id': user.id,
            'operator_username': user.username or user.first_name,
            'start_time': datetime.now(),
            'is_active': True
        }
        
        mode_name = Config.ACCOUNTING_MODES.get(group_info['accounting_mode'], '通用记账')
        
        await update.message.reply_text(
            f"✅ {mode_name}模式已启动！\n\n"
            f"操作员：@{user.username or user.first_name}\n"
            f"会话ID：{session_id}\n\n"
            f"现在可以开始记账操作。"
        )
        
        # 记录操作日志
        await self.db.log_operation(
            user_id=user.id,
            group_id=chat.id,
            operation_type='start_accounting',
            operation_data={
                'mode': group_info['accounting_mode'],
                'session_id': session_id
            }
        )
    
    async def pause_accounting_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """暂停记账命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        if chat.id in self.active_sessions:
            self.active_sessions[chat.id]['is_active'] = False
            await update.message.reply_text("⏸ 记账已暂停。")
        else:
            await update.message.reply_text("⚠️ 当前没有活跃的记账会话。")
    
    async def reset_accounting_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """重新记账命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        # 清空当前会话记录
        if chat.id in self.active_sessions:
            old_session_id = self.active_sessions[chat.id]['session_id']
            await self.db.clear_session_records(chat.id, old_session_id)
        
        # 开始新会话
        await self.start_accounting_command(update, context)
    
    async def delete_bill_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """删除账单命令 - 删除当前模式下的所有账单数据"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        # 获取当前模式名称
        mode_name = Config.ACCOUNTING_MODES.get(group_info['accounting_mode'], '通用记账')
        
        try:
            # 清空所有账单记录
            await self.db.clear_all_group_records(chat.id)
            
            # 停止当前活跃会话
            if chat.id in self.active_sessions:
                del self.active_sessions[chat.id]
            
            await update.message.reply_text(
                f"✅ 已删除【{mode_name}模式】的所有账单数据\n\n"
                f"📊 账单已重置，可以重新开始记账\n"
                f"👤 操作员：@{user.username or user.first_name}\n\n"
                f"💡 使用 [开始记账] 重新开始"
            )
            
        except Exception as e:
            logger.error(f"删除账单失败: {e}")
            await update.message.reply_text("⚠️ 删除账单失败，请稍后重试。")
    
    async def set_exchange_rate_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """设置汇率命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("🚫 权限不足 - 您没有权限执行此操作。")
            return
        
        # 解析汇率
        text = update.message.text
        match = re.search(r'设置汇率\s*(\d+(?:\.\d+)?)', text)
        
        if not match:
            await update.message.reply_text(
                "❌ 格式错误\n\n"
                "📝 正确格式：设置汇率 7.2\n"
                f"📊 汇率范围：≥ {Config.MIN_EXCHANGE_RATE}（无上限）"
            )
            return
        
        rate = float(match.group(1))
        is_valid, validated_rate = InputValidator.validate_exchange_rate(str(rate))
        
        if not is_valid:
            await update.message.reply_text(
                f"❌ 汇率无效\n"
                f"📊 有效范围：≥ {Config.MIN_EXCHANGE_RATE}（无上限）"
            )
            return
        
        # 更新汇率
        await self.db.update_group_exchange_rate(chat.id, validated_rate)
        
        await update.message.reply_text(
            f"✅ 汇率设置成功\n\n"
            f"💱 新汇率：{validated_rate:.3f}\n"
            f"👤 操作员：@{user.username or user.first_name}"
        )
        
        # 记录操作日志
        await self.db.log_operation(
            user_id=user.id,
            group_id=chat.id,
            operation_type='set_exchange_rate',
            operation_data={'rate': validated_rate}
        )
    
    async def set_operator_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """设置操作人命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限（只有超级管理员可以设置操作员）
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_super_admin(user.id, group_info):
            await update.message.reply_text("⚠️ 只有超级管理员可以设置操作人。")
            return
        
        # 获取目标用户
        target_user = None
        
        # 检查是否回复了某个用户的消息
        if update.message.reply_to_message and update.message.reply_to_message.from_user:
            target_user = update.message.reply_to_message.from_user
        else:
            # 从文本中解析用户名
            text = update.message.text
            username_match = re.search(r'@(\w+)', text)
            if username_match:
                username = username_match.group(1)
                try:
                    target_chat = await context.bot.get_chat(username)
                    target_user = target_chat
                except:
                    pass
        
        if not target_user:
            await update.message.reply_text(
                "⚠️ 请回复目标用户的消息或在命令中包含 @用户名"
            )
            return
        
        # 添加操作员
        operators = group_info.get('operators', [])
        if target_user.id not in operators:
            operators.append(target_user.id)
            await self.db.update_group_operators(chat.id, operators)
            
            await update.message.reply_text(
                f"✅ 已将 @{target_user.username or target_user.first_name} 设置为操作人"
            )
        else:
            await update.message.reply_text(
                f"⚠️ @{target_user.username or target_user.first_name} 已经是操作人"
            )
    
    async def remove_operator_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """移除操作人命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限（只有超级管理员可以移除操作员）
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_super_admin(user.id, group_info):
            await update.message.reply_text("⚠️ 只有超级管理员可以移除操作人。")
            return
        
        # 获取目标用户（逻辑同设置操作人）
        target_user = None
        
        if update.message.reply_to_message and update.message.reply_to_message.from_user:
            target_user = update.message.reply_to_message.from_user
        else:
            text = update.message.text
            username_match = re.search(r'@(\w+)', text)
            if username_match:
                username = username_match.group(1)
                try:
                    target_chat = await context.bot.get_chat(username)
                    target_user = target_chat
                except:
                    pass
        
        if not target_user:
            await update.message.reply_text(
                "⚠️ 请回复目标用户的消息或在命令中包含 @用户名"
            )
            return
        
        # 移除操作员
        operators = group_info.get('operators', [])
        if target_user.id in operators:
            operators.remove(target_user.id)
            await self.db.update_group_operators(chat.id, operators)
            
            await update.message.reply_text(
                f"✅ 已移除 @{target_user.username or target_user.first_name} 的操作权限"
            )
        else:
            await update.message.reply_text(
                f"⚠️ @{target_user.username or target_user.first_name} 不是操作人"
            )
    
    async def accounting_bill_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """查看账单命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("🚫 权限不足 - 您没有权限查看账单。")
            return
        
        try:
            # 获取当前会话记录
            session_id = None
            if chat.id in self.active_sessions:
                session_id = self.active_sessions[chat.id]['session_id']
            
            records = await self.db.get_current_session_records(chat.id, session_id)
            
            if not records:
                await update.message.reply_text("📋 账单为空 - 当前没有记账记录。")
                return
            
            # 格式化账单
            group_info['operator_username'] = user.username or user.first_name
            report = MessageFormatter.format_accounting_report(
                records, group_info, group_info['accounting_mode']
            )
            
            # 创建查看账单按钮
            from config import Config
            bill_url = f"{Config.WEB_SERVER_URL}/bill/{chat.id}"
            if session_id:
                bill_url += f"?session_id={session_id}"
            
            keyboard = [
                [InlineKeyboardButton("🌐 查看详细账单", url=bill_url)]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(report, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"生成账单失败: {e}")
            await update.message.reply_text("❌ 系统错误 - 生成账单失败，请稍后重试。")
    
    async def report_template_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """报备模板命令"""
        if update.effective_chat.type == 'private':
            return
        
        await update.message.reply_text(TextTemplates.REPORT_TEMPLATE)
    
    async def all_reports_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """查看所有报备命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.can_manage_reports(user.id, group_info):
            await update.message.reply_text("🚫 权限不足 - 您没有权限查看报备。")
            return
        
        try:
            # 获取群组报备统计
            completed_reports = await self.db.get_group_reports(chat.id, 'COMPLETED')
            pending_reports = await self.db.get_group_reports(chat.id, 'PENDING')
            confirmed_reports = await self.db.get_group_reports(chat.id, 'CONFIRMED')
            
            # 计算统计数据
            completed_count = len(completed_reports)
            completed_amount = sum(r['amount'] for r in completed_reports)
            
            pending_count = len(pending_reports) + len(confirmed_reports)
            pending_amount = sum(r['amount'] for r in pending_reports + confirmed_reports)
            
            message = f"📊 群组报备统计\n\n"
            message += f"✅ 已完成：{completed_count} 单   💰 已结算：{completed_amount:.2f} U\n"
            message += f"⏳ 进行中：{pending_count} 单   💎 待结算：{pending_amount:.2f} U\n\n"
            
            # 显示进行中的报备
            active_reports = pending_reports + confirmed_reports
            if active_reports:
                message += "📋 待处理订单：\n"
                for report in active_reports[:10]:  # 最多显示10个
                    message += f"🔸 单号 {report['report_id']}   💰 {report['amount']} {report['currency']}\n"
            
            # 添加操作按钮
            if active_reports:
                keyboard = KeyboardBuilder.build_group_reports_keyboard(active_reports)
                await update.message.reply_text(message, reply_markup=keyboard)
            else:
                await update.message.reply_text(message)
                
        except Exception as e:
            logger.error(f"获取群组报备失败: {e}")
            await update.message.reply_text("❌ 系统错误 - 获取报备信息失败，请稍后重试。")
    
    async def handle_accounting_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理记账输入"""
        chat = update.effective_chat
        user = update.effective_user
        text = update.message.text
        
        if chat.type == 'private':
            return
        
        # 检查是否是记账命令
        command_data = InputValidator.parse_accounting_command(text)
        if not command_data:
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("🚫 权限不足 - 您没有权限进行记账操作。")
            return
        
        # 检查是否有活跃会话
        if chat.id not in self.active_sessions or not self.active_sessions[chat.id]['is_active']:
            await update.message.reply_text("⚠️ 会话未启动 - 请先使用 开始记账 命令启动记账会话。")
            return
        
        try:
            session_id = self.active_sessions[chat.id]['session_id']
            
            # 确定汇率
            exchange_rate = command_data.get('exchange_rate')
            if exchange_rate is None:
                exchange_rate = group_info['exchange_rate']
            
            # 确定币种
            currency = command_data.get('currency', 'USDT')
            
            # 记录到数据库
            await self.db.add_accounting_record(
                group_id=chat.id,
                user_id=user.id,
                record_type=command_data['type'],
                amount=command_data['amount'],
                exchange_rate=exchange_rate,
                currency=currency,
                description=f"来自 @{user.username or user.first_name}",
                session_id=session_id
            )
            
            # 获取更新后的记录并格式化账单
            records = await self.db.get_current_session_records(chat.id, session_id)
            
            # 设置操作员信息
            group_info['operator_username'] = user.username or user.first_name
            
            # 格式化账单报告
            report = MessageFormatter.format_accounting_report(
                records, group_info, group_info['accounting_mode']
            )
            
            await update.message.reply_text(report)
            
            # 记录操作日志
            await self.db.log_operation(
                user_id=user.id,
                group_id=chat.id,
                operation_type=f'accounting_{command_data["type"]}',
                operation_data=command_data
            )
            
        except Exception as e:
            logger.error(f"记账操作失败: {e}")
            await update.message.reply_text("❌ 系统错误 - 记账失败，请稍后重试。")
    
    async def handle_undo_commands(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理撤回命令"""
        chat = update.effective_chat
        user = update.effective_user
        text = update.message.text
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        # 确定撤回类型
        if "撤回入款" in text or "撤回上分" in text:
            record_type = 'deposit'
            operation_name = "入款" if group_info['accounting_mode'] != 'GAME' else "上分"
        elif "撤回下发" in text or "撤回下分" in text:
            record_type = 'withdraw'
            operation_name = "下发" if group_info['accounting_mode'] != 'GAME' else "下分"
        else:
            return
        
        try:
            session_id = None
            if chat.id in self.active_sessions:
                session_id = self.active_sessions[chat.id]['session_id']
            
            success = await self.db.delete_last_record(chat.id, record_type, session_id)
            
            if success:
                await update.message.reply_text(
                    f"✅ 已撤回最后一笔{operation_name}记录\n"
                    f"操作员：@{user.username or user.first_name}"
                )
            else:
                await update.message.reply_text(f"⚠️ 没有找到可撤回的{operation_name}记录。")
                
        except Exception as e:
            logger.error(f"撤回操作失败: {e}")
            await update.message.reply_text("⚠️ 撤回失败，请稍后重试。")
    
    async def handle_report_submission(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理报备提交"""
        chat = update.effective_chat
        user = update.effective_user
        text = update.message.text
        
        if chat.type == 'private':
            return
        
        # 解析报备模板
        report_data = InputValidator.parse_report_template(text)
        if not report_data:
            return
        
        try:
            # 生成报备编号
            report_id = IDGenerator.generate_report_id()
            
            # 获取群组信息
            group_info = await self.db.get_group(chat.id)
            if not group_info:
                await update.message.reply_text("⚠️ 群组信息不存在，请重新添加机器人。")
                return
            
            # 创建报备
            success = await self.db.create_report(
                report_id=report_id,
                group_id=chat.id,
                user_id=user.id,
                amount=report_data['amount'],
                content=report_data['content'],
                rules=report_data['rules'],
                trader_id=report_data['trader_id'],
                manager_username=user.username or user.first_name
            )
            
            if not success:
                await update.message.reply_text("⚠️ 报备编号重复，请稍后重试。")
                return
            
            # 格式化报备详情
            report = await self.db.get_report(report_id)
            message = MessageFormatter.format_report_details(report, chat.title or "Unknown Group")
            
            # 创建确认按钮
            is_manager = PermissionChecker.can_manage_reports(user.id, group_info)
            keyboard = KeyboardBuilder.build_report_confirm_keyboard(
                report_id, report_data['trader_id'], is_manager
            )
            
            await update.message.reply_text(message, reply_markup=keyboard)
            
            # 记录操作日志
            await self.db.log_operation(
                user_id=user.id,
                group_id=chat.id,
                operation_type='create_report',
                operation_data={'report_id': report_id, 'amount': report_data['amount']}
            )
            
        except Exception as e:
            logger.error(f"创建报备失败: {e}")
            await update.message.reply_text("⚠️ 创建报备失败，请稍后重试。")
    
    async def handle_callback_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理群组回调查询"""
        query = update.callback_query
        await query.answer()
        
        data = query.data
        user_id = update.effective_user.id
        chat_id = update.effective_chat.id
        
        if data.startswith("mode_"):
            await self._handle_mode_selection(query, context, data, chat_id, user_id)
        elif data.startswith("confirm_report_"):
            await self._handle_report_confirmation(query, context, data, user_id)
        elif data.startswith("cancel_report_"):
            await self._handle_report_cancellation(query, context, data, user_id)
        elif data.startswith("complete_report_"):
            await self._handle_report_completion(query, context, data, user_id)
        elif data.startswith("view_report_"):
            await self._handle_view_report(query, context, data)
    
    async def _handle_mode_selection(self, query, context, data, chat_id, user_id):
        """处理模式选择"""
        mode = data.replace("mode_", "")
        
        # 检查权限
        group_info = await self.db.get_group(chat_id)
        if not group_info or not PermissionChecker.is_operator(user_id, group_info):
            await query.edit_message_text("⚠️ 您没有权限更改记账模式。")
            return
        
        try:
            await self.db.update_group_mode(chat_id, mode)
            mode_name = Config.ACCOUNTING_MODES.get(mode, mode)
            
            await query.edit_message_text(
                f"✅ 记账模式已切换为：{mode_name}\n\n"
                f"现在可以使用 [开始记账] 命令开始记账。"
            )
            
        except Exception as e:
            logger.error(f"更新记账模式失败: {e}")
            await query.edit_message_text("⚠️ 更新模式失败，请稍后重试。")
    
    async def _handle_report_confirmation(self, query, context, data, user_id):
        """处理报备确认"""
        parts = data.split("_")
        if len(parts) < 4:
            return
        
        report_id = parts[2]
        trader_id = int(parts[3])
        
        # 只有做单人可以确认
        if user_id != trader_id:
            await query.answer("⚠️ 只有做单人可以确认订单", show_alert=True)
            return
        
        try:
            await self.db.update_report_status(report_id, 'CONFIRMED', 'confirmed_at')
            await query.edit_message_text(
                f"✅ 报备订单 {report_id} 已确认\n\n"
                f"等待管理员结算..."
            )
            
        except Exception as e:
            logger.error(f"确认报备失败: {e}")
            await query.answer("⚠️ 确认失败，请稍后重试", show_alert=True)
    
    async def _handle_report_cancellation(self, query, context, data, user_id):
        """处理报备撤销"""
        report_id = data.replace("cancel_report_", "")
        chat_id = query.message.chat.id
        
        # 检查权限
        group_info = await self.db.get_group(chat_id)
        if not group_info or not PermissionChecker.can_manage_reports(user_id, group_info):
            await query.answer("⚠️ 您没有权限撤销报备", show_alert=True)
            return
        
        try:
            await self.db.update_report_status(report_id, 'CANCELLED')
            await query.edit_message_text(
                f"❌ 报备订单 {report_id} 已撤销\n\n"
                f"撤销人：@{query.from_user.username or query.from_user.first_name}"
            )
            
        except Exception as e:
            logger.error(f"撤销报备失败: {e}")
            await query.answer("⚠️ 撤销失败，请稍后重试", show_alert=True)
    
    async def _handle_report_completion(self, query, context, data, user_id):
        """处理报备完成"""
        report_id = data.replace("complete_report_", "")
        chat_id = query.message.chat.id
        
        # 检查权限
        group_info = await self.db.get_group(chat_id)
        if not group_info or not PermissionChecker.can_manage_reports(user_id, group_info):
            await query.answer("⚠️ 您没有权限结算报备", show_alert=True)
            return
        
        try:
            await self.db.update_report_status(report_id, 'COMPLETED', 'completed_at')
            await query.edit_message_text(
                f"✅ 报备订单 {report_id} 已结算完成\n\n"
                f"结算人：@{query.from_user.username or query.from_user.first_name}"
            )
            
        except Exception as e:
            logger.error(f"结算报备失败: {e}")
            await query.answer("⚠️ 结算失败，请稍后重试", show_alert=True)
    
    async def _handle_view_report(self, query, context, data):
        """处理查看报备详情"""
        report_id = data.replace("view_report_", "")
        
        try:
            report = await self.db.get_report(report_id)
            if not report:
                await query.answer("⚠️ 报备不存在", show_alert=True)
                return
            
            message = MessageFormatter.format_report_details(report)
            
            # 添加操作按钮
            keyboard = [[
                InlineKeyboardButton("结算订单", callback_data=f"complete_report_{report_id}")
            ]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(message, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"查看报备详情失败: {e}")
            await query.answer("⚠️ 获取详情失败，请稍后重试", show_alert=True)
    

    async def calculator_enable_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """开启计算器命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        # 开启计算器
        success = await self.db.set_calculator_status(chat.id, True)
        if success:
            await update.message.reply_text(
                "🧮 计算器已开启！\n\n"
                "📝 使用方式：\n"
                "• 直接输入数学表达式进行计算\n"
                "• 支持：加(+)、减(-)、乘(*)、除(/)\n"
                "• 示例：100+10、190-50、100*3、100/4\n\n"
                "💡 使用 [关闭计算器] 可以关闭功能"
            )
        else:
            await update.message.reply_text("❌ 开启计算器失败，请稍后重试。")
    
    async def calculator_disable_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """关闭计算器命令"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        # 关闭计算器
        success = await self.db.set_calculator_status(chat.id, False)
        if success:
            await update.message.reply_text("🔒 计算器已关闭")
        else:
            await update.message.reply_text("❌ 关闭计算器失败，请稍后重试。")
    
    async def handle_calculator_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理计算器输入"""
        chat = update.effective_chat
        text = update.message.text.strip()
        
        if chat.type == 'private':
            return
        
        # 检查计算器是否开启
        calculator_enabled = await self.db.get_calculator_status(chat.id)
        if not calculator_enabled:
            return
        
        # 验证是否为数学表达式
        import re
        # 匹配基本的数学表达式：数字、小数点、运算符、括号和空格
        math_pattern = r'^[\d\+\-\*\/\(\)\.\s]+$'
        if not re.match(math_pattern, text):
            return
        
        # 检查是否包含运算符
        if not any(op in text for op in ['+', '-', '*', '/']):
            return
        
        try:
            # 安全计算：只允许基本的数学运算
            # 移除所有空格
            expression = text.replace(' ', '')
            
            # 验证表达式安全性
            if not self._is_safe_expression(expression):
                return
            
            # 计算结果
            result = eval(expression)
            
            # 格式化结果
            if isinstance(result, float):
                if result.is_integer():
                    result_str = str(int(result))
                else:
                    result_str = f"{result:.6f}".rstrip('0').rstrip('.')
            else:
                result_str = str(result)
            
            # 回复计算结果
            await update.message.reply_text(
                f"🧮 计算结果：\n\n"
                f"📝 {text} = {result_str}",
                reply_to_message_id=update.message.message_id
            )
            
        except ZeroDivisionError:
            await update.message.reply_text(
                "⚠️ 除零错误：不能除以零",
                reply_to_message_id=update.message.message_id
            )
        except Exception as e:
            await update.message.reply_text(
                "❌ 计算错误：表达式格式不正确",
                reply_to_message_id=update.message.message_id
            )
    
    async def handle_exchange_rate_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理汇率转换查询 (z100 或 100u 格式，支持多币种)"""
        chat = update.effective_chat
        text = update.message.text.strip()
        
        if chat.type == 'private':
            return
        
        # 扩展匹配模式支持更多币种
        import re
        
        # 人民币转各种币种
        cny_patterns = {
            'USDT': r'^[zZ](\d+(?:\.\d+)?)$',  # z100 -> CNY to USDT
            'BTC': r'^[bB](\d+(?:\.\d+)?)$',   # b100 -> CNY to BTC  
            'ETH': r'^[eE](\d+(?:\.\d+)?)$',   # e100 -> CNY to ETH
            'BNB': r'^[nN](\d+(?:\.\d+)?)$',   # n100 -> CNY to BNB
        }
        
        # 各种币种转人民币
        crypto_patterns = {
            'USDT': r'^(\d+(?:\.\d+)?)[uU]$',  # 100u -> USDT to CNY
            'BTC': r'^(\d+(?:\.\d+)?)[bB]c$',  # 1bc -> BTC to CNY
            'ETH': r'^(\d+(?:\.\d+)?)[eE]h$',  # 1eh -> ETH to CNY
            'BNB': r'^(\d+(?:\.\d+)?)[nN]b$',  # 1nb -> BNB to CNY
        }
        
        conversion_found = False
        conversion_type = None
        amount = 0
        target_symbol = None
        
        # 检查人民币转币种格式
        for symbol, pattern in cny_patterns.items():
            match = re.match(pattern, text)
            if match:
                amount = float(match.group(1))
                conversion_type = "CNY_TO_CRYPTO"
                target_symbol = symbol
                conversion_found = True
                break
        
        # 检查币种转人民币格式
        if not conversion_found:
            for symbol, pattern in crypto_patterns.items():
                match = re.match(pattern, text)
                if match:
                    amount = float(match.group(1))
                    conversion_type = "CRYPTO_TO_CNY"
                    target_symbol = symbol
                    conversion_found = True
                    break
        
        if not conversion_found:
            return
        
        try:
            # 获取综合汇率数据
            comprehensive_rates = await exchange_rate_api.get_comprehensive_rates()
            if not comprehensive_rates or not comprehensive_rates.get("coins"):
                await update.message.reply_text(
                    "⚠️ 暂时无法获取汇率信息，请稍后重试。",
                    reply_to_message_id=update.message.message_id
                )
                return
            
            coins = comprehensive_rates["coins"]
            if target_symbol not in coins:
                await update.message.reply_text(
                    f"⚠️ 暂不支持 {target_symbol} 汇率查询。",
                    reply_to_message_id=update.message.message_id
                )
                return
            
            coin_data = coins[target_symbol]
            cny_price = coin_data.get("cny_price", 0)
            if cny_price <= 0:
                await update.message.reply_text(
                    f"⚠️ 无法获取 {target_symbol} 价格信息。",
                    reply_to_message_id=update.message.message_id
                )
                return
            
            source = comprehensive_rates["source"]
            
            # 币种图标
            icons = {
                'BTC': '₿', 'ETH': '🔷', 'USDT': '💵', 'BNB': '🟡',
                'XRP': '🌊', 'SOL': '☀️', 'ADA': '🔵', 'DOGE': '🐕',
                'TRX': '⚡', 'MATIC': '🟣'
            }
            icon = icons.get(target_symbol, '🪙')
            
            if conversion_type == "CNY_TO_CRYPTO":
                # 人民币转币种
                crypto_result = amount / cny_price
                message = f"💱 汇率转换\n\n"
                message += f"🇨🇳 {amount:,.2f} 人民币\n"
                
                if target_symbol == 'BTC':
                    message += f"{icon} ≈ {crypto_result:.8f} {target_symbol}\n\n"
                elif target_symbol == 'USDT':
                    message += f"{icon} ≈ {crypto_result:.4f} {target_symbol}\n\n"
                else:
                    message += f"{icon} ≈ {crypto_result:.6f} {target_symbol}\n\n"
                
                message += f"📊 当前汇率: 1 {target_symbol} = ¥{cny_price:,.4f}\n"
                message += f"📡 数据来源: {source}"
                
            else:
                # 币种转人民币
                cny_result = amount * cny_price
                message = f"💱 汇率转换\n\n"
                
                if target_symbol == 'BTC':
                    message += f"{icon} {amount:.8f} {target_symbol}\n"
                elif target_symbol == 'USDT':
                    message += f"{icon} {amount:.4f} {target_symbol}\n"
                else:
                    message += f"{icon} {amount:.6f} {target_symbol}\n"
                
                message += f"🇨🇳 ≈ {cny_result:,.2f} 人民币\n\n"
                message += f"📊 当前汇率: 1 {target_symbol} = ¥{cny_price:,.4f}\n"
                message += f"📡 数据来源: {source}"
            
            # 添加P2P价格信息（如果有）
            p2p_buy = coin_data.get('p2p_buy', 0)
            p2p_sell = coin_data.get('p2p_sell', 0)
            if p2p_buy > 0 and p2p_sell > 0:
                message += f"\n\n🔄 P2P价格:"
                message += f"\n📈 买入: ¥{p2p_buy:.4f}"
                message += f"\n📉 卖出: ¥{p2p_sell:.4f}"
                spread_pct = ((p2p_sell - p2p_buy) / p2p_buy) * 100
                message += f"\n📊 差价: {spread_pct:.2f}%"
            
            await update.message.reply_text(
                message,
                reply_to_message_id=update.message.message_id
            )
            
            logger.info(f"群组 {chat.id} 汇率转换查询: {text} -> {conversion_type} {target_symbol}")
            
        except ValueError:
            await update.message.reply_text(
                "⚠️ 数字格式不正确，请使用正确的格式\n\n" +
                "支持格式:\n" +
                "• z100 (人民币转USDT)\n" +
                "• 100u (USDT转人民币)\n" +
                "• b100 (人民币转BTC)\n" +
                "• 1bc (BTC转人民币)\n" +
                "• e100 (人民币转ETH)\n" +
                "• 1eh (ETH转人民币)",
                reply_to_message_id=update.message.message_id
            )
        except Exception as e:
            logger.error(f"汇率转换查询失败: {e}")
            await update.message.reply_text(
                "⚠️ 查询失败，请稍后重试。",
                reply_to_message_id=update.message.message_id
            )
    
    def _is_safe_expression(self, expression: str) -> bool:
        """检查表达式是否安全"""
        # 只允许数字、小数点和基本运算符
        import re
        
        # 检查是否只包含安全字符
        safe_pattern = r'^[\d\+\-\*\/\(\)\.]+$'
        if not re.match(safe_pattern, expression):
            return False
        
        # 检查是否有连续的运算符
        if re.search(r'[\+\-\*\/]{2,}', expression):
            return False
        
        # 检查括号是否匹配
        if expression.count('(') != expression.count(')'):
            return False
        
        # 检查是否以运算符开头或结尾（除了负号）
        if re.match(r'^[\+\*\/]', expression) or re.search(r'[\+\-\*\/]$', expression):
            return False
        
        return True 
    
    async def toggle_address_query_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """开启/关闭波场地址查询功能"""
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查权限
        group_info = await self.db.get_group(chat.id)
        if not group_info or not PermissionChecker.is_operator(user.id, group_info):
            await update.message.reply_text("⚠️ 您没有权限执行此操作。")
            return
        
        # 解析命令
        text = update.message.text.strip()
        if text in ["开启波场", "[开启波场]"]:
            enabled = True
            action = "开启"
        elif text in ["关闭波场", "[关闭波场]"]:
            enabled = False
            action = "关闭"
        else:
            await update.message.reply_text(
                "⚠️ 命令格式错误。请使用：\n"
                "• 开启波场 - 开启地址查询功能\n"
                "• 关闭波场 - 关闭地址查询功能"
            )
            return
        
        # 更新数据库
        success = await self.db.set_address_query_status(chat.id, enabled)
        
        if success:
            status_text = "🟢 已开启" if enabled else "🔴 已关闭"
            await update.message.reply_text(
                f"✅ {action}成功！\n\n"
                f"📍 地址查询状态：{status_text}\n"
                f"👤 操作员：@{user.username or user.first_name}\n"
                f"⏰ 时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
            
            logger.info(f"群组 {chat.id} 地址查询功能已{action}，操作员: {user.id}")
        else:
            await update.message.reply_text("❌ 操作失败，请稍后重试。")
    
    async def handle_address_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理地址查询消息"""
        from api_clients import blockchain_api
        from utils import detect_address_type, safe_send_message
        
        chat = update.effective_chat
        user = update.effective_user
        
        if chat.type == 'private':
            return
        
        # 检查群组是否开启地址查询功能
        is_enabled = await self.db.get_address_query_status(chat.id)
        if not is_enabled:
            return  # 静默返回，不提示
        
        # 检测地址
        text = update.message.text
        chain_type, address = detect_address_type(text)
        
        if not chain_type or not address:
            return  # 不是地址，忽略
        
        # 发送查询中的消息
        query_msg = None
        try:
            query_msg = await safe_send_message(
                context,
                chat.id,
                "🔍 检测到地址，正在查询...",
                reply_to_message_id=update.message.message_id
            )
        except:
            pass
        
        try:
            # 查询地址信息
            result = await blockchain_api.query_address(address, chain_type)
            
            if result:
                # 检查是否有错误信息
                if 'error' in result:
                    error_message = f"⚠️ {chain_icons.get(chain_type, '🔗')} 查询失败\n\n"
                    error_message += f"🔍 地址：`{address[:10]}...{address[-10:]}`\n"
                    error_message += f"❌ 错误：{result['error']}\n"
                    error_message += f"💡 建议：检查地址格式或稍后重试"
                    
                    if query_msg:
                        try:
                            await context.bot.delete_message(chat.id, query_msg.message_id)
                        except:
                            pass
                    
                    await safe_send_message(
                        context,
                        chat.id,
                        error_message,
                        reply_to_message_id=update.message.message_id,
                        parse_mode='Markdown'
                    )
                    return
                
                # 格式化回复消息
                chain_icons = {
                    'TRON': '⚡',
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
                
                # 根据不同链类型获取余额和符号
                if chain_type == 'TRON':
                    balance = result.get('trx_balance', 0)
                    symbol = 'TRX'
                    # 如果有USDT代币，优先显示USDT
                    tokens = result.get('tokens', {})
                    if 'USDT' in tokens and tokens['USDT'] > 0:
                        balance = tokens['USDT']
                        symbol = 'USDT'
                        
                    # 显示多个代币
                    token_info = ""
                    if tokens:
                        major_tokens = ['USDT', 'USDC', 'BTT', 'WIN']
                        for token_symbol, token_balance in tokens.items():
                            if token_symbol in major_tokens and token_balance > 0:
                                if token_balance >= 1:
                                    token_info += f"💰 {token_symbol}: {token_balance:.4f}\n"
                                else:
                                    token_info += f"💰 {token_symbol}: {token_balance:.8f}\n"
                else:
                    balance = result.get('balance', 0)
                    symbol = result.get('symbol', 'TOKEN')
                    token_info = ""
                
                # 格式化余额显示
                if balance >= 1000000:
                    balance_str = f"{balance/1000000:.2f}M"
                elif balance >= 1000:
                    balance_str = f"{balance/1000:.2f}K"
                elif balance >= 1:
                    balance_str = f"{balance:.4f}"
                else:
                    balance_str = f"{balance:.8f}"
                
                # 构建回复消息
                reply_message = f"{icon} {chain_type} 地址查询结果\n\n"
                
                if symbol == 'USDT' and balance > 0:
                    reply_message += f"💵 USDT：{balance_str}\n"
                elif symbol == 'TRX':
                    reply_message += f"⚡ TRX：{balance_str}\n"
                else:
                    reply_message += f"💰 余额：{balance_str} {symbol}\n"
                
                # 添加其他代币信息
                if token_info:
                    reply_message += token_info
                
                reply_message += f"\n📍 地址：`{address[:10]}...{address[-10:]}`\n"
                reply_message += f"⏰ 查询时间：{datetime.now().strftime('%H:%M:%S')}\n"
                reply_message += f"👤 查询者：@{user.username or user.first_name}"
                
                # 删除查询中的消息并发送结果
                if query_msg:
                    try:
                        await context.bot.delete_message(chat.id, query_msg.message_id)
                    except:
                        pass

                await safe_send_message(
                    context,
                    chat.id,
                    reply_message,
                    reply_to_message_id=update.message.message_id,
                    parse_mode='Markdown'
                )
                
                logger.info(f"群组 {chat.id} 地址查询: {chain_type} - {address[:10]}...{address[-10:]} by {user.id}")
                
            else:
                # 删除查询中的消息
                if query_msg:
                    try:
                        await context.bot.delete_message(chat.id, query_msg.message_id)
                    except:
                        pass
                
                await safe_send_message(
                    context,
                    chat.id,
                    f"⚠️ 查询失败，请检查地址格式或稍后重试。",
                    reply_to_message_id=update.message.message_id
                )
                
        except Exception as e:
            logger.error(f"地址查询处理失败: {e}")
            
            # 删除查询中的消息
            if query_msg:
                try:
                    await context.bot.delete_message(chat.id, query_msg.message_id)
                except:
                    pass
            
            await safe_send_message(
                context,
                chat.id,
                f"❌ 查询出错，请稍后重试。",
                reply_to_message_id=update.message.message_id
            ) 
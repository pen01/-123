import asyncio
import aiosqlite
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
import logging
from config import Config

logger = logging.getLogger(__name__)

class Database:
    def __init__(self, db_path: str = "accounting_bot.db"):
        self.db_path = db_path
        self._lock = asyncio.Lock()
    
    async def init_db(self):
        """初始化数据库表"""
        async with aiosqlite.connect(self.db_path) as db:
            # 用户表
            await db.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    language_code TEXT DEFAULT 'zh',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 群组表
            await db.execute('''
                CREATE TABLE IF NOT EXISTS groups (
                    group_id INTEGER PRIMARY KEY,
                    group_name TEXT,
                    group_type TEXT,
                    super_admin_id INTEGER,
                    operators TEXT DEFAULT '[]',
                    accounting_mode TEXT DEFAULT 'GENERAL',
                    exchange_rate REAL DEFAULT 7.0,
                    fee_rate REAL DEFAULT 0.0,
                    calculator_enabled BOOLEAN DEFAULT 0,
                    is_active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 账单表
            await db.execute('''
                CREATE TABLE IF NOT EXISTS accounting_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id INTEGER,
                    user_id INTEGER,
                    record_type TEXT, -- 'deposit', 'withdraw', 'correction'
                    amount REAL,
                    exchange_rate REAL,
                    currency TEXT DEFAULT 'USDT',
                    description TEXT,
                    session_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (group_id) REFERENCES groups (group_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # 报备表
            await db.execute('''
                CREATE TABLE IF NOT EXISTS reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    report_id TEXT UNIQUE,
                    group_id INTEGER,
                    user_id INTEGER,
                    amount REAL,
                    currency TEXT DEFAULT 'USD',
                    content TEXT,
                    rules TEXT,
                    trader_id INTEGER,
                    manager_username TEXT,
                    status TEXT DEFAULT 'PENDING', -- 'PENDING', 'CONFIRMED', 'COMPLETED', 'CANCELLED'
                    confirmed_at TIMESTAMP,
                    completed_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (group_id) REFERENCES groups (group_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # 地址监控表
            await db.execute('''
                CREATE TABLE IF NOT EXISTS monitored_addresses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    chain_type TEXT,
                    address TEXT,
                    alias TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    last_balance REAL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # 操作日志表
            await db.execute('''
                CREATE TABLE IF NOT EXISTS operation_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    group_id INTEGER,
                    operation_type TEXT,
                    operation_data TEXT,
                    ip_address TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (group_id) REFERENCES groups (group_id)
                )
            ''')
            
            await db.commit()
            
            # 数据库迁移：检查并添加 calculator_enabled 字段
            try:
                await db.execute('SELECT calculator_enabled FROM groups LIMIT 1')
            except Exception:
                logger.info("添加 calculator_enabled 字段到 groups 表")
                await db.execute('ALTER TABLE groups ADD COLUMN calculator_enabled BOOLEAN DEFAULT 0')
                await db.commit()
            
            # 数据库迁移：检查并添加 address_query_enabled 字段
            try:
                await db.execute('SELECT address_query_enabled FROM groups LIMIT 1')
            except Exception:
                logger.info("添加 address_query_enabled 字段到 groups 表")
                await db.execute('ALTER TABLE groups ADD COLUMN address_query_enabled BOOLEAN DEFAULT 0')
                await db.commit()
            
            logger.info("数据库初始化完成")
    
    async def add_user(self, user_id: int, username: str = None, first_name: str = None, 
                      last_name: str = None, language_code: str = 'zh'):
        """添加或更新用户"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    INSERT OR REPLACE INTO users 
                    (user_id, username, first_name, last_name, language_code, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (user_id, username, first_name, last_name, language_code, datetime.now()))
                await db.commit()
    
    async def get_user(self, user_id: int) -> Optional[Dict]:
        """获取用户信息"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('SELECT * FROM users WHERE user_id = ?', (user_id,)) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None
    
    async def add_group(self, group_id: int, group_name: str, group_type: str, 
                       super_admin_id: int):
        """添加群组"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    INSERT OR REPLACE INTO groups 
                    (group_id, group_name, group_type, super_admin_id, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                ''', (group_id, group_name, group_type, super_admin_id, datetime.now()))
                await db.commit()
    
    async def get_group(self, group_id: int) -> Optional[Dict]:
        """获取群组信息"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('SELECT * FROM groups WHERE group_id = ?', (group_id,)) as cursor:
                row = await cursor.fetchone()
                if row:
                    group_data = dict(row)
                    group_data['operators'] = json.loads(group_data['operators'])
                    return group_data
                return None
    
    async def update_group_operators(self, group_id: int, operators: List[int]):
        """更新群组操作员列表"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    UPDATE groups SET operators = ?, updated_at = ? WHERE group_id = ?
                ''', (json.dumps(operators), datetime.now(), group_id))
                await db.commit()
    
    async def update_group_mode(self, group_id: int, mode: str):
        """更新群组记账模式"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    UPDATE groups SET accounting_mode = ?, updated_at = ? WHERE group_id = ?
                ''', (mode, datetime.now(), group_id))
                await db.commit()
    
    async def update_group_exchange_rate(self, group_id: int, rate: float):
        """更新群组汇率"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    UPDATE groups SET exchange_rate = ?, updated_at = ? WHERE group_id = ?
                ''', (rate, datetime.now(), group_id))
                await db.commit()
    
    async def add_accounting_record(self, group_id: int, user_id: int, record_type: str,
                                   amount: float, exchange_rate: float, currency: str = 'USDT',
                                   description: str = '', session_id: str = ''):
        """添加记账记录"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    INSERT INTO accounting_records 
                    (group_id, user_id, record_type, amount, exchange_rate, currency, description, session_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (group_id, user_id, record_type, amount, exchange_rate, currency, description, session_id))
                await db.commit()
    
    async def get_current_session_records(self, group_id: int, session_id: str = None) -> List[Dict]:
        """获取当前会话的记账记录"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if session_id:
                query = '''
                    SELECT ar.*, u.username, u.first_name 
                    FROM accounting_records ar 
                    LEFT JOIN users u ON ar.user_id = u.user_id 
                    WHERE ar.group_id = ? AND ar.session_id = ? 
                    ORDER BY ar.created_at DESC
                '''
                params = (group_id, session_id)
            else:
                # 获取今天的记录（如果没有session_id，默认获取今天的记录）
                today = datetime.now().strftime('%Y-%m-%d')
                query = '''
                    SELECT ar.*, u.username, u.first_name 
                    FROM accounting_records ar 
                    LEFT JOIN users u ON ar.user_id = u.user_id 
                    WHERE ar.group_id = ? AND DATE(ar.created_at) = ? 
                    ORDER BY ar.created_at DESC
                '''
                params = (group_id, today)
            
            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]
    
    async def delete_last_record(self, group_id: int, record_type: str, session_id: str = None) -> bool:
        """删除最后一条指定类型的记录"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                if session_id:
                    query = '''
                        DELETE FROM accounting_records 
                        WHERE id = (
                            SELECT id FROM accounting_records 
                            WHERE group_id = ? AND record_type = ? AND session_id = ?
                            ORDER BY created_at DESC LIMIT 1
                        )
                    '''
                    params = (group_id, record_type, session_id)
                else:
                    query = '''
                        DELETE FROM accounting_records 
                        WHERE id = (
                            SELECT id FROM accounting_records 
                            WHERE group_id = ? AND record_type = ?
                            ORDER BY created_at DESC LIMIT 1
                        )
                    '''
                    params = (group_id, record_type)
                
                cursor = await db.execute(query, params)
                await db.commit()
                return cursor.rowcount > 0
    
    async def clear_session_records(self, group_id: int, session_id: str):
        """清空会话记录"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    DELETE FROM accounting_records WHERE group_id = ? AND session_id = ?
                ''', (group_id, session_id))
                await db.commit()
    
    async def clear_all_group_records(self, group_id: int):
        """清空群组的所有账单记录"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    DELETE FROM accounting_records WHERE group_id = ?
                ''', (group_id,))
                await db.commit()
    
    async def create_report(self, report_id: str, group_id: int, user_id: int, amount: float,
                           content: str, rules: str, trader_id: int, manager_username: str,
                           currency: str = 'USD') -> bool:
        """创建报备"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                try:
                    await db.execute('''
                        INSERT INTO reports 
                        (report_id, group_id, user_id, amount, currency, content, rules, trader_id, manager_username)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (report_id, group_id, user_id, amount, currency, content, rules, trader_id, manager_username))
                    await db.commit()
                    return True
                except aiosqlite.IntegrityError:
                    return False
    
    async def get_report(self, report_id: str) -> Optional[Dict]:
        """获取报备详情"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('SELECT * FROM reports WHERE report_id = ?', (report_id,)) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None
    
    async def update_report_status(self, report_id: str, status: str, timestamp_field: str = None):
        """更新报备状态"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                if timestamp_field:
                    await db.execute(f'''
                        UPDATE reports 
                        SET status = ?, {timestamp_field} = ?, updated_at = ? 
                        WHERE report_id = ?
                    ''', (status, datetime.now(), datetime.now(), report_id))
                else:
                    await db.execute('''
                        UPDATE reports SET status = ?, updated_at = ? WHERE report_id = ?
                    ''', (status, datetime.now(), report_id))
                await db.commit()
    
    async def get_user_reports(self, user_id: int) -> Dict:
        """获取用户报备统计"""
        async with aiosqlite.connect(self.db_path) as db:
            # 获取已完成的报备
            async with db.execute('''
                SELECT COUNT(*) as count, COALESCE(SUM(amount), 0) as total_amount 
                FROM reports WHERE trader_id = ? AND status = 'COMPLETED'
            ''', (user_id,)) as cursor:
                completed = await cursor.fetchone()
            
            # 获取进行中的报备
            async with db.execute('''
                SELECT COUNT(*) as count, COALESCE(SUM(amount), 0) as total_amount 
                FROM reports WHERE trader_id = ? AND status IN ('PENDING', 'CONFIRMED')
            ''', (user_id,)) as cursor:
                pending = await cursor.fetchone()
            
            # 获取最新的报备编号
            async with db.execute('''
                SELECT report_id FROM reports WHERE trader_id = ? 
                ORDER BY created_at DESC LIMIT 1
            ''', (user_id,)) as cursor:
                latest = await cursor.fetchone()
            
            return {
                'completed_count': completed[0],
                'completed_amount': completed[1],
                'pending_count': pending[0],
                'pending_amount': pending[1],
                'latest_report_id': latest[0] if latest else None
            }
    
    async def get_group_reports(self, group_id: int, status: str = None) -> List[Dict]:
        """获取群组报备列表"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if status:
                query = 'SELECT * FROM reports WHERE group_id = ? AND status = ? ORDER BY created_at DESC'
                params = (group_id, status)
            else:
                query = 'SELECT * FROM reports WHERE group_id = ? ORDER BY created_at DESC'
                params = (group_id,)
            
            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]
    
    async def add_monitored_address(self, user_id: int, chain_type: str, address: str, alias: str = ''):
        """添加监控地址"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    INSERT INTO monitored_addresses (user_id, chain_type, address, alias)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, chain_type, address, alias))
                await db.commit()
    
    async def get_user_addresses(self, user_id: int) -> List[Dict]:
        """获取用户监控地址列表"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('''
                SELECT * FROM monitored_addresses 
                WHERE user_id = ? AND is_active = 1 
                ORDER BY created_at DESC
            ''', (user_id,)) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]
    
    async def remove_monitored_address(self, user_id: int, address_id: int):
        """移除监控地址"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    UPDATE monitored_addresses SET is_active = 0 
                    WHERE id = ? AND user_id = ?
                ''', (address_id, user_id))
                await db.commit()
    
    async def log_operation(self, user_id: int, group_id: int, operation_type: str, 
                           operation_data: Dict, ip_address: str = ''):
        """记录操作日志"""
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute('''
                    INSERT INTO operation_logs 
                    (user_id, group_id, operation_type, operation_data, ip_address)
                    VALUES (?, ?, ?, ?, ?)
                ''', (user_id, group_id, operation_type, json.dumps(operation_data), ip_address))
                await db.commit()
    
    async def get_operation_logs(self, group_id: int = None, user_id: int = None, 
                                operation_type: str = None, days: int = 7) -> List[Dict]:
        """获取操作日志"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                db.row_factory = aiosqlite.Row
                
                where_conditions = []
                params = []
                
                if group_id:
                    where_conditions.append('group_id = ?')
                    params.append(group_id)
                
                if user_id:
                    where_conditions.append('user_id = ?')
                    params.append(user_id)
                
                if operation_type:
                    where_conditions.append('operation_type = ?')
                    params.append(operation_type)
                
                # 限制查询天数
                where_conditions.append('created_at >= ?')
                params.append(datetime.now() - timedelta(days=days))
                
                where_clause = ' AND '.join(where_conditions) if where_conditions else '1=1'
                
                query = f'''
                    SELECT * FROM operation_logs 
                    WHERE {where_clause} 
                    ORDER BY created_at DESC LIMIT 100
                '''
                
                async with db.execute(query, params) as cursor:
                    rows = await cursor.fetchall()
                    logs = []
                    for row in rows:
                        log_data = dict(row)
                        log_data['operation_data'] = json.loads(log_data['operation_data'])
                        logs.append(log_data)
                    return logs
                    
        except Exception as e:
            logger.error(f"获取操作日志失败: {e}")
            return []
    
    async def set_calculator_status(self, group_id: int, enabled: bool) -> bool:
        """设置群组计算器状态"""
        async with self._lock:
            try:
                async with aiosqlite.connect(self.db_path) as db:
                    await db.execute('''
                        UPDATE groups 
                        SET calculator_enabled = ?, updated_at = CURRENT_TIMESTAMP 
                        WHERE group_id = ?
                    ''', (1 if enabled else 0, group_id))
                    await db.commit()
                    
                    logger.info(f"群组 {group_id} 计算器状态已设置为: {'开启' if enabled else '关闭'}")
                    return True
                    
            except Exception as e:
                logger.error(f"设置计算器状态失败: {e}")
                return False
    
    async def get_calculator_status(self, group_id: int) -> bool:
        """获取群组计算器状态"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute('''
                    SELECT calculator_enabled FROM groups WHERE group_id = ?
                ''', (group_id,)) as cursor:
                    row = await cursor.fetchone()
                    return bool(row[0]) if row else False
                    
        except Exception as e:
            logger.error(f"获取计算器状态失败: {e}")
            return False
    
    async def set_address_query_status(self, group_id: int, enabled: bool) -> bool:
        """设置群组地址查询状态"""
        async with self._lock:
            try:
                async with aiosqlite.connect(self.db_path) as db:
                    await db.execute('''
                        UPDATE groups 
                        SET address_query_enabled = ?, updated_at = CURRENT_TIMESTAMP 
                        WHERE group_id = ?
                    ''', (1 if enabled else 0, group_id))
                    await db.commit()
                    
                    logger.info(f"群组 {group_id} 地址查询状态已设置为: {'开启' if enabled else '关闭'}")
                    return True
                    
            except Exception as e:
                logger.error(f"设置地址查询状态失败: {e}")
                return False
    
    async def get_address_query_status(self, group_id: int) -> bool:
        """获取群组地址查询状态"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute('''
                    SELECT address_query_enabled FROM groups WHERE group_id = ?
                ''', (group_id,)) as cursor:
                    row = await cursor.fetchone()
                    return bool(row[0]) if row else False
                    
        except Exception as e:
            logger.error(f"获取地址查询状态失败: {e}")
            return False 
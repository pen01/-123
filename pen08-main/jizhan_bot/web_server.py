from flask import Flask, render_template, request, jsonify
import asyncio
import sqlite3
import json
from datetime import datetime
from typing import Dict, List, Optional
import logging
from database import Database
from utils import MessageFormatter

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# 数据库实例
db = Database()

@app.route('/')
def index():
    """首页"""
    return render_template('index.html')

@app.route('/bill/<path:group_id>')
def view_bill(group_id):
    """查看账单页面 - 支持负数group_id"""
    # 验证和转换group_id
    try:
        if group_id.startswith('-'):
            if group_id[1:].isdigit():
                group_id_int = int(group_id)
            else:
                return "Invalid group ID", 400
        elif group_id.isdigit():
            group_id_int = int(group_id)
        else:
            return "Invalid group ID", 400
    except (ValueError, AttributeError):
        return "Invalid group ID", 400
    
    session_id = request.args.get('session_id')
    return render_template('bill.html', group_id=group_id_int, session_id=session_id)

@app.route('/api/bill/<path:group_id>')
def get_bill_data(group_id):
    """获取账单数据API - 支持负数group_id"""
    try:
        # 验证和转换group_id
        try:
            if group_id.startswith('-'):
                if group_id[1:].isdigit():
                    group_id_int = int(group_id)
                else:
                    return jsonify({'error': 'Invalid group ID'}), 400
            elif group_id.isdigit():
                group_id_int = int(group_id)
            else:
                return jsonify({'error': 'Invalid group ID'}), 400
        except (ValueError, AttributeError):
            return jsonify({'error': 'Invalid group ID'}), 400
        
        session_id = request.args.get('session_id')
        
        # 创建事件循环来运行异步函数
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # 获取群组信息
            group_info = loop.run_until_complete(db.get_group(group_id_int))
            if not group_info:
                return jsonify({'error': '群组不存在'}), 404
            
            # 获取记录
            records = loop.run_until_complete(db.get_current_session_records(group_id_int, session_id))
            
            # 处理记录数据
            processed_records = []
            for record in records:
                processed_records.append({
                    'id': record['id'],
                    'record_type': record['record_type'],
                    'amount': record['amount'],
                    'exchange_rate': record['exchange_rate'],
                    'currency': record['currency'],
                    'description': record['description'] or '',
                    'created_at': record['created_at'],
                    'user_id': record['user_id']
                })
            
            # 计算统计数据
            deposits = [r for r in processed_records if r['record_type'] == 'deposit']
            withdraws = [r for r in processed_records if r['record_type'] == 'withdraw']
            corrections = [r for r in processed_records if r['record_type'] == 'correction']
            
            total_deposit = sum(r['amount'] for r in deposits)
            total_withdraw = sum(r['amount'] for r in withdraws)
            total_correction = sum(r['amount'] for r in corrections)
            net_amount = total_deposit - total_withdraw + total_correction
            
            # 模式名称映射
            mode_names = {
                'GENERAL': '通用记账',
                'GAME': '游戏记账', 
                'RMB': '人民币记账',
                'USDT': 'USDT记账'
            }
            
            bill_data = {
                'group_info': {
                    'group_id': group_info['group_id'],
                    'group_name': group_info['group_name'],
                    'accounting_mode': group_info['accounting_mode'],
                    'mode_name': mode_names.get(group_info['accounting_mode'], '通用记账'),
                    'exchange_rate': group_info['exchange_rate'],
                    'fee_rate': group_info['fee_rate']
                },
                'records': processed_records,
                'statistics': {
                    'total_deposit': total_deposit,
                    'total_withdraw': total_withdraw,
                    'total_correction': total_correction,
                    'net_amount': net_amount,
                    'deposit_count': len(deposits),
                    'withdraw_count': len(withdraws),
                    'correction_count': len(corrections),
                    'total_count': len(processed_records)
                },
                'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            return jsonify(bill_data)
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"获取账单数据失败: {e}")
        return jsonify({'error': '获取账单数据失败'}), 500

if __name__ == '__main__':
    from config import Config
    
    # 初始化数据库
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(db.init_db())
    loop.close()
    
    # 启动Web服务器
    ssl_context = None
    if Config.SSL_CERT_PATH and Config.SSL_KEY_PATH:
        ssl_context = (Config.SSL_CERT_PATH, Config.SSL_KEY_PATH)
    
    app.run(
        host=Config.WEB_SERVER_HOST,
        port=Config.WEB_SERVER_PORT,
        debug=Config.DEBUG,
        ssl_context=ssl_context
    ) 
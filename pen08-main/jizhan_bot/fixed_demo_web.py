#!/usr/bin/env python3
"""
修复版演示Web服务器 - 支持负数group_id
"""

from flask import Flask, render_template_string, jsonify, abort
from datetime import datetime
import json
import re

app = Flask(__name__)

# 模拟数据
DEMO_DATA = {
    "group_info": {
        "group_id": -1002811295854,
        "group_name": "演示群组",
        "accounting_mode": "GENERAL",
        "mode_name": "通用记账",
        "exchange_rate": 7.2,
        "fee_rate": 0.0
    },
    "records": [
        {
            "id": 1,
            "record_type": "deposit",
            "amount": 1000.0,
            "exchange_rate": 7.2,
            "currency": "USDT",
            "description": "用户充值",
            "created_at": "2025-01-15 10:30:00",
            "user_id": 123456
        },
        {
            "id": 2,
            "record_type": "withdraw", 
            "amount": 300.0,
            "exchange_rate": 7.2,
            "currency": "USDT",
            "description": "提现申请",
            "created_at": "2025-01-15 11:15:00",
            "user_id": 123456
        },
        {
            "id": 3,
            "record_type": "deposit",
            "amount": 500.0,
            "exchange_rate": 7.2,
            "currency": "USDT",
            "description": "再次充值",
            "created_at": "2025-01-15 12:00:00",
            "user_id": 789012
        },
        {
            "id": 4,
            "record_type": "correction",
            "amount": 50.0,
            "exchange_rate": 7.2,
            "currency": "USDT",
            "description": "手续费调整",
            "created_at": "2025-01-15 12:30:00",
            "user_id": 123456
        }
    ],
    "statistics": {
        "total_deposit": 1500.0,
        "total_withdraw": 300.0,
        "total_correction": 50.0,
        "net_amount": 1250.0,
        "deposit_count": 2,
        "withdraw_count": 1,
        "correction_count": 1,
        "total_count": 4
    },
    "generated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
}

# HTML模板
INDEX_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>记账机器人 - 演示系统</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        body {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            font-family: 'Arial', sans-serif;
        }
        .main-container { padding: 50px 0; }
        .card {
            border: none;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            background: rgba(255,255,255,0.95);
        }
        .header-icon { font-size: 4rem; color: #667eea; margin-bottom: 20px; }
        .btn-primary {
            background: linear-gradient(45deg, #667eea, #764ba2);
            border: none;
            border-radius: 25px;
            padding: 12px 30px;
            font-weight: 600;
        }
    </style>
</head>
<body>
    <div class="container main-container">
        <div class="row justify-content-center">
            <div class="col-lg-8">
                <div class="card text-center">
                    <div class="card-body p-5">
                        <div class="header-icon">
                            <i class="fas fa-calculator"></i>
                        </div>
                        <h1 class="display-4 fw-bold text-dark mb-4">记账机器人演示</h1>
                        <p class="lead text-muted mb-5">专业的Telegram记账机器人账单查看系统</p>
                        
                        <div class="alert alert-success" role="alert">
                            <i class="fas fa-check-circle me-2"></i>
                            <strong>演示系统已就绪！</strong> 已修复负数group_id支持
                        </div>
                        
                        <div class="mt-4">
                            <a href="/bill/-1002811295854" class="btn btn-primary btn-lg me-3">
                                <i class="fas fa-eye me-2"></i>查看演示账单
                            </a>
                            <a href="/api/bill/-1002811295854" class="btn btn-outline-primary btn-lg" target="_blank">
                                <i class="fas fa-code me-2"></i>查看API数据
                            </a>
                        </div>
                        
                        <div class="mt-5">
                            <h5>✨ 主要功能展示</h5>
                            <div class="row mt-3">
                                <div class="col-md-4">
                                    <i class="fas fa-chart-bar fa-2x text-primary mb-2"></i>
                                    <p>统计图表</p>
                                </div>
                                <div class="col-md-4">
                                    <i class="fas fa-mobile-alt fa-2x text-success mb-2"></i>
                                    <p>响应式设计</p>
                                </div>
                                <div class="col-md-4">
                                    <i class="fas fa-download fa-2x text-warning mb-2"></i>
                                    <p>数据导出</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
'''

BILL_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>账单详情 - 记账机器人演示</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        body {
            background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
            min-height: 100vh;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        .main-header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 2rem 0;
            margin-bottom: 2rem;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        }
        .bill-card {
            background: white;
            border-radius: 15px;
            box-shadow: 0 8px 25px rgba(0,0,0,0.1);
            border: none;
            margin-bottom: 2rem;
        }
        .stats-card {
            background: white;
            border-radius: 12px;
            padding: 1.5rem;
            box-shadow: 0 4px 15px rgba(0,0,0,0.08);
            text-align: center;
            height: 100%;
            transition: transform 0.3s ease;
        }
        .stats-card:hover { transform: translateY(-5px); }
        .stats-number { font-size: 2rem; font-weight: bold; margin-bottom: 0.5rem; }
        .record-item {
            background: white;
            border-radius: 10px;
            padding: 1rem;
            margin-bottom: 0.5rem;
            border-left: 4px solid;
            box-shadow: 0 2px 8px rgba(0,0,0,0.05);
        }
        .record-deposit { border-left-color: #28a745; }
        .record-withdraw { border-left-color: #dc3545; }
        .record-correction { border-left-color: #ffc107; }
        .amount-positive { color: #28a745; font-weight: bold; }
        .amount-negative { color: #dc3545; font-weight: bold; }
        .status-badge { 
            position: fixed; 
            top: 20px; 
            right: 20px; 
            z-index: 1000;
            background: #28a745;
            color: white;
            padding: 8px 16px;
            border-radius: 20px;
            font-size: 0.9rem;
        }
    </style>
</head>
<body>
    <div class="status-badge">
        <i class="fas fa-check-circle me-1"></i>
        群组ID: {{ group_id }} 正常显示
    </div>

    <div class="main-header">
        <div class="container">
            <div class="row align-items-center">
                <div class="col-md-8">
                    <h1 class="mb-0">
                        <i class="fas fa-file-invoice-dollar me-3"></i>账单详情
                    </h1>
                    <p class="mb-0 mt-2 opacity-75">演示群组 (ID: {{ group_id }})</p>
                </div>
                <div class="col-md-4 text-end">
                    <button class="btn btn-light" onclick="refreshData()">
                        <i class="fas fa-sync-alt me-2"></i>刷新数据
                    </button>
                </div>
            </div>
        </div>
    </div>

    <div class="container">
        <div id="content">
            <!-- 账单概要 -->
            <div class="bill-card">
                <div class="card-body p-4">
                    <div class="row">
                        <div class="col-md-6">
                            <h5 class="mb-3"><i class="fas fa-info-circle me-2"></i>账单信息</h5>
                            <p><i class="fas fa-cog me-2"></i>记账模式: <span class="badge bg-primary">通用记账</span></p>
                            <p><i class="fas fa-exchange-alt me-2"></i>汇率: <span class="fw-bold">7.2 CNY/USDT</span></p>
                            <p><i class="fas fa-clock me-2"></i>生成时间: <span class="text-muted">{{ generated_time }}</span></p>
                        </div>
                        <div class="col-md-6">
                            <h5 class="mb-3"><i class="fas fa-calculator me-2"></i>净结算</h5>
                            <div class="text-center">
                                <div class="stats-number text-success" style="font-size: 3rem;">1,250.00</div>
                                <div class="text-muted">总计金额 (USDT)</div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- 统计卡片 -->
            <div class="row mb-4">
                <div class="col-lg-3 col-md-6 mb-3">
                    <div class="stats-card">
                        <div class="stats-number text-success">1,500.00</div>
                        <div class="text-muted"><i class="fas fa-arrow-up me-1"></i>入款</div>
                        <small class="text-muted">2 笔</small>
                    </div>
                </div>
                <div class="col-lg-3 col-md-6 mb-3">
                    <div class="stats-card">
                        <div class="stats-number text-danger">300.00</div>
                        <div class="text-muted"><i class="fas fa-arrow-down me-1"></i>下发</div>
                        <small class="text-muted">1 笔</small>
                    </div>
                </div>
                <div class="col-lg-3 col-md-6 mb-3">
                    <div class="stats-card">
                        <div class="stats-number text-warning">50.00</div>
                        <div class="text-muted"><i class="fas fa-edit me-1"></i>修正</div>
                        <small class="text-muted">1 笔</small>
                    </div>
                </div>
                <div class="col-lg-3 col-md-6 mb-3">
                    <div class="stats-card">
                        <div class="stats-number text-info">4</div>
                        <div class="text-muted"><i class="fas fa-list me-1"></i>总记录</div>
                        <small class="text-muted">全部交易</small>
                    </div>
                </div>
            </div>

            <!-- 交易记录详情 -->
            <div class="bill-card">
                <div class="card-header bg-primary text-white">
                    <h4 class="mb-0"><i class="fas fa-list-alt me-2"></i>交易记录明细</h4>
                </div>
                <div class="card-body p-4">
                    <div class="record-item record-deposit">
                        <div class="row align-items-center">
                            <div class="col-md-2"><span class="badge bg-success">入款</span></div>
                            <div class="col-md-3">
                                <span class="amount-positive">+1,000.00</span>
                                <small class="text-muted d-block">USDT</small>
                            </div>
                            <div class="col-md-2"><small class="text-muted">汇率: 7.2</small></div>
                            <div class="col-md-3"><small class="text-muted">2025-01-15 10:30:00</small></div>
                            <div class="col-md-2"><small class="text-info">用户充值</small></div>
                        </div>
                    </div>
                    <div class="record-item record-withdraw">
                        <div class="row align-items-center">
                            <div class="col-md-2"><span class="badge bg-danger">下发</span></div>
                            <div class="col-md-3">
                                <span class="amount-negative">-300.00</span>
                                <small class="text-muted d-block">USDT</small>
                            </div>
                            <div class="col-md-2"><small class="text-muted">汇率: 7.2</small></div>
                            <div class="col-md-3"><small class="text-muted">2025-01-15 11:15:00</small></div>
                            <div class="col-md-2"><small class="text-info">提现申请</small></div>
                        </div>
                    </div>
                    <div class="record-item record-deposit">
                        <div class="row align-items-center">
                            <div class="col-md-2"><span class="badge bg-success">入款</span></div>
                            <div class="col-md-3">
                                <span class="amount-positive">+500.00</span>
                                <small class="text-muted d-block">USDT</small>
                            </div>
                            <div class="col-md-2"><small class="text-muted">汇率: 7.2</small></div>
                            <div class="col-md-3"><small class="text-muted">2025-01-15 12:00:00</small></div>
                            <div class="col-md-2"><small class="text-info">再次充值</small></div>
                        </div>
                    </div>
                    <div class="record-item record-correction">
                        <div class="row align-items-center">
                            <div class="col-md-2"><span class="badge bg-warning">修正</span></div>
                            <div class="col-md-3">
                                <span class="amount-positive">+50.00</span>
                                <small class="text-muted d-block">USDT</small>
                            </div>
                            <div class="col-md-2"><small class="text-muted">汇率: 7.2</small></div>
                            <div class="col-md-3"><small class="text-muted">2025-01-15 12:30:00</small></div>
                            <div class="col-md-2"><small class="text-info">手续费调整</small></div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- 操作按钮 -->
            <div class="text-center mb-5">
                <button class="btn btn-outline-secondary me-3" onclick="shareLink()">
                    <i class="fas fa-share-alt me-2"></i>分享链接
                </button>
                <a href="/" class="btn btn-outline-primary">
                    <i class="fas fa-home me-2"></i>返回首页
                </a>
            </div>
        </div>
    </div>

    <script>
        function refreshData() {
            alert('这是演示系统，数据已是最新！\\n群组ID: {{ group_id }}');
        }
        

        
        function shareLink() {
            const url = window.location.href;
            if (navigator.clipboard) {
                navigator.clipboard.writeText(url).then(() => {
                    alert('链接已复制到剪贴板！');
                }).catch(() => {
                    prompt('请复制链接:', url);
                });
            } else {
                prompt('请复制链接:', url);
            }
        }
    </script>
</body>
</html>
'''

def validate_group_id(group_id_str):
    """验证和解析group_id，支持负数"""
    try:
        # 移除开头的负号来检查剩余部分是否都是数字
        if group_id_str.startswith('-'):
            if group_id_str[1:].isdigit():
                return int(group_id_str)
        elif group_id_str.isdigit():
            return int(group_id_str)
        return None
    except (ValueError, AttributeError):
        return None

@app.route('/')
def index():
    """首页"""
    return render_template_string(INDEX_TEMPLATE)

@app.route('/bill/<path:group_id>')
def view_bill(group_id):
    """查看账单页面 - 支持负数group_id"""
    # 验证group_id
    group_id_int = validate_group_id(group_id)
    if group_id_int is None:
        abort(404)
    
    generated_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    return render_template_string(BILL_TEMPLATE, 
                                generated_time=generated_time,
                                group_id=group_id_int)

@app.route('/api/bill/<path:group_id>')
def get_bill_data(group_id):
    """获取账单数据API - 支持负数group_id"""
    # 验证group_id
    group_id_int = validate_group_id(group_id)
    if group_id_int is None:
        return jsonify({"error": "Invalid group_id", "provided": group_id}), 400
    
    # 更新生成时间和group_id
    demo_data = DEMO_DATA.copy()
    demo_data['group_info']['group_id'] = group_id_int
    demo_data['generated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    return jsonify(demo_data)

@app.errorhandler(404)
def page_not_found(e):
    """处理404错误"""
    return render_template_string('''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>页面未找到 - 记账机器人演示</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        body {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .error-card {
            background: white;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            padding: 3rem;
            text-align: center;
            max-width: 500px;
        }
    </style>
</head>
<body>
    <div class="error-card">
        <div class="mb-4">
            <i class="fas fa-exclamation-triangle fa-4x text-warning"></i>
        </div>
        <h1 class="display-4 text-dark mb-3">404</h1>
        <h3 class="mb-3">页面未找到</h3>
        <p class="text-muted mb-4">抱歉，您访问的页面不存在。请检查群组ID格式。</p>
        <p class="text-muted mb-4">支持的格式: /bill/123456 或 /bill/-123456</p>
        <a href="/" class="btn btn-primary">
            <i class="fas fa-home me-2"></i>返回首页
        </a>
    </div>
</body>
</html>
    '''), 404

@app.errorhandler(500)
def internal_server_error(e):
    """处理500错误"""
    return render_template_string('''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>服务器错误 - 记账机器人演示</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        body {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .error-card {
            background: white;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            padding: 3rem;
            text-align: center;
            max-width: 500px;
        }
    </style>
</head>
<body>
    <div class="error-card">
        <div class="mb-4">
            <i class="fas fa-exclamation-circle fa-4x text-danger"></i>
        </div>
        <h1 class="display-4 text-dark mb-3">500</h1>
        <h3 class="mb-3">服务器错误</h3>
        <p class="text-muted mb-4">服务器遇到了一个错误，请稍后重试。</p>
        <a href="/" class="btn btn-primary">
            <i class="fas fa-home me-2"></i>返回首页
        </a>
    </div>
</body>
</html>
    '''), 500

if __name__ == '__main__':
    print("🔧 启动修复版演示Web服务器...")
    print("✅ 已修复负数group_id支持问题")
    print("📋 访问地址: http://localhost:5001")
    print("📊 演示账单: http://localhost:5001/bill/-1002811295854")
    print("🔗 API接口: http://localhost:5001/api/bill/-1002811295854")
    print("\n按 Ctrl+C 停止服务器")
    
    app.run(host='0.0.0.0', port=5001, debug=True) 
# QuantMC - A股量化交易助手

一个基于 FastAPI + React 的 A股量化交易助手，支持 K线数据、资金流向、龙虎榜等技术分析，自动生成交易信号，支持策略回测和多渠道通知推送。

## 🎯 核心功能

### 1. 股票池管理
- 添加/删除股票
- 批量操作（多选）
- 自动同步数据

### 2. K线与技术指标
- 日K线数据同步
- MA均线（5/10/20）
- MACD指标
- RSI指标
- ECharts 可视化

### 3. 数据增强
- **资金流向**: 主力/超大单/大单/中单/小单净流入
- **板块数据**: 行业板块、概念板块
- **龙虎榜**: 游资/机构动向
- **实时行情**: PE/PB/市值/换手率
- **财务指标**: EPS/ROE/毛利率

### 4. 策略系统
- **技术策略**: MACD金叉、均线策略、RSI策略
- **增强策略**: 
  - 资金流入策略（连续N日主力净流入）
  - 超大单买入策略
  - 龙虎榜净买入策略
  - 资金流出策略（卖出信号）

### 5. 批量操作
- ✅ 批量选择多只股票
- ✅ 批量同步数据
- ✅ 批量检测信号
- ✅ 批量生成信号
- ✅ 批量订阅策略

### 6. 策略回测
- ✅ 单股回测
- ✅ 策略比较（多策略对比）
- ✅ 组合回测（多股同策略）
- ✅ 收益指标：总收益、年化收益、夏普比率、最大回撤
- ✅ 交易统计：胜率、盈亏比、交易记录
- ✅ 净值曲线

### 7. 通知推送
- ✅ 企业微信机器人
- ✅ 钉钉机器人（支持加签）
- ✅ 飞书机器人（支持加签）
- ✅ Telegram Bot
- ✅ 邮件通知
- ✅ Server酱（微信推送）
- ✅ 多渠道路由配置

### 8. 自动化任务
- 每交易日 15:30 - K线数据同步
- 每交易日 15:35 - 增强数据同步
- 每交易日 15:40 - 策略信号生成
- 每交易日 15:45 - 增强信号生成

## 🏗️ 项目结构

```
quant-mc/
├── backend/                    # FastAPI 后端
│   ├── app/
│   │   ├── api/               # API 路由
│   │   │   ├── stocks.py      # 股票管理
│   │   │   ├── strategies.py  # 策略管理
│   │   │   ├── signals.py     # 信号管理
│   │   │   ├── klines.py      # K线接口
│   │   │   ├── enhanced.py    # 增强数据接口
│   │   │   ├── enhanced_signals.py  # 增强信号接口
│   │   │   ├── backtest.py    # 回测接口
│   │   │   └── notifications.py  # 通知配置接口
│   │   ├── models/            # 数据模型
│   │   │   ├── stock.py
│   │   │   ├── strategy.py
│   │   │   ├── signal.py
│   │   │   ├── kline.py
│   │   │   └── enhanced.py    # 增强数据模型
│   │   ├── services/          # 业务逻辑
│   │   │   ├── data_fetcher.py      # K线数据抓取
│   │   │   ├── strategy_engine.py   # 策略引擎
│   │   │   ├── enhanced_fetcher.py  # 增强数据抓取
│   │   │   ├── enhanced_strategy.py # 增强策略引擎
│   │   │   ├── backtest.py          # 回测引擎
│   │   │   └── notifier.py          # 通知服务
│   │   ├── scheduler/         # 定时任务
│   │   │   └── jobs.py
│   │   └── database.py        # 数据库配置
│   └── requirements.txt
│
└── frontend/                   # React 前端
    └── src/
        ├── components/        # 组件
        │   ├── KlineChart.tsx        # K线图
        │   ├── MoneyFlowChart.tsx    # 资金流向图
        │   └── StockOverview.tsx     # 股票概览
        ├── pages/              # 页面
        │   ├── StocksPage.tsx         # 股票列表（支持多选）
        │   ├── StockDetailPage.tsx    # 股票详情
        │   ├── StrategiesPage.tsx     # 策略管理
        │   ├── SignalsPage.tsx        # 信号记录
        │   ├── EnhancedSignalsPage.tsx # 增强信号
        │   ├── BacktestPage.tsx       # 策略回测
        │   └── NotificationPage.tsx   # 通知配置
        ├── services/
        │   └── api.ts          # API 调用
        └── App.tsx
```

## 📊 数据库表结构

| 表名 | 说明 |
|------|------|
| `stocks` | 股票基本信息 |
| `strategies` | 策略定义 |
| `stock_strategies` | 股票-策略订阅关系 |
| `signals` | 交易信号 |
| `daily_klines` | 日K线数据 |
| `money_flows` | 资金流向数据 |
| `stock_sectors` | 股票-板块关联 |
| `sector_indices` | 板块指数 |
| `dragon_tiger` | 龙虎榜数据 |
| `stock_financials` | 财务数据 |

## 🔌 API 接口

### 股票管理
- `GET /api/stocks/` - 获取股票列表
- `POST /api/stocks/` - 添加股票
- `POST /api/stocks/{code}/sync` - 同步单只股票数据
- `POST /api/stocks/sync-all` - 同步所有股票

### 策略管理
- `GET /api/strategies/` - 获取策略列表
- `POST /api/strategies/subscribe` - 订阅策略到股票
- `GET /api/strategies/stock/{code}/subscriptions` - 获取股票订阅的策略

### 信号
- `GET /api/signals/` - 获取信号列表
- `POST /api/signals/generate` - 手动生成信号
- `GET /api/signals/latest` - 获取最新信号

### K线与技术指标
- `GET /api/klines/{code}` - 获取K线数据
- `GET /api/klines/{code}/indicators` - 获取技术指标

### 增强数据
- `GET /api/enhanced/money-flow/{code}` - 资金流向
- `GET /api/enhanced/sectors/{code}` - 板块信息
- `GET /api/enhanced/dragon-tiger` - 龙虎榜
- `GET /api/enhanced/quote/{code}` - 实时行情
- `POST /api/enhanced/sync/{code}` - 同步增强数据

### 增强信号（批量操作）
- `GET /api/enhanced-signals/check/{code}` - 检测单只股票信号
- `POST /api/enhanced-signals/check-batch` - 批量检测信号
- `POST /api/enhanced-signals/generate` - 生成增强信号
- `GET /api/enhanced-signals/latest` - 获取最新增强信号
- `POST /api/enhanced-signals/subscribe-batch` - 批量订阅策略
- `POST /api/enhanced-signals/sync-batch` - 批量同步数据

### 回测
- `POST /api/backtest/run` - 运行单股回测
- `POST /api/backtest/compare` - 策略比较
- `POST /api/backtest/portfolio` - 组合回测
- `GET /api/backtest/strategies` - 获取可用策略

### 通知配置
- `GET /api/notifications/config` - 获取通知配置
- `POST /api/notifications/config` - 更新通知配置
- `POST /api/notifications/test?channel=wecom` - 测试通知渠道
- `GET /api/notifications/channels` - 获取可用渠道

## 🚀 快速开始

### 后端
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 初始化数据库
alembic upgrade head

# 启动服务
uvicorn app.main:app --reload
```

### 前端
```bash
cd frontend
pnpm install
pnpm run dev
```

### 访问
- 前端: http://localhost:3000
- API文档: http://localhost:8000/docs

## 📦 依赖

### 后端
- FastAPI - Web框架
- SQLAlchemy - ORM
- Akshare - A股数据源
- APScheduler - 定时任务
- Pandas - 数据处理
- httpx - 异步HTTP客户端

### 前端
- React 18
- Ant Design 5
- ECharts - 图表
- TanStack Query - 数据请求
- Axios - HTTP客户端
- Day.js - 日期处理

## ⚙️ 环境变量

```bash
# 企业微信
WECOM_WEBHOOK_URL=https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx

# 钉钉
DINGTALK_WEBHOOK_URL=https://oapi.dingtalk.com/robot/send?access_token=xxx
DINGTALK_SECRET=SECxxx

# Telegram
TELEGRAM_BOT_TOKEN=123456:ABC-DEF1234ghIkl
TELEGRAM_CHAT_ID=-1001234567890

# 邮件
SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USER=your@email.com
SMTP_PASSWORD=your_password
EMAIL_FROM=your@email.com

# Server酱
SERVERCHAN_KEY=SCTxxx

# 飞书
FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/xxx
FEISHU_SECRET=your_secret_key
```

## 📝 开发计划

- [x] K线数据同步
- [x] 技术指标计算
- [x] 策略引擎
- [x] 增强数据（资金流向、板块、龙虎榜）
- [x] 增强策略
- [x] 批量操作
- [x] 策略回测
- [x] 多渠道通知
- [x] 组合管理
- [x] 监控规则引擎
- [x] 智能通知
- [x] 云部署支持
- [ ] 分钟级K线数据
- [ ] 北向资金监控
- [ ] 融资融券数据
- [ ] 回测结果持久化

## 🚀 部署

详见 [DEPLOY.md](./DEPLOY.md)

**免费部署方案**：Fly.io（后端）+ Vercel（前端）

| 组件 | 平台 | 费用 |
|------|------|------|
| 后端 API | Fly.io | 免费 |
| 前端 | Vercel | 免费 |
| 数据库 | Fly.io 持久化卷 | 免费 (1GB) |
| CI/CD | GitHub Actions | 免费 |

## 📄 License

MIT

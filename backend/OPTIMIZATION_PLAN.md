# 🦞 量化交易系统优化方案

## 现状概览

**已有能力：** 股票自选、策略信号、增强信号（资金流/龙虎榜/板块）、回测、多渠道通知、定时任务  
**核心缺失：** 无持仓管理、无交易记录、信号与仓位不联动、监控推送不够智能

---

## 一、持仓与仓位管理（核心新增）

### 1.1 数据模型

```
Portfolio（投资组合）
├── id, name, cash_balance, total_value, created_at, updated_at
│
├── Position（持仓）
│   ├── id, portfolio_id(FK), stock_code(FK), stock_name
│   ├── quantity(持有数量), available_quantity(可卖数量)
│   ├── avg_cost(持仓均价), current_price(现价)
│   ├── market_value(市值), unrealized_pnl(浮盈亏), pnl_pct(浮盈亏%)
│   ├── stop_loss_price(止损价), take_profit_price(止盈价)
│   ├── status: open/closed, opened_at, closed_at
│   └── tags(JSON, 自定义标签: ["核心仓","短线"] 等)
│
├── Trade（交易记录）
│   ├── id, portfolio_id(FK), position_id(FK), stock_code(FK), stock_name
│   ├── direction: buy/sell, quantity, price, amount
│   ├── fee(手续费), tax(印花税), net_amount
│   ├── signal_id(FK, 可选, 关联触发的信号)
│   ├── reason(交易原因), created_at
│   └── tags(JSON)
│
└── PortfolioSnapshot（组合快照 - 每日）
    ├── id, portfolio_id(FK), date
    ├── cash_balance, total_market_value, total_value
    ├── daily_return, cumulative_return
    └── position_count, top_holdings(JSON)
```

### 1.2 API 设计

```
POST   /api/portfolio/                    # 创建组合
GET    /api/portfolio/                     # 列表
GET    /api/portfolio/{id}                 # 详情（含持仓汇总）
DELETE /api/portfolio/{id}                 # 删除

# 持仓
GET    /api/portfolio/{id}/positions       # 持仓列表（实时计算浮盈亏）
POST   /api/portfolio/{id}/positions       # 手动添加持仓
PATCH  /api/portfolio/{id}/positions/{pid} # 修改持仓（止损止盈价、标签）
POST   /api/portfolio/{id}/positions/{pid}/close  # 平仓

# 交易
POST   /api/portfolio/{id}/buy             # 买入（扣现金、建仓/加仓）
POST   /api/portfolio/{id}/sell            # 卖出（回现金、减仓/平仓）
GET    /api/portfolio/{id}/trades          # 交易记录
GET    /api/portfolio/{id}/trades/export   # 导出交易记录

# 快照 & 统计
GET    /api/portfolio/{id}/performance     # 绩效分析
GET    /api/portfolio/{id}/snapshots       # 历史净值曲线
```

### 1.3 业务逻辑

- **买入**：扣减 cash_balance → 创建/更新 Position → 创建 Trade → 触发通知
- **卖出**：增加 cash_balance → 更新/关闭 Position → 创建 Trade → 触发通知
- **浮盈亏计算**：定时或请求时从缓存取实时价格，计算 `unrealized_pnl = (current_price - avg_cost) * quantity`
- **成本计算**：加仓用加权平均，减仓不改变均价

---

## 二、信号→交易联动（智能触发）

### 2.1 信号增强

```
Signal 表新增字段：
├── suggested_action: strong_buy/buy/hold/sell/strong_sell
├── confidence: 0-100 信心分
├── target_price: 目标价
├── stop_loss_price: 建议止损价
├── position_advice: 建议仓位占比
└── related_position_id: 关联持仓(FK, 可选)
```

### 2.2 信号→交易流程

```
信号生成 → 信心评估 → 持仓检查 → 交易建议 → 用户确认/自动执行
                                        │
                         ┌──────────────┼──────────────┐
                         │              │              │
                    手动确认模式    半自动模式      全自动模式
                   (默认，需确认)  (小额自动执行)  (按规则自动执行)
```

**半自动规则示例：**
- 信心分 > 80 且无持仓 → 自动买入 1/4 仓位
- 信心分 > 90 且有仓位 → 自动加仓至 1/2 仓位
- 止损触发 → 自动卖出
- 单笔不超过总资金 20%

### 2.3 API

```
POST /api/signals/{id}/execute            # 手动执行信号（买入/卖出）
POST /api/signals/{id}/dismiss            # 忽略信号
GET  /api/signals/pending-actions         # 待执行的信号列表

# 自动交易配置
POST /api/portfolio/{id}/auto-trade-config    # 设置自动交易规则
GET  /api/portfolio/{id}/auto-trade-config
```

---

## 三、智能监控推送

### 3.1 监控规则引擎

```
MonitorRule（监控规则）
├── id, name, portfolio_id(FK), enabled
├── rule_type: price_alert/volume_alert/pnl_alert/signal_alert/drawdown_alert
├── conditions(JSON): 具体条件
│   例: {"field": "unrealized_pnl_pct", "operator": "<=", "value": -5}
│   例: {"field": "price", "operator": ">=", "value": 25.0}
├── actions(JSON): 触发后的动作
│   例: ["notify", "close_position", "create_signal"]
├── cooldown_minutes: 冷却时间（避免重复推送）
├── last_triggered_at
└── created_at
```

**预置规则模板：**

| 规则类型 | 条件 | 动作 |
|---------|------|------|
| 止损提醒 | 单只浮亏 > 5% | 推送 + 建议卖出 |
| 止盈提醒 | 单只浮盈 > 15% | 推送 + 建议减仓 |
| 回撤预警 | 组合回撤 > 8% | 推送 + 暂停自动买入 |
| 放量异动 | 换手率 > 10% | 推送 |
| 新信号 | 信心分 > 70 | 推送 + 可执行 |
| 持仓集中度 | 单只 > 总仓位 30% | 推送 + 风险提示 |

### 3.2 智能推送策略

```
PushStrategy（推送策略，替代现有的全局通知配置）
├── id, name
├── time_slots(JSON): 推送时段
│   例: {"weekday": "09:30-15:00", "evening": "20:00-22:00"}
├── quiet_hours: 静默时段（不推送）
├── priority_filter: 只推送优先级 ≥ 此值的通知
│   low: 所有通知
│   medium: 止损/止盈/强信号
│   high: 止损/强信号
│   critical: 仅止损
├── dedup_minutes: 相同股票去重间隔
├── channels: ["feishu", "telegram"] 优先级排序
└── daily_summary: 是否发送每日收评
```

### 3.3 通知分级

```
优先级:
  critical  → 止损触发、组合大幅回撤 → 立即推送所有渠道
  high      → 强信号(>80分)、止盈触发 → 推送主要渠道
  medium    → 一般信号、异动提醒     → 推送主要渠道，静默期可延迟
  low       → 日常数据同步完成、信息更新 → 仅每日汇总
  info      → 系统消息               → 不主动推送，可查
```

### 3.4 API

```
# 监控规则
POST   /api/monitor/rules
GET    /api/monitor/rules
PATCH  /api/monitor/rules/{id}
DELETE /api/monitor/rules/{id}

# 推送策略
POST   /api/monitor/push-strategy
GET    /api/monitor/push-strategy

# 检测触发（定时调用）
POST   /api/monitor/check                # 手动触发规则检测

# 通知记录
GET    /api/monitor/notifications         # 通知历史
PATCH  /api/monitor/notifications/{id}    # 标记已读
```

---

## 四、定时任务增强

```
现有:
  15:30  同步K线数据
  15:35  同步增强数据
  15:40  生成策略信号
  15:45  生成增强信号

新增:
  09:25  盘前检查 → 推送持仓概览 + 今日关注信号
  09:30  开盘监控启动 → 规则引擎启动
  10:00  实时行情刷新 → 更新浮盈亏 → 检查规则触发
  11:30  午间小结 → 推送上午异动
  13:00  下午监控继续
  15:00  尾盘提醒 → 触及止损止盈的持仓提醒
  15:30  收盘同步（现有）
  16:00  收盘小结 → 持仓盈亏汇总 + 信号执行建议
  20:00  每日收评 → 组合表现 + 次日关注
  每周日  盘后分析 → 周报 + 组合绩效分析
```

---

## 五、实施优先级

| 优先级 | 模块 | 预计工作量 | 价值 |
|--------|------|-----------|------|
| **P0** | 持仓与交易模型 + API | 2天 | 核心功能，其他都依赖它 |
| **P0** | 买入/卖出操作 + 仓位更新 | 1天 | 核心交互 |
| **P1** | 信号→交易联动（手动模式） | 1天 | 连接信号和仓位 |
| **P1** | 智能监控规则引擎 | 1.5天 | 核心差异化功能 |
| **P1** | 通知分级 + 智能推送 | 1天 | 提升体验 |
| **P2** | 每日收评 + 盘前提醒 | 0.5天 | 增值功能 |
| **P2** | 组合绩效分析 | 1天 | 数据分析 |
| **P2** | 半自动/全自动交易 | 1天 | 高级功能 |
| **P3** | 交易记录导出 | 0.5天 | 便利性 |
| **P3** | 周报 + 组合快照 | 0.5天 | 长期追踪 |

**总计约 10 天，P0+P1 约 6.5 天可交付核心功能。**

---

## 六、技术要点

1. **浮盈亏实时性**：复用 `EnhancedDataFetcher._spot_cache_df` 缓存，30秒刷新，请求时计算
2. **交易原子性**：买入/卖出用数据库事务，cash_balance + position + trade 一起更新
3. **规则引擎**：用简单条件表达式 JSON，不需要复杂 DSL，后续可扩展
4. **推送去重**：相同股票同一规则在 cooldown_minutes 内不重复推
5. **现有通知兼容**：保留 Notifier 类，MonitorRule 触发后调用 Notifier 发送，分级逻辑在规则层

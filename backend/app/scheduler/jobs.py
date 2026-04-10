"""
定时任务调度器
"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
import asyncio

from app.database import SessionLocal
from app.models import Stock, Strategy, StockStrategy, Signal, DailyKline
from app.services import DataFetcher, get_strategy
from app.services.enhanced_fetcher import EnhancedDataFetcher
from app.services.enhanced_strategy import EnhancedStrategyEngine
from app.services.notifier import notify_signal
import pandas as pd
import json


scheduler = BackgroundScheduler()


def sync_all_stocks_job():
    """定时同步所有股票数据"""
    print(f"🕐 [{datetime.now()}] 开始同步股票数据...")
    db = SessionLocal()
    try:
        stocks = db.query(Stock).filter(Stock.status == "active").all()
        for stock in stocks:
            result = DataFetcher.sync_stock_data(db, stock.code)
            print(f"  📊 {stock.code} {stock.name}: {result['message']}")
    except Exception as e:
        print(f"❌ 同步失败: {e}")
    finally:
        db.close()
    print(f"✅ [{datetime.now()}] 同步完成")


def sync_enhanced_data_job():
    """同步增强数据（资金流向、板块等）"""
    print(f"🕐 [{datetime.now()}] 开始同步增强数据...")
    db = SessionLocal()
    try:
        stocks = db.query(Stock).filter(Stock.status == "active").all()
        for stock in stocks:
            try:
                result = EnhancedDataFetcher.sync_enhanced_data(db, stock.code)
                print(f"  📈 {stock.code} {stock.name}: 资金{result['money_flow']}条, 板块{result['sectors']}个")
            except Exception as e:
                print(f"  ❌ {stock.code} 同步失败: {e}")
    except Exception as e:
        print(f"❌ 增强数据同步失败: {e}")
    finally:
        db.close()
    print(f"✅ [{datetime.now()}] 增强数据同步完成")


async def generate_signals_async():
    """异步生成信号"""
    db = SessionLocal()
    try:
        subscriptions = db.query(StockStrategy).filter(
            StockStrategy.enabled == True
        ).all()
        
        if not subscriptions:
            print("✅ 没有激活的策略订阅，跳过")
            return
        
        # 批量预加载关联数据，避免 N+1 查询
        stock_codes = {sub.stock_code for sub in subscriptions}
        strategy_ids = {sub.strategy_id for sub in subscriptions}
        
        stocks_map = {}
        if stock_codes:
            stocks = db.query(Stock).filter(Stock.code.in_(stock_codes)).all()
            stocks_map = {s.code: s for s in stocks}
        
        strategies_map = {}
        if strategy_ids:
            strategies = db.query(Strategy).filter(Strategy.id.in_(strategy_ids)).all()
            strategies_map = {s.id: s for s in strategies}
        
        # 批量预加载 K 线数据
        valid_stock_codes = set()
        for sub in subscriptions:
            stock = stocks_map.get(sub.stock_code)
            strategy = strategies_map.get(sub.strategy_id)
            if stock and strategy and strategy.enabled:
                valid_stock_codes.add(sub.stock_code)
        
        klines_map = {}
        if valid_stock_codes:
            all_klines = db.query(DailyKline).filter(
                DailyKline.stock_code.in_(valid_stock_codes)
            ).order_by(DailyKline.stock_code, DailyKline.trade_date.asc()).all()
            for k in all_klines:
                klines_map.setdefault(k.stock_code, []).append(k)
        
        signals_count = 0
        
        for sub in subscriptions:
            stock = stocks_map.get(sub.stock_code)
            strategy = strategies_map.get(sub.strategy_id)
            
            if not stock or not strategy or not strategy.enabled:
                continue
            
            # 获取K线数据（从预加载的 map 中取）
            klines = klines_map.get(stock.code, [])
            
            if len(klines) < 30:
                continue
            
            # 转为DataFrame
            df = pd.DataFrame([{
                "date": k.trade_date,
                "open": k.open,
                "high": k.high,
                "low": k.low,
                "close": k.close,
                "volume": k.volume
            } for k in klines])
            
            # 解析参数
            try:
                params = json.loads(strategy.params) if strategy.params else {}
            except:
                params = {}
            
            # 运行策略
            strategy_instance = get_strategy(strategy.type, params)
            if not strategy_instance:
                continue
            
            analysis = strategy_instance.analyze(df)
            
            # 有信号则保存并通知
            if analysis["signal"] in ["buy", "sell"]:
                # 检查是否已有相同信号（避免重复）
                recent = db.query(Signal).filter(
                    Signal.stock_code == stock.code,
                    Signal.strategy_id == strategy.id,
                    Signal.signal_type == analysis["signal"]
                ).order_by(Signal.created_at.desc()).first()
                
                # 如果最近24小时内已有相同信号，跳过
                if recent:
                    hours_diff = (datetime.now() - recent.created_at).total_seconds() / 3600
                    if hours_diff < 24:
                        continue
                
                signal = Signal(
                    stock_code=stock.code,
                    strategy_id=strategy.id,
                    signal_type=analysis["signal"],
                    price=analysis["price"],
                    reason=analysis["reason"]
                )
                db.add(signal)
                db.commit()
                
                # 发送通知
                await notify_signal(
                    stock.code,
                    stock.name,
                    analysis["signal"],
                    analysis["price"],
                    analysis["reason"],
                    strategy.name
                )
                
                signals_count += 1
                print(f"  📈 {stock.code} {stock.name}: {analysis['signal'].upper()} @ {analysis['price']}")
        
        print(f"✅ 生成 {signals_count} 个新信号")
        
    except Exception as e:
        print(f"❌ 信号生成失败: {e}")
    finally:
        db.close()


def generate_signals_job():
    """定时生成信号（包装异步函数）"""
    print(f"🕐 [{datetime.now()}] 开始运行策略...")
    asyncio.run(generate_signals_async())


def generate_enhanced_signals_job():
    """生成增强信号（资金流向、龙虎榜等）"""
    print(f"🕐 [{datetime.now()}] 开始生成增强信号...")
    db = SessionLocal()
    try:
        signals = EnhancedStrategyEngine.generate_enhanced_signals(db)
        
        # 统计
        buy_count = sum(1 for s in signals if s['recommendation'] == 'buy')
        sell_count = sum(1 for s in signals if s['recommendation'] == 'sell')
        
        print(f"✅ 增强信号生成完成: {len(signals)}只股票, 买入{buy_count}, 卖出{sell_count}")
        
        # 发送通知
        if buy_count > 0 or sell_count > 0:
            try:
                from app.services.notifier import notifier
                
                # 构建汇总消息
                message = f"""📊 增强信号日报

⏰ 时间: {datetime.now().strftime("%Y-%m-%d %H:%M")}

🟢 买入信号: {buy_count}只
🔴 卖出信号: {sell_count}只

"""
                # 添加买入信号详情（最多5只）
                buy_signals = [s for s in signals if s['recommendation'] == 'buy'][:5]
                if buy_signals:
                    message += "\n【买入信号】\n"
                    for s in buy_signals:
                        buy_types = ", ".join(b['signal_type'] for b in s.get('buy', []))
                        strength_summary = ", ".join(b.get('strength', 'medium') for b in s.get('buy', []))
                        message += f"• {s['stock_code']}\n"
                        message += f"  类型: {buy_types} | 强度: {strength_summary}\n"
                
                # 添加卖出信号详情（最多5只）
                sell_signals = [s for s in signals if s['recommendation'] == 'sell'][:5]
                if sell_signals:
                    message += "\n【卖出信号】\n"
                    for s in sell_signals:
                        sell_types = ", ".join(b['signal_type'] for b in s.get('sell', []))
                        strength_summary = ", ".join(b.get('strength', 'medium') for b in s.get('sell', []))
                        message += f"• {s['stock_code']}\n"
                        message += f"  类型: {sell_types} | 强度: {strength_summary}\n"
                
                # 异步发送通知
                asyncio.run(notifier.send_all(message, "增强信号日报"))
                print("  📤 通知已发送")
            except Exception as e:
                print(f"  ⚠️ 通知发送失败: {e}")
    except Exception as e:
        print(f"❌ 增强信号生成失败: {e}")
    finally:
        db.close()


def init_scheduler():
    """初始化调度器"""
    
    # 每个交易日 15:30 同步K线数据
    scheduler.add_job(
        sync_all_stocks_job,
        CronTrigger(day_of_week="mon-fri", hour=15, minute=30),
        id="sync_stocks",
        name="同步股票数据",
        replace_existing=True
    )
    
    # 每个交易日 15:35 同步增强数据
    scheduler.add_job(
        sync_enhanced_data_job,
        CronTrigger(day_of_week="mon-fri", hour=15, minute=35),
        id="sync_enhanced",
        name="同步增强数据",
        replace_existing=True
    )
    
    # 每个交易日 15:40 生成策略信号
    scheduler.add_job(
        generate_signals_job,
        CronTrigger(day_of_week="mon-fri", hour=15, minute=40),
        id="generate_signals",
        name="生成交易信号",
        replace_existing=True
    )
    
    # 每个交易日 15:45 生成增强信号
    scheduler.add_job(
        generate_enhanced_signals_job,
        CronTrigger(day_of_week="mon-fri", hour=15, minute=45),
        id="generate_enhanced_signals",
        name="生成增强信号",
        replace_existing=True
    )
    
    # 启动调度器
    scheduler.start()
    print("✅ 定时任务调度器已启动")
    print("  📅 K线同步: 每交易日 15:30")
    print("  📅 增强数据同步: 每交易日 15:35")
    print("  📅 策略信号: 每交易日 15:40")
    print("  📅 增强信号: 每交易日 15:45")


def shutdown_scheduler():
    """关闭调度器"""
    scheduler.shutdown()
    print("👋 调度器已关闭")

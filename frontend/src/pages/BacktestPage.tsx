import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Card, Form, Input, Button, Switch, Select, DatePicker, message, Spin, Row, Col, Statistic, Table, Alert, Tabs, InputNumber, Tag } from 'antd'
import { PlayCircleOutlined, StockOutlined, ThunderboltOutlined, HistoryOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'
import { stockApi, backtestApi } from '../services/api'
import type { ColumnsType } from 'antd/es/table'

const { RangePicker } = DatePicker

export default function BacktestPage() {
  const [form] = Form.useForm()
  const [compareForm] = Form.useForm()
  const [portfolioForm] = Form.useForm()
  const [result, setResult] = useState<any>(null)
  const [compareResult, setCompareResult] = useState<any>(null)
  const [portfolioResult, setPortfolioResult] = useState<any>(null)
  const [running, setRunning] = useState(false)
  const [activeTab, setActiveTab] = useState('single')
  
  // 获取股票列表
  const { data: stocks } = useQuery({
    queryKey: ['stocks'],
    queryFn: async () => {
      const res = await stockApi.list()
      return res.data as any[]
    }
  })
  
  // 获取可用策略
  const { data: strategies } = useQuery({
    queryKey: ['backtest-strategies'],
    queryFn: async () => {
      const res = await backtestApi.getStrategies()
      return res.data.strategies as any[]
    }
  })
  
  // 运行单股回测
  const runBacktest = async (values: any) => {
    setRunning(true)
    setResult(null)
    
    try {
      const [startDate, endDate] = values.dateRange || []
      const res = await backtestApi.run({
        stock_code: values.stock_code,
        strategy_type: values.strategy_type,
        params: values.params || {},
        start_date: startDate?.format('YYYY-MM-DD'),
        end_date: endDate?.format('YYYY-MM-DD'),
        initial_capital: values.initial_capital || 100000,
        strategy_name: values.strategy_name
      })
      
      setResult(res.data)
      message.success('回测完成')
    } catch (err: any) {
      message.error(err.response?.data?.detail || '回测失败')
    } finally {
      setRunning(false)
    }
  }
  
  // 策略比较
  const runCompare = async (values: any) => {
    setRunning(true)
    setCompareResult(null)
    
    try {
      const [startDate, endDate] = values.dateRange || []
      
      // 构建策略列表
      const strategyList = []
      if (values.ma_cross) {
        strategyList.push({
          name: '均线金叉(5/20)',
          type: 'ma_cross',
          params: { short_period: 5, long_period: 20 }
        })
      }
      if (values.macd) {
        strategyList.push({
          name: 'MACD策略',
          type: 'macd',
          params: {}
        })
      }
      if (values.rsi) {
        strategyList.push({
          name: 'RSI策略',
          type: 'rsi',
          params: {}
        })
      }
      
      if (strategyList.length < 2) {
        message.warning('请至少选择2个策略进行比较')
        return
      }
      
      const res = await backtestApi.compare({
        stock_code: values.stock_code,
        strategies: strategyList,
        start_date: startDate?.format('YYYY-MM-DD'),
        end_date: endDate?.format('YYYY-MM-DD')
      })
      
      setCompareResult(res.data)
      message.success('比较完成')
    } catch (err: any) {
      message.error(err.response?.data?.detail || '比较失败')
    } finally {
      setRunning(false)
    }
  }
  
  // 组合回测
  const runPortfolio = async (values: any) => {
    setRunning(true)
    setPortfolioResult(null)
    
    try {
      const [startDate, endDate] = values.dateRange || []
      const res = await backtestApi.portfolio({
        stock_codes: values.stock_codes,
        strategy_type: values.strategy_type,
        params: {},
        start_date: startDate?.format('YYYY-MM-DD'),
        end_date: endDate?.format('YYYY-MM-DD')
      })
      
      setPortfolioResult(res.data)
      message.success('组合回测完成')
    } catch (err: any) {
      message.error(err.response?.data?.detail || '组合回测失败')
    } finally {
      setRunning(false)
    }
  }
  
  // 交易记录列
  const tradeColumns: ColumnsType<any> = [
    { title: '日期', dataIndex: 'date', width: 100 },
    { title: '类型', dataIndex: 'type', width: 60, render: (v) => (
      <Tag color={v === 'buy' ? 'red' : 'green'}>{v === 'buy' ? '买入' : '卖出'}</Tag>
    )},
    { title: '价格', dataIndex: 'price', width: 80, align: 'right' },
    { title: '数量', dataIndex: 'shares', width: 80, align: 'right' },
    { title: '金额', dataIndex: 'amount', width: 100, align: 'right' },
    { title: '盈亏', dataIndex: 'profit', width: 80, align: 'right', render: (v) => 
      v !== undefined ? <span style={{ color: v >= 0 ? '#cf1322' : '#3f8600' }}>{v}</span> : '-'
    },
    { title: '收益率', dataIndex: 'profit_pct', width: 80, align: 'right', render: (v) =>
      v !== undefined ? <span style={{ color: v >= 0 ? '#cf1322' : '#3f8600' }}>{v}%</span> : '-'
    },
    { title: '原因', dataIndex: 'reason', ellipsis: true }
  ]
  
  // 比较结果列
  const compareColumns: ColumnsType<any> = [
    { title: '策略', dataIndex: 'strategy_name' },
    { title: '总收益率', dataIndex: 'total_return', render: (v) => (
      <span style={{ color: v >= 0 ? '#cf1322' : '#3f8600', fontWeight: 'bold' }}>{v}%</span>
    )},
    { title: '年化收益', dataIndex: 'annual_return', render: (v) => `${v}%` },
    { title: '最大回撤', dataIndex: 'max_drawdown', render: (v) => <span style={{ color: '#cf1322' }}>-{v}%</span> },
    { title: '夏普比率', dataIndex: 'sharpe_ratio' },
    { title: '胜率', dataIndex: 'win_rate', render: (v) => `${v}%` },
    { title: '交易次数', dataIndex: 'total_trades' }
  ]
  
  return (
    <div>
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={[
          {
            key: 'single',
            label: '单股回测',
            icon: <StockOutlined />,
            children: (
              <Row gutter={16}>
                {/* 左侧：配置 */}
                <Col span={8}>
                  <Card title="回测配置" size="small">
                    <Form
                      form={form}
                      layout="vertical"
                      onFinish={runBacktest}
                      initialValues={{
                        initial_capital: 100000,
                        dateRange: [dayjs().subtract(1, 'year'), dayjs()],
                        strategy_type: 'ma_cross'
                      }}
                    >
                      <Form.Item name="stock_code" label="股票" rules={[{ required: true }]}>
                        <Select
                          showSearch
                          placeholder="选择股票"
                          optionFilterProp="children"
                        >
                          {stocks?.map((s: any) => (
                            <Select.Option key={s.code} value={s.code}>
                              {s.name} ({s.code})
                            </Select.Option>
                          ))}
                        </Select>
                      </Form.Item>
                      
                      <Form.Item name="strategy_type" label="策略" rules={[{ required: true }]}>
                        <Select>
                          {strategies?.map((s: any) => (
                            <Select.Option key={s.type} value={s.type}>
                              {s.name}
                            </Select.Option>
                          ))}
                        </Select>
                      </Form.Item>
                      
                      <Form.Item name="strategy_name" label="策略名称">
                        <Input placeholder="自定义名称（可选）" />
                      </Form.Item>
                      
                      <Form.Item name="dateRange" label="回测区间">
                        <RangePicker style={{ width: '100%' }} />
                      </Form.Item>
                      
                      <Form.Item name="initial_capital" label="初始资金">
                        <InputNumber 
                          style={{ width: '100%' }} 
                          min={10000} 
                          step={10000}
                          formatter={v => `¥${v}`}
                        />
                      </Form.Item>
                      
                      <Form.Item>
                        <Button 
                          type="primary" 
                          htmlType="submit" 
                          icon={<PlayCircleOutlined />}
                          loading={running}
                          block
                        >
                          开始回测
                        </Button>
                      </Form.Item>
                    </Form>
                  </Card>
                </Col>
                
                {/* 右侧：结果 */}
                <Col span={16}>
                  {running && (
                    <Card>
                      <Spin tip="回测中...">
                        <div style={{ height: 200 }} />
                      </Spin>
                    </Card>
                  )}
                  
                  {result && !running && (
                    <>
                      {/* 收益概览 */}
                      <Card title="收益概览" size="small" style={{ marginBottom: 16 }}>
                        <Row gutter={16}>
                          <Col span={4}>
                            <Statistic 
                              title="总收益率" 
                              value={result.metrics.total_return}
                              suffix="%"
                              valueStyle={{ 
                                color: result.metrics.total_return >= 0 ? '#cf1322' : '#3f8600',
                                fontWeight: 'bold'
                              }}
                            />
                          </Col>
                          <Col span={4}>
                            <Statistic 
                              title="年化收益" 
                              value={result.metrics.annual_return}
                              suffix="%"
                            />
                          </Col>
                          <Col span={4}>
                            <Statistic 
                              title="基准收益" 
                              value={result.metrics.benchmark_return}
                              suffix="%"
                            />
                          </Col>
                          <Col span={4}>
                            <Statistic 
                              title="最大回撤" 
                              value={result.metrics.max_drawdown}
                              suffix="%"
                              valueStyle={{ color: '#cf1322' }}
                            />
                          </Col>
                          <Col span={4}>
                            <Statistic 
                              title="夏普比率" 
                              value={result.metrics.sharpe_ratio}
                            />
                          </Col>
                          <Col span={4}>
                            <Statistic 
                              title="胜率" 
                              value={result.trading.win_rate}
                              suffix="%"
                            />
                          </Col>
                        </Row>
                      </Card>
                      
                      {/* 交易统计 */}
                      <Card title="交易统计" size="small" style={{ marginBottom: 16 }}>
                        <Row gutter={16}>
                          <Col span={6}>
                            <Statistic title="总交易次数" value={result.trading.total_trades} />
                          </Col>
                          <Col span={6}>
                            <Statistic title="盈利次数" value={result.trading.win_trades} valueStyle={{ color: '#cf1322' }} />
                          </Col>
                          <Col span={6}>
                            <Statistic title="亏损次数" value={result.trading.lose_trades} valueStyle={{ color: '#3f8600' }} />
                          </Col>
                          <Col span={6}>
                            <Statistic title="盈亏比" value={result.trading.profit_loss_ratio} />
                          </Col>
                        </Row>
                      </Card>
                      
                      {/* 交易记录 */}
                      <Card title={`交易记录 (${result.trades.length}笔)`} size="small">
                        <Table
                          columns={tradeColumns}
                          dataSource={result.trades}
                          rowKey={(r, i) => `${r.date}-${i}`}
                          pagination={{ pageSize: 10 }}
                          size="small"
                          scroll={{ x: 800 }}
                        />
                      </Card>
                    </>
                  )}
                </Col>
              </Row>
            )
          },
          
          {
            key: 'compare',
            label: '策略比较',
            icon: <ThunderboltOutlined />,
            children: (
              <Row gutter={16}>
                <Col span={8}>
                  <Card title="选择策略" size="small">
                    <Form
                      form={compareForm}
                      layout="vertical"
                      onFinish={runCompare}
                      initialValues={{
                        dateRange: [dayjs().subtract(1, 'year'), dayjs()],
                        ma_cross: true,
                        macd: true,
                        rsi: false
                      }}
                    >
                      <Form.Item name="stock_code" label="股票" rules={[{ required: true }]}>
                        <Select showSearch placeholder="选择股票">
                          {stocks?.map((s: any) => (
                            <Select.Option key={s.code} value={s.code}>
                              {s.name} ({s.code})
                            </Select.Option>
                          ))}
                        </Select>
                      </Form.Item>
                      
                      <Form.Item label="选择要比较的策略">
                        <Form.Item name="ma_cross" valuePropName="checked" noStyle>
                          <Switch /> 均线金叉策略
                        </Form.Item>
                        <Form.Item name="macd" valuePropName="checked" noStyle>
                          <Switch /> MACD策略
                        </Form.Item>
                        <Form.Item name="rsi" valuePropName="checked" noStyle>
                          <Switch /> RSI策略
                        </Form.Item>
                      </Form.Item>
                      
                      <Form.Item name="dateRange" label="回测区间">
                        <RangePicker style={{ width: '100%' }} />
                      </Form.Item>
                      
                      <Form.Item>
                        <Button 
                          type="primary" 
                          htmlType="submit"
                          icon={<ThunderboltOutlined />}
                          loading={running}
                          block
                        >
                          开始比较
                        </Button>
                      </Form.Item>
                    </Form>
                  </Card>
                </Col>
                
                <Col span={16}>
                  {compareResult && (
                    <Card title="策略比较结果" size="small">
                      <Alert 
                        type="info" 
                        message={`股票: ${compareResult.stock_name} (${compareResult.stock_code})`}
                        style={{ marginBottom: 16 }}
                      />
                      <Table
                        columns={compareColumns}
                        dataSource={compareResult.comparison}
                        rowKey="strategy_name"
                        pagination={false}
                      />
                    </Card>
                  )}
                </Col>
              </Row>
            )
          },
          
          {
            key: 'portfolio',
            label: '组合回测',
            icon: <HistoryOutlined />,
            children: (
              <Row gutter={16}>
                <Col span={8}>
                  <Card title="组合配置" size="small">
                    <Form
                      form={portfolioForm}
                      layout="vertical"
                      onFinish={runPortfolio}
                      initialValues={{
                        dateRange: [dayjs().subtract(1, 'year'), dayjs()],
                        strategy_type: 'ma_cross'
                      }}
                    >
                      <Form.Item name="stock_codes" label="股票（多选）" rules={[{ required: true }]}>
                        <Select
                          mode="multiple"
                          placeholder="选择多只股票"
                          maxTagCount={5}
                        >
                          {stocks?.map((s: any) => (
                            <Select.Option key={s.code} value={s.code}>
                              {s.name} ({s.code})
                            </Select.Option>
                          ))}
                        </Select>
                      </Form.Item>
                      
                      <Form.Item name="strategy_type" label="策略" rules={[{ required: true }]}>
                        <Select>
                          {strategies?.map((s: any) => (
                            <Select.Option key={s.type} value={s.type}>
                              {s.name}
                            </Select.Option>
                          ))}
                        </Select>
                      </Form.Item>
                      
                      <Form.Item name="dateRange" label="回测区间">
                        <RangePicker style={{ width: '100%' }} />
                      </Form.Item>
                      
                      <Form.Item>
                        <Button 
                          type="primary" 
                          htmlType="submit"
                          loading={running}
                          block
                        >
                          开始组合回测
                        </Button>
                      </Form.Item>
                    </Form>
                  </Card>
                </Col>
                
                <Col span={16}>
                  {portfolioResult && (
                    <Card title="组合回测结果" size="small">
                      <Row gutter={16} style={{ marginBottom: 16 }}>
                        <Col span={6}>
                          <Statistic title="股票数量" value={portfolioResult.total_stocks} />
                        </Col>
                        <Col span={6}>
                          <Statistic title="平均收益" value={portfolioResult.avg_return} suffix="%" />
                        </Col>
                        <Col span={6}>
                          <Statistic title="平均夏普" value={portfolioResult.avg_sharpe} />
                        </Col>
                        <Col span={6}>
                          <Statistic title="平均胜率" value={portfolioResult.avg_win_rate} suffix="%" />
                        </Col>
                      </Row>
                      
                      <Alert 
                        type="success"
                        message={`最佳: ${portfolioResult.best_performer} | 最差: ${portfolioResult.worst_performer}`}
                        style={{ marginBottom: 16 }}
                      />
                      
                      <Table
                        columns={[
                          { title: '股票', dataIndex: 'stock_code' },
                          { title: '名称', dataIndex: 'stock_name' },
                          { title: '收益率', dataIndex: 'total_return', render: (v) => (
                            <span style={{ color: v >= 0 ? '#cf1322' : '#3f8600' }}>{v}%</span>
                          )},
                          { title: '夏普', dataIndex: 'sharpe_ratio' },
                          { title: '回撤', dataIndex: 'max_drawdown', render: (v) => `-${v}%` },
                          { title: '胜率', dataIndex: 'win_rate', render: (v) => `${v}%` }
                        ]}
                        dataSource={portfolioResult.results}
                        rowKey="stock_code"
                        pagination={false}
                      />
                    </Card>
                  )}
                </Col>
              </Row>
            )
          }
        ]}
      />
    </div>
  )
}

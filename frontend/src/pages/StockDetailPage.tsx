import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Card, Tabs, Button, Space, message, Tag, Descriptions, Spin, Checkbox, Divider, Table } from 'antd'
import { ArrowLeftOutlined, SyncOutlined, BellOutlined, DatabaseOutlined } from '@ant-design/icons'
import { stockApi, strategyApi, signalApi, enhancedApi } from '../services/api'
import { handleApiError } from '../utils/errorHandler'
import KlineChart from '../components/KlineChart'
import MoneyFlowChart from '../components/MoneyFlowChart'
import StockOverview from '../components/StockOverview'
import type { ColumnsType } from 'antd/es/table'

export default function StockDetailPage() {
  const { code } = useParams<{ code: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  // 获取股票信息
  const { data: stock, isLoading: loadingStock } = useQuery({
    queryKey: ['stock', code],
    queryFn: async () => {
      try {
        const res = await stockApi.get(code!)
        return res.data
      } catch (error) {
        handleApiError(error)
        return null
      }
    },
    enabled: !!code
  })

  // 获取所有策略
  const { data: strategies } = useQuery({
    queryKey: ['strategies'],
    queryFn: async () => {
      try {
        const res = await strategyApi.list()
        return res.data
      } catch (error) {
        console.error('获取策略列表失败:', error)
        return []
      }
    }
  })

  // 获取已订阅策略
  const { data: subscriptions } = useQuery({
    queryKey: ['subscriptions', code],
    queryFn: async () => {
      try {
        const res = await strategyApi.getSubscriptions(code!)
        return res.data
      } catch (error) {
        console.error('获取订阅列表失败:', error)
        return []
      }
    },
    enabled: !!code
  })

  // 获取龙虎榜数据
  const { data: dragonTiger } = useQuery({
    queryKey: ['dragonTiger', code],
    queryFn: async () => {
      try {
        const res = await enhancedApi.getDragonTiger({ stock_code: code, days: 30 })
        return res.data
      } catch (error) {
        console.error('获取龙虎榜数据失败:', error)
        return null
      }
    },
    enabled: !!code
  })

  // 同步K线数据
  const syncMutation = useMutation({
    mutationFn: () => stockApi.sync(code!),
    onSuccess: (res) => {
      message.success(res.data.message || '同步成功')
      queryClient.invalidateQueries({ queryKey: ['stock', code] })
      queryClient.invalidateQueries({ queryKey: ['klines', code] })
    }
  })

  // 同步增强数据
  const syncEnhancedMutation = useMutation({
    mutationFn: () => enhancedApi.syncAll(code!),
    onSuccess: (res) => {
      message.success(res.data.message || '同步成功')
      queryClient.invalidateQueries({ queryKey: ['moneyFlow', code] })
      queryClient.invalidateQueries({ queryKey: ['sectors', code] })
      queryClient.invalidateQueries({ queryKey: ['quote', code] })
    }
  })

  // 订阅策略
  const subscribeMutation = useMutation({
    mutationFn: (strategyId: number) => strategyApi.subscribe(code!, strategyId),
    onSuccess: () => {
      message.success('订阅成功')
      queryClient.invalidateQueries({ queryKey: ['subscriptions', code] })
    },
    onError: (err: any) => {
      message.error(err.response?.data?.detail || '订阅失败')
    }
  })

  // 取消订阅
  const unsubscribeMutation = useMutation({
    mutationFn: (strategyId: number) => strategyApi.unsubscribe(code!, strategyId),
    onSuccess: () => {
      message.success('取消订阅')
      queryClient.invalidateQueries({ queryKey: ['subscriptions', code] })
    }
  })

  // 生成信号
  const generateSignalMutation = useMutation({
    mutationFn: () => signalApi.generate(),
    onSuccess: (res) => {
      const count = res.data.results?.filter((r: any) => r.status === 'signal_generated').length || 0
      message.success(`生成完成，新增 ${count} 个信号`)
    }
  })

  if (loadingStock) {
    return <Spin />
  }

  if (!stock) {
    return <div>股票不存在</div>
  }

  const subscribedIds = new Set(subscriptions?.map((s: any) => s.strategy_id) || [])

  const dragonTigerColumns: ColumnsType<any> = [
    { title: '日期', dataIndex: 'date', width: 100 },
    { title: '涨幅%', dataIndex: 'change_pct', width: 80, render: v => <Tag color={v >= 0 ? 'red' : 'green'}>{v?.toFixed(2)}%</Tag> },
    { title: '净买入', dataIndex: 'net_buy_value', width: 100, render: v => `${(v / 10000).toFixed(0)}万` },
    { title: '买入额', dataIndex: 'buy_value', width: 100, render: v => `${(v / 10000).toFixed(0)}万` },
    { title: '卖出额', dataIndex: 'sell_value', width: 100, render: v => `${(v / 10000).toFixed(0)}万` },
    { title: '上榜原因', dataIndex: 'reason', ellipsis: true },
  ]

  return (
    <div>
      {/* 顶部操作栏 */}
      <div style={{ marginBottom: 16 }}>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/stocks')}>
            返回
          </Button>
          <Button 
            type="primary" 
            icon={<SyncOutlined />} 
            loading={syncMutation.isPending}
            onClick={() => syncMutation.mutate()}
          >
            同步K线
          </Button>
          <Button 
            icon={<DatabaseOutlined />}
            loading={syncEnhancedMutation.isPending}
            onClick={() => syncEnhancedMutation.mutate()}
          >
            同步增强数据
          </Button>
          <Button 
            icon={<BellOutlined />}
            loading={generateSignalMutation.isPending}
            onClick={() => generateSignalMutation.mutate()}
          >
            生成信号
          </Button>
        </Space>
      </div>

      {/* 股票信息 */}
      <Card style={{ marginBottom: 16 }}>
        <Descriptions column={4}>
          <Descriptions.Item label="代码">{stock.code}</Descriptions.Item>
          <Descriptions.Item label="名称">{stock.name}</Descriptions.Item>
          <Descriptions.Item label="交易所">
            <Tag color={stock.exchange === 'sh' ? 'red' : 'blue'}>
              {stock.exchange?.toUpperCase()}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="状态">
            <Tag color={stock.status === 'active' ? 'green' : 'default'}>
              {stock.status}
            </Tag>
          </Descriptions.Item>
        </Descriptions>
      </Card>

      {/* 标签页 */}
      <Tabs
        items={[
          {
            key: 'overview',
            label: '概览',
            children: (
              <div>
                <StockOverview stockCode={stock.code} />
                <Divider />
                <MoneyFlowChart stockCode={stock.code} />
              </div>
            )
          },
          {
            key: 'kline',
            label: 'K线图',
            children: <KlineChart stockCode={stock.code} stockName={stock.name} />
          },
          {
            key: 'dragon-tiger',
            label: `龙虎榜 (${dragonTiger?.count || 0})`,
            children: (
              <Card>
                <Table
                  columns={dragonTigerColumns}
                  dataSource={dragonTiger?.data || []}
                  rowKey="date"
                  pagination={{ pageSize: 10 }}
                  size="small"
                />
              </Card>
            )
          },
          {
            key: 'strategies',
            label: '策略订阅',
            children: (
              <Card>
                <div style={{ marginBottom: 16 }}>
                  选择要应用的策略，系统将自动监控并生成交易信号
                </div>
                {strategies?.map((s: any) => (
                  <div key={s.id} style={{ marginBottom: 12 }}>
                    <Checkbox
                      checked={subscribedIds.has(s.id)}
                      onChange={(e) => {
                        if (e.target.checked) {
                          subscribeMutation.mutate(s.id)
                        } else {
                          unsubscribeMutation.mutate(s.id)
                        }
                      }}
                    >
                      <strong>{s.name}</strong>
                      <span style={{ marginLeft: 8, color: '#888' }}>
                        {s.description}
                      </span>
                    </Checkbox>
                  </div>
                ))}
              </Card>
            )
          }
        ]}
      />
    </div>
  )
}

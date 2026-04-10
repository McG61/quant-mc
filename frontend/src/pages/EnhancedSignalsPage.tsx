import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Card, Table, Tag, Space, Button, Tabs, Modal, message, Descriptions, Badge, Row, Col, Statistic } from 'antd'
import { ThunderboltOutlined, ReloadOutlined, EyeOutlined } from '@ant-design/icons'
import { signalApi, enhancedSignalApi } from '../services/api'
import { handleApiError } from '../utils/errorHandler'
import type { ColumnsType } from 'antd/es/table'

export default function EnhancedSignalsPage() {
  const queryClient = useQueryClient()
  const [selectedSignal, setSelectedSignal] = useState<any>(null)
  const [detailModalOpen, setDetailModalOpen] = useState(false)
  
  // 获取增强信号
  const { data: enhancedSignals, isLoading: loadingEnhanced, refetch: refetchEnhanced } = useQuery({
    queryKey: ['enhanced-signals'],
    queryFn: async () => {
      try {
        const res = await enhancedSignalApi.getLatest({ limit: 50 })
        return res.data
      } catch (error) {
        handleApiError(error)
        return []
      }
    }
  })
  
  // 获取买入信号
  const { data: buySignals, refetch: refetchBuy } = useQuery({
    queryKey: ['enhanced-signals', 'buy'],
    queryFn: async () => {
      try {
        const res = await enhancedSignalApi.getLatest({ limit: 20, direction: 'buy' })
        return res.data
      } catch (error) {
        console.error('获取买入信号失败:', error)
        return []
      }
    }
  })
  
  // 获取卖出信号
  const { data: sellSignals, refetch: refetchSell } = useQuery({
    queryKey: ['enhanced-signals', 'sell'],
    queryFn: async () => {
      try {
        const res = await enhancedSignalApi.getLatest({ limit: 20, direction: 'sell' })
        return res.data
      } catch (error) {
        console.error('获取卖出信号失败:', error)
        return []
      }
    }
  })
  
  // 生成增强信号
  const generateMutation = useMutation({
    mutationFn: () => enhancedSignalApi.generate(),
    onSuccess: (res) => {
      message.success(`生成完成，处理 ${res.data.total_stocks} 只股票`)
      queryClient.invalidateQueries({ queryKey: ['enhanced-signals'] })
    }
  })
  
  // 标记已读
  const ackMutation = useMutation({
    mutationFn: (id: number) => signalApi.ack(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['enhanced-signals'] })
    }
  })
  
  // 刷新所有
  const handleRefreshAll = () => {
    refetchEnhanced()
    refetchBuy()
    refetchSell()
  }
  
  // 信号类型映射
  const signalTypeMap: Record<string, string> = {
    'money_flow_injection': '资金流入',
    'money_flow_outflow': '资金流出',
    'super_large_buy': '超大单买入',
    'dragon_tiger_buy': '龙虎榜净买',
    'sector_heat': '板块热度',
    'macd_golden_cross': 'MACD金叉',
    'ma_cross': '均线金叉',
    'rsi_oversold': 'RSI超卖',
  }
  
  // 强度颜色
  const strengthColor = {
    'strong': 'red',
    'medium': 'orange',
    'weak': 'blue'
  }
  
  const columns: ColumnsType<any> = [
    {
      title: '股票',
      width: 120,
      render: (_, record) => (
        <Space direction="vertical" size={0}>
          <strong>{record.stock_name}</strong>
          <span style={{ color: '#888', fontSize: 12 }}>{record.stock_code}</span>
        </Space>
      )
    },
    {
      title: '方向',
      dataIndex: 'direction',
      width: 80,
      render: (v) => (
        <Tag color={v === 'buy' ? 'red' : 'green'}>
          {v === 'buy' ? '买入' : '卖出'}
        </Tag>
      )
    },
    {
      title: '信号类型',
      dataIndex: 'signal_type',
      width: 120,
      render: (v) => signalTypeMap[v] || v
    },
    {
      title: '强度',
      dataIndex: 'strength',
      width: 80,
      render: (v) => (
        <Tag color={strengthColor[v as keyof typeof strengthColor] || 'default'}>
          {v === 'strong' ? '强' : v === 'medium' ? '中' : '弱'}
        </Tag>
      )
    },
    {
      title: '详情',
      width: 200,
      ellipsis: true,
      render: (_, record) => {
        if (!record.details) return '-'
        const d = record.details
        if (d.total_inflow) return `总流入: ${(d.total_inflow / 10000).toFixed(0)}万`
        if (d.total_outflow) return `总流出: ${(d.total_outflow / 10000).toFixed(0)}万`
        if (d.total_super_inflow) return `超大单: ${(d.total_super_inflow / 10000).toFixed(0)}万`
        if (d.total_net_buy) return `净买入: ${(d.total_net_buy / 10000).toFixed(0)}万`
        return '-'
      }
    },
    {
      title: '时间',
      dataIndex: 'created_at',
      width: 140,
      render: (v) => v?.substring(5, 16) || '-'
    },
    {
      title: '状态',
      dataIndex: 'is_read',
      width: 80,
      render: (v) => (
        <Badge status={v ? 'default' : 'processing'} text={v ? '已读' : '未读'} />
      )
    },
    {
      title: '操作',
      width: 100,
      render: (_, record) => (
        <Space>
          <Button 
            type="link" 
            size="small" 
            icon={<EyeOutlined />}
            onClick={() => {
              setSelectedSignal(record)
              setDetailModalOpen(true)
            }}
          >
            详情
          </Button>
          {!record.is_read && (
            <Button 
              type="link" 
              size="small"
              onClick={() => ackMutation.mutate(record.id)}
            >
              标记已读
            </Button>
          )}
        </Space>
      )
    }
  ]
  
  // 统计数据
  const buyCount = enhancedSignals?.data?.filter((s: any) => s.direction === 'buy').length || 0
  const sellCount = enhancedSignals?.data?.filter((s: any) => s.direction === 'sell').length || 0
  const strongCount = enhancedSignals?.data?.filter((s: any) => s.strength === 'strong').length || 0
  const unreadCount = enhancedSignals?.data?.filter((s: any) => !s.is_read).length || 0
  
  return (
    <div>
      {/* 统计卡片 */}
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}>
          <Card>
            <Statistic 
              title="买入信号" 
              value={buyCount} 
              valueStyle={{ color: '#cf1322' }}
              prefix={<ThunderboltOutlined />}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic 
              title="卖出信号" 
              value={sellCount} 
              valueStyle={{ color: '#3f8600' }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic 
              title="强信号" 
              value={strongCount} 
              valueStyle={{ color: '#fa8c16' }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic 
              title="未读信号" 
              value={unreadCount} 
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
      </Row>
      
      {/* 操作栏 */}
      <div style={{ marginBottom: 16 }}>
        <Space>
          <Button 
            type="primary" 
            icon={<ThunderboltOutlined />}
            loading={generateMutation.isPending}
            onClick={() => generateMutation.mutate()}
          >
            生成增强信号
          </Button>
          <Button 
            icon={<ReloadOutlined />}
            onClick={handleRefreshAll}
          >
            刷新
          </Button>
        </Space>
      </div>
      
      {/* 信号列表 */}
      <Tabs
        items={[
          {
            key: 'all',
            label: `全部 (${enhancedSignals?.count || 0})`,
            children: (
              <Card>
                <Table
                  columns={columns}
                  dataSource={enhancedSignals?.data || []}
                  rowKey="id"
                  loading={loadingEnhanced}
                  pagination={{ pageSize: 20 }}
                  size="small"
                />
              </Card>
            )
          },
          {
            key: 'buy',
            label: `买入 (${buySignals?.count || 0})`,
            children: (
              <Card>
                <Table
                  columns={columns}
                  dataSource={buySignals?.data || []}
                  rowKey="id"
                  pagination={{ pageSize: 20 }}
                  size="small"
                />
              </Card>
            )
          },
          {
            key: 'sell',
            label: `卖出 (${sellSignals?.count || 0})`,
            children: (
              <Card>
                <Table
                  columns={columns}
                  dataSource={sellSignals?.data || []}
                  rowKey="id"
                  pagination={{ pageSize: 20 }}
                  size="small"
                />
              </Card>
            )
          }
        ]}
      />
      
      {/* 信号详情弹窗 */}
      <Modal
        title="信号详情"
        open={detailModalOpen}
        onCancel={() => setDetailModalOpen(false)}
        footer={[
          <Button key="close" onClick={() => setDetailModalOpen(false)}>
            关闭
          </Button>
        ]}
        width={600}
      >
        {selectedSignal && (
          <Descriptions column={2} bordered size="small">
            <Descriptions.Item label="股票代码">{selectedSignal.stock_code}</Descriptions.Item>
            <Descriptions.Item label="股票名称">{selectedSignal.stock_name}</Descriptions.Item>
            <Descriptions.Item label="信号方向">
              <Tag color={selectedSignal.direction === 'buy' ? 'red' : 'green'}>
                {selectedSignal.direction === 'buy' ? '买入' : '卖出'}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="信号强度">
              <Tag color={strengthColor[selectedSignal.strength as keyof typeof strengthColor]}>
                {selectedSignal.strength === 'strong' ? '强' : selectedSignal.strength === 'medium' ? '中' : '弱'}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="信号类型" span={2}>
              {signalTypeMap[selectedSignal.signal_type] || selectedSignal.signal_type}
            </Descriptions.Item>
            <Descriptions.Item label="生成时间" span={2}>
              {selectedSignal.created_at}
            </Descriptions.Item>
            <Descriptions.Item label="详细信息" span={2}>
              <pre style={{ margin: 0, whiteSpace: 'pre-wrap' }}>
                {JSON.stringify(selectedSignal.details, null, 2)}
              </pre>
            </Descriptions.Item>
          </Descriptions>
        )}
      </Modal>
    </div>
  )
}

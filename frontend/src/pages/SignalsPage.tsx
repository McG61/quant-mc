import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Table, Button, Tag, message, Card, Statistic, Row, Col } from 'antd'
import { BellOutlined, CheckOutlined, ReloadOutlined } from '@ant-design/icons'
import { signalApi } from '../services/api'
import type { ColumnsType } from 'antd/es/table'
import dayjs from 'dayjs'

interface Signal {
  id: number
  stock_code: string
  stock_name: string
  strategy_name: string
  signal_type: string
  price: number
  reason: string
  status: string
  created_at: string
}

export default function SignalsPage() {
  const queryClient = useQueryClient()

  // 获取信号列表
  const { data: signals, isLoading } = useQuery({
    queryKey: ['signals'],
    queryFn: async () => {
      const res = await signalApi.latest(50)
      return res.data as Signal[]
    }
  })

  // 生成信号
  const generateMutation = useMutation({
    mutationFn: () => signalApi.generate(),
    onSuccess: (res) => {
      const count = res.data.results?.filter((r: any) => r.status === 'signal_generated').length || 0
      message.success(`信号生成完成，新增 ${count} 个信号`)
      queryClient.invalidateQueries({ queryKey: ['signals'] })
    },
    onError: () => {
      message.error('生成失败')
    }
  })

  // 确认信号
  const ackMutation = useMutation({
    mutationFn: (id: number) => signalApi.ack(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['signals'] })
    }
  })

  const columns: ColumnsType<Signal> = [
    {
      title: '时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (v) => dayjs(v).format('YYYY-MM-DD HH:mm:ss')
    },
    {
      title: '股票',
      key: 'stock',
      width: 140,
      render: (_, record) => (
        <span>
          <Tag color="blue">{record.stock_code}</Tag>
          {record.stock_name}
        </span>
      )
    },
    {
      title: '信号',
      dataIndex: 'signal_type',
      key: 'signal_type',
      width: 80,
      render: (v) => (
        <Tag color={v === 'buy' ? 'green' : 'red'}>
          {v === 'buy' ? '📈 买入' : '📉 卖出'}
        </Tag>
      )
    },
    {
      title: '价格',
      dataIndex: 'price',
      key: 'price',
      width: 100,
      render: (v) => `¥${v?.toFixed(2)}`
    },
    {
      title: '策略',
      dataIndex: 'strategy_name',
      key: 'strategy_name',
      width: 150,
    },
    {
      title: '原因',
      dataIndex: 'reason',
      key: 'reason',
      ellipsis: true,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (v) => (
        <Tag color={v === 'acked' ? 'green' : v === 'notified' ? 'blue' : 'default'}>
          {v === 'acked' ? '已确认' : v === 'notified' ? '已通知' : '待处理'}
        </Tag>
      )
    },
    {
      title: '操作',
      key: 'action',
      width: 80,
      render: (_, record) => (
        record.status !== 'acked' && (
          <Button
            type="link"
            size="small"
            icon={<CheckOutlined />}
            onClick={() => ackMutation.mutate(record.id)}
          >
            确认
          </Button>
        )
      )
    }
  ]

  // 统计数据
  const buyCount = signals?.filter(s => s.signal_type === 'buy').length || 0
  const sellCount = signals?.filter(s => s.signal_type === 'sell').length || 0

  return (
    <div>
      {/* 统计卡片 */}
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={8}>
          <Card>
            <Statistic
              title="总信号数"
              value={signals?.length || 0}
              prefix={<BellOutlined />}
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card>
            <Statistic
              title="买入信号"
              value={buyCount}
              valueStyle={{ color: '#3f8600' }}
              prefix="📈"
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card>
            <Statistic
              title="卖出信号"
              value={sellCount}
              valueStyle={{ color: '#cf1322' }}
              prefix="📉"
            />
          </Card>
        </Col>
      </Row>

      {/* 操作按钮 */}
      <div style={{ marginBottom: 16 }}>
        <Button
          type="primary"
          icon={<ReloadOutlined />}
          loading={generateMutation.isPending}
          onClick={() => generateMutation.mutate()}
        >
          立即生成信号
        </Button>
      </div>

      {/* 信号列表 */}
      <Table
        columns={columns}
        dataSource={signals}
        rowKey="id"
        loading={isLoading}
        pagination={{ pageSize: 20 }}
      />
    </div>
  )
}

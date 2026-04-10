import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Table, Card, Tag, Switch, Descriptions, Empty } from 'antd'
import { strategyApi } from '../services/api'
import type { ColumnsType } from 'antd/es/table'

interface Strategy {
  id: number
  name: string
  type: string
  params: string
  description: string
  enabled: boolean
}

export default function StrategiesPage() {
  const [selectedStrategy, setSelectedStrategy] = useState<Strategy | null>(null)
  const queryClient = useQueryClient()

  // 获取策略列表
  const { data: strategies, isLoading } = useQuery({
    queryKey: ['strategies'],
    queryFn: async () => {
      try {
        const res = await strategyApi.list()
        return res.data as Strategy[]
      } catch (error) {
        console.error('获取策略列表失败:', error)
        return []
      }
    }
  })

  // 切换策略状态
  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) =>
      strategyApi.update(id, { enabled }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['strategies'] })
    }
  })

  const typeColors: Record<string, string> = {
    ma_cross: 'blue',
    macd: 'green',
    rsi: 'orange',
  }

  const columns: ColumnsType<Strategy> = [
    {
      title: '策略名称',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: '类型',
      dataIndex: 'type',
      key: 'type',
      render: (v) => <Tag color={typeColors[v] || 'default'}>{v.toUpperCase()}</Tag>
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: '状态',
      dataIndex: 'enabled',
      key: 'enabled',
      width: 80,
      render: (v, record) => (
        <Switch
          checked={v}
          onChange={(checked) => toggleMutation.mutate({ id: record.id, enabled: checked })}
        />
      )
    },
  ]

  return (
    <div style={{ display: 'flex', gap: 24 }}>
      {/* 左侧策略列表 */}
      <Card title="策略列表" style={{ flex: 1 }}>
        <Table
          columns={columns}
          dataSource={strategies}
          rowKey="id"
          loading={isLoading}
          onRow={(record) => ({
            onClick: () => setSelectedStrategy(record),
            style: { cursor: 'pointer' }
          })}
          pagination={false}
        />
      </Card>

      {/* 右侧策略详情 */}
      <Card title="策略详情" style={{ width: 400 }}>
        {selectedStrategy ? (
          <Descriptions column={1} bordered size="small">
            <Descriptions.Item label="名称">{selectedStrategy.name}</Descriptions.Item>
            <Descriptions.Item label="类型">
              <Tag color={typeColors[selectedStrategy.type] || 'default'}>
                {selectedStrategy.type.toUpperCase()}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="参数">
              <code style={{ fontSize: 12 }}>
                {JSON.stringify(JSON.parse(selectedStrategy.params || '{}'), null, 2)}
              </code>
            </Descriptions.Item>
            <Descriptions.Item label="描述">
              {selectedStrategy.description || '-'}
            </Descriptions.Item>
            <Descriptions.Item label="状态">
              <Tag color={selectedStrategy.enabled ? 'green' : 'default'}>
                {selectedStrategy.enabled ? '启用' : '禁用'}
              </Tag>
            </Descriptions.Item>
          </Descriptions>
        ) : (
          <Empty description="点击左侧策略查看详情" />
        )}
      </Card>
    </div>
  )
}

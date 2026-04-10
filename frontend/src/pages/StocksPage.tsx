import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Table, Button, Modal, Form, Input, message, Tag, Space, Popconfirm, Checkbox, Dropdown, Menu } from 'antd'
import { PlusOutlined, SyncOutlined, DeleteOutlined, LineChartOutlined, CheckCircleOutlined, ThunderboltOutlined, ApiOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { stockApi, strategyApi, enhancedSignalApi } from '../services/api'
import { handleApiError } from '../utils/errorHandler'
import type { ColumnsType } from 'antd/es/table'

interface Stock {
  code: string
  name: string
  exchange: string
  status: string
  created_at: string
}

export default function StocksPage() {
  const [modalOpen, setModalOpen] = useState(false)
  const [syncing, setSyncing] = useState<string | null>(null)
  const [form] = Form.useForm()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  
  // 多选状态
  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([])
  const [batchStrategyModalOpen, setBatchStrategyModalOpen] = useState(false)
  const [, setBatchSyncing] = useState(false)

  // 获取股票列表
  const { data: stocks, isLoading } = useQuery({
    queryKey: ['stocks'],
    queryFn: async () => {
      try {
        const res = await stockApi.list()
        return res.data as Stock[]
      } catch (error) {
        handleApiError(error)
        return []
      }
    }
  })

  // 获取策略列表（用于批量订阅）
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

  // 添加股票
  const addMutation = useMutation({
    mutationFn: (data: { code: string }) => stockApi.create(data),
    onSuccess: () => {
      message.success('添加成功')
      setModalOpen(false)
      form.resetFields()
      queryClient.invalidateQueries({ queryKey: ['stocks'] })
    },
    onError: (err: any) => {
      message.error(err.response?.data?.detail || '添加失败')
    }
  })

  // 同步数据
  const handleSync = async (code: string) => {
    setSyncing(code)
    try {
      const res = await stockApi.sync(code)
      message.success(res.data.message || '同步成功')
      queryClient.invalidateQueries({ queryKey: ['stocks'] })
    } catch (err: any) {
      message.error(err.response?.data?.detail || '同步失败')
    } finally {
      setSyncing(null)
    }
  }

  // 删除股票
  const deleteMutation = useMutation({
    mutationFn: (code: string) => stockApi.delete(code),
    onSuccess: () => {
      message.success('删除成功')
      queryClient.invalidateQueries({ queryKey: ['stocks'] })
    }
  })

  // 同步所有
  const syncAllMutation = useMutation({
    mutationFn: () => stockApi.syncAll(),
    onSuccess: (res) => {
      message.success(`同步完成，共 ${res.data.total} 只股票`)
    }
  })

  // 批量同步数据
  const handleBatchSync = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请先选择股票')
      return
    }
    
    setBatchSyncing(true)
    try {
      const res = await enhancedSignalApi.syncBatch(selectedRowKeys as string[])
      message.success(`批量同步完成，处理 ${res.data.total} 只股票`)
      setSelectedRowKeys([])
    } catch (err: any) {
      message.error(err.response?.data?.detail || '批量同步失败')
    } finally {
      setBatchSyncing(false)
    }
  }

  // 批量检测信号
  const handleBatchCheckSignals = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请先选择股票')
      return
    }
    
    try {
      const res = await enhancedSignalApi.checkBatch(selectedRowKeys as string[])
      const { buy_signals, sell_signals } = res.data
      
      Modal.info({
        title: '信号检测结果',
        width: 600,
        content: (
          <div>
            <p>共检测 {selectedRowKeys.length} 只股票</p>
            <p><Tag color="red">买入信号: {buy_signals.length}</Tag></p>
            <p><Tag color="green">卖出信号: {sell_signals.length}</Tag></p>
            {buy_signals.length > 0 && (
              <div>
                <strong>建议买入：</strong>
                {buy_signals.map((s: any) => (
                  <Tag key={s.stock_code} color="red" style={{ margin: 2 }}>
                    {s.stock_name} ({s.stock_code})
                  </Tag>
                ))}
              </div>
            )}
            {sell_signals.length > 0 && (
              <div style={{ marginTop: 8 }}>
                <strong>建议卖出：</strong>
                {sell_signals.map((s: any) => (
                  <Tag key={s.stock_code} color="green" style={{ margin: 2 }}>
                    {s.stock_name} ({s.stock_code})
                  </Tag>
                ))}
              </div>
            )}
          </div>
        )
      })
    } catch (err: any) {
      message.error(err.response?.data?.detail || '检测失败')
    }
  }

  // 批量生成信号
  const handleBatchGenerateSignals = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请先选择股票')
      return
    }
    
    try {
      const res = await enhancedSignalApi.generate(selectedRowKeys as string[])
      message.success(`生成信号完成，处理 ${res.data.total_stocks} 只股票`)
    } catch (err: any) {
      message.error(err.response?.data?.detail || '生成信号失败')
    }
  }

  // 批量操作菜单
  const batchMenu = (
    <Menu>
      <Menu.Item key="sync" icon={<SyncOutlined />} onClick={handleBatchSync}>
        批量同步数据
      </Menu.Item>
      <Menu.Item key="check" icon={<ThunderboltOutlined />} onClick={handleBatchCheckSignals}>
        批量检测信号
      </Menu.Item>
      <Menu.Item key="generate" icon={<CheckCircleOutlined />} onClick={handleBatchGenerateSignals}>
        批量生成信号
      </Menu.Item>
      <Menu.Item key="strategy" icon={<ApiOutlined />} onClick={() => setBatchStrategyModalOpen(true)}>
        批量订阅策略
      </Menu.Item>
    </Menu>
  )

  const columns: ColumnsType<Stock> = [
    {
      title: '代码',
      dataIndex: 'code',
      key: 'code',
      width: 100,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      width: 120,
      render: (name, record) => (
        <a onClick={() => navigate(`/stock/${record.code}`)}>{name || '-'}</a>
      )
    },
    {
      title: '交易所',
      dataIndex: 'exchange',
      key: 'exchange',
      width: 80,
      render: (v) => <Tag color={v === 'sh' ? 'red' : 'blue'}>{v?.toUpperCase()}</Tag>
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (v) => <Tag color={v === 'active' ? 'green' : 'default'}>{v}</Tag>
    },
    {
      title: '操作',
      key: 'action',
      width: 220,
      render: (_, record) => (
        <Space>
          <Button
            type="link"
            size="small"
            icon={<LineChartOutlined />}
            onClick={() => navigate(`/stock/${record.code}`)}
          >
            K线
          </Button>
          <Button
            type="link"
            size="small"
            icon={<SyncOutlined />}
            loading={syncing === record.code}
            onClick={() => handleSync(record.code)}
          >
            同步
          </Button>
          <Popconfirm
            title="确定删除？"
            onConfirm={() => deleteMutation.mutate(record.code)}
          >
            <Button type="link" size="small" danger icon={<DeleteOutlined />}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      )
    }
  ]

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', gap: 8, justifyContent: 'space-between' }}>
        <Space>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => setModalOpen(true)}
          >
            添加股票
          </Button>
          <Button
            icon={<SyncOutlined />}
            loading={syncAllMutation.isPending}
            onClick={() => syncAllMutation.mutate()}
          >
            同步全部K线
          </Button>
        </Space>
        
        <Dropdown overlay={batchMenu} disabled={selectedRowKeys.length === 0}>
          <Button>
            批量操作 ({selectedRowKeys.length})
          </Button>
        </Dropdown>
      </div>

      <Table
        columns={columns}
        dataSource={stocks}
        rowKey="code"
        loading={isLoading}
        pagination={{ pageSize: 20 }}
        rowSelection={{
          selectedRowKeys,
          onChange: setSelectedRowKeys,
        }}
      />

      {/* 添加股票弹窗 */}
      <Modal
        title="添加股票"
        open={modalOpen}
        onOk={() => form.submit()}
        onCancel={() => setModalOpen(false)}
        confirmLoading={addMutation.isPending}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={(values) => addMutation.mutate(values)}
        >
          <Form.Item
            name="code"
            label="股票代码"
            rules={[
              { required: true, message: '请输入股票代码' },
              { pattern: /^\d{6}$/, message: '请输入6位数字代码' }
            ]}
          >
            <Input placeholder="如：000001" />
          </Form.Item>
          <Form.Item
            name="name"
            label="股票名称（可选）"
          >
            <Input placeholder="留空自动获取" />
          </Form.Item>
        </Form>
      </Modal>

      {/* 批量订阅策略弹窗 */}
      <BatchStrategyModal
        open={batchStrategyModalOpen}
        onClose={() => setBatchStrategyModalOpen(false)}
        stockCodes={selectedRowKeys as string[]}
        strategies={strategies || []}
        onSuccess={() => {
          setSelectedRowKeys([])
          setBatchStrategyModalOpen(false)
        }}
      />
    </div>
  )
}

// 批量订阅策略弹窗组件
function BatchStrategyModal({ 
  open, 
  onClose, 
  stockCodes, 
  strategies,
  onSuccess 
}: { 
  open: boolean
  onClose: () => void
  stockCodes: string[]
  strategies: any[]
  onSuccess: () => void
}) {
  const [selectedStrategies, setSelectedStrategies] = useState<number[]>([])
  const [loading, setLoading] = useState(false)
  
  const handleSubscribe = async () => {
    if (selectedStrategies.length === 0) {
      message.warning('请选择策略')
      return
    }
    
    setLoading(true)
    try {
      const res = await enhancedSignalApi.subscribeBatch(stockCodes, selectedStrategies)
      message.success(res.data.message)
      onSuccess()
    } catch (err: any) {
      message.error(err.response?.data?.detail || '订阅失败')
    } finally {
      setLoading(false)
    }
  }
  
  return (
    <Modal
      title={`批量订阅策略 - 已选 ${stockCodes.length} 只股票`}
      open={open}
      onOk={handleSubscribe}
      onCancel={onClose}
      confirmLoading={loading}
    >
      <div style={{ marginBottom: 16 }}>
        选择要应用到所选股票的策略：
      </div>
      <Checkbox.Group
        value={selectedStrategies}
        onChange={(values) => setSelectedStrategies(values as number[])}
      >
        <Space direction="vertical">
          {strategies.map((s: any) => (
            <Checkbox key={s.id} value={s.id}>
              <strong>{s.name}</strong>
              <span style={{ marginLeft: 8, color: '#888' }}>{s.description}</span>
            </Checkbox>
          ))}
        </Space>
      </Checkbox.Group>
    </Modal>
  )
}

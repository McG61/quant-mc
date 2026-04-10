import { useState, useEffect } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { Card, Form, Input, Switch, Button, Space, message, Divider, Row, Col, Alert, Select, InputNumber, Spin } from 'antd'
import { SendOutlined, CheckCircleOutlined } from '@ant-design/icons'
import { notificationApi } from '../services/api'

// 渠道启用状态独立管理
interface EnabledState {
  wecom_enabled: boolean
  dingtalk_enabled: boolean
  telegram_enabled: boolean
  email_enabled: boolean
  serverchan_enabled: boolean
  feishu_enabled: boolean
}

export default function NotificationPage() {
  const [form] = Form.useForm()
  const [testing, setTesting] = useState<string | null>(null)
  const [enabledState, setEnabledState] = useState<EnabledState>({
    wecom_enabled: false,
    dingtalk_enabled: false,
    telegram_enabled: false,
    email_enabled: false,
    serverchan_enabled: false,
    feishu_enabled: false,
  })

  // 获取配置
  const { data: config, isLoading, refetch } = useQuery({
    queryKey: ['notification-config'],
    queryFn: async () => {
      try {
        const res = await notificationApi.getConfig()
        return res.data
      } catch (error) {
        console.error('获取通知配置失败:', error)
        return null
      }
    }
  })

  // 当配置加载后，同步表单和 Switch 状态
  useEffect(() => {
    if (config) {
      // 安全地提取纯数据，避免循环引用
      const cleanConfig = { ...config }
      form.setFieldsValue(cleanConfig)
      setEnabledState({
        wecom_enabled: !!cleanConfig.wecom_enabled,
        dingtalk_enabled: !!cleanConfig.dingtalk_enabled,
        telegram_enabled: !!cleanConfig.telegram_enabled,
        email_enabled: !!cleanConfig.email_enabled,
        serverchan_enabled: !!cleanConfig.serverchan_enabled,
        feishu_enabled: !!cleanConfig.feishu_enabled,
      })
    }
  }, [config, form])

  // Switch 切换处理
  const handleToggle = (field: keyof EnabledState, value: boolean) => {
    setEnabledState(prev => ({ ...prev, [field]: value }))
    form.setFieldValue(field, value)
  }

  // 保存配置
  const saveMutation = useMutation({
    mutationFn: (values: any) => notificationApi.updateConfig(values),
    onSuccess: () => {
      message.success('配置已保存')
      refetch()
    },
    onError: (err: any) => {
      message.error(err.response?.data?.detail || '保存失败')
    }
  })
  
  // 测试通知（把当前表单值传给测试接口，避免脱敏值问题）
  const testNotification = async (channel: string) => {
    setTesting(channel)
    try {
      const formValues = form.getFieldsValue()
      const testPayload: Record<string, any> = { channel }
      
      // 根据渠道把对应的表单字段传给后端
      const channelFields: Record<string, string[]> = {
        wecom: ['wecom_webhook'],
        dingtalk: ['dingtalk_webhook', 'dingtalk_secret'],
        telegram: ['telegram_token', 'telegram_chat_id'],
        email: ['smtp_host', 'smtp_port', 'smtp_user', 'smtp_password', 'email_from', 'email_to'],
        serverchan: ['serverchan_key'],
        feishu: ['feishu_webhook', 'feishu_secret'],
      }
      
      const fields = channelFields[channel] || []
      for (const field of fields) {
        const val = formValues[field]
        if (val !== undefined && val !== null && val !== '') {
          testPayload[field] = val
        }
      }
      
      const res = await notificationApi.test(testPayload)
      if (res.data.success) {
        message.success(res.data.message)
      } else {
        message.error(res.data.message)
      }
    } catch (err: any) {
      message.error(err.response?.data?.detail || '测试失败')
    } finally {
      setTesting(null)
    }
  }
  
  // 保存
  const handleSave = (values: any) => {
    // 合并 enabled 状态到提交数据
    saveMutation.mutate({ ...values, ...enabledState })
  }
  
  if (isLoading) {
    return <Spin />
  }
  
  return (
    <div style={{ maxWidth: 800 }}>
      <Alert
        type="info"
        message="通知配置"
        description="配置交易信号推送渠道。启用后，当策略触发买入/卖出信号时，会自动推送到配置的渠道。"
        style={{ marginBottom: 16 }}
        showIcon
      />
      
      <Form
        form={form}
        layout="vertical"
        onFinish={handleSave}
      >
        {/* 企业微信 */}
        <Card 
          title={
            <Space>
              <Switch 
                checked={enabledState.wecom_enabled}
                onChange={(v) => handleToggle('wecom_enabled', v)}
              />
              企业微信
            </Space>
          }
          size="small"
          style={{ marginBottom: 16 }}
        >
          <Form.Item name="wecom_webhook" label="Webhook URL">
            <Input.Password placeholder="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx" />
          </Form.Item>
          
          <Button 
            icon={<SendOutlined />}
            onClick={() => testNotification('wecom')}
            loading={testing === 'wecom'}
            disabled={!enabledState.wecom_enabled || !form.getFieldValue('wecom_webhook')}
          >
            测试
          </Button>
        </Card>
        
        {/* 钉钉 */}
        <Card 
          title={
            <Space>
              <Switch 
                checked={enabledState.dingtalk_enabled}
                onChange={(v) => handleToggle('dingtalk_enabled', v)}
              />
              钉钉
            </Space>
          }
          size="small"
          style={{ marginBottom: 16 }}
        >
          <Row gutter={16}>
            <Col span={16}>
              <Form.Item name="dingtalk_webhook" label="Webhook URL">
                <Input.Password placeholder="https://oapi.dingtalk.com/robot/send?access_token=xxx" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="dingtalk_secret" label="加签密钥（可选）">
                <Input.Password placeholder="SECxxx" />
              </Form.Item>
            </Col>
          </Row>
          
          <Button 
            icon={<SendOutlined />}
            onClick={() => testNotification('dingtalk')}
            loading={testing === 'dingtalk'}
            disabled={!enabledState.dingtalk_enabled || !form.getFieldValue('dingtalk_webhook')}
          >
            测试
          </Button>
        </Card>
        
        {/* Telegram */}
        <Card 
          title={
            <Space>
              <Switch 
                checked={enabledState.telegram_enabled}
                onChange={(v) => handleToggle('telegram_enabled', v)}
              />
              Telegram
            </Space>
          }
          size="small"
          style={{ marginBottom: 16 }}
        >
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="telegram_token" label="Bot Token">
                <Input.Password placeholder="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="telegram_chat_id" label="Chat ID">
                <Input placeholder="-1001234567890" />
              </Form.Item>
            </Col>
          </Row>
          
          <Button 
            icon={<SendOutlined />}
            onClick={() => testNotification('telegram')}
            loading={testing === 'telegram'}
            disabled={!enabledState.telegram_enabled || !form.getFieldValue('telegram_token') || !form.getFieldValue('telegram_chat_id')}
          >
            测试
          </Button>
        </Card>
        
        {/* 邮件 */}
        <Card 
          title={
            <Space>
              <Switch 
                checked={enabledState.email_enabled}
                onChange={(v) => handleToggle('email_enabled', v)}
              />
              邮件
            </Space>
          }
          size="small"
          style={{ marginBottom: 16 }}
        >
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="smtp_host" label="SMTP服务器">
                <Input placeholder="smtp.gmail.com" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="smtp_port" label="端口">
                <InputNumber style={{ width: '100%' }} min={1} max={65535} />
              </Form.Item>
            </Col>
          </Row>
          
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="smtp_user" label="用户名">
                <Input placeholder="your@email.com" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="smtp_password" label="密码/授权码">
                <Input.Password />
              </Form.Item>
            </Col>
          </Row>
          
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="email_from" label="发件人">
                <Input placeholder="your@email.com" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="email_to" label="收件人">
                <Input placeholder="target@email.com" />
              </Form.Item>
            </Col>
          </Row>
          
          <Button 
            icon={<SendOutlined />}
            onClick={() => testNotification('email')}
            loading={testing === 'email'}
            disabled={!enabledState.email_enabled || !form.getFieldValue('smtp_host')}
          >
            测试
          </Button>
        </Card>
        
        {/* Server酱 */}
        <Card 
          title={
            <Space>
              <Switch 
                checked={enabledState.serverchan_enabled}
                onChange={(v) => handleToggle('serverchan_enabled', v)}
              />
              Server酱（微信推送）
            </Space>
          }
          size="small"
          style={{ marginBottom: 16 }}
        >
          <Form.Item name="serverchan_key" label="SendKey">
            <Input.Password placeholder="SCTxxx" />
          </Form.Item>
          
          <Button 
            icon={<SendOutlined />}
            onClick={() => testNotification('serverchan')}
            loading={testing === 'serverchan'}
            disabled={!enabledState.serverchan_enabled || !form.getFieldValue('serverchan_key')}
          >
            测试
          </Button>
        </Card>
        
        {/* 飞书 */}
        <Card 
          title={
            <Space>
              <Switch 
                checked={enabledState.feishu_enabled}
                onChange={(v) => handleToggle('feishu_enabled', v)}
              />
              飞书
            </Space>
          }
          size="small"
          style={{ marginBottom: 16 }}
        >
          <Form.Item name="feishu_webhook" label="Webhook URL">
            <Input.Password placeholder="https://open.feishu.cn/open-apis/bot/v2/hook/xxx" />
          </Form.Item>
          
          <Form.Item name="feishu_secret" label="签名密钥（可选）">
            <Input.Password placeholder="用于签名验证" />
          </Form.Item>
          
          <Button 
            icon={<SendOutlined />}
            onClick={() => testNotification('feishu')}
            loading={testing === 'feishu'}
            disabled={!enabledState.feishu_enabled || !form.getFieldValue('feishu_webhook')}
          >
            测试
          </Button>
        </Card>
        
        <Divider>通知设置</Divider>
        
        <Card size="small">
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="notify_on_buy" valuePropName="checked" label="买入信号通知">
                <Switch />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="notify_on_sell" valuePropName="checked" label="卖出信号通知">
                <Switch />
              </Form.Item>
            </Col>
          </Row>
          
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="quiet_hours_start" label="静默时段开始（小时）">
                <InputNumber min={0} max={23} style={{ width: '100%' }} placeholder="23" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="quiet_hours_end" label="静默时段结束（小时）">
                <InputNumber min={0} max={23} style={{ width: '100%' }} placeholder="7" />
              </Form.Item>
            </Col>
          </Row>
          
          <Form.Item name="signal_channels" label="信号通知渠道">
            <Select mode="multiple" placeholder="选择通知渠道">
              <Select.Option value="wecom">企业微信</Select.Option>
              <Select.Option value="dingtalk">钉钉</Select.Option>
              <Select.Option value="feishu">飞书</Select.Option>
              <Select.Option value="telegram">Telegram</Select.Option>
              <Select.Option value="email">邮件</Select.Option>
              <Select.Option value="serverchan">Server酱</Select.Option>
            </Select>
          </Form.Item>
        </Card>
        
        <div style={{ marginTop: 16, textAlign: 'right' }}>
          <Button 
            type="primary" 
            htmlType="submit"
            icon={<CheckCircleOutlined />}
            loading={saveMutation.isPending}
          >
            保存配置
          </Button>
        </div>
      </Form>
    </div>
  )
}

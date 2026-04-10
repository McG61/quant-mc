import { Empty, Button, Typography } from 'antd'
import { InboxOutlined, SearchOutlined, FileAddOutlined } from '@ant-design/icons'

const { Text } = Typography

interface EmptyStateProps {
  type?: 'default' | 'search' | 'data' | 'error'
  title?: string
  description?: string
  action?: {
    text: string
    onClick: () => void
  }
}

/**
 * 通用空状态组件
 */
export function EmptyState({ type = 'default', title, description, action }: EmptyStateProps) {
  const config = {
    default: {
      icon: <InboxOutlined style={{ fontSize: 48, color: '#bfbfbf' }} />,
      title: title || '暂无数据',
      description: description || '这里还没有任何内容'
    },
    search: {
      icon: <SearchOutlined style={{ fontSize: 48, color: '#bfbfbf' }} />,
      title: title || '未找到结果',
      description: description || '尝试使用不同的关键词搜索'
    },
    data: {
      icon: <FileAddOutlined style={{ fontSize: 48, color: '#bfbfbf' }} />,
      title: title || '暂无数据',
      description: description || '点击按钮添加第一条数据'
    },
    error: {
      icon: <InboxOutlined style={{ fontSize: 48, color: '#ff4d4f' }} />,
      title: title || '加载失败',
      description: description || '数据加载失败，请稍后重试'
    }
  }

  const { icon, title: defaultTitle, description: defaultDesc } = config[type]

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '48px 24px',
      textAlign: 'center'
    }}>
      {icon}
      <Text strong style={{ fontSize: 16, marginTop: 16, color: '#262626' }}>
        {defaultTitle}
      </Text>
      <Text type="secondary" style={{ marginTop: 8, maxWidth: 300 }}>
        {defaultDesc}
      </Text>
      {action && (
        <Button type="primary" onClick={action.onClick} style={{ marginTop: 24 }}>
          {action.text}
        </Button>
      )}
    </div>
  )
}

/**
 * 表格空状态
 */
export function TableEmpty({ 
  title = '暂无数据', 
  description = '点击添加按钮添加数据',
  onAdd 
}: { 
  title?: string
  description?: string
  onAdd?: () => void 
}) {
  return (
    <Empty
      image={Empty.PRESENTED_IMAGE_SIMPLE}
      description={
        <span>
          <Text strong>{title}</Text>
          <br />
          <Text type="secondary">{description}</Text>
        </span>
      }
    >
      {onAdd && <Button type="primary" onClick={onAdd}>添加数据</Button>}
    </Empty>
  )
}

/**
 * 搜索空状态
 */
export function SearchEmpty({ 
  keyword,
  onReset 
}: { 
  keyword?: string
  onReset?: () => void 
}) {
  return (
    <Empty
      image={Empty.PRESENTED_IMAGE_SIMPLE}
      description={
        <span>
          未找到 {keyword && <Text strong>"{keyword}"</Text>} 相关结果
          <br />
          <Text type="secondary">尝试使用不同的关键词</Text>
        </span>
      }
    >
      {onReset && <Button onClick={onReset}>清除搜索</Button>}
    </Empty>
  )
}

export default EmptyState

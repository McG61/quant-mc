import { Spin } from 'antd'
import { LoadingOutlined } from '@ant-design/icons'

interface LoadingProps {
  tip?: string
  size?: 'small' | 'default' | 'large'
  fullScreen?: boolean
}

/**
 * 通用加载状态组件
 */
export function Loading({ tip = '加载中...', size = 'default', fullScreen = false }: LoadingProps) {
  const content = (
    <div style={{ 
      display: 'flex', 
      flexDirection: 'column',
      alignItems: 'center', 
      justifyContent: 'center',
      padding: size === 'large' ? '48px' : size === 'small' ? '16px' : '24px'
    }}>
      <Spin 
        indicator={<LoadingOutlined style={{ fontSize: size === 'large' ? 48 : size === 'small' ? 20 : 32 }} spin />} 
        size={size}
      />
      {tip && <div style={{ marginTop: 16, color: '#666' }}>{tip}</div>}
    </div>
  )

  if (fullScreen) {
    return (
      <div style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: 'rgba(255, 255, 255, 0.8)',
        zIndex: 1000
      }}>
        {content}
      </div>
    )
  }

  return content
}

/**
 * 页面级加载状态
 */
export function PageLoading({ tip = '页面加载中...' }: { tip?: string }) {
  return (
    <div style={{
      height: '100vh',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center'
    }}>
      <Loading tip={tip} size="large" />
    </div>
  )
}

/**
 * 卡片级加载状态
 */
export function CardLoading({ tip = '加载中...' }: { tip?: string }) {
  return (
    <div style={{
      height: 200,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center'
    }}>
      <Loading tip={tip} />
    </div>
  )
}

export default Loading

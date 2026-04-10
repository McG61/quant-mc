import { Result, Button, Typography } from 'antd'
import { ReloadOutlined, HomeOutlined, BugOutlined } from '@ant-design/icons'

const { Paragraph, Text } = Typography

interface ErrorDisplayProps {
  title?: string
  message?: string
  error?: Error | null
  onRetry?: () => void
  onHome?: () => void
  showDetails?: boolean
}

/**
 * 错误显示组件
 */
export function ErrorDisplay({
  title = '加载失败',
  message = '抱歉，数据加载出现问题',
  error,
  onRetry,
  onHome,
  showDetails = false
}: ErrorDisplayProps) {
  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '48px 24px',
      minHeight: 200
    }}>
      <Result
        status="error"
        title={title}
        subTitle={message}
        extra={[
          onRetry && (
            <Button key="retry" type="primary" icon={<ReloadOutlined />} onClick={onRetry}>
              重试
            </Button>
          ),
          onHome && (
            <Button key="home" icon={<HomeOutlined />} onClick={onHome}>
              返回首页
            </Button>
          )
        ].filter(Boolean)}
      >
        {showDetails && error && (
          <div style={{ textAlign: 'left', maxWidth: 500, margin: '0 auto' }}>
            <Paragraph>
              <Text strong>错误详情：</Text>
            </Paragraph>
            <Paragraph>
              <Text type="danger">{error.message}</Text>
            </Paragraph>
            {error.stack && (
              <pre style={{
                fontSize: 12,
                overflow: 'auto',
                maxHeight: 200,
                background: '#f5f5f5',
                padding: 12,
                borderRadius: 4
              }}>
                {error.stack}
              </pre>
            )}
          </div>
        )}
      </Result>
    </div>
  )
}

/**
 * 网络错误组件
 */
export function NetworkError({ onRetry }: { onRetry?: () => void }) {
  return (
    <ErrorDisplay
      title="网络错误"
      message="请检查网络连接后重试"
      onRetry={onRetry}
    />
  )
}

/**
 * 404 错误组件
 */
export function NotFound({ onHome }: { onHome?: () => void }) {
  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      height: '100%',
      minHeight: 400
    }}>
      <Result
        status="404"
        title="页面不存在"
        subTitle="抱歉，您访问的页面不存在"
        extra={
          onHome && (
            <Button type="primary" onClick={onHome}>
              返回首页
            </Button>
          )
        }
      />
    </div>
  )
}

/**
 * 403 错误组件
 */
export function Forbidden({ onHome }: { onHome?: () => void }) {
  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      height: '100%',
      minHeight: 400
    }}>
      <Result
        status="403"
        title="无访问权限"
        subTitle="抱歉，您没有权限访问此页面"
        extra={
          onHome && (
            <Button type="primary" onClick={onHome}>
              返回首页
            </Button>
          )
        }
      />
    </div>
  )
}

/**
 * 数据加载错误组件（用于 Query 错误）
 */
export function QueryError({ 
  error, 
  onRetry 
}: { 
  error: Error 
  onRetry?: () => void 
}) {
  const isNetworkError = error.message.includes('Network') || 
                         error.message.includes('fetch') ||
                         error.message.includes('timeout')

  if (isNetworkError) {
    return <NetworkError onRetry={onRetry} />
  }

  return (
    <ErrorDisplay
      title="数据加载失败"
      message={error.message || '请稍后重试'}
      error={error}
      onRetry={onRetry}
      showDetails={import.meta.env.DEV}
    />
  )
}

export default ErrorDisplay

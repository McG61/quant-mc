import { Component, ErrorInfo, ReactNode } from 'react'
import { Result, Button, Collapse, Typography } from 'antd'

const { Text, Paragraph } = Typography

interface Props {
  children: ReactNode
  fallback?: ReactNode
  onError?: (error: Error, errorInfo: ErrorInfo) => void
}

interface State {
  hasError: boolean
  error: Error | null
  errorInfo: ErrorInfo | null
  eventId: string | null
}

class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null,
      eventId: null
    }
  }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('ErrorBoundary caught an error:', error, errorInfo)
    
    // 调用外部错误处理回调
    this.props.onError?.(error, errorInfo)
    
    // 上报到 Sentry
    let eventId: string | null = null
    try {
      // 动态导入 Sentry，避免未安装时报错
      import('../utils/sentry').then(({ captureError }) => {
        eventId = captureError(error, {
          componentStack: errorInfo.componentStack,
          url: window.location.href,
          userAgent: navigator.userAgent,
          timestamp: new Date().toISOString()
        })
        this.setState({ eventId })
      }).catch(() => {
        // Sentry 未安装，忽略
      })
    } catch {
      // Sentry 未配置，忽略
    }
    
    this.setState({ errorInfo })
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null, errorInfo: null, eventId: null })
  }

  handleReload = () => {
    window.location.reload()
  }

  handleGoHome = () => {
    window.location.href = '/'
  }

  handleCopyError = () => {
    const { error, errorInfo } = this.state
    const errorText = `
错误信息: ${error?.message}
错误堆栈: ${error?.stack}
组件堆栈: ${errorInfo?.componentStack}
URL: ${window.location.href}
时间: ${new Date().toLocaleString()}
    `.trim()
    
    navigator.clipboard.writeText(errorText).then(() => {
      // 可以添加 toast 提示
    })
  }

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback
      }

      const isDev = import.meta.env.DEV
      const { error, errorInfo, eventId } = this.state

      return (
        <div style={{ 
          height: '100vh', 
          display: 'flex', 
          alignItems: 'center', 
          justifyContent: 'center',
          background: '#f0f2f5',
          padding: '24px'
        }}>
          <div style={{ maxWidth: '600px', width: '100%' }}>
            <Result
              status="error"
              title="页面出错了"
              subTitle={
                <div>
                  <Paragraph type="secondary">
                    抱歉，页面遇到了一些问题。请尝试刷新页面或返回首页。
                  </Paragraph>
                  {eventId && (
                    <Text type="secondary" style={{ fontSize: '12px' }}>
                      错误ID: {eventId}
                    </Text>
                  )}
                </div>
              }
              extra={[
                <Button type="primary" key="home" onClick={this.handleGoHome}>
                  返回首页
                </Button>,
                <Button key="reset" onClick={this.handleReset}>
                  重试
                </Button>,
                <Button key="reload" onClick={this.handleReload}>
                  刷新页面
                </Button>,
                isDev && (
                  <Button key="copy" onClick={this.handleCopyError}>
                    复制错误信息
                  </Button>
                )
              ].filter(Boolean)}
            />
            
            {/* 开发环境显示详细错误 */}
            {isDev && error && (
              <Collapse
                style={{ marginTop: '16px', textAlign: 'left' }}
                items={[
                  {
                    key: '1',
                    label: '错误详情（仅开发环境可见）',
                    children: (
                      <div>
                        <Paragraph>
                          <Text strong>错误信息：</Text>
                          <Text type="danger">{error.message}</Text>
                        </Paragraph>
                        
                        {error.stack && (
                          <Paragraph>
                            <Text strong>错误堆栈：</Text>
                            <pre style={{ 
                              fontSize: '12px', 
                              overflow: 'auto',
                              maxHeight: '200px',
                              background: '#f5f5f5',
                              padding: '8px',
                              borderRadius: '4px'
                            }}>
                              {error.stack}
                            </pre>
                          </Paragraph>
                        )}
                        
                        {errorInfo?.componentStack && (
                          <Paragraph>
                            <Text strong>组件堆栈：</Text>
                            <pre style={{ 
                              fontSize: '12px', 
                              overflow: 'auto',
                              maxHeight: '200px',
                              background: '#f5f5f5',
                              padding: '8px',
                              borderRadius: '4px'
                            }}>
                              {errorInfo.componentStack}
                            </pre>
                          </Paragraph>
                        )}
                      </div>
                    )
                  }
                ]}
              />
            )}
          </div>
        </div>
      )
    }

    return this.props.children
  }
}

export default ErrorBoundary

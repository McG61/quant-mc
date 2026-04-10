import { Alert } from 'antd'

interface ErrorMessageProps {
  error: any
  onRetry?: () => void
}

export default function ErrorMessage({ error, onRetry }: ErrorMessageProps) {
  const getErrorMessage = (error: any): string => {
    if (!error) return '未知错误'
    
    // Axios 错误
    if (error.response) {
      const { status, data } = error.response
      if (status === 404) return '资源不存在'
      if (status === 401) return '未授权，请先登录'
      if (status === 403) return '无权限访问'
      if (status === 500) return '服务器内部错误'
      if (data?.detail) return data.detail
      return `请求失败 (${status})`
    }
    
    // 网络错误
    if (error.message?.includes('Network Error')) {
      return '网络连接失败，请检查网络'
    }
    
    // 超时
    if (error.code === 'ECONNABORTED') {
      return '请求超时，请稍后重试'
    }
    
    // 其他错误
    return error.message || '操作失败'
  }

  return (
    <Alert
      message="出错了"
      description={getErrorMessage(error)}
      type="error"
      showIcon
      closable
      onClose={onRetry}
      action={
        onRetry && (
          <button 
            onClick={onRetry}
            style={{
              background: 'transparent',
              border: '1px solid #ff4d4f',
              color: '#ff4d4f',
              padding: '2px 8px',
              borderRadius: 4,
              cursor: 'pointer'
            }}
          >
            重试
          </button>
        )
      }
    />
  )
}

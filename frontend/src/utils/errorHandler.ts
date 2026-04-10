import { AxiosError } from 'axios'
import { message } from 'antd'

/**
 * 统一的错误处理函数
 */
export function handleApiError(error: any, showMessage: boolean = true): string {
  const errorMessage = getErrorMessage(error)
  
  if (showMessage) {
    message.error(errorMessage)
  }
  
  return errorMessage
}

/**
 * 获取错误消息
 */
export function getErrorMessage(error: any): string {
  if (!error) return '未知错误'
  
  // Axios 错误
  if (error.isAxiosError || error.response) {
    const axiosError = error as AxiosError<any>
    
    if (axiosError.response) {
      const { status, data } = axiosError.response
      
      // 后端返回的错误消息
      if (data?.detail) {
        return data.detail
      }
      
      // HTTP 状态码错误
      switch (status) {
        case 400:
          return '请求参数错误'
        case 401:
          return '未授权，请先登录'
        case 403:
          return '无权限访问'
        case 404:
          return '资源不存在'
        case 409:
          return '资源冲突'
        case 422:
          return '数据验证失败'
        case 429:
          return '请求过于频繁，请稍后重试'
        case 500:
          return '服务器内部错误'
        case 502:
          return '服务器网关错误'
        case 503:
          return '服务暂时不可用'
        default:
          return `请求失败 (${status})`
      }
    }
    
    // 网络错误
    if (axiosError.message?.includes('Network Error')) {
      return '网络连接失败，请检查网络'
    }
    
    // 超时
    if (axiosError.code === 'ECONNABORTED' || axiosError.message?.includes('timeout')) {
      return '请求超时，请稍后重试'
    }
  }
  
  // 标准错误对象
  if (error.message) {
    return error.message
  }
  
  // 字符串错误
  if (typeof error === 'string') {
    return error
  }
  
  return '操作失败，请稍后重试'
}

/**
 * 判断是否应该重试
 */
export function shouldRetry(error: any): boolean {
  // 网络错误可以重试
  if (error?.message?.includes('Network Error')) {
    return true
  }
  
  // 超时可以重试
  if (error?.code === 'ECONNABORTED') {
    return true
  }
  
  // 5xx 错误可以重试
  const status = error?.response?.status
  if (status >= 500 && status < 600) {
    return true
  }
  
  // 429 (Too Many Requests) 可以重试
  if (status === 429) {
    return true
  }
  
  return false
}

/**
 * 安全的 JSON 解析
 */
export function safeJsonParse<T>(text: string, fallback: T): T {
  try {
    return JSON.parse(text)
  } catch {
    return fallback
  }
}

/**
 * 安全的数字转换
 */
export function safeNumber(value: any, fallback: number = 0): number {
  if (value === null || value === undefined || value === '') {
    return fallback
  }
  const num = Number(value)
  return isNaN(num) ? fallback : num
}

/**
 * 安全的字符串
 */
export function safeString(value: any, fallback: string = ''): string {
  if (value === null || value === undefined) {
    return fallback
  }
  return String(value)
}

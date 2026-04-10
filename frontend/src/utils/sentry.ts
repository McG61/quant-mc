/**
 * Sentry 错误监控配置
 * 
 * 使用方式:
 * 1. 安装依赖: npm install @sentry/react
 * 2. 配置环境变量: VITE_SENTRY_DSN=https://xxx@sentry.io/xxx
 * 3. 在 main.tsx 中调用 initSentry()
 */

type SentryLevel = 'info' | 'warning' | 'error' | 'fatal'

// Sentry 是否已初始化
let sentryInitialized = false

/**
 * 初始化 Sentry
 * 如果未安装 @sentry/react 或未配置 DSN，会静默跳过
 */
export async function initSentry() {
  const dsn = import.meta.env.VITE_SENTRY_DSN
  const environment = import.meta.env.VITE_ENVIRONMENT || import.meta.env.MODE
  
  if (!dsn) {
    console.log('[Sentry] DSN not configured, skipping initialization')
    return false
  }
  
  try {
    const Sentry = await import('@sentry/react')
    
    Sentry.init({
      dsn,
      environment,
      integrations: [
        Sentry.browserTracingIntegration(),
        Sentry.replayIntegration({
          maskAllText: false,
          blockAllMedia: false,
        }),
      ],
      // 性能监控采样率
      tracesSampleRate: 0.1,
      // Session Replay 采样率
      replaysSessionSampleRate: 0.1,
      replaysOnErrorSampleRate: 1.0,
      // 忽略特定错误
      ignoreErrors: [
        // 浏览器扩展错误
        'ResizeObserver loop limit exceeded',
        'Network error',
        // 随机浏览器错误
        'Non-Error promise rejection captured',
      ],
    })
    
    sentryInitialized = true
    console.log('[Sentry] Initialized successfully')
    return true
  } catch (error) {
    console.warn('[Sentry] Failed to initialize:', error)
    return false
  }
}

/**
 * 捕获错误并发送到 Sentry
 */
export function captureError(error: Error | unknown, context?: Record<string, any>): string | null {
  if (!sentryInitialized) {
    console.error('[Sentry] Not initialized, error:', error, context)
    return null
  }
  
  try {
    // 动态导入以避免循环依赖
    import('@sentry/react').then(Sentry => {
      Sentry.captureException(error, { 
        extra: context,
        level: 'error'
      })
    })
    return Date.now().toString(36) // 返回临时 ID
  } catch {
    return null
  }
}

/**
 * 捕获消息并发送到 Sentry
 */
export function captureMessage(message: string, level: SentryLevel = 'info'): void {
  if (!sentryInitialized) {
    console.log(`[Sentry] Message (${level}):`, message)
    return
  }
  
  try {
    import('@sentry/react').then(Sentry => {
      Sentry.captureMessage(message, level)
    })
  } catch {
    // 静默失败
  }
}

/**
 * 设置用户上下文
 */
export function setUserContext(user: { id: string; username?: string; email?: string } | null): void {
  if (!sentryInitialized) return
  
  try {
    import('@sentry/react').then(Sentry => {
      if (user) {
        Sentry.setUser(user)
      } else {
        Sentry.setUser(null)
      }
    })
  } catch {
    // 静默失败
  }
}

/**
 * 添加面包屑（用于追踪用户行为）
 */
export function addBreadcrumb(category: string, message: string, data?: Record<string, any>): void {
  if (!sentryInitialized) return
  
  try {
    import('@sentry/react').then(Sentry => {
      Sentry.addBreadcrumb({
        category,
        message,
        data,
        level: 'info',
      })
    })
  } catch {
    // 静默失败
  }
}

/**
 * 包装异步函数，自动捕获错误
 */
export function withErrorBoundary<T extends (...args: any[]) => Promise<any>>(
  fn: T,
  context?: string
): T {
  return (async (...args: Parameters<T>) => {
    try {
      return await fn(...args)
    } catch (error) {
      captureError(error, { context, args: args.map(a => typeof a) })
      throw error
    }
  }) as T
}

// 导出类型
export type { SentryLevel }

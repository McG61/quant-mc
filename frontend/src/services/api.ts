import axios, { AxiosError } from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000  // 回测可能较慢
})

// 全局错误拦截器
api.interceptors.response.use(
  response => response,
  (error: AxiosError<any>) => {
    // 不在拦截器里弹错误消息，让组件自己处理
    // 但可以在这里记录日志
    console.error('API Error:', {
      url: error.config?.url,
      method: error.config?.method,
      status: error.response?.status,
      data: error.response?.data,
      message: error.message
    })
    
    return Promise.reject(error)
  }
)

// === 股票相关 ===
export const stockApi = {
  list: () => api.get('/stocks/'),
  get: (code: string) => api.get(`/stocks/${code}`),
  create: (data: { code: string; name?: string }) => api.post('/stocks/', data),
  update: (code: string, data: { name?: string; status?: string }) => api.patch(`/stocks/${code}`, data),
  delete: (code: string) => api.delete(`/stocks/${code}`),
  sync: (code: string) => api.post(`/stocks/${code}/sync`),
  syncAll: () => api.post('/stocks/sync-all'),
}

// === 策略相关 ===
export const strategyApi = {
  list: () => api.get('/strategies/'),
  get: (id: number) => api.get(`/strategies/${id}`),
  create: (data: { name: string; type: string; params?: string; description?: string }) => 
    api.post('/strategies/', data),
  update: (id: number, data: { name?: string; params?: string; enabled?: boolean }) => 
    api.patch(`/strategies/${id}`, data),
  delete: (id: number) => api.delete(`/strategies/${id}`),
  subscribe: (stockCode: string, strategyId: number) => 
    api.post('/strategies/subscribe', { stock_code: stockCode, strategy_id: strategyId }),
  unsubscribe: (stockCode: string, strategyId: number) => 
    api.delete('/strategies/subscribe', { params: { stock_code: stockCode, strategy_id: strategyId } }),
  getSubscriptions: (stockCode: string) => 
    api.get(`/strategies/stock/${stockCode}/subscriptions`),
}

// === 信号相关 ===
export const signalApi = {
  list: (params?: { stock_code?: string; signal_type?: string; limit?: number }) => 
    api.get('/signals/', { params }),
  generate: () => api.post('/signals/generate'),
  ack: (id: number) => api.patch(`/signals/${id}/ack`),
  latest: (limit?: number) => api.get('/signals/latest', { params: { limit } }),
}

// === K线相关 ===
export const klineApi = {
  get: (stockCode: string, params?: { start_date?: string; end_date?: string; limit?: number }) =>
    api.get(`/klines/${stockCode}`, { params }),
  getIndicators: (stockCode: string, params?: { ma?: string; macd?: boolean; rsi?: number; limit?: number }) =>
    api.get(`/klines/${stockCode}/indicators`, { params }),
}

// === 数据增强 ===
export const enhancedApi = {
  getMoneyFlow: (stockCode: string, days?: number) => 
    api.get(`/enhanced/money-flow/${stockCode}`, { params: { days } }),
  syncMoneyFlow: (stockCode: string, days?: number) => 
    api.post(`/enhanced/money-flow/${stockCode}/sync`, null, { params: { days } }),
  getSectors: (stockCode: string) => 
    api.get(`/enhanced/sectors/${stockCode}`),
  syncSectors: (stockCode: string) => 
    api.post(`/enhanced/sectors/${stockCode}/sync`),
  getDragonTiger: (params?: { stock_code?: string; days?: number }) => 
    api.get('/enhanced/dragon-tiger', { params }),
  syncDragonTiger: (days?: number) => 
    api.post('/enhanced/dragon-tiger/sync', null, { params: { days } }),
  syncAll: (stockCode: string) => 
    api.post(`/enhanced/sync/${stockCode}`),
  syncAllStocks: () => 
    api.post('/enhanced/sync-all'),
  getQuote: (stockCode: string) => 
    api.get(`/enhanced/quote/${stockCode}`),
  getFinancial: (stockCode: string) => 
    api.get(`/enhanced/financial/${stockCode}`),
}

// === 增强信号（批量操作） ===
export const enhancedSignalApi = {
  checkStock: (stockCode: string) => 
    api.get(`/enhanced-signals/check/${stockCode}`),
  checkBatch: (stockCodes: string[]) => 
    api.post('/enhanced-signals/check-batch', { stock_codes: stockCodes }),
  generate: (stockCodes?: string[]) => 
    api.post('/enhanced-signals/generate', { stock_codes: stockCodes }),
  getLatest: (params?: { limit?: number; direction?: 'buy' | 'sell' }) => 
    api.get('/enhanced-signals/latest', { params }),
  subscribeBatch: (stockCodes: string[], strategyIds: number[]) => 
    api.post('/enhanced-signals/subscribe-batch', { stock_codes: stockCodes, strategy_ids: strategyIds }),
  unsubscribeBatch: (stockCodes: string[], strategyIds: number[]) => 
    api.post('/enhanced-signals/unsubscribe-batch', { stock_codes: stockCodes, strategy_ids: strategyIds }),
  getBatchSubscriptions: (stockCodes: string[]) => 
    api.get('/enhanced-signals/subscriptions', { params: { stock_codes: stockCodes.join(',') } }),
  syncBatch: (stockCodes: string[], syncTypes?: string[]) => 
    api.post('/enhanced-signals/sync-batch', { 
      stock_codes: stockCodes, 
      sync_types: syncTypes || ['kline', 'money_flow', 'sectors', 'quote']
    }),
}

// === 回测 ===
export const backtestApi = {
  run: (data: {
    stock_code: string
    strategy_type: string
    params?: Record<string, any>
    start_date?: string
    end_date?: string
    initial_capital?: number
    strategy_name?: string
    save_result?: boolean
  }) => api.post('/backtest/run', data),
  
  compare: (data: {
    stock_code: string
    strategies: Array<{ name: string; type: string; params?: Record<string, any> }>
    start_date?: string
    end_date?: string
  }) => api.post('/backtest/compare', data),
  
  portfolio: (data: {
    stock_codes: string[]
    strategy_type: string
    params?: Record<string, any>
    start_date?: string
    end_date?: string
  }) => api.post('/backtest/portfolio', data),
  
  getStrategies: () => api.get('/backtest/strategies'),
  getHistory: (stockCode: string, limit?: number) => 
    api.get(`/backtest/history/${stockCode}`, { params: { limit } }),
  listHistory: (params?: { limit?: number; strategy_type?: string }) => 
    api.get('/backtest/history', { params }),
  deleteHistory: (resultId: number) => 
    api.delete(`/backtest/history/${resultId}`),
}

// === 通知配置 ===
export const notificationApi = {
  getConfig: () => api.get('/notifications/config'),
  updateConfig: (data: Record<string, any>) => api.post('/notifications/config', data),
  test: (data: Record<string, any>) => api.post('/notifications/test', data),
  getChannels: () => api.get('/notifications/channels'),
}

export default api

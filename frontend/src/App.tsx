import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Link, useLocation } from 'react-router-dom'
import { Layout, Menu, Spin } from 'antd'
import {
  StockOutlined,
  LineChartOutlined,
  BellOutlined,
  ThunderboltOutlined,
  HistoryOutlined,
  SettingOutlined
} from '@ant-design/icons'

import PageErrorBoundary from './components/PageErrorBoundary'

// 懒加载页面组件
const StocksPage = lazy(() => import('./pages/StocksPage'))
const StockDetailPage = lazy(() => import('./pages/StockDetailPage'))
const StrategiesPage = lazy(() => import('./pages/StrategiesPage'))
const SignalsPage = lazy(() => import('./pages/SignalsPage'))
const EnhancedSignalsPage = lazy(() => import('./pages/EnhancedSignalsPage'))
const BacktestPage = lazy(() => import('./pages/BacktestPage'))
const NotificationPage = lazy(() => import('./pages/NotificationPage'))

const { Header, Content, Sider } = Layout

const menuItems = [
  { key: '/stocks', icon: <StockOutlined />, label: '股票池', path: '/stocks' },
  { key: '/strategies', icon: <LineChartOutlined />, label: '策略管理', path: '/strategies' },
  { key: '/signals', icon: <BellOutlined />, label: '信号记录', path: '/signals' },
  { key: '/enhanced-signals', icon: <ThunderboltOutlined />, label: '增强信号', path: '/enhanced-signals' },
  { key: '/backtest', icon: <HistoryOutlined />, label: '策略回测', path: '/backtest' },
  { key: '/notifications', icon: <SettingOutlined />, label: '通知配置', path: '/notifications' },
]

// 加载中组件
function PageLoader() {
  return (
    <div style={{ 
      height: '100%', 
      display: 'flex', 
      alignItems: 'center', 
      justifyContent: 'center',
      minHeight: 400 
    }}>
      <Spin size="large" tip="加载中..." />
    </div>
  )
}

// 懒加载包装器
function LazyPage({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<PageLoader />}>
      {children}
    </Suspense>
  )
}

function AppLayout() {
  const location = useLocation()

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={200} theme="light">
        <div style={{
          height: 64,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: 20,
          fontWeight: 'bold',
          color: '#1890ff'
        }}>
          📈 QuantMC
        </div>
        <Menu
          mode="inline"
          selectedKeys={[location.pathname.startsWith('/stock/') ? '/stocks' : location.pathname]}
          items={menuItems.map(item => ({
            key: item.key,
            icon: item.icon,
            label: <Link to={item.path}>{item.label}</Link>
          }))}
        />
      </Sider>
      <Layout>
        <Header style={{
          background: '#fff',
          padding: '0 24px',
          display: 'flex',
          alignItems: 'center',
          boxShadow: '0 1px 4px rgba(0,0,0,0.08)'
        }}>
          <span style={{ fontSize: 18, fontWeight: 500 }}>
            A股量化交易助手
          </span>
        </Header>
        <Content style={{ margin: 24, background: '#fff', borderRadius: 8, padding: 24 }}>
          <Routes>
            <Route path="/" element={<LazyPage><PageErrorBoundary pageName="股票池"><StocksPage /></PageErrorBoundary></LazyPage>} />
            <Route path="/stocks" element={<LazyPage><PageErrorBoundary pageName="股票池"><StocksPage /></PageErrorBoundary></LazyPage>} />
            <Route path="/stock/:code" element={<LazyPage><PageErrorBoundary pageName="股票详情"><StockDetailPage /></PageErrorBoundary></LazyPage>} />
            <Route path="/strategies" element={<LazyPage><PageErrorBoundary pageName="策略管理"><StrategiesPage /></PageErrorBoundary></LazyPage>} />
            <Route path="/signals" element={<LazyPage><PageErrorBoundary pageName="信号记录"><SignalsPage /></PageErrorBoundary></LazyPage>} />
            <Route path="/enhanced-signals" element={<LazyPage><PageErrorBoundary pageName="增强信号"><EnhancedSignalsPage /></PageErrorBoundary></LazyPage>} />
            <Route path="/backtest" element={<LazyPage><PageErrorBoundary pageName="策略回测"><BacktestPage /></PageErrorBoundary></LazyPage>} />
            <Route path="/notifications" element={<LazyPage><PageErrorBoundary pageName="通知配置"><NotificationPage /></PageErrorBoundary></LazyPage>} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AppLayout />
    </BrowserRouter>
  )
}

export default App

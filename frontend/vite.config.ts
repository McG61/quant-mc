import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true
      }
    }
  },
  build: {
    // 代码分割配置
    rollupOptions: {
      output: {
        // 分包策略
        manualChunks: {
          // React 核心
          'react-vendor': ['react', 'react-dom', 'react-router-dom'],
          // Ant Design UI
          'antd-vendor': ['antd', '@ant-design/icons'],
          // 图表库
          'echarts-vendor': ['echarts', 'echarts-for-react'],
          // 数据请求
          'query-vendor': ['@tanstack/react-query', 'axios'],
          // 工具库
          'utils-vendor': ['dayjs'],
        }
      }
    },
    // 提高 chunk 大小警告阈值
    chunkSizeWarningLimit: 600
  },
  // 优化依赖预构建
  optimizeDeps: {
    include: ['react', 'react-dom', 'react-router-dom', 'antd', '@ant-design/icons']
  }
})

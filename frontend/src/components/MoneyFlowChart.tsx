import { useMemo } from 'react'
import ReactECharts from 'echarts-for-react'
import { useQuery } from '@tanstack/react-query'
import { enhancedApi } from '../services/api'
import { Spin, Card, Empty } from 'antd'

interface MoneyFlowChartProps {
  stockCode: string
}

export default function MoneyFlowChart({ stockCode }: MoneyFlowChartProps) {
  // 获取资金流向数据
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['moneyFlow', stockCode],
    queryFn: async () => {
      try {
        const res = await enhancedApi.getMoneyFlow(stockCode, 30)
        return res.data
      } catch (error) {
        console.error('获取资金流向失败:', error)
        return null
      }
    },
    retry: false
  })

  const chartOption = useMemo(() => {
    if (!data?.data?.length) return {}

    const chartData = data.data
    const dates = chartData.map((d: any) => d.date)
    
    // 安全的数据提取，确保 null/undefined 转为 0
    const safeValue = (val: any) => (val ?? 0) / 10000
    const mainInflow = chartData.map((d: any) => safeValue(d.main_net_inflow))
    const superLarge = chartData.map((d: any) => safeValue(d.super_large_net_inflow))
    const large = chartData.map((d: any) => safeValue(d.large_net_inflow))
    const medium = chartData.map((d: any) => safeValue(d.medium_net_inflow))
    const small = chartData.map((d: any) => safeValue(d.small_net_inflow))

    return {
      title: {
        text: '资金流向（近30日）',
        left: 'center',
        textStyle: { fontSize: 14 }
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: function (params: any) {
          if (!params || !params.length) return ''
          const idx = params[0].dataIndex
          const d = chartData[idx]
          if (!d) return ''
          const fmt = (v: any) => ((v ?? 0) / 10000).toFixed(0)
          return `<b>${d.date}</b><br/>
            主力: ${fmt(d.main_net_inflow)}万<br/>
            超大单: ${fmt(d.super_large_net_inflow)}万<br/>
            大单: ${fmt(d.large_net_inflow)}万<br/>
            中单: ${fmt(d.medium_net_inflow)}万<br/>
            小单: ${fmt(d.small_net_inflow)}万`
        }
      },
      legend: {
        data: ['主力净流入', '超大单', '大单', '中单', '小单'],
        top: 30
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        top: 80,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: { rotate: 45, fontSize: 10 }
      },
      yAxis: {
        type: 'value',
        name: '万元',
        axisLabel: { formatter: '{value}' }
      },
      series: [
        {
          name: '主力净流入',
          type: 'bar',
          data: mainInflow,
          itemStyle: {
            color: function (params: any) {
              return params.value >= 0 ? '#f5222d' : '#52c41a'
            }
          }
        },
        {
          name: '超大单',
          type: 'line',
          data: superLarge,
          smooth: true,
          lineStyle: { width: 1 },
          showSymbol: false,
          itemStyle: { color: '#1890ff' }
        },
        {
          name: '大单',
          type: 'line',
          data: large,
          smooth: true,
          lineStyle: { width: 1 },
          showSymbol: false,
          itemStyle: { color: '#722ed1' }
        },
        {
          name: '中单',
          type: 'line',
          data: medium,
          smooth: true,
          lineStyle: { width: 1, type: 'dashed' },
          showSymbol: false,
          itemStyle: { color: '#fa8c16' }
        },
        {
          name: '小单',
          type: 'line',
          data: small,
          smooth: true,
          lineStyle: { width: 1, type: 'dashed' },
          showSymbol: false,
          itemStyle: { color: '#13c2c2' }
        }
      ]
    }
  }, [data])

  if (isLoading) {
    return <Spin />
  }

  if (error) {
    return (
      <Card size="small">
        <div style={{ textAlign: 'center', padding: 20, color: '#ff4d4f' }}>
          加载失败
          <br />
          <a onClick={() => refetch()}>重试</a>
        </div>
      </Card>
    )
  }

  if (!data?.data?.length) {
    return <Empty description="暂无资金流向数据" />
  }

  return (
    <Card size="small" extra={<a onClick={() => refetch()}>刷新</a>}>
      <ReactECharts
        option={chartOption}
        style={{ height: 300 }}
        notMerge={true}
      />
    </Card>
  )
}

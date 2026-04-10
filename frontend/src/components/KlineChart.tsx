import { useMemo } from 'react'
import ReactECharts from 'echarts-for-react'
import { useQuery } from '@tanstack/react-query'
import { klineApi } from '../services/api'
import { Spin, Card, Button } from 'antd'

interface KlineChartProps {
  stockCode: string
  stockName: string
}

export default function KlineChart({ stockCode, stockName }: KlineChartProps) {
  // 获取K线数据 + 指标
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['klines', stockCode, 'indicators'],
    queryFn: async () => {
      try {
        const res = await klineApi.getIndicators(stockCode, {
          ma: '5,10,20',
          macd: true,
          rsi: 14,
          limit: 120
        })
        return res.data
      } catch (error) {
        console.error('获取K线数据失败:', error)
        return null
      }
    },
    retry: false
  })

  const chartOption = useMemo(() => {
    if (!data?.data) return {}

    const klineData = data.data
    const dates = klineData.map((d: any) => d.date)
    // 安全数据提取，处理 null/undefined
    const safeNumber = (val: any) => val ?? null
    const ohlc = klineData.map((d: any) => [d.open, d.close, d.low, d.high])
    const volumes = klineData.map((d: any) => d.volume ?? 0)
    
    // 均线数据
    const ma5 = klineData.map((d: any) => safeNumber(d.ma5))
    const ma10 = klineData.map((d: any) => safeNumber(d.ma10))
    const ma20 = klineData.map((d: any) => safeNumber(d.ma20))
    
    // MACD数据
    const dif = klineData.map((d: any) => safeNumber(d.dif))
    const dea = klineData.map((d: any) => safeNumber(d.dea))
    const macd = klineData.map((d: any) => safeNumber(d.macd))

    return {
      animation: false,
      legend: {
        top: 10,
        left: 'center',
        data: ['K线', 'MA5', 'MA10', 'MA20']
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        backgroundColor: 'rgba(255,255,255,0.9)',
        borderColor: '#ccc',
        textStyle: { color: '#333' },
        formatter: function (params: any) {
          const data = params[0]
          const idx = data.dataIndex
          const k = klineData[idx]
          let tip = `<b>${k.date}</b><br/>`
          tip += `开盘: ${k.open}<br/>`
          tip += `收盘: ${k.close}<br/>`
          tip += `最高: ${k.high}<br/>`
          tip += `最低: ${k.low}<br/>`
          tip += `成交量: ${(k.volume / 10000).toFixed(0)}万<br/>`
          if (k.ma5) tip += `MA5: ${k.ma5}<br/>`
          if (k.ma10) tip += `MA10: ${k.ma10}<br/>`
          if (k.ma20) tip += `MA20: ${k.ma20}<br/>`
          return tip
        }
      },
      axisPointer: {
        link: [{ xAxisIndex: 'all' }]
      },
      grid: [
        { left: '10%', right: '8%', top: 60, height: '40%' },
        { left: '10%', right: '8%', top: '55%', height: '15%' },
        { left: '10%', right: '8%', top: '75%', height: '15%' }
      ],
      xAxis: [
        {
          type: 'category',
          data: dates,
          boundaryGap: false,
          axisLine: { onZero: false },
          splitLine: { show: false },
          min: 'dataMin',
          max: 'dataMax'
        },
        {
          type: 'category',
          gridIndex: 1,
          data: dates,
          boundaryGap: false,
          axisLine: { onZero: false },
          axisTick: { show: false },
          splitLine: { show: false },
          axisLabel: { show: false },
          min: 'dataMin',
          max: 'dataMax'
        },
        {
          type: 'category',
          gridIndex: 2,
          data: dates,
          boundaryGap: false,
          axisLine: { onZero: false },
          axisTick: { show: false },
          splitLine: { show: false },
          axisLabel: { show: false },
          min: 'dataMin',
          max: 'dataMax'
        }
      ],
      yAxis: [
        { scale: true, splitArea: { show: true } },
        { scale: true, gridIndex: 1, splitNumber: 2, axisLabel: { show: false }, axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false } },
        { scale: true, gridIndex: 2, splitNumber: 2, axisLabel: { show: false }, axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false } }
      ],
      dataZoom: [
        { type: 'inside', xAxisIndex: [0, 1, 2], start: 50, end: 100 },
        { show: true, xAxisIndex: [0, 1, 2], type: 'slider', top: '92%', start: 50, end: 100 }
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: ohlc,
          itemStyle: {
            color: '#ef5350',
            color0: '#26a69a',
            borderColor: '#ef5350',
            borderColor0: '#26a69a'
          }
        },
        {
          name: 'MA5',
          type: 'line',
          data: ma5,
          smooth: true,
          lineStyle: { width: 1 },
          showSymbol: false
        },
        {
          name: 'MA10',
          type: 'line',
          data: ma10,
          smooth: true,
          lineStyle: { width: 1 },
          showSymbol: false
        },
        {
          name: 'MA20',
          type: 'line',
          data: ma20,
          smooth: true,
          lineStyle: { width: 1 },
          showSymbol: false
        },
        {
          name: '成交量',
          type: 'bar',
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: volumes,
          itemStyle: {
            color: function (params: any) {
              const idx = params.dataIndex
              const k = klineData[idx]
              return k.close >= k.open ? '#ef5350' : '#26a69a'
            }
          }
        },
        {
          name: 'MACD',
          type: 'bar',
          xAxisIndex: 2,
          yAxisIndex: 2,
          data: macd,
          itemStyle: {
            color: function (params: any) {
              return params.value >= 0 ? '#ef5350' : '#26a69a'
            }
          }
        },
        {
          name: 'DIF',
          type: 'line',
          xAxisIndex: 2,
          yAxisIndex: 2,
          data: dif,
          lineStyle: { width: 1 },
          showSymbol: false
        },
        {
          name: 'DEA',
          type: 'line',
          xAxisIndex: 2,
          yAxisIndex: 2,
          data: dea,
          lineStyle: { width: 1 },
          showSymbol: false
        }
      ]
    }
  }, [data])

  if (isLoading) {
    return (
      <Card>
        <Spin tip="加载中..." />
      </Card>
    )
  }

  if (error) {
    return (
      <Card>
        <div style={{ textAlign: 'center', padding: 40, color: '#ff4d4f' }}>
          加载K线数据失败
          <br />
          <Button type="link" onClick={() => refetch()}>重试</Button>
        </div>
      </Card>
    )
  }

  if (!data?.data?.length) {
    return (
      <Card>
        <div style={{ textAlign: 'center', padding: 40 }}>
          暂无K线数据，请先同步数据
        </div>
      </Card>
    )
  }

  return (
    <Card 
      title={`${stockName} (${stockCode}) K线图`}
      extra={
        <Button onClick={() => refetch()}>刷新</Button>
      }
    >
      <ReactECharts
        option={chartOption}
        style={{ height: 600 }}
        notMerge={true}
        lazyUpdate={true}
      />
    </Card>
  )
}

import { useQuery } from '@tanstack/react-query'
import { enhancedApi } from '../services/api'
import { Card, Descriptions, Tag, Spin, Empty, Row, Col } from 'antd'
import ErrorMessage from './ErrorMessage'

interface StockOverviewProps {
  stockCode: string
}

// 安全的数字格式化函数
const safeToFixed = (value: any, digits: number = 2): string => {
  if (value === null || value === undefined) return '-'
  const num = Number(value)
  if (isNaN(num)) return '-'
  return num.toFixed(digits)
}

export default function StockOverview({ stockCode }: StockOverviewProps) {
  // 获取实时行情
  const { data: quote, isLoading: loadingQuote, error: quoteError } = useQuery({
    queryKey: ['quote', stockCode],
    queryFn: async () => {
      try {
        const res = await enhancedApi.getQuote(stockCode)
        return res.data
      } catch (error) {
        console.error('获取行情失败:', error)
        return null
      }
    },
    retry: false
  })

  // 获取板块信息
  const { data: sectors, isLoading: loadingSectors } = useQuery({
    queryKey: ['sectors', stockCode],
    queryFn: async () => {
      try {
        const res = await enhancedApi.getSectors(stockCode)
        return res.data
      } catch (error) {
        console.error('获取板块失败:', error)
        return null
      }
    },
    retry: false
  })

  // 获取财务指标
  const { data: financial } = useQuery({
    queryKey: ['financial', stockCode],
    queryFn: async () => {
      try {
        const res = await enhancedApi.getFinancial(stockCode)
        return res.data
      } catch (error) {
        console.error('获取财务数据失败:', error)
        return null
      }
    },
    retry: false
  })

  if (loadingQuote) {
    return <Spin />
  }

  // 显示错误
  if (quoteError && !quote) {
    return (
      <ErrorMessage 
        error={quoteError} 
        onRetry={() => window.location.reload()}
      />
    )
  }

  return (
    <Row gutter={16}>
      {/* 实时行情 */}
      <Col span={12}>
        <Card title="实时行情" size="small">
          {quote ? (
            <Descriptions column={2} size="small">
              <Descriptions.Item label="最新价">
                <span style={{ fontSize: 18, fontWeight: 'bold', color: Number(quote.change_pct) >= 0 ? '#f5222d' : '#52c41a' }}>
                  ¥{safeToFixed(quote.price)}
                </span>
              </Descriptions.Item>
              <Descriptions.Item label="涨跌幅">
                <Tag color={Number(quote.change_pct) >= 0 ? 'red' : 'green'}>
                  {Number(quote.change_pct) >= 0 ? '+' : ''}{safeToFixed(quote.change_pct)}%
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="成交额">{safeToFixed(quote.amount / 100000000)}亿</Descriptions.Item>
              <Descriptions.Item label="换手率">{safeToFixed(quote.turnover_rate)}%</Descriptions.Item>
              <Descriptions.Item label="市盈率(PE)">{safeToFixed(quote.pe_ratio)}</Descriptions.Item>
              <Descriptions.Item label="市净率(PB)">{safeToFixed(quote.pb_ratio)}</Descriptions.Item>
              <Descriptions.Item label="总市值">{safeToFixed(quote.total_market_value / 100000000)}亿</Descriptions.Item>
              <Descriptions.Item label="流通市值">{safeToFixed(quote.circulating_market_value / 100000000)}亿</Descriptions.Item>
            </Descriptions>
          ) : (
            <Empty description="暂无行情数据" />
          )}
        </Card>
      </Col>

      {/* 板块信息 */}
      <Col span={12}>
        <Card title="所属板块" size="small">
          {loadingSectors ? <Spin /> : (
            <div>
              <div style={{ marginBottom: 12 }}>
                <span style={{ fontWeight: 'bold', marginRight: 8 }}>行业：</span>
                {sectors?.sectors?.industry?.length ? (
                  sectors.sectors.industry.map((name: string) => (
                    <Tag key={name} color="blue">{name}</Tag>
                  ))
                ) : <span style={{ color: '#999' }}>暂无</span>}
              </div>
              <div>
                <span style={{ fontWeight: 'bold', marginRight: 8 }}>概念：</span>
                <div style={{ marginTop: 4 }}>
                  {sectors?.sectors?.concept?.length ? (
                    sectors.sectors.concept.slice(0, 10).map((name: string) => (
                      <Tag key={name} style={{ marginBottom: 4 }}>{name}</Tag>
                    ))
                  ) : <span style={{ color: '#999' }}>暂无</span>}
                </div>
              </div>
            </div>
          )}
        </Card>
      </Col>

      {/* 财务指标 */}
      {financial && (
        <Col span={24} style={{ marginTop: 16 }}>
          <Card title="财务指标" size="small">
            <Descriptions column={4} size="small">
              <Descriptions.Item label="每股收益(EPS)">{safeToFixed(financial.eps)}</Descriptions.Item>
              <Descriptions.Item label="每股净资产">{safeToFixed(financial.bvps)}</Descriptions.Item>
              <Descriptions.Item label="净资产收益率(ROE)">{safeToFixed(financial.roe)}%</Descriptions.Item>
              <Descriptions.Item label="销售毛利率">{safeToFixed(financial.gross_margin)}%</Descriptions.Item>
            </Descriptions>
          </Card>
        </Col>
      )}
    </Row>
  )
}

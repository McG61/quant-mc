import { UseQueryResult, UseMutationResult } from '@tanstack/react-query'
import { Loading, CardLoading, PageLoading } from './Loading'
import { QueryError } from './ErrorDisplay'
import { EmptyState } from './EmptyState'

interface QueryWrapperProps<T> {
  query: UseQueryResult<T>
  children: (data: T) => React.ReactNode
  loading?: React.ReactNode
  error?: React.ReactNode
  empty?: boolean | ((data: T) => boolean)
  emptyText?: string
  onRetry?: () => void
  cardMode?: boolean
  pageMode?: boolean
}

/**
 * React Query 包装组件
 * 统一处理加载、错误、空状态
 */
export function QueryWrapper<T>({
  query,
  children,
  loading,
  error,
  empty = false,
  emptyText = '暂无数据',
  onRetry,
  cardMode = false,
  pageMode = false
}: QueryWrapperProps<T>) {
  // 加载状态
  if (query.isLoading) {
    if (loading) return <>{loading}</>
    if (pageMode) return <PageLoading />
    if (cardMode) return <CardLoading />
    return <Loading />
  }

  // 错误状态
  if (query.isError) {
    if (error) return <>{error}</>
    return <QueryError error={query.error as Error} onRetry={onRetry || query.refetch} />
  }

  // 成功状态
  const data = query.data

  // 空状态检查
  if (empty) {
    const isEmpty = typeof empty === 'function' ? empty(data) : empty && (!data || (Array.isArray(data) && data.length === 0))
    if (isEmpty) {
      return <EmptyState type="data" description={emptyText} />
    }
  }

  return <>{children(data)}</>
}

interface MutationWrapperProps<T, V> {
  mutation: UseMutationResult<T, Error, V>
  children: (mutate: (variables: V) => void, data: T | undefined) => React.ReactNode
  loading?: React.ReactNode
  error?: React.ReactNode
}

/**
 * React Mutation 包装组件
 * 统一处理加载和错误状态
 */
export function MutationWrapper<T, V>({
  mutation,
  children,
  loading,
  error
}: MutationWrapperProps<T, V>) {
  // 加载状态覆盖
  if (mutation.isPending && loading) {
    return <>{loading}</>
  }

  // 错误状态（可选显示）
  // 大多数情况下，mutation 错误由 Toast 或 Message 处理

  return <>{children(mutation.mutate, mutation.data)}</>
}

/**
 * 查询状态 Hook
 * 返回查询状态的布尔值，便于条件渲染
 */
export function useQueryStatus(query: UseQueryResult) {
  return {
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    isSuccess: query.isSuccess,
    isStale: query.isStale,
    isEmpty: !query.data || (Array.isArray(query.data) && query.data.length === 0),
    refetch: query.refetch
  }
}

export default QueryWrapper

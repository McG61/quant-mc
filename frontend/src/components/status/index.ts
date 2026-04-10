/**
 * 状态组件统一导出
 * 
 * 包含：
 * - ErrorBoundary: React 错误边界
 * - ErrorFallback: 轻量级错误边界
 * - Loading: 加载状态
 * - EmptyState: 空状态
 * - ErrorDisplay: 错误显示
 * - QueryWrapper: React Query 包装器
 * 
 * 使用示例：
 * 
 * // 1. 在 main.tsx 使用 ErrorBoundary
 * import { ErrorBoundary } from './components/status'
 * <ErrorBoundary>
 *   <App />
 * </ErrorBoundary>
 * 
 * // 2. 页面加载状态
 * import { PageLoading } from './components/status'
 * if (isLoading) return <PageLoading />
 * 
 * // 3. 空状态
 * import { EmptyState } from './components/status'
 * if (!data?.length) return <EmptyState type="data" />
 * 
 * // 4. 错误状态
 * import { QueryError } from './components/status'
 * if (isError) return <QueryError error={error} onRetry={refetch} />
 * 
 * // 5. React Query 包装器（推荐）
 * import { QueryWrapper } from './components/status'
 * <QueryWrapper query={query} empty={(d) => !d?.length}>
 *   {(data) => <MyComponent data={data} />}
 * </QueryWrapper>
 */

// 错误边界
export { default as ErrorBoundary } from './ErrorBoundary'
export { default as ErrorFallback } from './ErrorFallback'

// 加载状态
export { Loading, PageLoading, CardLoading } from './Loading'
export type { LoadingProps } from './Loading'

// 空状态
export { EmptyState, TableEmpty, SearchEmpty } from './EmptyState'
export type { EmptyStateProps } from './EmptyState'

// 错误显示
export { ErrorDisplay, NetworkError, NotFound, Forbidden, QueryError } from './ErrorDisplay'
export type { ErrorDisplayProps } from './ErrorDisplay'

// Query 包装器
export { QueryWrapper, MutationWrapper, useQueryStatus } from './QueryWrapper'

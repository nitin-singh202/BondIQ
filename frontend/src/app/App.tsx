import { Suspense, lazy } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { ToastProvider } from '../components/feedback/ToastProvider'
import { AppShell } from '../components/layout/AppShell'
import { SkeletonBlock } from '../components/ui/Primitives'

const DashboardPage = lazy(() =>
  import('../pages/dashboard/DashboardPage').then((m) => ({ default: m.DashboardPage })),
)
const BondPricingPage = lazy(() =>
  import('../pages/bond-pricing/BondPricingPage').then((m) => ({ default: m.BondPricingPage })),
)
const RiskLaboratoryPage = lazy(() =>
  import('../pages/risk-laboratory/RiskLaboratoryPage').then((m) => ({
    default: m.RiskLaboratoryPage,
  })),
)
const MarketIntelligencePage = lazy(() =>
  import('../pages/market-intelligence/MarketIntelligencePage').then((m) => ({
    default: m.MarketIntelligencePage,
  })),
)
const BatchValuationPage = lazy(() =>
  import('../pages/batch-valuation/BatchValuationPage').then((m) => ({
    default: m.BatchValuationPage,
  })),
)
const ValuationHistoryPage = lazy(() =>
  import('../pages/valuation-history/ValuationHistoryPage').then((m) => ({
    default: m.ValuationHistoryPage,
  })),
)
const NotFoundPage = lazy(() =>
  import('../pages/not-found/NotFoundPage').then((m) => ({ default: m.NotFoundPage })),
)

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
})

export function AppRoutes() {
  return (
    <AppShell>
      <Suspense fallback={<SkeletonBlock className="h-96 w-full" />}>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/pricing" element={<BondPricingPage />} />
          <Route path="/risk" element={<RiskLaboratoryPage />} />
          <Route path="/market" element={<MarketIntelligencePage />} />
          <Route path="/batch" element={<BatchValuationPage />} />
          <Route path="/history" element={<ValuationHistoryPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </AppShell>
  )
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  )
}

export default App

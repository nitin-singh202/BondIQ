import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../src/app/App'
import { ToastProvider } from '../src/components/feedback/ToastProvider'
import { saveKnownBond } from '../src/features/session/workspaceStore'
import type { BondResponse } from '../src/api/types'

const SAMPLE_BOND: BondResponse = {
  bond_id: '11111111-1111-1111-1111-111111111111',
  isin: 'US912828ZT04',
  name: 'US Treasury 5Y Test',
  currency: 'USD',
  face_value: '1000.00',
  coupon_rate: '0.055',
  coupon_frequency: 'SEMIANNUAL',
  issue_date: '2022-01-15',
  maturity_date: '2027-01-15',
  day_count_convention: 'ACT/ACT_ICMA',
  business_day_convention: 'UNADJUSTED',
  end_of_month_rule: false,
  schedule_generation_rule: 'BACKWARD',
  stub_policy: 'SHORT',
  first_coupon_date: null,
  last_coupon_date: null,
}

function renderAt(initialRoute: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={[initialRoute]}>
          <AppRoutes />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  )
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('BondIQ Frontend Application', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('renders 404 route for unknown paths and navigates home', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/health/ready')) return jsonResponse({ status: 'ready', database: 'connected' })
      return jsonResponse([])
    })

    renderAt('/does-not-exist')
    expect(await screen.findByText('Workspace Route Not Found')).toBeInTheDocument()
  })

  it('renders Executive Overview with real API counts and empty states', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/health/ready')) return jsonResponse({ status: 'ready', database: 'connected' })
      if (url.includes('/api/v1/curves')) return jsonResponse([])
      if (url.includes('/api/v1/market-data/observations')) return jsonResponse([])
      if (url.includes('/api/v1/credit-spreads')) return jsonResponse([])
      if (url.includes('/api/v1/market-data/sources')) return jsonResponse([])
      return jsonResponse({})
    })

    renderAt('/')
    expect(
      await screen.findByText('Executive Overview', {}, { timeout: 10000 }),
    ).toBeInTheDocument()
    expect(await screen.findByText('No stored yield curves')).toBeInTheDocument()
    expect(await screen.findByText('No session valuations recorded')).toBeInTheDocument()
  })

  it('prices a bond, renders cashflows, and rejects invalid yield input', async () => {
    saveKnownBond(SAMPLE_BOND)
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/health/ready')) return jsonResponse({ status: 'ready', database: 'connected' })
      if (url.endsWith(`/api/v1/bonds/${SAMPLE_BOND.bond_id}/cashflows`)) {
        return jsonResponse({
          bond_id: SAMPLE_BOND.bond_id,
          currency: 'USD',
          dates_unadjusted: true,
          cash_flows: [
            {
              period_number: 1,
              accrual_start: '2022-01-15',
              accrual_end: '2022-07-15',
              payment_date: '2022-07-15',
              year_fraction: '0.5',
              unrounded_coupon_amount: '27.5',
              coupon_amount: '27.50',
              principal_amount: '0.00',
              total_amount: '27.50',
              currency: 'USD',
              cash_flow_type: 'COUPON',
              dates_unadjusted: true,
            },
          ],
        })
      }
      if (url.endsWith(`/api/v1/bonds/${SAMPLE_BOND.bond_id}/schedule`)) {
        return jsonResponse({
          bond_id: SAMPLE_BOND.bond_id,
          generation_rule: 'BACKWARD',
          end_of_month_rule: false,
          dates_unadjusted: true,
          periods: [],
        })
      }
      if (url.endsWith('/api/v1/pricing/price')) {
        return jsonResponse({
          bond_id: SAMPLE_BOND.bond_id,
          settlement_date: '2024-06-10',
          annual_yield: '0.055',
          compounding_frequency: 'SEMIANNUAL',
          dirty_price: '1022.15',
          clean_price: '999.95',
          accrued_interest: '22.20',
          currency: 'USD',
          future_cash_flow_count: 6,
        })
      }
      return jsonResponse({})
    })

    const user = userEvent.setup()
    renderAt('/pricing')

    expect(
      await screen.findByText('Bond Pricing Terminal', {}, { timeout: 5000 }),
    ).toBeInTheDocument()

    // Invalid yield blocked before fetch
    const yieldInput = screen.getByLabelText(/Annual Yield/i)
    await user.clear(yieldInput)
    await user.type(yieldInput, 'not-a-number')
    await user.click(screen.getByRole('button', { name: /Calculate Bond Price/i }))
    expect(await screen.findByText(/Enter a valid finite decimal/i)).toBeInTheDocument()

    // Valid pricing
    await user.clear(yieldInput)
    await user.type(yieldInput, '0.055')
    await user.click(screen.getByRole('button', { name: /Calculate Bond Price/i }))

    expect(await screen.findByText('$999.95')).toBeInTheDocument()
    expect(await screen.findByText('$1,022.15')).toBeInTheDocument()
    expect(await screen.findByText('2022-07-15')).toBeInTheDocument()
  })

  it('runs Risk & Scenario Laboratory and distinguishes exact vs approx values', async () => {
    saveKnownBond(SAMPLE_BOND)
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/health/ready')) return jsonResponse({ status: 'ready', database: 'connected' })
      if (url.endsWith('/api/v1/pricing/risk')) {
        return jsonResponse({
          bond_id: SAMPLE_BOND.bond_id,
          settlement_date: '2024-06-10',
          annual_yield: '0.055',
          dirty_price: '1022.15',
          clean_price: '999.95',
          macaulay_duration: '2.4500',
          modified_duration: '2.3844',
          convexity: '7.1200',
          dv01: '0.2437',
          signed_price_change_1bp: '-0.2437',
          currency: 'USD',
        })
      }
      if (url.endsWith('/api/v1/analytics/scenarios')) {
        return jsonResponse({
          bond_id: SAMPLE_BOND.bond_id,
          settlement_date: '2024-06-10',
          currency: 'USD',
          base_yield: '0.055',
          base_dirty_price: '1022.15',
          base_clean_price: '999.95',
          base_accrued_interest: '22.20',
          modified_duration: '2.3844',
          convexity: '7.1200',
          dv01: '0.2437',
          scenarios: [
            {
              scenario_id: 's0',
              shift_bps: '0',
              label: '0 bps',
              base_yield: '0.055',
              scenario_yield: '0.055',
              dirty_price: '1022.15',
              clean_price: '999.95',
              accrued_interest: '22.20',
              dirty_price_change: '0.00',
              clean_price_change: '0.00',
              dirty_price_pct_change: '0.00',
              clean_price_pct_change: '0.00',
              duration_approx_dirty_change: '0.00',
              duration_convexity_approx_dirty_change: '0.00',
              approximation_error_duration_only: '0.00',
              approximation_error_duration_convexity: '0.00',
            },
          ],
        })
      }
      if (url.endsWith('/api/v1/analytics/sensitivity')) {
        return jsonResponse({
          bond_id: SAMPLE_BOND.bond_id,
          settlement_date: '2024-06-10',
          currency: 'USD',
          base_yield: '0.055',
          base_dirty_price: '1022.15',
          base_clean_price: '999.95',
          base_accrued_interest: '22.20',
          modified_duration: '2.3844',
          convexity: '7.1200',
          dv01: '0.2437',
          points: [
            {
              shift_bps: '0',
              yield_value: '0.055',
              dirty_price: '1022.15',
              clean_price: '999.95',
              accrued_interest: '22.20',
              dirty_price_change: '0',
              clean_price_change: '0',
              dirty_price_pct_change: '0',
              clean_price_pct_change: '0',
              duration_approx_dirty_price: '1022.15',
              duration_convexity_approx_dirty_price: '1022.15',
            },
          ],
        })
      }
      return jsonResponse({})
    })

    const user = userEvent.setup()
    renderAt('/risk')
    await user.click(await screen.findByRole('button', { name: /Run Analysis/i }))

    expect(await screen.findByText('2.4500 yrs')).toBeInTheDocument()
    expect(await screen.findByText('Yield Scenario Repricing Table')).toBeInTheDocument()
  })

  it('executes Batch Valuation with partial failure isolation and filtering', async () => {
    saveKnownBond(SAMPLE_BOND)
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/health/ready')) return jsonResponse({ status: 'ready', database: 'connected' })
      if (url.endsWith('/api/v1/pricing/batch')) {
        return jsonResponse({
          total_items: 2,
          succeeded_count: 1,
          failed_count: 1,
          elapsed_ms: 1.42,
          items: [
            {
              index: 0,
              item_id: 'batch-1',
              bond_id: SAMPLE_BOND.bond_id,
              status: 'success',
              price: {
                bond_id: SAMPLE_BOND.bond_id,
                settlement_date: '2024-06-10',
                annual_yield: '0.055',
                compounding_frequency: 'SEMIANNUAL',
                dirty_price: '1022.15',
                clean_price: '999.95',
                accrued_interest: '22.20',
                currency: 'USD',
                future_cash_flow_count: 6,
              },
              risk: null,
              error_code: null,
              error_message: null,
            },
            {
              index: 1,
              item_id: 'batch-bad',
              bond_id: '22222222-2222-2222-2222-222222222222',
              status: 'error',
              price: null,
              risk: null,
              error_code: 'BondNotFound',
              error_message: 'Bond not found',
            },
          ],
        })
      }
      return jsonResponse({})
    })

    const user = userEvent.setup()
    renderAt('/batch')
    await user.click(await screen.findByRole('button', { name: /Run Batch/i }))

    expect(await screen.findByText('BondNotFound')).toBeInTheDocument()
    expect(await screen.findByText('$999.95')).toBeInTheDocument()

    // Filter Errors Only
    await user.selectOptions(screen.getByLabelText('Filter status'), 'error')
    await waitFor(() => {
      expect(screen.queryByText('$999.95')).not.toBeInTheDocument()
    })
    expect(screen.getByText('BondNotFound')).toBeInTheDocument()
  })

  it('renders Market Intelligence curves and runs Market-Aware Valuation', async () => {
    saveKnownBond(SAMPLE_BOND)
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/health/ready')) return jsonResponse({ status: 'ready', database: 'connected' })
      if (url.includes('/api/v1/market-data/sources')) return jsonResponse([])
      if (url.includes('/api/v1/market-data/observations')) return jsonResponse([])
      if (url.includes('/api/v1/credit-spreads')) return jsonResponse([])
      if (url.includes('/api/v1/curves')) {
        return jsonResponse([
          {
            curve_id: '33333333-3333-3333-3333-333333333333',
            curve_name: 'US_TREASURY_SYNTH',
            curve_version: '1.0',
            currency: 'USD',
            market: 'US',
            curve_type: 'TREASURY_REFERENCE',
            yield_semantics: 'PAR_YIELD',
            valuation_date: '2024-06-10',
            source_id: '44444444-4444-4444-4444-444444444444',
            construction_method: 'DIRECT_PAR_NODES',
            compounding_convention: 'SEMIANNUAL',
            day_count_convention: 'ACT/ACT_ICMA',
            created_at: '2024-06-10T00:00:00Z',
            nodes: [
              {
                tenor_years: '2.0',
                maturity_date: '2026-06-10',
                yield_decimal: '0.045',
                observation_id: '55555555-5555-5555-5555-555555555555',
                source_id: '44444444-4444-4444-4444-444444444444',
              },
              {
                tenor_years: '5.0',
                maturity_date: '2029-06-10',
                yield_decimal: '0.048',
                observation_id: '66666666-6666-6666-6666-666666666666',
                source_id: '44444444-4444-4444-4444-444444444444',
              },
            ],
          },
        ])
      }
      if (url.endsWith('/api/v1/market-valuation/value')) {
        return jsonResponse({
          bond_id: SAMPLE_BOND.bond_id,
          valuation_date: '2024-06-10',
          settlement_date: '2024-06-10',
          snapshot_id: null,
          resolved_market_yield: {
            bond_id: SAMPLE_BOND.bond_id,
            reference_curve_id: '33333333-3333-3333-3333-333333333333',
            curve_version: '1.0',
            curve_valuation_date: '2024-06-10',
            interpolated_reference_yield: '0.0465',
            reference_yield_semantics: 'PAR_YIELD',
            interpolation_method: 'LINEAR',
            target_tenor_years: '2.5',
            spread_type: null,
            spread_bps: null,
            spread_decimal: null,
            resolved_market_yield: '0.0465',
            source_observation_ids: [],
            snapshot_id: null,
            data_quality_status: 'VALID',
            currency: 'USD',
            valuation_classification: 'INDICATIVE_PAR_YIELD_PROXY',
            warnings: ['Par-yield proxy used'],
            provenance: {
              curve_id: '33333333-3333-3333-3333-333333333333',
              curve_name: 'US_TREASURY_SYNTH',
              curve_version: '1.0',
              curve_valuation_date: '2024-06-10',
              yield_semantics: 'PAR_YIELD',
              compounding_convention: 'SEMIANNUAL',
              interpolation_method: 'LINEAR',
              source_id: '44444444-4444-4444-4444-444444444444',
              observation_ids: [],
              snapshot_id: null,
              spread_id: null,
              spread_type: null,
              selection_reason: 'Latest USD curve',
            },
          },
          pricing_yield: '0.0465',
          clean_price: '1018.40',
          dirty_price: '1040.60',
          accrued_interest: '22.20',
          currency: 'USD',
          macaulay_duration: '2.46',
          modified_duration: '2.40',
          convexity: '7.15',
          dv01: '0.2497',
          valuation_classification: 'INDICATIVE_PAR_YIELD_PROXY',
          warnings: ['Par-yield proxy used'],
          provenance: {
            curve_id: '33333333-3333-3333-3333-333333333333',
            curve_name: 'US_TREASURY_SYNTH',
            curve_version: '1.0',
            curve_valuation_date: '2024-06-10',
            yield_semantics: 'PAR_YIELD',
            compounding_convention: 'SEMIANNUAL',
            interpolation_method: 'LINEAR',
            source_id: '44444444-4444-4444-4444-444444444444',
            observation_ids: [],
            snapshot_id: null,
            spread_id: null,
            spread_type: null,
            selection_reason: 'Latest USD curve',
          },
        })
      }
      return jsonResponse({})
    })

    const user = userEvent.setup()
    renderAt('/market')
    expect(
      await screen.findByText('Market Intelligence & Valuation', {}, { timeout: 5000 }),
    ).toBeInTheDocument()
    expect(await screen.findByText(/US_TREASURY_SYNTH \(v1.0\)/i)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Market Valuation, Replay & Compare/i }))
    await user.click(await screen.findByRole('button', { name: /Value Bond/i }))
    expect(await screen.findByText('$1,018.40')).toBeInTheDocument()
    expect(await screen.findByText('INDICATIVE_PAR_YIELD_PROXY')).toBeInTheDocument()
  })
})

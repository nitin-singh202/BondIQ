import { useState } from 'react'
import { Plus, Search } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { bondiqApi } from '../../api/endpoints'
import type {
  BondCreateRequest,
  BondResponse,
  CouponFrequency,
  DayCountConvention,
} from '../../api/types'
import { useToast } from '../../components/feedback/toastContext'
import {
  Badge,
  inputClass,
  labelClass,
  primaryBtnClass,
  secondaryBtnClass,
} from '../../components/ui/Primitives'
import { formatPercentFromDecimal, shortUuid } from '../../utils/format'

const createBondSchema = z.object({
  name: z.string().trim().min(1, 'Bond name is required'),
  isin: z.string().trim().optional(),
  currency: z.string().trim().length(3, '3-letter ISO currency (e.g. USD)'),
  face_value: z.string().refine((v) => Number(v) > 0, 'Face value must be > 0'),
  coupon_rate: z.string().refine((v) => Number(v) >= 0, 'Coupon rate must be >= 0'),
  coupon_frequency: z.enum(['ANNUAL', 'SEMIANNUAL', 'QUARTERLY', 'MONTHLY']),
  day_count_convention: z.enum([
    'ACT/360',
    'ACT/365_FIXED',
    'ACT/ACT_ISDA',
    'ACT/ACT_ICMA',
    '30/360_US',
    '30E/360',
    '30E/360_ISDA',
  ]),
  issue_date: z.string().min(10, 'Issue date is required'),
  maturity_date: z.string().min(10, 'Maturity date is required'),
  end_of_month_rule: z.boolean(),
  schedule_generation_rule: z.enum(['BACKWARD', 'FORWARD']),
  stub_policy: z.enum(['SHORT', 'LONG']),
})

type CreateBondForm = z.infer<typeof createBondSchema>

export function BondSelectorBar({
  knownBonds,
  selectedBond,
  onSelectBond,
  onBondCreatedOrLoaded,
}: {
  knownBonds: BondResponse[]
  selectedBond: BondResponse | null
  onSelectBond: (bond: BondResponse) => void
  onBondCreatedOrLoaded: (bond: BondResponse) => void
}) {
  const [lookupId, setLookupId] = useState('')
  const [lookupLoading, setLookupLoading] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const { pushToast } = useToast()

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<CreateBondForm>({
    resolver: zodResolver(createBondSchema),
    defaultValues: {
      name: 'US Treasury 5Y Benchmark',
      isin: '',
      currency: 'USD',
      face_value: '1000.00',
      coupon_rate: '0.055',
      coupon_frequency: 'SEMIANNUAL',
      day_count_convention: 'ACT/ACT_ICMA',
      issue_date: '2022-01-15',
      maturity_date: '2027-01-15',
      end_of_month_rule: false,
      schedule_generation_rule: 'BACKWARD',
      stub_policy: 'SHORT',
    },
  })

  const handleLookup = async () => {
    const id = lookupId.trim()
    if (!id) return
    setLookupLoading(true)
    try {
      const bond = await bondiqApi.getBond(id)
      onBondCreatedOrLoaded(bond)
      setLookupId('')
      pushToast({ type: 'success', title: 'Bond loaded', message: bond.name })
    } catch (err) {
      pushToast({
        type: 'error',
        title: 'Bond lookup failed',
        message: err instanceof Error ? err.message : 'Unable to fetch bond',
      })
    } finally {
      setLookupLoading(false)
    }
  }

  const onCreateSubmit = async (values: CreateBondForm) => {
    const payload: BondCreateRequest = {
      name: values.name,
      isin: values.isin ? values.isin.toUpperCase() : null,
      currency: values.currency.toUpperCase(),
      face_value: values.face_value,
      coupon_rate: values.coupon_rate,
      coupon_frequency: values.coupon_frequency as CouponFrequency,
      day_count_convention: values.day_count_convention as DayCountConvention,
      issue_date: values.issue_date,
      maturity_date: values.maturity_date,
      end_of_month_rule: values.end_of_month_rule,
      schedule_generation_rule: values.schedule_generation_rule,
      stub_policy: values.stub_policy,
    }
    try {
      const created = await bondiqApi.createBond(payload)
      onBondCreatedOrLoaded(created)
      setShowCreate(false)
      reset()
      pushToast({
        type: 'success',
        title: 'Bond instrument created',
        message: `${created.name} (${shortUuid(created.bond_id)})`,
      })
    } catch (err) {
      pushToast({
        type: 'error',
        title: 'Bond creation failed',
        message: err instanceof Error ? err.message : 'Validation error',
      })
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 rounded-lg border border-slate-800 bg-[#0f172a] p-4 lg:flex-row lg:items-end lg:justify-between">
        <div className="grid flex-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="active-bond-select" className={labelClass}>
              Active Bond Instrument
            </label>
            <select
              id="active-bond-select"
              className={inputClass}
              value={selectedBond?.bond_id ?? ''}
              onChange={(e) => {
                const found = knownBonds.find((b) => b.bond_id === e.target.value)
                if (found) onSelectBond(found)
              }}
            >
              {knownBonds.length === 0 ? (
                <option value="">No bonds in session — create or load by UUID</option>
              ) : null}
              {knownBonds.map((b) => (
                <option key={b.bond_id} value={b.bond_id}>
                  {b.name} · {b.currency} {formatPercentFromDecimal(b.coupon_rate, 2)} ·{' '}
                  {b.maturity_date} ({shortUuid(b.bond_id)})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="lookup-bond-uuid" className={labelClass}>
              Load Persisted Bond by UUID
            </label>
            <div className="flex gap-2">
              <input
                id="lookup-bond-uuid"
                type="text"
                value={lookupId}
                onChange={(e) => setLookupId(e.target.value)}
                placeholder="Paste bond UUID…"
                className={`${inputClass} font-mono text-xs`}
              />
              <button
                type="button"
                onClick={handleLookup}
                disabled={lookupLoading || !lookupId.trim()}
                className={secondaryBtnClass}
              >
                <Search className="h-3.5 w-3.5" />
                Load
              </button>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowCreate((s) => !s)}
            className={primaryBtnClass}
          >
            <Plus className="h-4 w-4" />
            {showCreate ? 'Close Form' : 'New Bond'}
          </button>
        </div>
      </div>

      {selectedBond ? (
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-slate-800/80 bg-[#0b1120] px-4 py-2.5 text-xs text-slate-300">
          <span className="font-semibold text-slate-100">{selectedBond.name}</span>
          <Badge variant="teal">{selectedBond.currency}</Badge>
          <Badge>{selectedBond.coupon_frequency}</Badge>
          <Badge>{selectedBond.day_count_convention}</Badge>
          <span className="text-slate-400">
            Coupon:{' '}
            <strong className="font-mono text-slate-200">
              {formatPercentFromDecimal(selectedBond.coupon_rate, 3)}
            </strong>
          </span>
          <span className="text-slate-400">
            Term:{' '}
            <strong className="font-mono text-slate-200">
              {selectedBond.issue_date} → {selectedBond.maturity_date}
            </strong>
          </span>
          <span className="ml-auto font-mono text-[11px] text-slate-500">
            ID: {selectedBond.bond_id}
          </span>
        </div>
      ) : null}

      {showCreate ? (
        <form
          onSubmit={handleSubmit(onCreateSubmit)}
          className="rounded-lg border border-teal-500/30 bg-[#0f172a] p-5"
        >
          <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Create Fixed-Rate Bullet Bond
              </h3>
              <p className="text-xs text-slate-400">
                Persists to PostgreSQL via POST /api/v1/bonds with M2 domain validation.
              </p>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="bond-name" className={labelClass}>
                Instrument Name
              </label>
              <input id="bond-name" className={inputClass} {...register('name')} />
              {errors.name ? (
                <p className="mt-1 text-xs text-rose-400">{errors.name.message}</p>
              ) : null}
            </div>
            <div>
              <label htmlFor="bond-isin" className={labelClass}>
                ISIN (optional)
              </label>
              <input
                id="bond-isin"
                placeholder="e.g. US912828ZT04"
                className={`${inputClass} font-mono`}
                {...register('isin')}
              />
            </div>
            <div>
              <label htmlFor="bond-currency" className={labelClass}>
                Currency
              </label>
              <select id="bond-currency" className={inputClass} {...register('currency')}>
                {['USD', 'EUR', 'GBP', 'INR', 'JPY', 'CHF', 'CAD', 'AUD', 'SGD', 'HKD'].map(
                  (ccy) => (
                    <option key={ccy} value={ccy}>
                      {ccy}
                    </option>
                  ),
                )}
              </select>
            </div>
            <div>
              <label htmlFor="bond-face" className={labelClass}>
                Face Value
              </label>
              <input
                id="bond-face"
                className={`${inputClass} font-mono`}
                {...register('face_value')}
              />
              {errors.face_value ? (
                <p className="mt-1 text-xs text-rose-400">{errors.face_value.message}</p>
              ) : null}
            </div>

            <div>
              <label htmlFor="bond-coupon" className={labelClass}>
                Coupon Rate (decimal, e.g. 0.055)
              </label>
              <input
                id="bond-coupon"
                className={`${inputClass} font-mono`}
                {...register('coupon_rate')}
              />
              {errors.coupon_rate ? (
                <p className="mt-1 text-xs text-rose-400">{errors.coupon_rate.message}</p>
              ) : null}
            </div>
            <div>
              <label htmlFor="bond-freq" className={labelClass}>
                Coupon Frequency
              </label>
              <select id="bond-freq" className={inputClass} {...register('coupon_frequency')}>
                <option value="ANNUAL">ANNUAL</option>
                <option value="SEMIANNUAL">SEMIANNUAL</option>
                <option value="QUARTERLY">QUARTERLY</option>
                <option value="MONTHLY">MONTHLY</option>
              </select>
            </div>
            <div>
              <label htmlFor="bond-dcc" className={labelClass}>
                Day-Count Convention
              </label>
              <select id="bond-dcc" className={inputClass} {...register('day_count_convention')}>
                <option value="ACT/ACT_ICMA">ACT/ACT_ICMA</option>
                <option value="ACT/ACT_ISDA">ACT/ACT_ISDA</option>
                <option value="ACT/360">ACT/360</option>
                <option value="ACT/365_FIXED">ACT/365_FIXED</option>
                <option value="30/360_US">30/360_US</option>
                <option value="30E/360">30E/360</option>
                <option value="30E/360_ISDA">30E/360_ISDA</option>
              </select>
            </div>
            <div>
              <label htmlFor="bond-rule" className={labelClass}>
                Schedule Rule / Stub
              </label>
              <div className="grid grid-cols-2 gap-2">
                <select
                  id="bond-rule"
                  className={inputClass}
                  {...register('schedule_generation_rule')}
                >
                  <option value="BACKWARD">BACKWARD</option>
                  <option value="FORWARD">FORWARD</option>
                </select>
                <select className={inputClass} {...register('stub_policy')}>
                  <option value="SHORT">SHORT</option>
                  <option value="LONG">LONG</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="bond-issue" className={labelClass}>
                Issue Date
              </label>
              <input
                id="bond-issue"
                type="date"
                className={inputClass}
                {...register('issue_date')}
              />
            </div>
            <div>
              <label htmlFor="bond-maturity" className={labelClass}>
                Maturity Date
              </label>
              <input
                id="bond-maturity"
                type="date"
                className={inputClass}
                {...register('maturity_date')}
              />
            </div>
            <div className="flex items-end pb-2">
              <label className="inline-flex items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  className="h-4 w-4 rounded border-slate-700 bg-slate-900 text-teal-500"
                  {...register('end_of_month_rule')}
                />
                End-of-Month (EOM) Rule
              </label>
            </div>
            <div className="flex items-end justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className={secondaryBtnClass}
              >
                Cancel
              </button>
              <button type="submit" disabled={isSubmitting} className={primaryBtnClass}>
                {isSubmitting ? 'Creating…' : 'Create Bond'}
              </button>
            </div>
          </div>
        </form>
      ) : null}
    </div>
  )
}

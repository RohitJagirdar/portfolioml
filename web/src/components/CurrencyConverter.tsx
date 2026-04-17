import { useState, useMemo } from 'react'
import { ArrowLeftRight, RefreshCw, Search, TrendingUp } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { useFxRates, useFxCurrencies } from '@/hooks/useFxRates'
import { cn, formatNumber } from '@/theme/tokens'

const POPULAR = ['USD', 'EUR', 'GBP', 'JPY', 'INR', 'HKD', 'SGD', 'AUD', 'CAD', 'CHF']

function CurrencySelect({
  value,
  onChange,
  currencies,
  label,
}: {
  value: string
  onChange: (v: string) => void
  currencies: Record<string, { name: string; symbol: string; flag: string }>
  label: string
}) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')

  const filtered = useMemo(() => {
    const q = search.toLowerCase()
    return Object.entries(currencies).filter(
      ([code, meta]) =>
        code.toLowerCase().includes(q) || meta.name.toLowerCase().includes(q)
    )
  }, [currencies, search])

  const meta = currencies[value]

  return (
    <div className="relative">
      <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">{label}</label>
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center gap-2 px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 hover:border-[var(--color-primary)] transition-colors text-left"
      >
        <span className="text-xl leading-none">{meta?.flag}</span>
        <span className="flex-1 font-semibold text-slate-900 dark:text-slate-100 text-sm">{value}</span>
        <span className="text-xs text-slate-500 dark:text-slate-400 truncate max-w-[100px]">{meta?.name}</span>
        <span className="text-slate-400 text-xs">▾</span>
      </button>

      <AnimatePresence>
        {open && (
          <>
            <div className="fixed inset-0 z-10" onClick={() => { setOpen(false); setSearch('') }} />
            <motion.div
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.15 }}
              className="absolute z-20 left-0 right-0 top-full mt-1 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl shadow-xl overflow-hidden"
            >
              {/* Search */}
              <div className="p-2 border-b border-slate-100 dark:border-slate-700 flex items-center gap-2">
                <Search size={13} className="text-slate-400 shrink-0" />
                <input
                  autoFocus
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                  placeholder="Search currency…"
                  className="flex-1 text-sm bg-transparent outline-none text-slate-900 dark:text-slate-100 placeholder:text-slate-400"
                />
              </div>

              {/* Popular */}
              {!search && (
                <div className="p-2 border-b border-slate-100 dark:border-slate-700">
                  <p className="text-[10px] font-semibold text-slate-400 uppercase tracking-wide px-1 mb-1">Popular</p>
                  <div className="flex flex-wrap gap-1">
                    {POPULAR.map(code => currencies[code] && (
                      <button
                        key={code}
                        onClick={() => { onChange(code); setOpen(false); setSearch('') }}
                        className={cn(
                          'px-2 py-0.5 rounded-md text-xs font-medium transition-colors',
                          code === value
                            ? 'bg-[var(--color-primary)] text-white'
                            : 'bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-600'
                        )}
                      >
                        {currencies[code].flag} {code}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Full list */}
              <div className="max-h-52 overflow-y-auto">
                {filtered.map(([code, meta]) => (
                  <button
                    key={code}
                    onClick={() => { onChange(code); setOpen(false); setSearch('') }}
                    className={cn(
                      'w-full flex items-center gap-2 px-3 py-2 text-sm text-left hover:bg-slate-50 dark:hover:bg-slate-700/50 transition-colors',
                      code === value && 'bg-slate-50 dark:bg-slate-700/50 font-semibold'
                    )}
                  >
                    <span className="text-base leading-none">{meta.flag}</span>
                    <span className="font-medium text-slate-900 dark:text-slate-100 w-10 shrink-0">{code}</span>
                    <span className="text-slate-500 dark:text-slate-400 text-xs truncate">{meta.name}</span>
                    <span className="ml-auto text-slate-400 text-xs shrink-0">{meta.symbol}</span>
                  </button>
                ))}
                {filtered.length === 0 && (
                  <p className="text-center text-sm text-slate-400 py-4">No currencies found</p>
                )}
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  )
}

export function CurrencyConverter() {
  const [base, setBase] = useState('USD')
  const [target, setTarget] = useState('INR')
  const [amount, setAmount] = useState('1000')

  const { data: currencyData } = useFxCurrencies()
  const { data: ratesData, isLoading, isError, dataUpdatedAt, refetch, isFetching } = useFxRates(base)

  const currencies = currencyData?.currencies ?? {}
  const rates = ratesData?.rates ?? {}

  const numericAmount = parseFloat(amount) || 0
  const rate = rates[target] ?? null
  const converted = rate !== null ? numericAmount * rate : null

  const lastUpdated = dataUpdatedAt
    ? new Date(dataUpdatedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : null

  function swap() {
    setBase(target)
    setTarget(base)
  }

  // Major currencies to show in the rate table (excluding base)
  const tableRates = useMemo(() => {
    const majors = ['USD', 'EUR', 'GBP', 'JPY', 'INR', 'HKD', 'SGD', 'AUD', 'CAD', 'CHF', 'CNY', 'KRW', 'MXN', 'BRL', 'ZAR']
    return majors
      .filter(code => code !== base && rates[code])
      .map(code => ({ code, rate: rates[code], meta: currencies[code] }))
  }, [rates, base, currencies])

  return (
    <div className="space-y-5">
      {/* Converter card */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/60 p-5 space-y-4">

        {/* Amount input */}
        <div>
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">Amount</label>
          <input
            type="number"
            min="0"
            value={amount}
            onChange={e => setAmount(e.target.value)}
            className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 text-lg font-semibold outline-none focus:border-[var(--color-primary)] transition-colors"
            placeholder="Enter amount"
          />
        </div>

        {/* Currency selectors */}
        <div className="grid grid-cols-[1fr_auto_1fr] gap-2 items-end">
          <CurrencySelect
            value={base}
            onChange={setBase}
            currencies={currencies}
            label="From"
          />

          <button
            onClick={swap}
            title="Swap currencies"
            className="mb-0.5 p-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 hover:bg-slate-50 dark:hover:bg-slate-700 text-slate-500 hover:text-[var(--color-primary)] transition-all hover:scale-110"
          >
            <ArrowLeftRight size={15} />
          </button>

          <CurrencySelect
            value={target}
            onChange={setTarget}
            currencies={currencies}
            label="To"
          />
        </div>

        {/* Result */}
        <div className="rounded-xl bg-slate-50 dark:bg-slate-700/40 px-4 py-4">
          {isLoading ? (
            <div className="h-8 w-48 bg-slate-200 dark:bg-slate-600 rounded animate-pulse" />
          ) : isError ? (
            <p className="text-sm text-red-500">Could not fetch live rates. Check connection.</p>
          ) : converted !== null ? (
            <div className="space-y-1">
              <p className="text-2xl font-bold text-slate-900 dark:text-slate-100">
                {currencies[target]?.symbol}{' '}
                {formatNumber(converted, converted > 100 ? 2 : 4)}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                1 {base} = {currencies[target]?.flag} {formatNumber(rate!, rate! > 100 ? 2 : 4)} {target}
              </p>
            </div>
          ) : (
            <p className="text-sm text-slate-400">Select currencies to convert</p>
          )}
        </div>

        {/* Footer: last updated + refresh */}
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span>
            {lastUpdated ? `Rates updated at ${lastUpdated}` : 'ECB via frankfurter.app · 1h cache'}
          </span>
          <button
            onClick={() => refetch()}
            disabled={isFetching}
            className="flex items-center gap-1 hover:text-[var(--color-primary)] transition-colors disabled:opacity-50"
          >
            <RefreshCw size={11} className={isFetching ? 'animate-spin' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* Live rate table */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/60 overflow-hidden">
        <div className="flex items-center gap-2 px-4 py-3 border-b border-slate-100 dark:border-slate-700">
          <TrendingUp size={14} className="text-[var(--color-primary)]" />
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Live Rates — 1 {base}
          </h3>
          {isFetching && <RefreshCw size={11} className="animate-spin text-slate-400 ml-auto" />}
        </div>

        {isLoading ? (
          <div className="p-4 space-y-2">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="h-8 bg-slate-100 dark:bg-slate-700 rounded animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-700/50">
            {tableRates.map(({ code, rate, meta }) => (
              <div
                key={code}
                className="flex items-center px-4 py-2.5 hover:bg-slate-50 dark:hover:bg-slate-700/30 transition-colors cursor-pointer group"
                onClick={() => setTarget(code)}
              >
                <span className="text-lg leading-none mr-2">{meta?.flag ?? '🌐'}</span>
                <div className="flex-1">
                  <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{code}</span>
                  <span className="text-xs text-slate-400 ml-1.5">{meta?.name}</span>
                </div>
                <span className="text-sm font-mono font-medium text-slate-700 dark:text-slate-200 group-hover:text-[var(--color-primary)] transition-colors">
                  {formatNumber(rate, rate > 100 ? 2 : 4)}
                </span>
                <span className="text-xs text-slate-400 ml-1.5 w-8 shrink-0">{meta?.symbol}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

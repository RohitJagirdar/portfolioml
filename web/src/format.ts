// Number formatting in Indian style: ₹1,23,456.

const rupees = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

export function inr(value: number | null): string {
  return value === null ? '—' : rupees.format(value)
}

/** 0.123 -> "+12.3%" */
export function pct(value: number | null, signed = true): string {
  if (value === null) return '—'
  const text = `${(value * 100).toFixed(1)}%`
  return signed && value > 0 ? `+${text}` : text
}

export function score(value: number | null): string {
  if (value === null) return '—'
  return (value > 0 ? '+' : '') + value.toFixed(2)
}

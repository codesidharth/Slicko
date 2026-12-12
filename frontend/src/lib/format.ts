/** Format a rupee amount for display, e.g. 3699 -> "₹3,699". */
export function formatPrice(value: string | number): string {
  const amount = Number(value)

  if (!Number.isFinite(amount)) return 'Price unavailable'

  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(amount)
}

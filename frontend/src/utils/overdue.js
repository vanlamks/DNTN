/** Research/demo fee calculation; this is NOT an inferred UCI PAY_ value. */
export function overdueQuote(principal, daysLate) {
  const amount = Number(principal)
  const days = Number(daysLate)
  if (!Number.isFinite(amount) || amount < 0 || !Number.isInteger(days) || days < 0)
    throw new Error('Gốc phải >=0 và số ngày trễ phải là số nguyên không âm')
  const rate = days === 0 ? 0 : days < 30 ? 0.05 : 0.10
  return { principal: amount, daysLate: days, rate, fee: Math.round(amount * rate * 100) / 100,
    total: Math.round(amount * (1 + rate) * 100) / 100 }
}

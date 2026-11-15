// NT$ (TWD) is the canonical monetary unit for the historical UCI model.
// Indicative FX snapshot; 2026 rates used for user-interface conversion only.
// Cross-country/2005 monetary comparability is NOT validated.
export const FX_SNAPSHOT = Object.freeze({
  asOf: '2026-11-08',
  baseCurrency: 'NTD',
  source: 'Indicative reference snapshot (not an executable quote)',
  sourceNote: 'Manually maintained; do not use as an historical 2005 conversion',
  // 1 NT$ = 780.542 VND on the reference date.
  ntdPerUnit: Object.freeze({
    NTD: 1,
    VND: 1 / 780.542,
    USD: 25582.5 / 780.542,
    EUR: 28583 / 780.542,
  }),
  vndPerUnit: Object.freeze({ VND: 1, USD: 25582.5, EUR: 28583, NTD: 780.542 }),
})
export function rateToNtd(currency) {
  const value = FX_SNAPSHOT.ntdPerUnit[currency]
  if (!Number.isFinite(value) || value <= 0) throw new Error('Unsupported currency')
  return value
}
export function convertAmount(amount, from, to) {
  const numeric = Number(amount)
  if (!Number.isFinite(numeric)) throw new Error('Amount must be finite')
  return numeric * rateToNtd(from) / rateToNtd(to)
}

// ---------------------------------------------------------------------------
// Nhập theo tiền của người dùng, quy đổi NT$ CHÍNH XÁC (không làm tròn về số tròn
// NT$). Model nhận số thực nên không cần ép về số nguyên.
// ---------------------------------------------------------------------------
export const SUPPORTED_CURRENCIES = Object.freeze(['VND', 'NTD', 'USD', 'EUR'])
export const DEFAULT_CURRENCY = 'VND'

export function isSupportedCurrency(code) {
  return SUPPORTED_CURRENCIES.includes(code)
}

/** Số tiền theo `currency` -> NT$ (giữ tối đa 6 chữ số thập phân để loại nhiễu dấu phẩy động). */
export function toNtd(amount, currency) {
  const n = Number(amount)
  if (!Number.isFinite(n)) return NaN
  return Number((n * rateToNtd(currency)).toFixed(6))
}

/** NT$ -> số tiền theo `currency`. */
export function fromNtd(ntd, currency) {
  const n = Number(ntd)
  if (!Number.isFinite(n)) return NaN
  return n / rateToNtd(currency)
}

const SYMBOL = { VND: 'VNĐ', NTD: 'NT$', USD: 'USD', EUR: 'EUR' }
export function currencySymbol(currency) {
  return SYMBOL[currency] || currency
}

/** Định dạng số tiền: VND không lẻ, NT$/USD/EUR tối đa 2 số lẻ (bỏ số 0 thừa). */
export function formatMoney(amount, currency = DEFAULT_CURRENCY, locale = 'vi-VN') {
  const n = Number(amount)
  if (!Number.isFinite(n)) return ''
  const maxFrac = currency === 'VND' ? 0 : 2
  return `${n.toLocaleString(locale, { maximumFractionDigits: maxFrac })} ${currencySymbol(currency)}`
}

/** Định dạng NT$ chính xác: luôn hiển thị phần lẻ nếu có (tối đa 2 chữ số). */
export function formatNtd(ntd, locale = 'vi-VN') {
  const n = Number(ntd)
  if (!Number.isFinite(n)) return ''
  return `${n.toLocaleString(locale, { maximumFractionDigits: 2 })} NT$`
}

/** Đơn vị người dùng đã chọn ở trang Dự báo (lưu localStorage); mặc định VNĐ. */
export function getStoredCurrency() {
  try {
    const saved = window.localStorage.getItem('credit-risk-pca:currency')
    return isSupportedCurrency(saved) ? saved : DEFAULT_CURRENCY
  } catch {
    return DEFAULT_CURRENCY
  }
}

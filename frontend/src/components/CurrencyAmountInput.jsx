import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import {
  DEFAULT_CURRENCY, fromNtd, toNtd, formatMoney, formatNtd, currencySymbol,
} from '../utils/exchangeRates.js'
import { amountInWords } from '../utils/numberWords.js'
import { useLanguage } from '../context/LanguageContext.jsx'

/**
 * Ô nhập tiền: người dùng gõ theo ĐƠN VỊ MÌNH CHỌN (`currency`, mặc định VNĐ), còn
 * model luôn cần NT$ — nên ngay bên dưới ô nhập hiện số NT$ tương ứng, tính chính
 * xác từ tỷ giá (không ép về số tròn NT$).
 *
 *  - value    : số tiền NT$ chính xác (number | '') do component cha giữ.
 *  - onChange : nhận lại số NT$ chính xác (hoặc '' khi ô rỗng).
 *  - currency : đơn vị đang nhập, do cha điều khiển (chọn 1 lần cho cả form).
 *  - min/max  : giới hạn THEO NT$ (khớp dữ liệu huấn luyện) — nếu vượt thì báo màu đỏ
 *               kèm khoảng cho phép đổi sang đơn vị đang dùng.
 *  - autoHint : 'auto' | undefined — nhãn "tự điền" khi số được hệ thống gợi ý.
 */
export default function CurrencyAmountInput({
  value, onChange, currency = DEFAULT_CURRENCY, min, max, disabled = false, readOnlyHint,
}) {
  const toText = (ntd, cur) => {
    if (ntd === '' || ntd === null || ntd === undefined) return ''
    const n = fromNtd(ntd, cur)
    if (!Number.isFinite(n)) return ''
    // Số hiển thị trong ô: tối đa 2 số lẻ (VNĐ: nguyên); chỉ để hiển thị, KHÔNG ghi ngược lên cha.
    return String(Number(n.toFixed(cur === 'VND' ? 0 : 2)))
  }

  const { lang } = useLanguage()
  const isVnd = currency === 'VND'
  // VNĐ: ô hiện số có dấu chấm ngăn nghìn (5.000.000) và đọc thành chữ ngay bên dưới.
  const group = (digits) => digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  const inputRef = useRef(null)
  const caretDigits = useRef(null)
  const [text, setText] = useState(() => toText(value, currency))
  const lastEmitted = useRef(value)
  const lastCurrency = useRef(currency)

  // Đồng bộ lại ô khi value đổi từ BÊN NGOÀI (tự điền, tải hồ sơ cũ, xoá form) hoặc đổi đơn vị.
  useEffect(() => {
    const externalChange = value !== lastEmitted.current
    const currencyChange = lastCurrency.current !== currency
    if (externalChange || currencyChange) {
      setText(toText(value, currency))
      lastEmitted.current = value
      lastCurrency.current = currency
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, currency])

  const shown = isVnd ? group(text) : text

  // Giữ con trỏ đúng chỗ sau khi chèn dấu chấm (đếm số chữ số đứng trước con trỏ).
  useLayoutEffect(() => {
    const el = inputRef.current
    if (caretDigits.current === null || !el || document.activeElement !== el) return
    let seen = 0
    let pos = 0
    while (pos < shown.length && seen < caretDigits.current) { if (/\d/.test(shown[pos])) seen += 1; pos += 1 }
    el.setSelectionRange(pos, pos)
    caretDigits.current = null
  })

  const handleChange = (e) => {
    if (isVnd) {
      const rawStr = e.target.value
      const caret = e.target.selectionStart ?? rawStr.length
      const before = rawStr.slice(0, caret).replace(/\D/g, '').length
      const digits = rawStr.replace(/\D/g, '').replace(/^0+(?=\d)/, '')
      caretDigits.current = Math.min(before, digits.length)
      setText(digits)
      if (digits === '') { lastEmitted.current = ''; onChange(''); return }
      const ntdV = toNtd(digits, 'VND')
      lastEmitted.current = ntdV
      onChange(ntdV)
      return
    }
    const raw = e.target.value
    setText(raw)
    if (raw === '' || raw === '-') {
      lastEmitted.current = ''
      onChange('')
      return
    }
    const ntd = toNtd(raw, currency)
    if (!Number.isFinite(ntd)) return
    lastEmitted.current = ntd
    onChange(ntd)
  }

  const handleBlur = () => {
    if (text === '' || text === '-') {
      lastEmitted.current = 0
      onChange(0)
      setText('0')
    }
  }

  const hasValue = value !== '' && value !== null && value !== undefined && Number.isFinite(Number(value))
  const ntdNum = hasValue ? Number(value) : null
  const outOfRange = ntdNum !== null
    && ((min !== undefined && ntdNum < min) || (max !== undefined && ntdNum > max))

  return (
    <div className="money-input">
      <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
        <input
          ref={inputRef}
          type={isVnd ? 'text' : 'number'}
          step={isVnd ? undefined : 'any'}
          inputMode={isVnd ? 'numeric' : 'decimal'}
          autoComplete="off"
          value={shown}
          disabled={disabled}
          onChange={handleChange}
          onBlur={handleBlur}
          aria-invalid={outOfRange || undefined}
          style={{ flex: 1, minWidth: 0 }}
        />
        <span style={{ fontSize: 12, color: '#64748b', whiteSpace: 'nowrap' }}>{currencySymbol(currency)}</span>
      </div>
      {/* Dòng quy đổi: luôn nằm ngay dưới ô nhập, NT$ chính xác. */}
      {ntdNum !== null && (
        <p style={{ fontSize: 11, color: '#64748b', margin: '2px 0 0' }}>
          {currency === 'NTD'
            ? readOnlyHint || ''
            : <>≈ <b>{formatNtd(ntdNum)}</b>{currency !== 'VND' ? ` · ${formatMoney(fromNtd(ntdNum, 'VND'), 'VND')}` : ''}</>}
        </p>
      )}
      {hasValue && Math.abs(ntdNum) > 0 && (
        <p style={{ fontSize: 12, color: '#0f766e', margin: '2px 0 0', fontWeight: 500 }}>
          {amountInWords(fromNtd(ntdNum, currency), currency, lang)}
        </p>
      )}
      {outOfRange && (
        <p style={{ fontSize: 11, color: '#dc2626', margin: '2px 0 0' }}>
          {formatNtd(min)} – {formatNtd(max)}
          {currency !== 'NTD' && ` (≈ ${formatMoney(fromNtd(min, currency), currency)} – ${formatMoney(fromNtd(max, currency), currency)})`}
        </p>
      )}
    </div>
  )
}

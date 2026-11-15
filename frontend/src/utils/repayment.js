/**
 * Tự tính TIỀN THỪA / THIẾU NỢ từng kỳ (tất cả số tiền trong file này là NT$ — đơn vị
 * model đang dùng; phần hiển thị sẽ đổi sang đơn vị người dùng chọn).
 *
 * Quy ước theo bộ dữ liệu UCI (kỳ 1 = gần nhất, kỳ 6 = xa nhất):
 *   dư nợ đầu kỳ i  = BILL_AMT(i+1)   (dư nợ cuối của kỳ liền trước)
 *   đã trả trong kỳ = PAY_AMTi        (trả vào dư nợ đầu kỳ)
 *   dư nợ cuối kỳ i = BILL_AMTi
 *
 *   còn lại sau khi trả = đầu kỳ − đã trả
 *       > 0  -> THIẾU: còn nợ chưa trả
 *       < 0  -> THỪA : trả dư so với dư nợ đầu kỳ
 *       = 0  -> đủ
 *   phát sinh trong kỳ  = dư nợ cuối kỳ − còn lại sau khi trả   (chi tiêu mới + lãi/phí)
 *
 * Kỳ 6 không có dư nợ đầu kỳ trong dữ liệu (cần BILL_AMT7) nên không tính được.
 * Đây là phép tính gợi ý để kiểm tra nhập liệu, không phải kết luận nợ thật.
 */

export const TOLERANCE_NTD = 1 // chênh lệch ≤ 1 NT$ coi như đủ (sai số làm tròn khi đổi tiền)

const num = (v) => {
  const n = Number(v)
  return Number.isFinite(n) ? n : 0
}

export function openingBalance(fin, i) {
  return i >= 1 && i <= 5 ? num(fin[`BILL_AMT${i + 1}`]) : null
}

/**
 * Quy tắc tự điền "số đã trả" từ trạng thái trả nợ của kỳ i (chỉ kỳ 1–5):
 *   PAY_i = -2 (không phát sinh giao dịch) -> không có gì để trả: 0, ô bị khoá (hidden)
 *   PAY_i = -1 (đã trả đủ)                 -> đã trả = dư nợ đầu kỳ (nếu dương)
 *   trạng thái khác                        -> không đoán (null) — người dùng tự nhập
 */
export function autoPayRule(fin, i) {
  if (i < 1 || i > 5) return null
  const status = fin[`PAY_${i}`]
  if (status === '' || status === undefined || status === null) return null
  if (Number(status) === -2) return { hidden: true, value: 0, reason: 'noConsumption' }
  if (Number(status) === -1) {
    return { hidden: false, value: Math.max(0, openingBalance(fin, i)), reason: 'paidInFull' }
  }
  return null
}

export function computeRepayment(fin, i) {
  const opening = openingBalance(fin, i)
  const paid = num(fin[`PAY_AMT${i}`])
  const closing = num(fin[`BILL_AMT${i}`])
  if (opening === null) {
    return { period: i, opening: null, paid, closing, remaining: null, shortfall: null, surplus: null, newCharges: null, state: 'unknown' }
  }
  // Chỉ phần nợ THẬT đầu kỳ mới có thể bị thiếu/thừa. Đầu kỳ âm = khách đang có dư có từ trước: không tính lại khoản đó
  // vào "thừa" của kỳ này (nếu không, cùng một khoản dư có bị cộng dồn qua nhiều kỳ).
  const owed = Math.max(opening, 0)
  const remaining = owed - paid
  const state = Math.abs(remaining) <= TOLERANCE_NTD ? 'even' : remaining > 0 ? 'shortfall' : 'surplus'
  return {
    period: i, opening, paid, closing, remaining,
    shortfall: remaining > TOLERANCE_NTD ? remaining : 0,
    surplus: remaining < -TOLERANCE_NTD ? -remaining : 0,
    newCharges: closing - (opening - paid),   // dùng đầu kỳ thật (kể cả âm) để khớp công thức dư nợ cuối kỳ của form
    state,
  }
}

export function computeAllRepayments(fin) {
  return [1, 2, 3, 4, 5, 6].map((i) => computeRepayment(fin, i))
}

export function summarizeRepayments(rows) {
  const known = rows.filter((r) => r.state !== 'unknown')
  // Tổng kết = dư nợ cuối kỳ gần nhất (kỳ 1): đã gồm mọi khoản chi, trả và dư có cộng dồn, nên không đếm trùng.
  // Cộng thừa/thiếu của từng kỳ sẽ đếm một khoản dư có hoặc nợ tồn nhiều lần.
  const current = rows.length ? rows[0].closing : 0
  const totalShortfall = current > TOLERANCE_NTD ? current : 0
  const totalSurplus = current < -TOLERANCE_NTD ? -current : 0
  return {
    totalShortfall,
    totalSurplus,
    net: current, // > 0: hiện còn nợ, < 0: hiện đang dư có
    shortPeriods: known.filter((r) => r.state === 'shortfall').map((r) => r.period),
  }
}

/**
 * Cảnh báo mềm (không chặn dự báo) khi trạng thái trả nợ lệch với số tiền thật nhập.
 * Trả về mảng { code, period }; component/trang tự dịch code sang câu chữ.
 */
export function repaymentWarnings(fin) {
  const out = []
  const limit = num(fin.LIMIT_BAL)
  for (const r of computeAllRepayments(fin)) {
    const status = fin[`PAY_${r.period}`]
    if (r.state !== 'unknown') {
      if (Number(status) === -1 && r.state === 'shortfall') out.push({ code: 'paidFullButShort', period: r.period })
      if (status !== '' && Number(status) > 0 && r.opening > TOLERANCE_NTD && r.state !== 'shortfall') {
        out.push({ code: 'delayedButPaidFull', period: r.period })
      }
      if (r.newCharges < -TOLERANCE_NTD) out.push({ code: 'closingBelowPossible', period: r.period })
    }
    if (limit > 0 && r.closing > limit) out.push({ code: 'overLimit', period: r.period })
  }
  return out
}

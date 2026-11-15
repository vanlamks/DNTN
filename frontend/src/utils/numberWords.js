// Đọc số tiền thành chữ theo NGÔN NGỮ (vi/en/zh) và ĐƠN VỊ TIỀN (VND/NTD/USD/EUR).
// Ví dụ: 100000 NTD -> "một trăm nghìn đô la Đài Loan mới" | "one hundred thousand New Taiwan dollars" | "十万新台币".

// ---------- Tiếng Việt ----------
const VD = ['không', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín']
const VSCALE = ['', 'nghìn', 'triệu', 'tỷ', 'nghìn tỷ', 'triệu tỷ']
function viTriple(n, full) {
  const h = Math.floor(n / 100), t = Math.floor(n / 10) % 10, u = n % 10
  const out = []
  if (h > 0 || full) out.push(`${VD[h]} trăm`)
  if (t > 1) {
    out.push(`${VD[t]} mươi`)
    if (u === 1) out.push('mốt'); else if (u === 4) out.push('tư'); else if (u === 5) out.push('lăm'); else if (u > 0) out.push(VD[u])
  } else if (t === 1) {
    out.push('mười')
    if (u === 5) out.push('lăm'); else if (u > 0) out.push(VD[u])
  } else if (u > 0) {
    if (h > 0 || full) out.push('lẻ')
    out.push(VD[u])
  }
  return out.join(' ')
}
function viInt(n) {
  if (n === 0) return 'không'
  const g = []
  for (let x = n; x > 0; x = Math.floor(x / 1000)) g.push(x % 1000)
  const parts = []
  for (let i = g.length - 1; i >= 0; i--) {
    if (g[i] === 0) continue
    const s = viTriple(g[i], parts.length > 0)
    parts.push(VSCALE[i] ? `${s} ${VSCALE[i]}` : s)
  }
  return parts.join(' ')
}

// ---------- English ----------
const EO = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve',
  'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen']
const ET = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']
const ESCALE = ['', 'thousand', 'million', 'billion', 'trillion', 'quadrillion']
function enTriple(n) {
  const h = Math.floor(n / 100), r = n % 100
  const out = []
  if (h) out.push(`${EO[h]} hundred`)
  if (r) out.push(r < 20 ? EO[r] : ET[Math.floor(r / 10)] + (r % 10 ? `-${EO[r % 10]}` : ''))
  return out.join(' ')
}
function enInt(n) {
  if (n === 0) return 'zero'
  const g = []
  for (let x = n; x > 0; x = Math.floor(x / 1000)) g.push(x % 1000)
  const parts = []
  for (let i = g.length - 1; i >= 0; i--) {
    if (g[i] === 0) continue
    parts.push(ESCALE[i] ? `${enTriple(g[i])} ${ESCALE[i]}` : enTriple(g[i]))
  }
  return parts.join(' ')
}

// ---------- 中文 ----------
const ZD = ['零', '一', '二', '三', '四', '五', '六', '七', '八', '九']
const ZUNIT = ['', '万', '亿', '万亿']
function zhSection(v) {
  let s = ''
  let zero = false
  ;[[Math.floor(v / 1000) % 10, '千'], [Math.floor(v / 100) % 10, '百'], [Math.floor(v / 10) % 10, '十'], [v % 10, '']].forEach(([d, u]) => {
    if (d === 0) { if (s !== '') zero = true } else { if (zero) { s += '零'; zero = false } s += ZD[d] + u }
  })
  return s
}
function zhInt(n) {
  if (n === 0) return '零'
  const g = []
  for (let x = n; x > 0; x = Math.floor(x / 10000)) g.push(x % 10000)
  let res = ''
  let needZero = false
  for (let i = g.length - 1; i >= 0; i--) {
    const v = g[i]
    if (v === 0) { if (res !== '') needZero = true; continue }
    let s = zhSection(v)
    if (res === '' && s.startsWith('一十')) s = s.slice(1)
    if (res !== '' && (needZero || v < 1000)) s = `零${s}`
    res += s + ZUNIT[i]
    needZero = false
  }
  return res
}

// ---------- Tên đơn vị tiền ----------
const NAMES = {
  vi: { VND: ['đồng', 'đồng', ''], NTD: ['đô la Đài Loan mới', 'đô la Đài Loan mới', 'xu'], USD: ['đô la Mỹ', 'đô la Mỹ', 'xu'], EUR: ['euro', 'euro', 'xu'] },
  en: { VND: ['Vietnamese dong', 'Vietnamese dong', ''], NTD: ['New Taiwan dollar', 'New Taiwan dollars', 'cent'], USD: ['US dollar', 'US dollars', 'cent'], EUR: ['euro', 'euros', 'cent'] },
  zh: { VND: ['越南盾', '越南盾', ''], NTD: ['新台币', '新台币', '分'], USD: ['美元', '美元', '美分'], EUR: ['欧元', '欧元', '欧分'] },
}

/** amount: số tiền theo `currency` (không phải NT$ nếu currency khác NTD). */
export function amountInWords(amount, currency = 'VND', lang = 'vi') {
  const L = NAMES[lang] ? lang : 'vi'
  const nm = NAMES[L][currency] || NAMES[L].VND
  const a = Math.abs(Number(amount))
  if (!Number.isFinite(a) || a > 999999999999999) return ''
  const total = currency === 'VND' ? Math.round(a) : Math.round(a * 100) / 100
  const whole = Math.floor(total)
  const cents = currency === 'VND' ? 0 : Math.round((total - whole) * 100)
  const unit = L === 'en' ? (whole === 1 ? nm[0] : nm[1]) : nm[0]
  let w = L === 'vi' ? viInt(whole) : L === 'en' ? enInt(whole) : zhInt(whole)
  let out = L === 'zh' ? `${w}${unit}` : `${w} ${unit}`
  if (cents > 0) {
    const c = L === 'vi' ? viInt(cents) : L === 'en' ? enInt(cents) : zhInt(cents)
    if (L === 'vi') out += ` và ${c} ${nm[2]}`
    else if (L === 'en') out += ` and ${c} ${nm[2]}${cents === 1 ? '' : 's'}`
    else out += `又${c}${nm[2]}`
  }
  return out
}

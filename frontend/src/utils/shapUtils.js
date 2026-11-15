// Tiện ích dùng chung cho ShapWaterfall và ShapLegend: dịch tên biến kỹ thuật
// (num__DELAY_MONTHS, cat__EDUCATION_2...) sang nhãn người đọc được, tính % ảnh
// hưởng và màu sắc theo cường độ.

// Bỏ tiền tố "num__"/"cat__" do ColumnTransformer (sklearn) tự thêm vào.
function stripPrefix(rawKey) {
  return rawKey.replace(/^num__/, '').replace(/^cat__/, '')
}

// translations.shapFeatures (đặc trưng phái sinh + biến định danh dạng one-hot)
// dùng key đã bỏ tiền tố. Nếu không có, thử translations.fields (23 biến gốc).
// Không có nữa thì trả về chính tên gốc.
export function translateShapFeature(rawKey, t) {
  const key = stripPrefix(rawKey)
  const fromShap = t(`shapFeatures.${key}`)
  if (fromShap !== `shapFeatures.${key}`) return fromShap
  const fromFields = t(`fields.${key}`)
  if (fromFields !== `fields.${key}`) return fromFields
  return key
}

/**
 * Chuẩn hoá toàn bộ shap_values thành mảng đã sắp xếp, kèm % ảnh hưởng (tỉ lệ
 * |giá trị| trên tổng |giá trị| toàn bộ biến) và độ đậm màu (0 nhạt nhất, 1 đậm
 * nhất) theo đúng tỉ lệ đó — nhạt tương ứng ảnh hưởng nhỏ, đậm tương ứng ảnh
 * hưởng lớn.
 */
export function buildShapRows(shapValues, t) {
  const entries = Object.entries(shapValues).map(([feature, value]) => ({
    feature, label: translateShapFeature(feature, t), value,
  }))
  const totalAbs = entries.reduce((sum, e) => sum + Math.abs(e.value), 0) || 1
  const maxAbs = Math.max(...entries.map((e) => Math.abs(e.value)), 1e-9)

  return entries
    .map((e) => ({
      ...e,
      percent: (Math.abs(e.value) / totalAbs) * 100,
      intensity: Math.abs(e.value) / maxAbs, // 0..1, dùng để tô màu nhạt -> đậm
      direction: e.value >= 0 ? 'up' : 'down', // up = tăng rủi ro, down = giảm rủi ro
    }))
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
}

// Màu nền theo hướng ảnh hưởng (đỏ = tăng rủi ro, xanh = giảm rủi ro) và độ đậm
// theo intensity (0..1). alpha tối thiểu 0.12 để hàng có ảnh hưởng nhỏ vẫn thấy được.
export function shapColor(direction, intensity) {
  const alpha = 0.12 + 0.78 * Math.max(0, Math.min(1, intensity))
  return direction === 'up' ? `rgba(220, 38, 38, ${alpha})` : `rgba(22, 163, 74, ${alpha})`
}

export function shapBarColor(direction) {
  return direction === 'up' ? '#dc2626' : '#16a34a'
}
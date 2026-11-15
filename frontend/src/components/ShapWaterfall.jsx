import { BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer, Cell } from 'recharts'
import { useLanguage } from '../context/LanguageContext.jsx'
import { buildShapRows, shapBarColor } from '../utils/shapUtils.js'

/**
 * Vẽ đóng góp SHAP của từng feature dưới dạng bar chart ngang (đơn giản hoá của
 * waterfall chart). Tên biến được dịch theo ngôn ngữ đang chọn (xem shapUtils.js).
 */
export default function ShapWaterfall({ explanation, topN = 12 }) {
  const { t } = useLanguage()
  if (!explanation) return null

  const data = buildShapRows(explanation.shap_values, t).slice(0, topN)

  return (
    <div className="card">
      <h3>{t('explain.chartTitle')(topN)}</h3>
      <p style={{ fontSize: 12, color: '#6b7280' }}>
        Base value: {explanation.base_value.toFixed(4)}
      </p>
      <ResponsiveContainer width="100%" height={400}>
        <BarChart data={data} layout="vertical" margin={{ left: 160 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis type="number" />
          <YAxis type="category" dataKey="label" width={200} tick={{ fontSize: 12 }} />
          <Tooltip formatter={(value) => value.toFixed(4)} />
          <Bar dataKey="value">
            {data.map((entry, idx) => (
              <Cell key={idx} fill={shapBarColor(entry.direction)} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

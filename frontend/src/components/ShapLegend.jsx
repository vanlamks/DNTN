import { useLanguage } from '../context/LanguageContext.jsx'
import { buildShapRows, shapColor } from '../utils/shapUtils.js'

function LegendGroup({ title, color, rows, percentLabel }) {
  return (
    <div style={{ marginBottom: 16 }}>
      <p style={{ fontSize: 13, fontWeight: 700, color, margin: '0 0 6px' }}>{title}</p>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
        <tbody>
          {rows.map((row) => (
            <tr key={row.feature} style={{ borderTop: '1px solid #f3f4f6' }}>
              <td style={{ padding: '6px 4px', width: 22 }}>
                <span style={{
                  display: 'inline-block', width: 16, height: 16, borderRadius: 4,
                  background: shapColor(row.direction, row.intensity),
                  border: '1px solid rgba(0,0,0,0.08)',
                }} />
              </td>
              <td style={{ padding: '6px 4px' }}>{row.label}</td>
              <td style={{ padding: '6px 4px', textAlign: 'right', fontVariantNumeric: 'tabular-nums', color: '#6b7280' }}>
                {row.percent.toFixed(1)}%
              </td>
            </tr>
          ))}
          {rows.length === 0 && (
            <tr><td colSpan={3} style={{ padding: '6px 4px', color: '#9ca3af', fontStyle: 'italic' }}>—</td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

/**
 * Bảng chú thích, TÁCH RIÊNG thành 2 khối: "Làm tăng rủi ro" và "Làm giảm rủi
 * ro" — mỗi khối tự sắp xếp từ nhạt (ảnh hưởng nhỏ) đến đậm (ảnh hưởng lớn)
 * bên trong chính khối đó. Tách khối giúp tránh chữ "Làm tăng/giảm rủi ro" bị
 * vỡ dòng chồng lên số liệu khi để chung 1 cột như trước.
 */
export default function ShapLegend({ explanation }) {
  const { t } = useLanguage()
  if (!explanation) return null

  const rows = buildShapRows(explanation.shap_values, t)
  const upRows = rows.filter((r) => r.direction === 'up').reverse() // nhạt -> đậm
  const downRows = rows.filter((r) => r.direction === 'down').reverse()

  return (
    <div className="card">
      <h3>{t('shapLegend.title')}</h3>
      <p style={{ fontSize: 12, color: '#6b7280', marginTop: -8, marginBottom: 14 }}>
        {t('shapLegend.subtitle')}
      </p>
      <div style={{ maxHeight: 460, overflowY: 'auto', paddingRight: 6 }}>
        <LegendGroup title={`▲ ${t('shapLegend.up')}`} color="#dc2626" rows={upRows} />
        <LegendGroup title={`▼ ${t('shapLegend.down')}`} color="#16a34a" rows={downRows} />
      </div>
    </div>
  )
}

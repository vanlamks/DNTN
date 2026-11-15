import { useLanguage } from '../context/LanguageContext.jsx'

const LOCALE = { vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }

/**
 * SHAP gộp theo NHÓM YẾU TỐ. Độ dài thanh = tỷ trọng ảnh hưởng của nhóm; độ đậm màu = `emphasis`
 * (đã nâng luỹ thừa để yếu tố chủ chốt nổi hẳn lên, yếu tố nhỏ mờ đi). Dòng dưới mỗi nhóm đối chiếu
 * với dữ liệu: nhóm này chiếm bao nhiêu % tầm quan trọng toàn cục của model.
 */
export default function ExplainGroups({ explanation }) {
  const { t, lang } = useLanguage()
  const groups = explanation?.groups
  if (!groups || groups.length === 0) return null
  const locale = LOCALE[lang] || 'vi-VN'
  const pct = (x) => `${(x * 100).toLocaleString(locale, { maximumFractionDigits: 1 })}%`

  return (
    <div className="card">
      <h3>{t('explainPlus.groupsTitle')}</h3>
      <p style={{ fontSize: 12, color: '#6b7280', marginTop: -6 }}>{t('explainPlus.groupsSubtitle')}</p>
      {groups.map((g) => {
        const up = g.direction === 'up'
        const base = up ? '220, 38, 38' : '22, 163, 74'
        const alpha = 0.18 + 0.82 * g.emphasis
        return (
          <div key={g.id} style={{ margin: '12px 0' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 8 }}>
              <span style={{ fontWeight: g.key ? 700 : 400, opacity: g.key ? 1 : 0.7 }}>
                {up ? '▲' : g.direction === 'down' ? '▼' : '•'} {t(`explainPlus.group.${g.id}.name`)}
                {g.key && (
                  <span style={{ marginLeft: 8, fontSize: 11, padding: '1px 6px', borderRadius: 10,
                    background: `rgba(${base}, 0.15)`, color: `rgb(${base})` }}>
                    {t('explainPlus.keyBadge')}
                  </span>
                )}
              </span>
              <span style={{ fontVariantNumeric: 'tabular-nums', fontSize: 13 }}>
                {pct(g.share)} · {g.shap_sum >= 0 ? '+' : ''}{g.shap_sum.toFixed(3)}
              </span>
            </div>
            <div style={{ height: g.key ? 16 : 10, background: '#f1f5f9', borderRadius: 8, overflow: 'hidden', marginTop: 4 }}>
              <div style={{ width: `${Math.max(2, g.share * 100)}%`, height: '100%', background: `rgba(${base}, ${alpha})` }} />
            </div>
            <p style={{ fontSize: 11, color: '#64748b', margin: '3px 0 0' }}>
              {t(`explainPlus.group.${g.id}.desc`)}
              {g.global_share != null && <> · {t('explainPlus.globalShare')(pct(g.global_share))}</>}
              {g.members.length > 1 && <> · {t('explainPlus.members')(g.members.length)}</>}
            </p>
          </div>
        )
      })}
      {explanation.pd_percentile != null && explanation.probability_default != null && (
        <p style={{ fontSize: 13, background: '#f8fafc', padding: 10, borderRadius: 8, marginBottom: 0 }}>
          {t('explainPlus.summary')(
            (explanation.probability_default * 100).toLocaleString(locale, { maximumFractionDigits: 1 }),
            Math.round(explanation.pd_percentile),
            explanation.reference?.default_rate != null
              ? (explanation.reference.default_rate * 100).toLocaleString(locale, { maximumFractionDigits: 1 })
              : '—',
          )}
        </p>
      )}
    </div>
  )
}

import { useEffect } from 'react'
import ShapWaterfall from '../components/ShapWaterfall.jsx'
import ShapLegend from '../components/ShapLegend.jsx'
import ExplainGroups from '../components/ExplainGroups.jsx'
import ExplainEvidence from '../components/ExplainEvidence.jsx'
import WhatIfPanel from '../components/WhatIfPanel.jsx'
import { useShapExplanation } from '../hooks/useShapExplanation'
import { usePredictionContext } from '../context/PredictionContext.jsx'
import { useLanguage } from '../context/LanguageContext.jsx'

export default function Explainability() {
  const { t } = useLanguage()
  const { lastCustomerInput, lastPrediction } = usePredictionContext()
  const { explain, explanation, loading, error } = useShapExplanation()

  useEffect(() => {
    if (lastCustomerInput) {
      explain(lastCustomerInput).catch(() => {})
    }
  }, [lastCustomerInput, explain])

  if (!lastCustomerInput) {
    return (
      <div>
        <h2 className="page-title">{t('explain.pageTitle')}</h2>
        <div className="card">
          <p>{t('explain.noCustomer')}</p>
        </div>
      </div>
    )
  }

  return (
    <div>
      <h2 className="page-title">{t('explain.pageTitle')}</h2>
      {lastPrediction && (
        <p style={{ color: '#6b7280', fontSize: 13 }}>
          {t('explain.segmentInfo')(lastPrediction.segment, (lastPrediction.probability_default * 100).toFixed(1))}
        </p>
      )}
      {loading && <p>{t('explain.loading')}</p>}
      {error && <p style={{ color: '#dc2626' }}>{error}</p>}
      {/* Tầng 1: yếu tố chủ chốt (SHAP gộp theo nhóm) + bằng chứng từ dữ liệu */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 16, alignItems: 'start' }}>
        <ExplainGroups explanation={explanation} />
        <ExplainEvidence explanation={explanation} />
      </div>
      {/* Tầng 2: nếu đầu vào khác đi thì PD đổi thế nào (counterfactual) */}
      <WhatIfPanel explanation={explanation} />
      {/* Tầng 3: SHAP chi tiết từng đặc trưng (như trước) */}
      <div style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr', gap: 16, alignItems: 'start' }}>
        <ShapWaterfall explanation={explanation} />
        <ShapLegend explanation={explanation} />
      </div>
    </div>
  )
}

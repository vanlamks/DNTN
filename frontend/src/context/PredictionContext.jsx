import { createContext, useContext, useState } from 'react'

const PredictionContext = createContext(null)

/**
 * Giữ lại "khách hàng vừa dự báo" để dùng chung giữa RiskPrediction.jsx và
 * Explainability.jsx (SHAP waterfall cho đúng khách hàng đó), tránh phải
 * nhập lại form hoặc truyền props qua nhiều tầng.
 */
export function PredictionProvider({ children }) {
  const [lastCustomerInput, setLastCustomerInput] = useState(null)
  const [lastPrediction, setLastPrediction] = useState(null)
  const [lastApplicantContext, setLastApplicantContext] = useState(null)   // thông tin bổ sung (mô hình 2) của lần dự báo gần nhất

  return (
    <PredictionContext.Provider
      value={{ lastCustomerInput, setLastCustomerInput, lastPrediction, setLastPrediction, lastApplicantContext, setLastApplicantContext }}
    >
      {children}
    </PredictionContext.Provider>
  )
}

export function usePredictionContext() {
  const ctx = useContext(PredictionContext)
  if (!ctx) throw new Error('usePredictionContext phải dùng bên trong <PredictionProvider>')
  return ctx
}

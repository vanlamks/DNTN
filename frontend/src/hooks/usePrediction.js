import { useState, useCallback } from 'react'
import { predictCustomer } from '../services/predictionApi'
import { usePredictionContext } from '../context/PredictionContext.jsx'

export function usePrediction() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const { setLastCustomerInput, setLastPrediction, setLastApplicantContext, lastPrediction } = usePredictionContext()

  // request: { identity, financial } — financial được lưu lại riêng (lastCustomerInput)
  // vì trang Explainability chỉ cần 23 trường tài chính cho API /explain, không
  // cần phần identity.
  const predict = useCallback(async ({ identity, financial, applicant_context }) => {
    setLoading(true)
    setError(null)
    try {
      const result = await predictCustomer({ identity, financial, applicant_context })
      setLastCustomerInput(financial)
      setLastApplicantContext(applicant_context || null)
      setLastPrediction(result)
      return result
    } catch (err) {
      setError(err.message)
      throw err
    } finally {
      setLoading(false)
    }
  }, [setLastCustomerInput, setLastPrediction, setLastApplicantContext])

  return { predict, prediction: lastPrediction, loading, error }
}
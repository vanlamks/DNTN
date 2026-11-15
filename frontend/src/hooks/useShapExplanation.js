import { useState, useCallback } from 'react'
import { getShapExplanation } from '../services/explainApi'

export function useShapExplanation() {
  const [explanation, setExplanation] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const explain = useCallback(async (customerInput) => {
    setLoading(true)
    setError(null)
    try {
      const result = await getShapExplanation(customerInput)
      setExplanation(result)
      return result
    } catch (err) {
      setError(err.message)
      throw err
    } finally {
      setLoading(false)
    }
  }, [])

  return { explain, explanation, loading, error }
}

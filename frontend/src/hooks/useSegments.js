import { useState, useEffect } from 'react'
import { getSegments } from '../services/segmentApi'

export function useSegments() {
  const [segments, setSegments] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let mounted = true
    getSegments()
      .then((data) => { if (mounted) setSegments(data.segments || []) })
      .catch((err) => { if (mounted) setError(err.message) })
      .finally(() => { if (mounted) setLoading(false) })
    return () => { mounted = false }
  }, [])

  return { segments, loading, error }
}

import { useState, useEffect } from 'react'
import { getCustomerSchema } from '../services/customerApi'

/**
 * Lấy metadata các trường của bảng customers từ backend (tên, nhãn 3 ngôn ngữ,
 * có tra cứu được không). Thêm cột mới ở backend (schema.py) thì danh sách này
 * tự có thêm trường mới ở lần tải trang kế tiếp — không cần sửa code ở đây.
 */
export function useCustomerSchema() {
  const [fields, setFields] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let mounted = true
    getCustomerSchema()
      .then((data) => { if (mounted) setFields(data.fields || []) })
      .catch((err) => { if (mounted) setError(err.message) })
      .finally(() => { if (mounted) setLoading(false) })
    return () => { mounted = false }
  }, [])

  return { fields, loading, error }
}
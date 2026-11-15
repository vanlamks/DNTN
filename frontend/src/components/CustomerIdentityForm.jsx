import { useState } from 'react'
import { useLanguage } from '../context/LanguageContext.jsx'
import { useCustomerSchema } from '../hooks/useCustomerSchema'
import { lookupCustomer } from '../services/customerApi'

/**
 * Chỉ render DANH SÁCH Ô NHẬP định danh khách hàng (không có <fieldset>/khung
 * riêng) — để ghép CHUNG 1 lưới với CustomerForm (FinancialFields) trong cùng
 * 1 bảng tại RiskPrediction.jsx, theo đúng yêu cầu "gộp chung 1 bảng".
 *
 * TỰ VẼ theo metadata trả về từ GET /api/v1/customers/schema — thêm cột mới
 * vào bảng `customers` ở backend là form này tự hiện thêm ô nhập mới.
 */
export default function CustomerIdentityForm({ value, onChange, onFound }) {
  const { t, lang } = useLanguage()
  const { fields, loading } = useCustomerSchema()
  const [lookingUpField, setLookingUpField] = useState(null)
  const [message, setMessage] = useState(null)

  const handleLookup = async (fieldName) => {
    const query = value[fieldName]
    if (!query) return
    setLookingUpField(fieldName)
    setMessage(null)
    try {
      const found = await lookupCustomer(fieldName, query)
      onFound(found)
      setMessage({ type: 'success', text: t('customerIdentity.found') })
    } catch {
      setMessage({ type: 'error', text: t('customerIdentity.notFound') })
    } finally {
      setLookingUpField(null)
    }
  }

  if (loading || fields.length === 0) return null

  return (
    <>
      <p style={{ gridColumn: '1 / -1', fontSize: 12, color: '#6b7280', margin: '0 0 4px' }}>
        {t('customerIdentity.hint')}
      </p>
      {fields.filter(field => field.name !== 'national_id').map((field) => (
        <div key={field.name} className="customer-form-field">
          <label>{field.label[lang] || field.label.en || field.name}</label>
          <div style={{ display: 'flex', gap: 6 }}>
            <input
              type="text"
              value={value[field.name] || ''}
              onChange={(e) => onChange(field.name, e.target.value)}
              style={{ flex: 1 }}
            />
            {field.lookupable && JSON.parse(sessionStorage.getItem('credit_permissions') || '[]').includes('CUSTOMER_READ') && (
              <button
                type="button"
                onClick={() => handleLookup(field.name)}
                disabled={lookingUpField === field.name || !value[field.name]}
                style={{
                  whiteSpace: 'nowrap', padding: '0 10px', borderRadius: 6,
                  border: '1px solid #d1d5db', background: '#f3f4f6', cursor: 'pointer',
                }}
              >
                {lookingUpField === field.name ? t('customerIdentity.looking') : t('customerIdentity.lookupButton')}
              </button>
            )}
          </div>
        </div>
      ))}
      {message && (
        <p style={{
          gridColumn: '1 / -1', fontSize: 12, margin: '2px 0 4px',
          color: message.type === 'success' ? '#16a34a' : '#ca8a04',
        }}>
          {message.text}
        </p>
      )}
    </>
  )
}

import { useResultText } from '../i18n/resultText.js'

/** Ghi chú cho KHÁCH HÀNG về thông tin dùng trong dự báo (hiện cho mọi người dùng sau khi có kết quả). */
export default function PredictionNotes({ result, detailed = false }) {
  const rt = useResultText()
  if (!result) return null
  const adjusted = result.probability_default_uci != null && result.probability_default_uci !== result.probability_default
  const ens = result.ensemble
  if (!detailed) {
    return (
      <div className="card" style={{ background: 'var(--ink-50, #f8fafc)' }}>
        <p style={{ margin: 0, fontSize: 14, lineHeight: 1.6 }}>
          <b>{rt('noteLabel')}</b> {rt('noteShort')}
        </p>
      </div>
    )
  }
  return (
    <div className="card" style={{ background: 'var(--ink-50, #f8fafc)' }}>
      <h3 style={{ marginTop: 0 }}>{rt('noteTitle')}</h3>
      <ul style={{ fontSize: 14, lineHeight: 1.6, paddingLeft: 20 }}>
        <li><b>{rt('n1b')}</b>{rt('n1')}</li>
        <li><b>{rt('n2b')}</b>{rt('n2')}</li>
        {detailed && (<>
          <li><b>{rt('n3b')}</b>{rt('n3')}</li>
          <li><b>{rt('n4b')}</b>{rt('n4')}</li>
          {adjusted && <li>{rt('n5a')}<b>{rt('n5b')}</b>{rt('n5c')}</li>}
          {ens?.used
            ? <li><b>{rt('n6ub')}</b>{rt('n6u')}</li>
            : <li>{rt('n6n')}</li>}
        </>)}
        <li>{rt('n7')}</li>
      </ul>
    </div>
  )
}

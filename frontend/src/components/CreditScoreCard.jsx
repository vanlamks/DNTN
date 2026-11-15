export default function CreditScoreCard({ score, label = 'Credit Score' }) {
  return (
    <div className="card" style={{ textAlign: 'center' }}>
      <p style={{ fontSize: 13, color: '#6b7280', margin: 0 }}>{label}</p>
      <p style={{ fontSize: 42, fontWeight: 700, margin: '4px 0' }}>{Math.round(score)}</p>
    </div>
  )
}

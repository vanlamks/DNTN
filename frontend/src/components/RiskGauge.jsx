/**
 * Gauge đơn giản (bằng CSS) hiển thị PD (xác suất vỡ nợ) từ 0 -> 1.
 * label: nhãn đã được dịch sẵn ở component cha (PredictionResult), để component
 * này không cần biết ngôn ngữ hiện tại.
 */
export default function RiskGauge({ probability, label = 'PD' }) {
  const pct = Math.round(probability * 100)
  return (
    <div>
      <div style={{
        height: 14, borderRadius: 999, background: '#e5e7eb', overflow: 'hidden',
      }}>
        <div style={{
          width: `${pct}%`, height: '100%',
          background: pct < 20 ? '#16a34a' : pct < 40 ? '#ca8a04' : '#dc2626',
          transition: 'width 0.4s ease',
        }} />
      </div>
      <p style={{ marginTop: 6, fontSize: 14 }}>{label}: <b>{pct}%</b></p>
    </div>
  )
}

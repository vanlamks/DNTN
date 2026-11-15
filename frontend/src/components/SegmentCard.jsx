export default function SegmentCard({ segment }) {
  return (
    <div className="card">
      <h4>Phân khúc {segment.id}</h4>
      <p><b>{segment.name}</b></p>
      {segment.description && <p style={{ fontSize: 13 }}>{segment.description}</p>}
      {segment.default_rate != null && (
        <p style={{ color: '#6b7280', fontSize: 13 }}>
          Tỉ lệ vỡ nợ: {(segment.default_rate * 100).toFixed(1)}%
        </p>
      )}
    </div>
  )
}

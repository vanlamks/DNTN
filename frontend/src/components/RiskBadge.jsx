const COLORS = {
  1: '#16a34a', 2: '#65a30d', 3: '#ca8a04', 4: '#ea580c', 5: '#dc2626',
}

// label: nhãn mức rủi ro đã dịch sẵn (component cha tự tra translations theo `level`).
export default function RiskBadge({ level, label, prefix = 'Level' }) {
  return (
    <span style={{
      display: 'inline-block', padding: '4px 12px', borderRadius: 999,
      background: COLORS[level] || '#6b7280', color: '#fff', fontWeight: 600, fontSize: 13,
    }}>
      {prefix} {level} — {label}
    </span>
  )
}

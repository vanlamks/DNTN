import { LineChart, Line, XAxis, YAxis, Tooltip, Legend, CartesianGrid, ResponsiveContainer } from 'recharts'

/** series: [{ name: 'Baseline - LightGBM', points: [{fpr, tpr}, ...] }, ...] */
export default function ROCCurveChart({ series = [] }) {
  // Gộp các điểm theo fpr để vẽ nhiều đường trên cùng 1 chart (đơn giản hoá demo)
  const merged = {}
  series.forEach((s) => {
    s.points.forEach((p) => {
      merged[p.fpr] = { ...(merged[p.fpr] || { fpr: p.fpr }), [s.name]: p.tpr }
    })
  })
  const data = Object.values(merged).sort((a, b) => a.fpr - b.fpr)

  return (
    <ResponsiveContainer width="100%" height={360}>
      <LineChart data={data}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="fpr" label={{ value: 'False Positive Rate', position: 'insideBottom', offset: -5 }} />
        <YAxis label={{ value: 'True Positive Rate', angle: -90, position: 'insideLeft' }} />
        <Tooltip />
        <Legend />
        {series.map((s, idx) => (
          <Line key={s.name} type="monotone" dataKey={s.name} stroke={`hsl(${idx * 90}, 70%, 45%)`} dot={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  )
}

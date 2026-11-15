import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, CartesianGrid, ResponsiveContainer } from 'recharts'

/** data: [{ segment: 0, default_rate: 18.3 }, ...] */
export default function ClusterBarChart({ data = [] }) {
  return (
    <ResponsiveContainer width="100%" height={320}>
      <BarChart data={data}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="segment" tickFormatter={(v) => `Segment ${v}`} />
        <YAxis unit="%" />
        <Tooltip />
        <Legend />
        <Bar dataKey="default_rate" name="Tỉ lệ vỡ nợ (%)" fill="#dc2626" />
      </BarChart>
    </ResponsiveContainer>
  )
}

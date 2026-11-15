import { BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer } from 'recharts'

/** data: [{ feature: 'PAY_1', mean_abs_shap: 0.51 }, ...] — top feature importance */
export default function ShapSummaryChart({ data = [] }) {
  const sorted = [...data].sort((a, b) => b.mean_abs_shap - a.mean_abs_shap).slice(0, 15)
  return (
    <ResponsiveContainer width="100%" height={420}>
      <BarChart data={sorted} layout="vertical" margin={{ left: 100 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis type="number" />
        <YAxis type="category" dataKey="feature" width={140} />
        <Tooltip />
        <Bar dataKey="mean_abs_shap" name="Mean |SHAP value|" fill="#2563eb" />
      </BarChart>
    </ResponsiveContainer>
  )
}

import { ScatterChart, Scatter, XAxis, YAxis, ZAxis, Tooltip, CartesianGrid, ResponsiveContainer } from 'recharts'

const COLORS = ['#2563eb', '#16a34a', '#dc2626', '#ca8a04', '#7c3aed']

/**
 * data: [{ pc1, pc2, segment }, ...]  — lấy từ endpoint /api/v1/segments hoặc
 * một endpoint riêng trả dữ liệu PCA scatter (TODO thêm ở backend nếu cần).
 */
export default function PCAScatterChart({ data = [] }) {
  const bySegment = data.reduce((acc, point) => {
    acc[point.segment] = acc[point.segment] || []
    acc[point.segment].push(point)
    return acc
  }, {})

  return (
    <ResponsiveContainer width="100%" height={400}>
      <ScatterChart margin={{ top: 20, right: 20, bottom: 20, left: 20 }}>
        <CartesianGrid />
        <XAxis type="number" dataKey="pc1" name="PC1" />
        <YAxis type="number" dataKey="pc2" name="PC2" />
        <ZAxis range={[40, 40]} />
        <Tooltip cursor={{ strokeDasharray: '3 3' }} />
        {Object.entries(bySegment).map(([segment, points], idx) => (
          <Scatter key={segment} name={`Segment ${segment}`} data={points} fill={COLORS[idx % COLORS.length]} />
        ))}
      </ScatterChart>
    </ResponsiveContainer>
  )
}

import { useEffect, useState } from 'react'
import axiosClient from '../services/axiosClient'
import { useSegments } from '../hooks/useSegments'
import SegmentCard from '../components/SegmentCard.jsx'
import { ResponsiveContainer, LineChart, Line, BarChart, Bar as RBar, CartesianGrid, XAxis, YAxis, Tooltip, Legend, ReferenceLine } from 'recharts'

const C = { pca: '#1d4ed8', raw: '#94a3b8', ink: '#0f172a', mute: '#64748b', line: '#e2e8f0' }
const pct = (v) => (v == null ? '–' : `${(v * 100).toFixed(1)}%`)
const f3 = (v) => (v == null ? '–' : v.toFixed(3))

function Stat({ label, value, hint, good }) {
  return (
    <div className="card" style={{ padding: 14 }}>
      <div style={{ fontSize: 12, color: C.mute }}>{label}</div>
      <div style={{ fontSize: 22, fontWeight: 700, color: good ? '#047857' : C.ink }}>{value}</div>
      {hint && <div style={{ fontSize: 12, color: C.mute }}>{hint}</div>}
    </div>
  )
}

function Bar({ label, a, b, fmt, higherBetter }) {
  const max = Math.max(a, b) || 1
  const win = higherBetter ? a > b : a < b
  return (
    <tr>
      <td style={{ padding: '6px 8px' }}>{label}</td>
      {[['pca', a], ['raw', b]].map(([k, v]) => (
        <td key={k} style={{ padding: '6px 8px', width: '32%' }}>
          <div style={{ background: C.line, borderRadius: 4, height: 10 }}>
            <div style={{ width: `${(v / max) * 100}%`, height: 10, borderRadius: 4, background: C[k] }} />
          </div>
          <span style={{ fontSize: 12 }}>{fmt(v)}{(k === 'pca') === win ? ' ✓' : ''}</span>
        </td>
      ))}
    </tr>
  )
}

function ClusterTable({ space }) {
  return (
    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
      <thead><tr style={{ textAlign: 'left', color: C.mute }}>
        <th>Cụm</th><th>Số KH</th><th>Tỷ trọng</th><th>Tỷ lệ vỡ nợ</th><th>Hạn mức TB</th><th>Trễ hạn TB (tháng)</th>
      </tr></thead>
      <tbody>
        {space.clusters.map((c) => (
          <tr key={c.id} style={{ borderTop: `1px solid ${C.line}` }}>
            <td>#{c.id}</td><td>{c.n.toLocaleString()}</td><td>{pct(c.share)}</td>
            <td><b>{pct(c.default_rate)}</b></td>
            <td>{Math.round(c.profile.LIMIT_BAL ?? 0).toLocaleString()}</td>
            <td>{(c.profile.DELAY_MONTHS ?? 0).toFixed(2)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

const CLUSTER_COLORS = ['#16a34a', '#d97706', '#dc2626', '#7c3aed']
const zText = (z) => (z >= 1 ? 'cao hơn hẳn' : z >= 0.4 ? 'cao hơn' : z <= -1 ? 'thấp hơn hẳn' : z <= -0.4 ? 'thấp hơn' : 'gần mức chung')

function ClusterTimeline({ timeline }) {
  if (!timeline) {
    return <p style={{ color: C.mute, marginTop: 14 }}>Chưa có dữ liệu diễn biến theo tháng. Chạy lại: python scripts/build_segmentation_report.py (thêm --save-db nếu đang dùng PostgreSQL).</p>
  }
  const { months, clusters, criteria } = timeline
  const name = (c) => `Cụm ${c.id} (vỡ nợ ${pct(c.default_rate)})`
  const rows = (key) => months.map((m, i) => Object.fromEntries([['month', m], ...clusters.map((c) => [`c${c.id}`, c[key][i]])]))
  const lines = clusters.map((c) => <Line key={c.id} type="monotone" dataKey={`c${c.id}`} name={name(c)} stroke={CLUSTER_COLORS[c.id % 4]} strokeWidth={2} dot={{ r: 3 }} />)
  const chart = (key, title, hint, fmt) => (
    <div className="card" style={{ minWidth: 0 }}>
      <h4 style={{ marginTop: 0 }}>{title}</h4>
      <p style={{ fontSize: 12, color: C.mute, marginTop: 0 }}>{hint}</p>
      <div style={{ width: '100%', height: 250 }}>
        <ResponsiveContainer>
          <LineChart data={rows(key)} margin={{ top: 5, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid stroke={C.line} strokeDasharray="3 3" />
            <XAxis dataKey="month" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} tickFormatter={fmt} />
            <Tooltip formatter={(v) => fmt(v)} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            {lines}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
  return (
    <div style={{ marginTop: 14 }}>
      <h4>Các nhóm khác nhau ở tiêu chí nào, và thay đổi ra sao theo thời gian</h4>
      <p style={{ color: C.mute, fontSize: 13 }}>
        Diễn biến 6 tháng lịch sử (tháng 4 đến tháng 9/2005) của từng cụm. Nhãn vỡ nợ chỉ có cho tháng kế tiếp nên không chia theo tháng được;
        biểu đồ cho thấy hành vi trước đó khác nhau thế nào giữa các cụm.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(340px,1fr))', gap: 14 }}>
        {chart('delay', 'Trạng thái trả nợ trung bình theo tháng', 'Giá trị càng cao là càng trễ hạn (−1: trả đủ, 0: trả tối thiểu, 1 trở lên: trễ từ 1 tháng)', (v) => v.toFixed(1))}
        {chart('utilization', 'Mức sử dụng hạn mức theo tháng', 'Dư nợ sao kê chia hạn mức; 100% là dùng hết hạn mức', (v) => `${Math.round(v * 100)}%`)}
        {chart('bill', 'Dư nợ sao kê trung bình theo tháng', 'Đơn vị tiền của bộ dữ liệu (NT$)', (v) => Math.round(v).toLocaleString())}
        {chart('paid', 'Số tiền đã trả trung bình theo tháng', 'Đơn vị tiền của bộ dữ liệu (NT$)', (v) => Math.round(v).toLocaleString())}
      </div>

      <div className="card" style={{ marginTop: 14 }}>
        <h4 style={{ marginTop: 0 }}>Tiêu chí phân chia 4 cụm</h4>
        <p style={{ fontSize: 12, color: C.mute, marginTop: 0 }}>
          Số trong bảng là giá trị trung bình của cụm; dấu chấm màu cho biết cụm cao hay thấp hơn mức chung của toàn bộ khách (đo bằng độ lệch chuẩn: càng xa vạch giữa càng khác biệt).
        </p>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead><tr style={{ textAlign: 'left', color: C.mute }}>
              <th style={{ padding: '6px 8px' }}>Tiêu chí</th>
              {clusters.map((c) => <th key={c.id} style={{ padding: '6px 8px', color: CLUSTER_COLORS[c.id % 4] }}>Cụm {c.id}</th>)}
            </tr></thead>
            <tbody>
              {criteria.map((cr) => (
                <tr key={cr.feature} style={{ borderTop: `1px solid ${C.line}` }}>
                  <td style={{ padding: '6px 8px' }}><b>{cr.label}</b><div style={{ fontSize: 11, color: C.mute }}>{cr.hint}</div></td>
                  {cr.by_cluster.map((b) => (
                    <td key={b.id} style={{ padding: '6px 8px', minWidth: 120 }}>
                      <div>{Math.abs(cr.overall_mean) < 10 ? b.mean.toFixed(2) : Math.round(b.mean).toLocaleString()}</div>
                      <div style={{ position: 'relative', height: 8, background: C.line, borderRadius: 4, marginTop: 4 }}>
                        <div style={{ position: 'absolute', left: '50%', top: 0, bottom: 0, width: 1, background: C.mute }} />
                        <div style={{ position: 'absolute', top: -1, width: 10, height: 10, borderRadius: 5, background: CLUSTER_COLORS[b.id % 4],
                          left: `calc(${50 + Math.max(-3, Math.min(3, b.z)) * 16}% - 5px)` }} />
                      </div>
                      <div style={{ fontSize: 11, color: C.mute }}>{zText(b.z)}</div>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div style={{ marginTop: 10, fontSize: 13 }}>
          {clusters.map((c) => {
            const top = criteria.map((cr) => ({ cr, z: cr.by_cluster.find((b) => b.id === c.id).z })).sort((a, b) => Math.abs(b.z) - Math.abs(a.z)).slice(0, 2)
            return (
              <p key={c.id} style={{ margin: '4px 0' }}>
                <b style={{ color: CLUSTER_COLORS[c.id % 4] }}>Cụm {c.id}</b> ({c.n.toLocaleString()} khách, vỡ nợ thật {pct(c.default_rate)}): nổi bật ở{' '}
                {top.map((t) => `${t.cr.label.toLowerCase()} ${zText(t.z)} mức chung`).join('; ')}.
              </p>
            )
          })}
        </div>
      </div>
    </div>
  )
}

function PcaVsRaw() {
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    axiosClient.get('/segments/analysis').then(setData).catch((e) => setErr(e.message || 'Không tải được báo cáo PCA'))
  }, [])
  if (err) return <p style={{ color: '#b91c1c' }}>{err}</p>
  if (!data) return <p>Đang tải báo cáo PCA...</p>
  const { meta, spaces, decision, agreement, robustness, pca } = data
  const p = spaces.pca.metrics, r = spaces.raw.metrics
  return (
    <section style={{ marginTop: 28 }}>
      <h3>Phân vùng PCA và không PCA</h3>
      <p style={{ color: C.mute }}>
        K-Means k={meta.n_clusters} trên {meta.n_train.toLocaleString()} hồ sơ huấn luyện: không gian gốc {meta.n_features} chiều
        so với PCA {meta.n_components} chiều (giữ {pct(meta.variance_kept)} phương sai).
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(190px,1fr))', gap: 12 }}>
        <Stat label="Không gian được chọn" value={decision.chosen === 'pca' ? 'PCA' : 'Không PCA'} good
          hint={decision.agree ? 'Silhouette và Davies-Bouldin đồng thuận' : 'Mâu thuẫn → ưu tiên Silhouette'} />
        <Stat label="ARI giữa hai cách" value={f3(agreement.ari)} hint="Gần 1 = chia cụm gần như giống nhau" />
        <Stat label="Khách cùng cụm" value={pct(agreement.same_cluster_share)} />
        <Stat label="Giảm chiều" value={`${meta.n_features} → ${meta.n_components}`} />
      </div>

      <div className="card" style={{ marginTop: 14 }}>
        <h4 style={{ marginTop: 0 }}>Chất lượng cụm <span style={{ fontSize: 12, color: C.mute }}>(xanh = PCA, xám = không PCA)</span></h4>
        <table style={{ width: '100%', fontSize: 13 }}><tbody>
          <Bar label="Silhouette (cao tốt)" a={p.silhouette} b={r.silhouette} fmt={f3} higherBetter />
          <Bar label="Davies-Bouldin (thấp tốt)" a={p.davies_bouldin} b={r.davies_bouldin} fmt={f3} />
          <Bar label="Calinski-Harabasz (cao tốt)" a={p.calinski_harabasz} b={r.calinski_harabasz} fmt={(v) => Math.round(v).toLocaleString()} higherBetter />
        </tbody></table>
        <p style={{ fontSize: 12, color: C.mute, marginBottom: 0 }}>
          Độ bền theo seed (Silhouette PCA / không PCA): {robustness.map((x) => `seed ${x.seed}: ${f3(x.pca)} / ${f3(x.raw)}`).join(' · ')}
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(360px,1fr))', gap: 14, marginTop: 14 }}>
        <div className="card"><h4 style={{ marginTop: 0, color: C.pca }}>Có PCA ({spaces.pca.dims} chiều)</h4><ClusterTable space={spaces.pca} /></div>
        <div className="card"><h4 style={{ marginTop: 0 }}>Không PCA ({spaces.raw.dims} chiều)</h4><ClusterTable space={spaces.raw} /></div>
      </div>

      <ClusterTimeline timeline={data.timeline} />

      <div className="card" style={{ marginTop: 14 }}>
        <h4 style={{ marginTop: 0 }}>Thành phần chính nổi bật</h4>
        {pca.loadings.map((l) => (
          <p key={l.pc} style={{ margin: '4px 0', fontSize: 13 }}>
            <b>PC{l.pc}</b> ({pct(l.variance)}): {l.top.map((t) => `${t.feature} ${t.weight > 0 ? '+' : ''}${t.weight.toFixed(2)}`).join(', ')}
          </p>
        ))}
      </div>
      <p style={{ fontSize: 12, color: C.mute }}>
        Dữ liệu UCI Đài Loan 2005. Chọn không gian là gợi ý theo chỉ số; ý nghĩa nghiệp vụ của cụm cần con người xác nhận.
        Tạo lại: <code>python scripts/build_segmentation_report.py</code>
      </p>
    </section>
  )
}

const ALGO = { logistic: 'Logistic', hist_gb: 'Gradient boosting (HistGB)', xgboost: 'XGBoost' }

function PcaPrediction() {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    axiosClient.get('/segments/pca-prediction').then(setD).catch((e) => setErr(e.message || 'Chưa có kết quả thí nghiệm'))
  }, [])
  if (err) return <p style={{ color: C.mute }}>{err}</p>
  if (!d) return null
  const keyName = `pca${Math.round(d.pca_threshold_project * 100)}`
  return (
    <section style={{ marginTop: 28 }}>
      <h3>PCA ở bước dự báo: có giúp không?</h3>
      <p style={{ color: C.mute, fontSize: 13 }}>Cùng split, cùng tiền xử lý, PCA chỉ fit trên tập train; {d.seeds.length} seed. Kết quả là số đo thật, không định sẵn kết luận.</p>
      <table className="data">
        <thead><tr><th>Thuật toán</th><th>Không gian</th><th>Số chiều</th><th>AUC (TB ± độ lệch)</th><th>KS</th><th>Thời gian huấn luyện (s)</th></tr></thead>
        <tbody>
          {d.summary.map((r) => (
            <tr key={`${r.algorithm}-${r.space}`} style={r.space === keyName ? { background: '#eff6ff' } : undefined}>
              <td>{ALGO[r.algorithm] || r.algorithm}</td><td>{r.space === 'raw' ? 'Không PCA' : `PCA ${r.space.replace('pca', '')}%`}</td>
              <td>{Math.round(r.dims)}</td><td><b>{f3(r.AUC_mean)}</b> ± {f3(r.AUC_std)}</td><td>{f3(r.KS_mean)}</td><td>{r.fit_seconds.toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {Object.entries(d.pca_vs_raw).map(([a, w]) => (
        <p key={a} style={{ fontSize: 14 }}>{ALGO[a] || a}: PCA {Math.round(d.pca_threshold_project * 100)}% thắng không-PCA ở <b>{w.pca_beats_raw_seeds}/{w.n_seeds}</b> seed; chênh lệch AUC trung bình <b>{w.mean_diff_auc.toFixed(3)}</b>.</p>
      ))}
    </section>
  )
}

const ALGO2 = { logistic: 'Logistic', hist_gb: 'HistGB', xgboost: 'XGBoost' }
const ALGO_COLOR = { logistic: '#2563eb', hist_gb: '#ea580c', xgboost: '#059669' }

function PcaDeep() {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => { axiosClient.get('/segments/pca-deep').then(setD).catch((e) => setErr(e.message || 'Chưa có kết quả')) }, [])
  if (err) return <p style={{ color: C.mute }}>{err}</p>
  if (!d) return null
  const kRows = {}
  d.summary.filter((r) => r.family === 'A_k_curve').forEach((r) => { (kRows[r.dims] ||= { k: r.dims })[r.algorithm] = r.AUC })
  const kData = Object.values(kRows).sort((a, b) => a.k - b.k)
  const base = Object.fromEntries(d.summary.filter((r) => r.variant === 'raw').map((r) => [r.algorithm, r.AUC]))
  const other = d.summary.filter((r) => ['B_block', 'C_augment', 'D_pls'].includes(r.family))
  const FAM = { B_block: 'Chỉ nén khối hóa đơn', C_augment: 'Gốc + điểm PCA', D_pls: 'PLS (có giám sát)' }
  const comps = d.components.slice(0, 12).map((c) => ({ pc: `PC${c.pc}`, variance: +(c.variance_ratio * 100).toFixed(1), predictive: +((c.auc_univariate - 0.5) * 100).toFixed(1) }))
  return (
    <section style={{ marginTop: 28 }}>
      <h3>PCA đi sâu: PCA giúp ở đâu và vì sao không tăng AUC</h3>
      <p style={{ color: C.mute, fontSize: 13 }}>{d.seeds.length} seed; PCA/PLS fit trên train. Đường nét đứt là mô hình không PCA.</p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(320px,1fr))', gap: 16 }}>
        <div className="card">
          <b>AUC theo số thành phần chính</b>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={kData} margin={{ top: 10, right: 12, left: 0, bottom: 18 }}>
              <CartesianGrid stroke={C.line} /><XAxis dataKey="k" label={{ value: 'Số thành phần', position: 'insideBottom', offset: -8, fontSize: 12 }} />
              <YAxis domain={['dataMin - 0.01', 'dataMax + 0.01']} tickFormatter={(v) => v.toFixed(2)} /><Tooltip formatter={(v) => v.toFixed(4)} /><Legend />
              {d.algorithms.map((a) => <Line key={a} dataKey={a} name={`${ALGO2[a] || a} + PCA`} stroke={ALGO_COLOR[a]} dot />)}
              {d.algorithms.map((a) => <ReferenceLine key={`b${a}`} y={base[a]} stroke={ALGO_COLOR[a]} strokeDasharray="5 4" />)}
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="card">
          <b>Phương sai và sức dự báo của từng thành phần</b>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={comps} margin={{ top: 10, right: 12, left: 0, bottom: 5 }}>
              <CartesianGrid stroke={C.line} /><XAxis dataKey="pc" fontSize={11} /><YAxis /><Tooltip /><Legend />
              <RBar dataKey="variance" name="Phương sai (%)" fill={C.pca} />
              <RBar dataKey="predictive" name="Sức dự báo đơn biến (AUC − 0.5, %)" fill="#ea580c" />
            </BarChart>
          </ResponsiveContainer>
          <small style={{ color: C.mute }}>Tương quan phương sai và sức dự báo: {d.variance_vs_predictive_corr.toFixed(2)}. Thành phần phương sai nhỏ vẫn mang tín hiệu.</small>
        </div>
      </div>
      <table className="data" style={{ marginTop: 14 }}>
        <thead><tr><th>Nhóm</th><th>Phương án</th><th>Thuật toán</th><th>Số chiều</th><th>AUC</th><th>Chênh so với không PCA</th></tr></thead>
        <tbody>
          {other.map((r) => (
            <tr key={`${r.algorithm}-${r.variant}`}>
              <td>{FAM[r.family]}</td><td>{r.variant}</td><td>{ALGO2[r.algorithm] || r.algorithm}</td><td>{Math.round(r.dims)}</td>
              <td>{f3(r.AUC)}</td><td style={{ color: r.delta_vs_raw < -0.005 ? '#b91c1c' : C.ink }}>{r.delta_vs_raw >= 0 ? '+' : ''}{r.delta_vs_raw.toFixed(4)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <h4>Các thành phần chính nghĩa là gì</h4>
      <ul style={{ fontSize: 14 }}>
        {d.loadings.slice(0, 4).map((l) => (
          <li key={l.pc}><b>PC{l.pc}</b> ({pct(l.variance_ratio)} phương sai): {l.top.slice(0, 4).map((t) => `${t.feature} (${t.weight > 0 ? '+' : ''}${t.weight})`).join(', ')}</li>
        ))}
      </ul>
      <p style={{ fontSize: 13, color: C.mute }}>Độ ổn định không gian con 17 chiều giữa các seed: {d.stability.map((s) => s.subspace_similarity_17.toFixed(3)).join(', ')} (1 = trùng hoàn toàn).</p>
    </section>
  )
}

function Rigorous() {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => { axiosClient.get('/segments/rigorous-evaluation').then(setD).catch((e) => setErr(e.message || 'Chưa có kết quả')) }, [])
  if (err) return <p style={{ color: C.mute }}>{err}</p>
  if (!d) return null
  const best = d.error_analysis.model
  const costKey = (r) => d.cost[best]?.[r]
  return (
    <section style={{ marginTop: 28 }}>
      <h3>Đánh giá chặt: kiểm định, chi phí, hiệu chỉnh, phân tích lỗi</h3>
      <p style={{ color: C.mute, fontSize: 13 }}>Repeated stratified CV {d.repeats}×{d.folds} trên {d.n_rows.toLocaleString()} hồ sơ; PCA fit trong từng fold.</p>
      <h4>PCA {Math.round(d.pca_variance * 100)}% so với không PCA</h4>
      <table className="data">
        <thead><tr><th>Thuật toán</th><th>AUC không PCA</th><th>AUC PCA</th><th>Chênh (KTC 95%)</th><th>p (Nadeau-Bengio)</th><th>p (Wilcoxon)</th><th>PCA thắng</th></tr></thead>
        <tbody>
          {Object.entries(d.statistics).map(([a, s]) => (
            <tr key={a}><td>{ALGO2[a] || a}</td><td>{f3(s.auc_raw)}</td><td>{f3(s.auc_pca)}</td>
              <td>{s.mean_diff.toFixed(4)} [{s.ci95_diff_normal[0].toFixed(4)}; {s.ci95_diff_normal[1].toFixed(4)}]</td>
              <td>{s.p_nadeau_bengio < 0.001 ? '< 0.001' : s.p_nadeau_bengio.toFixed(3)}</td><td>{s.p_wilcoxon < 0.001 ? '< 0.001' : s.p_wilcoxon.toFixed(3)}</td><td>{s.pca_wins_folds}/{s.n_folds}</td></tr>
          ))}
        </tbody>
      </table>
      <h4>Chi phí quyết định ({ALGO2[best.split('/')[0]] || best})</h4>
      <p style={{ color: C.mute, fontSize: 13 }}>{d.cost_ratio_note}</p>
      <table className="data">
        <thead><tr><th>Chi phí bỏ sót : từ chối nhầm</th><th>Ngưỡng tối ưu</th><th>Chi phí/khách</th><th>Duyệt tất cả</th><th>Từ chối tất cả</th><th>Recall</th><th>Tỷ lệ bị từ chối</th></tr></thead>
        <tbody>
          {['2', '3', '5', '10'].map((r) => { const c = costKey(r); return c && (
            <tr key={r}><td>{r} : 1</td><td>{c.threshold.toFixed(3)}</td><td><b>{c.cost_per_customer.toFixed(3)}</b></td><td>{c.cost_accept_all.toFixed(3)}</td><td>{c.cost_reject_all.toFixed(3)}</td><td>{pct(c.recall)}</td><td>{pct(c.reject_share)}</td></tr>) })}
        </tbody>
      </table>
      <h4>Hiệu chỉnh xác suất</h4>
      <table className="data">
        <thead><tr><th>Mô hình</th><th>Brier</th><th>ECE</th><th>PD trung bình</th><th>Tỷ lệ vỡ nợ thật</th><th>ECE sau điều chỉnh mặt bằng</th><th>PD TB sau điều chỉnh</th></tr></thead>
        <tbody>
          {Object.entries(d.calibration).map(([k, c]) => (
            <tr key={k}><td>{k}</td><td>{c.brier.toFixed(4)}</td><td>{c.ece.toFixed(4)}</td><td>{pct(c.mean_pd)}</td><td>{pct(c.observed_rate)}</td><td>{c.ece_after_pd_adjustment.toFixed(4)}</td><td>{pct(c.mean_pd_after_adjustment)}</td></tr>
          ))}
        </tbody>
      </table>
      <p style={{ fontSize: 13, color: C.mute }}>ECE sau điều chỉnh cao trên UCI là có chủ đích (kéo PD về mặt bằng giả định thấp hơn); PD đã điều chỉnh chỉ kiểm chứng được khi có tỷ lệ vỡ nợ thật của danh mục.</p>
      <h4>Phân tích lỗi theo trạng thái trả nợ kỳ gần nhất (PAY_1), ngưỡng chi phí 5:1</h4>
      <table className="data">
        <thead><tr><th>PAY_1</th><th>Số hồ sơ</th><th>Vỡ nợ thật</th><th>PD trung bình</th><th>AUC trong nhóm</th><th>Bỏ sót</th><th>Từ chối nhầm</th></tr></thead>
        <tbody>
          {d.error_analysis.groups.PAY_1.map((g) => (
            <tr key={g.group}><td>{g.group}</td><td>{g.n.toLocaleString()}</td><td>{pct(g.observed_default)}</td><td>{pct(g.mean_pd)}</td><td>{g.auc == null ? '–' : g.auc.toFixed(2)}</td><td>{pct(g.miss_rate_at_cost5)}</td><td>{pct(g.false_reject_rate_at_cost5)}</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

export default function Segmentation() {
  const { segments, loading, error } = useSegments()
  return (
    <div>
      <h2>Phân khúc khách hàng</h2>
      {loading && <p>Đang tải...</p>}
      {error && <p style={{ color: '#dc2626' }}>{error}</p>}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(240px,1fr))', gap: 16 }}>
        {segments.map((seg) => <SegmentCard key={seg.id} segment={seg} />)}
      </div>
      <p style={{ color: C.mute }}>Chỉ hiển thị hồ sơ phân khúc đã được lưu và phê duyệt; không suy diễn tỷ lệ vỡ nợ khi thiếu dữ liệu.</p>
      <PcaVsRaw />
      <PcaPrediction />
      <PcaDeep />
      <Rigorous />
    </div>
  )
}

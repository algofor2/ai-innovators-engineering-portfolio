import { useState, useEffect, useCallback } from 'react'
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine
} from 'recharts'
import {
  Server, Cpu, MemoryStick, Activity, AlertTriangle,
  TrendingUp, TrendingDown, Minus, RefreshCw, Shield,
  ChevronUp, ChevronDown
} from 'lucide-react'
import './App.css'

// ── Mock Data (Flask API bağlantısı yokken kullanılır) ──────────────
const generateMockMetrics = () => {
  const data = []
  const now = Date.now()
  for (let i = 60; i >= 0; i--) {
    const t = new Date(now - i * 60000)
    const base = 45 + Math.sin(i * 0.15) * 20
    data.push({
      time: t.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }),
      cpu_avg: Math.min(99, Math.max(5, base + (Math.random() - 0.5) * 15)),
      ram_avg: Math.min(99, Math.max(10, 55 + Math.sin(i * 0.1) * 15 + (Math.random() - 0.5) * 10)),
    })
  }
  return data
}

const MOCK_EVENTS = [
  { time: '14:32:10', event_type: 'scale_out', severity: 'warning', ai_comment: 'CPU 3 ölçümde %87 üzerinde seyretti.', action_taken: 'Yeni droplet açıldı (ID: 45231)' },
  { time: '13:15:40', event_type: 'ai_analysis', severity: 'info', ai_comment: 'Sistem saatlik özet: Stabil. Maliyet optimize edilebilir.', action_taken: 'Bildirim gönderildi' },
  { time: '12:01:05', event_type: 'scale_in', severity: 'info', ai_comment: 'CPU 3 ölçümde %18 altında kaldı.', action_taken: 'Droplet silindi (ID: 45198)' },
  { time: '11:00:00', event_type: 'ai_analysis', severity: 'info', ai_comment: 'Yük yönetimi sağlıklı.', action_taken: 'Bildirim gönderildi' },
  { time: '09:45:18', event_type: 'scale_out', severity: 'warning', ai_comment: 'CPU ani spike: %91.', action_taken: 'Yeni droplet açıldı (ID: 45198)' },
]

const MOCK_INSTANCES = [
  { id: '45100', name: 'smartscale-worker-base', status: 'active', cpu: 72, ram: 61 },
  { id: '45231', name: 'smartscale-worker-1751281930', status: 'active', cpu: 68, ram: 58 },
  { id: '45198', name: 'smartscale-worker-1751278210', status: 'active', cpu: 71, ram: 63 },
]

// ── Yardımcı Fonksiyonlar ──────────────────────────────────────────
const statusColor = (val, warn = 70, crit = 85) => {
  if (val >= crit) return '#f85149'
  if (val >= warn) return '#d29922'
  return '#3fb950'
}

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="chart-tooltip">
      <div className="tt-time">{label}</div>
      {payload.map((p, i) => (
        <div key={i} className="tt-row">
          <span className="tt-dot" style={{ background: p.color }} />
          <span>{p.name}: <strong>{p.value?.toFixed(1)}%</strong></span>
        </div>
      ))}
    </div>
  )
}

// ── Stat Card Bileşeni ─────────────────────────────────────────────
const StatCard = ({ icon: Icon, label, value, sub, color, trend }) => (
  <div className="stat-card">
    <div className="stat-header">
      <Icon size={16} style={{ color: color || 'var(--muted)' }} />
      <span className="stat-label">{label}</span>
    </div>
    <div className="stat-value" style={{ color: color || 'var(--text)' }}>{value}</div>
    {sub && <div className="stat-sub">{sub}</div>}
    {trend !== undefined && (
      <div className={`stat-trend ${trend > 0 ? 'up' : trend < 0 ? 'down' : 'flat'}`}>
        {trend > 0 ? <ChevronUp size={12} /> : trend < 0 ? <ChevronDown size={12} /> : <Minus size={12} />}
        <span>{Math.abs(trend).toFixed(1)}%</span>
      </div>
    )}
  </div>
)

// ── Grafik Bileşeni ────────────────────────────────────────────────
const MetricChart = ({ data, dataKey, label, color, threshold }) => (
  <div className="chart-card">
    <div className="chart-title">
      <span>{label}</span>
      <span className="chart-current" style={{ color }}>
        {data[data.length - 1]?.[dataKey]?.toFixed(1)}%
      </span>
    </div>
    <ResponsiveContainer width="100%" height={200}>
      <AreaChart data={data} margin={{ top: 5, right: 4, left: -20, bottom: 0 }}>
        <defs>
          <linearGradient id={`grad-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor={color} stopOpacity={0.2} />
            <stop offset="95%" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#21262d" />
        <XAxis dataKey="time" tick={{ fill: '#8b949e', fontSize: 10 }} tickLine={false} interval="preserveStartEnd" />
        <YAxis domain={[0, 100]} tick={{ fill: '#8b949e', fontSize: 10 }} tickLine={false} tickFormatter={v => v + '%'} />
        <Tooltip content={<CustomTooltip />} />
        {threshold && (
          <ReferenceLine y={threshold} stroke="#f85149" strokeDasharray="4 3"
            label={{ value: `Eşik: ${threshold}%`, fill: '#f85149', fontSize: 10, position: 'insideTopRight' }} />
        )}
        <Area type="monotone" dataKey={dataKey} name={label} stroke={color} strokeWidth={2}
          fill={`url(#grad-${dataKey})`} dot={false} activeDot={{ r: 4, fill: color }} />
      </AreaChart>
    </ResponsiveContainer>
  </div>
)

// ── Olay Rozeti ────────────────────────────────────────────────────
const EventBadge = ({ type }) => {
  const map = {
    scale_out: { color: '#3fb950', label: 'SCALE OUT', icon: TrendingUp },
    scale_in:  { color: '#f85149', label: 'SCALE IN',  icon: TrendingDown },
    ai_analysis: { color: '#58a6ff', label: 'AI ANALİZ', icon: Activity },
  }
  const cfg = map[type] || { color: '#8b949e', label: type.toUpperCase(), icon: Activity }
  const Icon = cfg.icon
  return (
    <span className="event-badge" style={{ background: cfg.color + '22', color: cfg.color, border: `1px solid ${cfg.color}44` }}>
      <Icon size={11} /> {cfg.label}
    </span>
  )
}

// ── Ana Uygulama ──────────────────────────────────────────────────
export default function App() {
  const [metrics, setMetrics] = useState(generateMockMetrics())
  const [events, setEvents] = useState(MOCK_EVENTS)
  const [instances, setInstances] = useState(MOCK_INSTANCES)
  const [lastUpdate, setLastUpdate] = useState(new Date())
  const [loading, setLoading] = useState(false)
  const [apiMode, setApiMode] = useState(false)

  const fetchData = useCallback(async () => {
    try {
      const res = await fetch('/api/metrics')
      if (!res.ok) throw new Error('API hatası')
      const json = await res.json()
      if (json.data?.length) {
        setMetrics(json.data.map(d => ({ ...d, time: d.time?.split(' ')[1]?.slice(0,5) || d.time })))
        setApiMode(true)
      }
    } catch {
      // API yoksa mock data kullan
    }
    try {
      const res = await fetch('/api/events')
      if (!res.ok) throw new Error()
      const json = await res.json()
      if (json.data?.length) setEvents(json.data)
    } catch {}
    setLastUpdate(new Date())
    setLoading(false)
  }, [])

  useEffect(() => {
    fetchData()
    const id = setInterval(fetchData, 30000)
    return () => clearInterval(id)
  }, [fetchData])

  const latest = metrics[metrics.length - 1] || {}
  const cpu = latest.cpu_avg || 0
  const ram = latest.ram_avg || 0
  const cpuTrend = metrics.length > 5
    ? cpu - metrics[metrics.length - 6].cpu_avg
    : 0

  const systemStatus = cpu >= 85 || ram >= 90
    ? { label: 'YÜKSEK YÜK', color: '#f85149' }
    : cpu >= 70 || ram >= 75
    ? { label: 'DİKKAT', color: '#d29922' }
    : { label: 'SAĞLIKLI', color: '#3fb950' }

  return (
    <div className="app">
      {/* ── Header ── */}
      <header className="header">
        <div className="header-left">
          <div className="logo">
            <Server size={20} />
            <span>SmartScale</span>
          </div>
          <div className={`live-badge ${apiMode ? 'live' : 'demo'}`}>
            <span className="live-dot" />
            {apiMode ? 'CANLI' : 'DEMO'}
          </div>
        </div>
        <div className="header-right">
          <span className="header-time">Son güncelleme: {lastUpdate.toLocaleTimeString('tr-TR')}</span>
          <button className="refresh-btn" onClick={() => { setLoading(true); fetchData() }} disabled={loading}>
            <RefreshCw size={14} className={loading ? 'spinning' : ''} />
          </button>
        </div>
      </header>

      <main className="main">
        {/* ── Stat Cards ── */}
        <div className="stat-grid">
          <StatCard
            icon={Server}
            label="Aktif Instance"
            value={`${instances.length} / 5`}
            sub={`Min: 1 · Maks: 5`}
            color="#58a6ff"
          />
          <StatCard
            icon={Cpu}
            label="CPU (Ort.)"
            value={`${cpu.toFixed(1)}%`}
            sub={`Maks: ${latest.cpu_max?.toFixed(1) || '—'}%`}
            color={statusColor(cpu)}
            trend={cpuTrend}
          />
          <StatCard
            icon={MemoryStick}
            label="RAM (Ort.)"
            value={`${ram.toFixed(1)}%`}
            sub={`Maks: ${latest.ram_max?.toFixed(1) || '—'}%`}
            color={statusColor(ram, 75, 90)}
          />
          <StatCard
            icon={Shield}
            label="Sistem Durumu"
            value={systemStatus.label}
            sub="Otomatik kontrol aktif"
            color={systemStatus.color}
          />
          <StatCard
            icon={AlertTriangle}
            label="CPU Eşiği"
            value="85%"
            sub="Scale-Out tetikleyici"
            color="#d29922"
          />
        </div>

        {/* ── Grafikler ── */}
        <div className="section-label">📈 Gerçek Zamanlı Metrikler</div>
        <div className="chart-grid">
          <MetricChart data={metrics} dataKey="cpu_avg" label="CPU Kullanımı" color="#58a6ff" threshold={85} />
          <MetricChart data={metrics} dataKey="ram_avg" label="RAM Kullanımı" color="#3fb950" threshold={90} />
        </div>

        {/* ── Instance Listesi ── */}
        <div className="section-label">🖥️ Aktif Instance'lar (Load Balancer)</div>
        <div className="instance-grid">
          {instances.map(inst => (
            <div key={inst.id} className="instance-card">
              <div className="inst-header">
                <div className="inst-dot" style={{ background: inst.status === 'active' ? '#3fb950' : '#f85149' }} />
                <span className="inst-name">{inst.name}</span>
                <span className="inst-id">#{inst.id}</span>
              </div>
              <div className="inst-metrics">
                <div className="inst-metric">
                  <span className="inst-metric-label">CPU</span>
                  <div className="mini-bar">
                    <div className="mini-fill" style={{ width: `${inst.cpu}%`, background: statusColor(inst.cpu) }} />
                  </div>
                  <span className="inst-metric-val" style={{ color: statusColor(inst.cpu) }}>{inst.cpu}%</span>
                </div>
                <div className="inst-metric">
                  <span className="inst-metric-label">RAM</span>
                  <div className="mini-bar">
                    <div className="mini-fill" style={{ width: `${inst.ram}%`, background: statusColor(inst.ram, 75, 90) }} />
                  </div>
                  <span className="inst-metric-val" style={{ color: statusColor(inst.ram, 75, 90) }}>{inst.ram}%</span>
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* ── Olay Tablosu ── */}
        <div className="section-label">🔔 Son Olaylar</div>
        <div className="events-table">
          <table>
            <thead>
              <tr>
                <th>Zaman</th>
                <th>Tür</th>
                <th>Detay</th>
                <th>Aksiyon</th>
              </tr>
            </thead>
            <tbody>
              {events.map((e, i) => (
                <tr key={i}>
                  <td className="td-time">{e.time}</td>
                  <td><EventBadge type={e.event_type} /></td>
                  <td className="td-comment">{e.ai_comment}</td>
                  <td className="td-action">{e.action_taken}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>

      <footer className="footer">
        SmartScale — AI Destekli Yatay Ölçekleme Sistemi &nbsp;·&nbsp;
        <span style={{ color: 'var(--muted)' }}>Her 30sn otomatik güncelleme</span>
      </footer>
    </div>
  )
}

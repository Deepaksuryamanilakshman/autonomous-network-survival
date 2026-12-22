import { useEffect, useMemo, useState } from 'react'
import { BrowserRouter, NavLink, Route, Routes } from 'react-router-dom'
import {
  Activity, BarChart3, Bell, ChevronDown, CircleGauge, CloudOff, Cpu,
  Download, Globe2, LayoutDashboard, ListChecks, Network, Play, Pause,
  Radio, RefreshCw, RotateCcw, Settings, ShieldCheck, Square, Wifi
} from 'lucide-react'
import {
  Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis
} from 'recharts'
import './App.css'

const API = 'http://localhost:8000'

async function api(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`)
  return response.json()
}

function formatLocalTime(value) {
  if (!value) return 'Waiting for telemetry'
  const date = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(date.getTime())) return 'Waiting for telemetry'
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

const navItems = [
  ['Overview', '/', LayoutDashboard],
  ['Live Monitoring', '/monitoring', Activity],
  ['Network Topology', '/topology', Network],
  ['Outage Simulator', '/simulator', CloudOff],
  ['Autonomous Recovery', '/recovery', RotateCcw],
  ['Offline Survival', '/offline', ListChecks],
  ['Network Analysis', '/intelligence', Cpu],
  ['Analytics & Reports', '/analytics', BarChart3],
  ['Event Logs', '/events', Radio],
  ['Settings', '/settings', Settings],
]

function AppShell() {
  const [status, setStatus] = useState(null)
  const [metrics, setMetrics] = useState([])
  const [events, setEvents] = useState([])
  const [refreshing, setRefreshing] = useState(false)
  const [now, setNow] = useState(() => new Date())
  const [lastUpdated, setLastUpdated] = useState(null)

  useEffect(() => {
    const clockTimer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(clockTimer)
  }, [])

  async function refresh() {
    setRefreshing(true)
    try {
      const [statusData, metricData, eventData] = await Promise.all([
        api('/api/network/status'),
        api('/api/network/metrics?limit=40'),
        api('/api/events?limit=20'),
      ])
      setStatus(statusData)
      setMetrics(metricData)
      setEvents(eventData)
      setLastUpdated(new Date())
    } catch (error) {
      console.error(error)
    } finally {
      setRefreshing(false)
    }
  }

  useEffect(() => {
    refresh()
    const timer = setInterval(refresh, 5000)
    return () => clearInterval(timer)
  }, [])

  const chartData = useMemo(() => metrics.map((item, index) => ({
    time: new Date(item.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
    latency: item.latency,
    loss: item.packet_loss,
    jitter: item.jitter,
    index,
  })), [metrics])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><ShieldCheck size={20} /></div>
          <div><strong>NETSURVIVE</strong><span>Intelligence Console</span></div>
        </div>
        <nav>
          {navItems.map(([label, path, Icon]) => (
            <NavLink key={path} to={path} end={path === '/'} className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'}>
              <Icon size={18} /><span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="operator-avatar">OPS</div>
          <div><strong>Network Operator</strong><span>Administrator</span></div>
          <ChevronDown size={15} />
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <span className="eyebrow">NOC / {status?.mode === 'simulation' ? 'SIMULATION' : 'REAL NETWORK'}</span>
            <h1>Network Operations</h1>
          </div>
          <div className="top-actions">
            <div className="live-clock" aria-label="Current local time">
              <strong>{now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}</strong>
              <span>{now.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' })}</span>
            </div>
            <span className={`mode-badge ${status?.mode === 'simulation' ? 'simulation' : ''}`}>
              {status?.mode === 'simulation' ? 'Simulation Mode' : 'Real Network'}
            </span>
            <button className="icon-button" aria-label="Refresh" onClick={refresh}><RefreshCw size={18} className={refreshing ? 'spin' : ''} /></button>
            <button className="icon-button notification" aria-label="Notifications"><Bell size={18} /><i /></button>
          </div>
        </header>

        <Routes>
          <Route path="/" element={<Overview status={status} chartData={chartData} events={events} now={now} lastUpdated={lastUpdated} />} />
          <Route path="/monitoring" element={<Monitoring status={status} chartData={chartData} now={now} lastUpdated={lastUpdated} />} />
          <Route path="/topology" element={<Topology status={status} now={now} lastUpdated={lastUpdated} />} />
          <Route path="/simulator" element={<Simulator status={status} onRefresh={refresh} />} />
          <Route path="/recovery" element={<Recovery />} />
          <Route path="/offline" element={<OfflineSurvival />} />
          <Route path="/intelligence" element={<Intelligence />} />
          <Route path="/analytics" element={<Analytics />} />
          <Route path="/events" element={<EventsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Routes>
      </main>
    </div>
  )
}

function StatusPill({ status }) {
  const value = status?.status || 'unknown'
  return <span className={`status-pill ${value}`}><i />{value}</span>
}

function MetricCard({ label, value, unit, icon: Icon, tone, detail }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon ${tone}`}><Icon size={19} /></div>
      <div className="metric-content"><span>{label}</span><strong>{value}<small>{unit}</small></strong><p>{detail}</p></div>
    </article>
  )
}

function Overview({ status, chartData, events, now, lastUpdated }) {
  const dataLabel = status?.mode === 'simulation' ? 'SIMULATED DATA' : 'LIVE REAL DATA'
  return (
    <div className="page">
      <div className="metrics-grid">
        <MetricCard label="Internet Status" value={status?.status || 'Checking'} icon={Wifi} tone="green" detail={status?.mode === 'simulation' ? 'Virtual network' : 'Real-time monitor'} />
        <MetricCard label="Health Score" value={status?.health_score ?? '--'} unit="/100" icon={CircleGauge} tone="cyan" detail="Transparent weighted score" />
        <MetricCard label="Average Latency" value={status?.latency ?? '--'} unit=" ms" icon={Activity} tone="blue" detail="Round-trip response" />
        <MetricCard label="Packet Loss" value={status?.packet_loss ?? '--'} unit="%" icon={Radio} tone="amber" detail="Current loss rate" />
      </div>

      <div className="dashboard-grid">
        <section className="panel performance">
          <PanelHeader title="Live Network Performance" badge={dataLabel} />
          <div className="chart-wrap">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <defs><linearGradient id="latencyFill" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="#37c9a5" stopOpacity={0.28}/><stop offset="95%" stopColor="#37c9a5" stopOpacity={0}/></linearGradient></defs>
                <CartesianGrid stroke="#1b2a3a" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="time" stroke="#668096" tick={{ fill: '#668096', fontSize: 11 }} tickLine={false} axisLine={false} />
                <YAxis stroke="#668096" tick={{ fill: '#668096', fontSize: 11 }} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={{ background: '#101b29', border: '1px solid #26384a', borderRadius: 8 }} />
                <Area type="monotone" dataKey="latency" stroke="#37c9a5" strokeWidth={2} fill="url(#latencyFill)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <TelemetryFooter now={now} lastUpdated={lastUpdated} mode={status?.mode} />
        </section>

        <section className="panel intelligence">
          <PanelHeader title="Network Intelligence" />
          <div className="intelligence-score">
            <div className="ring" style={{ '--p': `${(status?.health_score || 0) * 3.6}deg` }}><strong>{status?.health_score ?? 0}</strong><span>HEALTH</span></div>
            <div><span>Current condition</span><strong>{status?.status === 'online' ? 'Stable' : status?.status === 'unstable' ? 'Degraded' : 'Interrupted'}</strong><p>Based on live latency, loss and jitter</p></div>
          </div>
          <Recommendation status={status} />
        </section>

        <section className="panel topology-preview">
          <PanelHeader title="Network Topology" action={<NavLink to="/topology">View full map</NavLink>} />
          <Topology compact status={status} now={now} lastUpdated={lastUpdated} />
          <TelemetryFooter now={now} lastUpdated={lastUpdated} mode={status?.mode} compact />
        </section>

        <section className="panel recent-events">
          <PanelHeader title="Recent Outage Events" action={<NavLink to="/events">View all</NavLink>} />
          <div className="event-list">
            {events.slice(0, 5).map(event => (
              <div className="event-row" key={event.id}>
                <div className={`event-dot ${event.severity}`} />
                <div><strong>{event.event_type.replaceAll('_', ' ')}</strong><span>{event.description}</span></div>
                <time>{new Date(event.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</time>
              </div>
            ))}
            {!events.length && <p className="empty">No events recorded.</p>}
          </div>
        </section>
      </div>
    </div>
  )
}

function PanelHeader({ title, badge, action }) {
  return <div className="panel-header"><div><h2>{title}</h2>{badge && <span className="live-badge"><i />{badge}</span>}</div>{action}</div>
}

function TelemetryFooter({ now, lastUpdated, mode, compact = false }) {
  return (
    <div className={`telemetry-footer ${compact ? 'compact' : ''}`}>
      <span className={mode === 'simulation' ? 'simulation-label' : 'real-label'}>
        <i />{mode === 'simulation' ? 'Virtual simulation' : 'Measured real network'}
      </span>
      <span>Updated {formatLocalTime(lastUpdated || now)}</span>
    </div>
  )
}

function Recommendation({ status }) {
  let text = 'No immediate action required. Continue monitoring network conditions.'
  if (status?.status === 'offline') text = 'Check router, gateway and DNS connectivity. Evaluate the backup route.'
  if (status?.status === 'unstable') text = 'Network degradation detected. Monitor latency and packet loss.'
  return <div className="recommendation"><Cpu size={17} /><div><span>Operational Recommendation</span><p>{text}</p></div></div>
}

function Monitoring({ status, chartData, now, lastUpdated }) {
  return (
    <div className="page">
      <div className="page-heading"><div><span className="eyebrow">TELEMETRY</span><h2>Live Monitoring</h2></div><StatusPill status={status} /></div>
      <div className="metrics-grid three">
        <MetricCard label="Latency" value={status?.latency ?? '--'} unit=" ms" icon={Activity} tone="cyan" detail="Round-trip time" />
        <MetricCard label="Jitter" value={status?.jitter ?? '--'} unit=" ms" icon={Radio} tone="blue" detail="Latency variation" />
        <MetricCard label="DNS Response" value={status?.dns_response ?? '--'} unit=" ms" icon={Globe2} tone="green" detail="Name resolution time" />
      </div>
      <section className="panel wide-chart">
        <PanelHeader title="Latency & Packet Loss" badge={status?.mode === 'simulation' ? 'SIMULATED DATA' : 'LIVE REAL DATA'} />
        <div className="chart-wrap tall">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid stroke="#1b2a3a" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="time" stroke="#668096" tick={{ fill: '#668096', fontSize: 11 }} tickLine={false} axisLine={false} />
              <YAxis stroke="#668096" tick={{ fill: '#668096', fontSize: 11 }} tickLine={false} axisLine={false} />
              <Tooltip contentStyle={{ background: '#101b29', border: '1px solid #26384a', borderRadius: 8 }} />
              <Line type="monotone" dataKey="latency" stroke="#37c9a5" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="loss" stroke="#f1b76b" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <TelemetryFooter now={now} lastUpdated={lastUpdated} mode={status?.mode} />
      </section>
    </div>
  )
}

function Topology({ compact = false, status, now, lastUpdated }) {
  const [topology, setTopology] = useState(null)
  useEffect(() => { api('/api/network/topology').then(setTopology).catch(console.error) }, [])
  const nodes = topology?.nodes || [
    { id: 'device', label: 'User Device', status: 'active', x: 50, y: 12 },
    { id: 'router', label: 'Router', status: 'active', x: 50, y: 33 },
    { id: 'gateway', label: 'Gateway', status: status?.status === 'offline' ? 'failed' : 'active', x: 25, y: 58 },
    { id: 'dns', label: 'DNS', status: 'active', x: 75, y: 58 },
    { id: 'internet', label: 'Internet', status: status?.status === 'online' ? 'active' : 'failed', x: 50, y: 82 },
  ]
  return (
    <div className={`topology-map ${compact ? 'compact' : ''}`}>
      {nodes.map(node => (
        <div key={node.id} className={`topology-node ${node.status}`} style={{ left: `${node.x}%`, top: `${node.y}%` }}>
          <div className="node-icon">{node.id === 'backup' ? <ShieldCheck /> : node.id === 'internet' ? <Globe2 /> : <Network />}</div>
          <span>{node.label}</span>
        </div>
      ))}
      <svg className="topology-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <line x1="50" y1="12" x2="50" y2="33" /><line x1="50" y1="33" x2="25" y2="58" /><line x1="50" y1="33" x2="75" y2="58" />
        <line x1="25" y1="58" x2="50" y2="82" /><line x1="75" y1="58" x2="50" y2="82" />
      </svg>
      <div className="topology-time">
        {status?.mode === 'simulation' ? 'SIMULATION' : 'REAL'} · {formatLocalTime(lastUpdated || now)}
      </div>
    </div>
  )
}

function Simulator({ status, onRefresh }) {
  const scenarios = [
    ['complete_outage', 'Complete Outage'], ['high_latency', 'High Latency'], ['packet_loss', 'Packet Loss'],
    ['dns_failure', 'DNS Failure'], ['gateway_failure', 'Gateway Failure'], ['intermittent', 'Intermittent'],
    ['slow_network', 'Slow Network'], ['primary_failure', 'Primary Network Failure'], ['multiple_failures', 'Multiple Failures'],
  ]
  const [scenario, setScenario] = useState('complete_outage')
  const [state, setState] = useState(status?.simulation?.state || 'stopped')

  async function action(path, payload) {
    const data = await api(path, { method: 'POST', body: payload ? JSON.stringify(payload) : '{}' })
    setState(data.simulation?.state || state)
    onRefresh()
  }
  return (
    <div className="page">
      <div className="page-heading"><div><span className="eyebrow">VIRTUAL ENVIRONMENT</span><h2>Outage Simulator</h2></div><span className={`status-pill ${state === 'running' ? 'unstable' : 'online'}`}><i />{state}</span></div>
      <div className="sim-layout">
        <section className="panel scenario-list">
          <PanelHeader title="Scenario Library" />
          {scenarios.map(([id, label]) => <button key={id} className={scenario === id ? 'scenario active' : 'scenario'} onClick={() => setScenario(id)}><CloudOff size={17}/><span>{label}</span><small>Virtual</small></button>)}
        </section>
        <section className="panel sim-console">
          <PanelHeader title="Simulation Console" badge={state === 'running' ? 'Running' : 'Ready'} />
          <div className="console-readout">
            <div className="console-orb"><Activity size={30} /></div>
            <strong>{scenarios.find(([id]) => id === scenario)?.[1]}</strong>
            <span>Actual network settings remain unchanged</span>
          </div>
          <div className="control-row">
            <button className="primary" onClick={() => action('/api/simulation/start', { scenario, interval_seconds: 5 })}><Play size={16}/>Start</button>
            <button onClick={() => action('/api/simulation/pause')}><Pause size={16}/>Pause</button>
            <button onClick={() => action('/api/simulation/resume')}><RotateCcw size={16}/>Resume</button>
            <button className="danger" onClick={() => action('/api/simulation/stop')}><Square size={16}/>Stop</button>
          </div>
        </section>
      </div>
    </div>
  )
}

function Recovery() {
  const [data, setData] = useState(null)
  useEffect(() => { api('/api/recovery/status').then(setData).catch(console.error) }, [])
  async function execute() { setData(await api('/api/recovery/execute', { method: 'POST', body: '{}' })) }
  return (
    <div className="page">
      <div className="page-heading"><div><span className="eyebrow">AUTONOMOUS ENGINE</span><h2>Recovery Control</h2></div></div>
      <section className="panel recovery-panel">
        <div className="recovery-status"><div className="metric-icon cyan"><ShieldCheck /></div><div><span>Recovery Status</span><strong>{data?.recovery_status || 'Monitoring'}</strong></div></div>
        <div className="recovery-grid">
          <div><span>Failure detected</span><strong>{data?.failure_detected ? 'Yes' : 'No'}</strong></div>
          <div><span>Failure type</span><strong>{data?.failure_type || 'Unknown'}</strong></div>
          <div><span>Backup available</span><strong>{data?.backup_available ? 'Yes' : 'No'}</strong></div>
          <div><span>Selected interface</span><strong>{data?.selected_interface || 'None'}</strong></div>
        </div>
        <button className="primary" onClick={execute}><RotateCcw size={16}/>Execute Recovery</button>
      </section>
    </div>
  )
}

function OfflineSurvival() {
  const [tasks, setTasks] = useState([])
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  async function refresh() { setTasks(await api('/api/offline/tasks')) }
  useEffect(() => { refresh() }, [])
  async function addTask(e) {
    e.preventDefault()
    await api('/api/offline/tasks', { method: 'POST', body: JSON.stringify({ title, description }) })
    setTitle(''); setDescription(''); refresh()
  }
  async function sync() { await api('/api/sync/execute', { method: 'POST', body: '{}' }); refresh() }
  return (
    <div className="page">
      <div className="page-heading"><div><span className="eyebrow">LOCAL OPERATIONS</span><h2>Offline Survival</h2></div><button className="primary" onClick={sync}><RefreshCw size={16}/>Synchronize</button></div>
      <div className="offline-layout">
        <section className="panel"><PanelHeader title="Create Local Task" /><form className="task-form" onSubmit={addTask}><input required value={title} onChange={e => setTitle(e.target.value)} placeholder="Task title" /><textarea value={description} onChange={e => setDescription(e.target.value)} placeholder="Description" /><button className="primary" type="submit">Add Task</button></form></section>
        <section className="panel"><PanelHeader title="Pending Operations" /><div className="task-list">{tasks.map(task => <div className="task-row" key={task.id}><div><strong>{task.title}</strong><span>{task.description || 'No description'}</span></div><span className={`sync-pill ${task.sync_status}`}>{task.sync_status}</span></div>)}{!tasks.length && <p className="empty">No local tasks.</p>}</div></section>
      </div>
    </div>
  )
}

function Intelligence() {
  const [anomaly, setAnomaly] = useState(null)
  const [prediction, setPrediction] = useState(null)
  useEffect(() => { Promise.all([api('/api/ai/anomalies'), api('/api/ai/predictions')]).then(([a, p]) => { setAnomaly(a); setPrediction(p) }).catch(console.error) }, [])
  return (
    <div className="page">
      <div className="page-heading"><div><span className="eyebrow">ANALYSIS ENGINE</span><h2>Network Analysis</h2></div></div>
      <div className="metrics-grid three">
        <MetricCard label="Anomaly Score" value={anomaly?.anomaly_score ?? '--'} icon={Cpu} tone="cyan" detail={anomaly?.anomaly_detected ? 'Anomaly detected' : 'No anomaly detected'} />
        <MetricCard label="Prediction" value={prediction?.probability ? `${Math.round(prediction.probability * 100)}%` : '--'} icon={Activity} tone="amber" detail={prediction?.prediction || 'Calculating'} />
        <MetricCard label="Analysis Mode" value={prediction?.mode || '--'} icon={ShieldCheck} tone="green" detail="Not a guaranteed forecast" />
      </div>
      <section className="panel"><PanelHeader title="Intelligent Recommendations" /><div className="recommendation-stack">{prediction?.recommendations?.map((item, i) => <RecommendationRow key={i} text={item} />)}{!prediction?.recommendations && <p className="empty">Analyzing network data...</p>}</div></section>
    </div>
  )
}

function RecommendationRow({ text }) {
  return <div className="recommendation-row"><div className="metric-icon cyan"><Cpu size={16}/></div><p>{text}</p></div>
}

function Analytics() {
  const [summary, setSummary] = useState(null)
  useEffect(() => { api('/api/analytics/summary').then(setSummary).catch(console.error) }, [])
  return (
    <div className="page">
      <div className="page-heading"><div><span className="eyebrow">HISTORICAL DATA</span><h2>Analytics & Reports</h2></div><a className="primary" href={`${API}/api/reports/export`} target="_blank" rel="noreferrer"><Download size={16}/>Export CSV</a></div>
      <div className="metrics-grid three">
        <MetricCard label="Network Uptime" value={summary?.uptime ?? '--'} unit="%" icon={Activity} tone="green" detail="Observed period" />
        <MetricCard label="Avg. Latency" value={summary?.average_latency ?? '--'} unit=" ms" icon={CircleGauge} tone="cyan" detail="Maximum tracked" />
        <MetricCard label="Outage Duration" value={summary?.outage_duration ?? '--'} unit=" sec" icon={CloudOff} tone="amber" detail="Recorded outages" />
        <MetricCard label="Failure Frequency" value={summary?.failure_frequency ?? '--'} icon={Radio} tone="blue" detail="Outage events" />
        <MetricCard label="MTTR" value={summary?.mean_time_to_recovery ?? '--'} unit=" sec" icon={RotateCcw} tone="green" detail="Mean recovery time" />
        <MetricCard label="Recovery Success" value={summary?.recovery_success_rate ?? '--'} unit="%" icon={ShieldCheck} tone="cyan" detail="Logged attempts" />
      </div>
    </div>
  )
}

function EventsPage() {
  const [events, setEvents] = useState([])
  useEffect(() => { api('/api/events?limit=100').then(setEvents).catch(console.error) }, [])
  return (
    <div className="page">
      <div className="page-heading"><div><span className="eyebrow">SYSTEM HISTORY</span><h2>Event Logs</h2></div></div>
      <section className="panel"><div className="event-table">{events.map(event => <div className="event-table-row" key={event.id}><time>{new Date(event.timestamp).toLocaleString()}</time><span className={`severity ${event.severity}`}>{event.severity}</span><strong>{event.event_type.replaceAll('_', ' ')}</strong><p>{event.description}</p></div>)}{!events.length && <p className="empty">No event logs.</p>}</div></section>
    </div>
  )
}

function SettingsPage() {
  const [interval, setInterval] = useState(5)
  const [mode, setMode] = useState('real')
  const [modeMessage, setModeMessage] = useState('')

  useEffect(() => {
    api('/api/network/status').then(data => setMode(data.mode)).catch(console.error)
  }, [])

  async function setMonitoringMode(nextMode) {
    try {
      const data = await api('/api/network/mode', {
        method: 'POST',
        body: JSON.stringify({ mode: nextMode }),
      })
      setMode(data.mode)
      setModeMessage(data.message)
    } catch (error) {
      setModeMessage(error.message)
    }
  }

  return (
    <div className="page">
      <div className="page-heading"><div><span className="eyebrow">CONFIGURATION</span><h2>Settings</h2></div></div>
      <section className="panel settings-panel">
        <div className="setting-row">
          <div><strong>Monitoring mode</strong><span>Choose measured real data or a safe virtual simulation</span></div>
          <div className="mode-buttons">
            <button className={mode === 'real' ? 'primary' : ''} onClick={() => setMonitoringMode('real')}>Real Network</button>
            <button className={mode === 'simulation' ? 'primary' : ''} onClick={() => setMonitoringMode('simulation')}>Simulation</button>
          </div>
        </div>
        {modeMessage && <div className="setting-message">{modeMessage}</div>}
        <div className="setting-row"><div><strong>Monitoring interval</strong><span>Configures the dashboard refresh cadence</span></div><label><input type="number" min="1" max="60" value={interval} onChange={e => setInterval(e.target.value)} /><span>seconds</span></label></div>
        <div className="setting-row"><div><strong>Network modifications</strong><span>Automatic real-network failover is disabled</span></div><span className="status-pill online"><i/>Protected</span></div>
      </section>
    </div>
  )
}

export default function App() {
  return <BrowserRouter><AppShell /></BrowserRouter>
}

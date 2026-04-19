export default function KPIDashboard({ summary }) {
  const s = summary?.summary || {}
  const kpis = [
    { label: 'Total Anomalies', value: s.total_anomalies ?? 0, color: 'bg-red-500' },
    { label: 'Resolved Today', value: s.resolved_today ?? 0, color: 'bg-green-500' },
    { label: 'Loss Prevented (L)', value: s.total_loss_prevented_liters ?? 0, color: 'bg-blue-500' },
    { label: 'Avg Response (min)', value: Math.round(s.avg_response_time_min ?? 0), color: 'bg-purple-500' },
  ]

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      {kpis.map((kpi) => (
        <div key={kpi.label} className={`${kpi.color} text-white rounded-lg shadow p-6`}>
          <p className="text-sm opacity-90">{kpi.label}</p>
          <p className="text-3xl font-bold">{kpi.value}</p>
        </div>
      ))}
    </div>
  )
}

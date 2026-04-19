import { useState, useEffect, useMemo } from 'react'
import axios from 'axios'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'

const SCENARIO_PRESETS = {
  burst: {
    label: 'Pipe Burst',
    overrides: { pressure_bar: 1.20, flow_lpm: 640, is_peak_hour: 0, anomaly: 1, hour: 3 },
  },
  seepage: {
    label: 'Slow Seepage',
    overrides: { pressure_bar: 3.15, flow_lpm_offset: 35, is_peak_hour: 0, anomaly: 1, hour: 14 },
  },
  illegal: {
    label: 'Illegal Tap',
    overrides: { pressure_bar: 3.45, flow_lpm: 420, is_peak_hour: 0, anomaly: 1, hour: 2 },
  },
  normal: {
    label: 'Normal Reading',
    overrides: { anomaly: 0, is_peak_hour: 0, hour: 10 },
  },
}

const authHeaders = () => ({
  headers: { Authorization: `Bearer ${localStorage.getItem('access_token')}` },
})

const Field = ({ label, value, onChange, type = 'text', step, placeholder, readOnly }) => (
  <div>
    <label className="block text-xs font-medium text-gray-700 mb-1">{label}</label>
    <input
      type={type}
      step={step}
      value={value === null || value === undefined ? '' : value}
      onChange={onChange}
      placeholder={placeholder}
      readOnly={readOnly}
      className={`w-full px-2 py-1 text-sm border rounded focus:outline-none focus:ring-1 focus:ring-blue-500 ${
        readOnly ? 'bg-gray-100 text-gray-600' : ''
      }`}
    />
  </div>
)

export default function PredictForm({ onAnomalyCreated }) {
  const [sensors, setSensors] = useState([])
  const [sensorKey, setSensorKey] = useState('')
  const [form, setForm] = useState({
    timestamp: new Date().toISOString().slice(0, 16),
    zone: '', sensor_id: '', segment_id: '',
    latitude: '', longitude: '',
    pressure_bar: '', flow_lpm: '',
    expected_pressure_bar: '', expected_flow_lpm: '',
    is_peak_hour: 0, anomaly: 1,
  })
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const applySensor = (s) => {
    if (!s) return
    setForm((f) => ({
      ...f,
      zone: s.zone || '',
      sensor_id: s.sensor_id || '',
      segment_id: s.segment_id || '',
      latitude: s.latitude ?? '',
      longitude: s.longitude ?? '',
      expected_pressure_bar: s.expected_pressure_bar ?? '',
      expected_flow_lpm: s.expected_flow_lpm ?? '',
      pressure_bar: s.expected_pressure_bar ?? f.pressure_bar ?? '',
      flow_lpm: s.expected_flow_lpm ?? f.flow_lpm ?? '',
    }))
  }

  useEffect(() => {
    axios
      .get(`${API}/anomalies/sensor-defaults`, authHeaders())
      .then((res) => {
        const list = res.data.sensors || []
        setSensors(list)
        if (list.length) {
          applySensor(list[0])
          setSensorKey(`${list[0].zone}|${list[0].sensor_id}`)
        }
      })
      .catch((err) => setError('Failed to load sensors: ' + (err.response?.data?.detail || err.message)))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const sensorsByZone = useMemo(() => {
    const g = {}
    for (const s of sensors) {
      if (!g[s.zone]) g[s.zone] = []
      g[s.zone].push(s)
    }
    return g
  }, [sensors])

  const onSensorChange = (e) => {
    const key = e.target.value
    setSensorKey(key)
    const [zone, sensor_id] = key.split('|')
    const s = sensors.find((x) => x.zone === zone && x.sensor_id === sensor_id)
    applySensor(s)
    setResult(null)
  }

  const applyPreset = (presetKey) => {
    const preset = SCENARIO_PRESETS[presetKey]
    const s = sensors.find((x) => x.zone === form.zone && x.sensor_id === form.sensor_id) || sensors[0]
    if (!s) return
    const ov = preset.overrides
    const ts = new Date()
    if (ov.hour != null) ts.setHours(ov.hour, 0, 0, 0)

    const nextPressure = ov.pressure_bar ?? s.expected_pressure_bar ?? 3.5
    let nextFlow = s.expected_flow_lpm ?? 320
    if (ov.flow_lpm != null) nextFlow = ov.flow_lpm
    else if (ov.flow_lpm_offset != null) nextFlow = (s.expected_flow_lpm ?? 320) + ov.flow_lpm_offset

    setForm({
      timestamp: ts.toISOString().slice(0, 16),
      zone: s.zone, sensor_id: s.sensor_id, segment_id: s.segment_id || '',
      latitude: s.latitude ?? '', longitude: s.longitude ?? '',
      pressure_bar: nextPressure,
      flow_lpm: Number(Number(nextFlow).toFixed(2)),
      expected_pressure_bar: s.expected_pressure_bar ?? '',
      expected_flow_lpm: s.expected_flow_lpm ?? '',
      is_peak_hour: ov.is_peak_hour ?? 0,
      anomaly: ov.anomaly ?? 1,
    })
    setResult(null)
    setError('')
  }

  const update = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    setResult(null)
    try {
      if (form.latitude === '' || form.longitude === '') {
        throw new Error('Select a sensor first — latitude/longitude are required')
      }
      const payload = {}
      for (const [k, v] of Object.entries(form)) {
        if (v === '' || v === null) continue
        if (['latitude','longitude','pressure_bar','flow_lpm','expected_pressure_bar',
             'expected_flow_lpm'].includes(k)) {
          payload[k] = Number(v)
        } else if (['is_peak_hour','anomaly'].includes(k)) {
          payload[k] = Number(v)
        } else if (k === 'timestamp' && v) {
          payload[k] = new Date(v).toISOString()
        } else {
          payload[k] = v
        }
      }
      payload.persist = true

      const res = await axios.post(`${API}/anomalies/predict`, payload, authHeaders())
      setResult(res.data)
      if (res.data.persisted && onAnomalyCreated) onAnomalyCreated(res.data.anomaly_id)
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="bg-white rounded-lg shadow p-5">
      <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
        <h2 className="text-xl font-bold">Manual ML Prediction</h2>
        <div className="flex gap-2">
          {Object.entries(SCENARIO_PRESETS).map(([k, p]) => (
            <button key={k} type="button" onClick={() => applyPreset(k)}
                    className="text-xs px-2 py-1 bg-gray-100 hover:bg-gray-200 rounded">
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mb-4">
        <label className="block text-xs font-medium text-gray-700 mb-1">
          Sensor (auto-fills zone / sensor_id / segment / lat / lng / expected values)
        </label>
        <select value={sensorKey} onChange={onSensorChange}
                className="w-full px-2 py-1 text-sm border rounded">
          <option value="">Select a sensor</option>
          {Object.entries(sensorsByZone).map(([zone, zs]) => (
            <optgroup key={zone} label={`Zone ${zone}`}>
              {zs.map((s) => (
                <option key={s.sensor_id} value={`${s.zone}|${s.sensor_id}`}>
                  {s.sensor_id} ({s.segment_id}) — expP={s.expected_pressure_bar} expF={s.expected_flow_lpm}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      </div>

      <form onSubmit={submit} className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Field label="Timestamp" value={form.timestamp} onChange={update('timestamp')} type="datetime-local" />
        <Field label="Zone" value={form.zone} onChange={update('zone')} readOnly />
        <Field label="Sensor ID" value={form.sensor_id} onChange={update('sensor_id')} readOnly />
        <Field label="Segment ID" value={form.segment_id} onChange={update('segment_id')} readOnly />
        <Field label="Pressure (bar)" value={form.pressure_bar} onChange={update('pressure_bar')} type="number" step="0.01" />
        <Field label="Flow (LPM)" value={form.flow_lpm} onChange={update('flow_lpm')} type="number" step="0.1" />
        <div>
          <label className="block text-xs font-medium text-gray-700 mb-1">Peak Hour</label>
          <select value={form.is_peak_hour} onChange={update('is_peak_hour')}
                  className="w-full px-2 py-1 text-sm border rounded">
            <option value={0}>No</option>
            <option value={1}>Yes</option>
          </select>
        </div>

        <div className="col-span-2 md:col-span-4 flex items-center gap-3 pt-2">
          <button type="submit" disabled={loading}
                  className="bg-blue-600 text-white px-4 py-2 rounded font-medium hover:bg-blue-700 disabled:bg-gray-400">
            {loading ? 'Predicting...' : 'Predict & Add'}
          </button>
          {error && <span className="text-red-600 text-sm">{error}</span>}
        </div>
      </form>

      {result && (
        <div className="mt-5 border-t pt-4">
          <div className="flex items-center gap-3 mb-3 flex-wrap">
            <span className={`px-3 py-1 rounded text-white text-sm font-medium ${
              result.nrw_type === 'none' ? 'bg-gray-500' :
              result.nrw_type === 'pipe_burst' ? 'bg-red-600' :
              result.nrw_type === 'slow_seepage' ? 'bg-yellow-600' :
              'bg-orange-600'
            }`}>
              {result.nrw_type.toUpperCase()}
              {result.mapped_nrw_type && result.mapped_nrw_type !== result.nrw_type && (
                <span className="ml-1 opacity-80 text-xs">→ {result.mapped_nrw_type}</span>
              )}
            </span>
            <span className="text-sm text-gray-600">
              confidence: <b>{(result.confidence * 100).toFixed(2)}%</b>
            </span>
            {result.persisted && (
              <span className="text-sm text-green-700">✓ Anomaly saved ({String(result.anomaly_id).slice(0, 8)}...)</span>
            )}
            {result.dispatched && (
              <span className="text-sm text-green-700 font-medium">
                📱 WhatsApp sent to {result.crew_name} ({result.crew_phone})
              </span>
            )}
            {result.persisted && !result.dispatched && result.dispatch_error && (
              <span className="text-sm text-red-600">⚠ Dispatch failed: {result.dispatch_error}</span>
            )}
          </div>

          <div className="grid grid-cols-2 md:grid-cols-5 gap-2 mb-3 text-xs">
            <div className="bg-gray-50 px-2 py-1 rounded"><div className="text-gray-500">Zone</div><div className="font-mono">{result.zone}</div></div>
            <div className="bg-gray-50 px-2 py-1 rounded"><div className="text-gray-500">Sensor</div><div className="font-mono">{result.sensor_id}</div></div>
            <div className="bg-gray-50 px-2 py-1 rounded"><div className="text-gray-500">Segment</div><div className="font-mono">{result.segment_id || '—'}</div></div>
            <div className="bg-gray-50 px-2 py-1 rounded"><div className="text-gray-500">Latitude</div><div className="font-mono">{result.latitude?.toFixed(6)}</div></div>
            <div className="bg-gray-50 px-2 py-1 rounded"><div className="text-gray-500">Longitude</div><div className="font-mono">{result.longitude?.toFixed(6)}</div></div>
          </div>

          <div className="text-xs">
            <div className="font-medium mb-1">Class probabilities:</div>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
              {Object.entries(result.probabilities)
                .sort((a, b) => b[1] - a[1])
                .map(([k, v]) => (
                  <div key={k} className="flex justify-between bg-gray-50 px-2 py-1 rounded">
                    <span>{k}</span><span className="font-mono">{(v * 100).toFixed(1)}%</span>
                  </div>
                ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

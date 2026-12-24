import { useEffect, useRef, useState } from 'react'
import { api } from './api'
import { Prevention } from './Prevention'
import { LearningPanel } from './LearningPanel'
import { LearningCurve } from './LearningCurve'

type Incident = {
  incident_id: string
  service: string
  severity: string
  summary: string
  symptoms: string[]
  metrics: { name: string; before: number | null; during: number | null; unit?: string }[]
  logs: { level: string; message: string }[]
  deployment?: { change_summary?: string; previous_retry_attempts?: number; retry_attempts?: number }
}
type Diagnosis = {
  incident_id: string
  mode: string
  validation_status: string
  source_incident_ids: string[]
  memory_evidence: { incident_id?: string; document_id?: string; text: string; type: string }[]
  output: {
    summary: string
    confidence: string
    hypotheses: { cause: string; current_evidence: string[]; supporting_incident_ids: string[]; contradicting_evidence: string[] }[]
    recommended_actions: { action: string; reason: string }[]
    approaches_to_avoid: { approach: string; reason: string }[]
    missing_evidence: string[]
  }
}

const modes = { on: 'Memory on', off: 'Memory off', full_context: 'Full context' }
type Mode = keyof typeof modes
const descriptions = {
  on: 'Compare current evidence alone with relevant lessons from local memory.',
  off: 'Use only the evidence from this incident.',
  full_context: 'Consider all other seed summaries. Saved corrections and resolutions are excluded.',
}

async function requestDiagnosis(id: string, mode: Mode) {
  const result = await api<Diagnosis>('/incidents/' + id + '/diagnoses', {
    method: 'POST', body: JSON.stringify({ mode }),
  })
  const output = result?.output
  const strings = (value: unknown) => Array.isArray(value) && value.every(x => typeof x === 'string')
  if (result?.mode !== mode || result.incident_id !== id || result.validation_status !== 'valid' ||
    typeof output?.summary !== 'string' || !output.summary.trim() || !['low', 'medium', 'high'].includes(output.confidence) ||
    !Array.isArray(output.hypotheses) || !output.hypotheses.length ||
    !output.hypotheses.every(h => typeof h?.cause === 'string' && strings(h.current_evidence) &&
      strings(h.supporting_incident_ids) && strings(h.contradicting_evidence)) ||
    !Array.isArray(output.recommended_actions) || !output.recommended_actions.every(a =>
      typeof a?.action === 'string' && typeof a.reason === 'string') ||
    !Array.isArray(output.approaches_to_avoid) || !output.approaches_to_avoid.every(a =>
      typeof a?.approach === 'string' && typeof a.reason === 'string') ||
    !strings(output.missing_evidence) || !strings(result.source_incident_ids) ||
    !Array.isArray(result.memory_evidence) || !result.memory_evidence.every(f =>
      typeof f?.text === 'string' && typeof f.type === 'string' &&
      [f.document_id, f.incident_id].every(v => v == null || typeof v === 'string'))) {
    throw Error('The diagnosis was incomplete. Please retry.')
  }
  return result
}

function DiagnosisView({ result, mode }: { result: Diagnosis; mode: Mode }) {
  const { output } = result
  return <article className={'comparison-col ' + mode}>
    <div className="label">{modes[mode]}</div>
    <strong className={'confidence ' + output.confidence}>{output.confidence} confidence</strong>
    <p className="diagnosis-summary">{output.summary}</p>
    {output.hypotheses.map((h, i) => <div className="hypothesis" key={i}>
      <strong>{h.supporting_incident_ids.join(' · ') || 'Current evidence only'}</strong>
      <details><summary>Why this diagnosis?</summary><p>{h.cause}</p>{h.current_evidence.join(' · ')}</details>
      {h.contradicting_evidence.map((item, j) => <p key={j}>{item}</p>)}
    </div>)}
    {output.approaches_to_avoid.map((x, i) => <div className="warning" key={i}>
      <b>Failed or incomplete approaches</b><p>{x.approach}</p>{x.reason}
    </div>)}
    {output.recommended_actions.map((x, i) => <div className="action" key={i}>
      <b>Next action · approval required</b><p>{x.action}</p>{x.reason}
    </div>)}
    {output.missing_evidence.length > 0 && <div className="muted">
      <b>Missing evidence</b><p>{output.missing_evidence.join(' · ')}</p>
    </div>}
  </article>
}

function Evidence({ item }: { item: Incident }) {
  const deploy = item.deployment
  return <section className="panel evidence">
    <div className="section-head"><span className="label">Current evidence</span>
      <span className="severity">{item.severity}</span></div>
    <h2>{item.incident_id} · {item.service}</h2>
    <p className="summary">{item.summary}</p>
    {!!item.metrics.length && <table><thead><tr><th>Metric</th><th>Before</th><th>During</th></tr></thead>
      <tbody>{item.metrics.map(m => {
        const unit = m.unit === 'percent' ? '%' : m.unit || ''
        return <tr key={m.name}>
          <td>{m.name.replace(/_(ms|percent)$/, '').replace(/_/g, ' ')}</td>
          <td>{m.before == null ? '—' : m.before + unit}</td>
          <td>{m.during == null ? '—' : m.during + unit}</td>
        </tr>
      })}</tbody></table>}
    <h3>Symptoms</h3><ul>{item.symptoms.map((x, i) => <li key={i}>{x}</li>)}</ul>
    {!!item.logs.length && <><h3>Logs</h3><div className="logs">
      {item.logs.map((x, i) => <div key={i}><span>{x.level}</span>{x.message}</div>)}
    </div></>}
    <h3>Deployment</h3>
    {deploy ? <>{deploy.change_summary}
      {deploy.retry_attempts != null && <p className="attempts">Retry attempts
        <b>{deploy.previous_retry_attempts ?? '—'} → {deploy.retry_attempts}</b></p>}
      <details><summary>View manifest</summary><pre>{JSON.stringify(deploy, null, 2)}</pre></details>
    </> : 'No deployment attached.'}
  </section>
}

function App() {
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [selected, setSelected] = useState<Incident | null>(null)
  const [mode, setMode] = useState<Mode>('on')
  const [diagnosis, setDiagnosis] = useState<Diagnosis | null>(null)
  const [baseline, setBaseline] = useState<Diagnosis | null>(null)
  const [review, setReview] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [resetError, setResetError] = useState('')
  const confirm = useRef<HTMLDialogElement>(null)
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    let current = true
    api<Incident[]>('/incidents').then(items => {
      if (!current) return
      if (!items?.length) throw Error('No incidents available.')
      const initial = items.find(x => x.incident_id === 'INC-101') || items[0]
      setIncidents([initial, ...items.filter(item => item !== initial)])
      setSelected(initial)
    }).catch(e => { if (current) setError(e.message) })
    return () => { current = false }
  }, [revision])

  function clearResults() {
    setDiagnosis(null)
    setBaseline(null)
    setError('')
  }

  async function diagnose() {
    if (!selected || busy) return
    setBusy(true)
    clearResults()
    try {
      const result = await requestDiagnosis(selected.incident_id, mode)
      if (mode === 'on') setBaseline(await requestDiagnosis(selected.incident_id, 'off'))
      setDiagnosis(result)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function reset() {
    setBusy(true)
    setResetError('')
    try {
      const receipt = await api<{ status: string }>('/demo/reset', { method: 'POST' })
      if (receipt?.status !== 'reset') throw Error('Could not confirm the reset. Reload to check the current records.')
      clearResults()
      setMode('on')
      setSelected(null)
      setRevision(r => r + 1)
      confirm.current?.close()
    } catch (e) {
      setResetError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return <main>
    <header>
      <h1><svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
        <rect width="36" height="36" rx="9" fill="#9ce8ba"/>
        <path d="M5 19h7l4-10 5 18 3-8h7" stroke="#123e34" strokeWidth="3" fill="none" strokeLinejoin="round"/>
      </svg>ScarTissue</h1>
      <span className="live">Local demo · Simulated memory</span>
      <div className="workspace-actions">
        <button className="refresh" disabled={busy || !selected} onClick={() => {
          setResetError('')
          confirm.current?.showModal()
        }}>Reset demo</button>
        <button className="primary" disabled={busy} onClick={() => setReview('')}>Deployment checks</button>
      </div>
    </header>
    <dialog className="reset" ref={confirm} aria-labelledby="reset-title" onCancel={e => { if (busy) e.preventDefault() }}>
      <h2 id="reset-title">Clear this demo database?</h2>
      <p>This permanently deletes all saved diagnoses, learning records, rules and deployment decisions for everyone using this database. Seed incidents and the offline evaluation stay available.</p>
      {resetError && <p className="error" role="alert">{resetError}</p>}
      <footer><button className="secondary" disabled={busy} onClick={() => confirm.current?.close()}>Cancel</button>
        <button className="primary" disabled={busy} onClick={reset}>{busy ? 'Resetting…' : 'Clear demo data'}</button></footer>
    </dialog>
    {review !== null && <Prevention initial={review} close={() => setReview(null)} />}
    {!selected ? error ? <div className="error" role="alert">{error}
      <button className="refresh" onClick={() => { setError(''); setRevision(r => r + 1) }}>Retry incidents</button>
    </div> : <p role="status">Loading incidents…</p> :
    <div className="layout">
      <aside className="panel incident-list">
        <div className="label">Incidents · {incidents.length}</div>
        {incidents.map(item => <button className={selected === item ? 'incident selected' : 'incident'}
          aria-pressed={selected === item} disabled={busy} key={item.incident_id}
          onClick={() => { setSelected(item); clearResults() }}>
          <span>{item.incident_id}</span><b>{item.severity}</b><small>{item.summary}</small>
        </button>)}
      </aside>
      <Evidence item={selected}/>
      <section className="panel diagnosis" aria-busy={busy}>
        <div className="label">Diagnosis · {selected.incident_id}</div>
        <h2>{mode === 'on' ? 'Compare diagnosis modes' : modes[mode]}</h2>
        <div className="run">
          <select aria-label="Diagnosis mode" value={mode} disabled={busy}
            onChange={e => { setMode(e.target.value as Mode); clearResults() }}>
            {Object.entries(modes).map(([value, title]) => <option key={value} value={value}>{title}</option>)}
          </select>
          <button className="primary" onClick={diagnose} disabled={busy}>
            {busy ? 'Running…' : error ? 'Retry diagnosis' : 'Run diagnosis'}
          </button>
        </div>
        <p className="hint">{descriptions[mode]}</p>
        {error && <div role="alert" className="error">{error}</div>}
        {diagnosis && <div className="comparison" aria-live="polite">
          {baseline && <DiagnosisView result={baseline} mode="off"/>}
          <DiagnosisView result={diagnosis} mode={mode}/>
        </div>}
        <LearningCurve/>
      </section>
      <section className="panel memory">
        <LearningPanel key={selected.incident_id} incident={selected.incident_id}
          hypothesis={diagnosis?.output.hypotheses[0]?.cause} onReview={setReview} />
        <div className="label">Historical evidence</div>
        <h2>Memory trail</h2>
        {diagnosis?.mode === 'full_context' ?
          <p>Seed summaries considered · {diagnosis.source_incident_ids.join(', ')}</p> :
          diagnosis?.memory_evidence.length ? diagnosis.memory_evidence.map((x, i) =>
            <article className="memory-card" key={i}>
              <strong>{x.incident_id || 'Unknown source'} · {x.type}</strong>
              <p>{x.text}</p><code>{x.document_id}</code>
            </article>) :
            <div className="empty">{diagnosis ? 'No historical facts in this result.' :
              'Run with memory on to see prior incidents and the documents behind each recommendation.'}</div>}
      </section>
    </div>}
  </main>
}

export default App

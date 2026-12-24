import { useEffect, useRef, useState } from 'react'
import { api } from './api'
import './prevention.css'

type Condition = { field: string; operator: string; value?: number | string | boolean | null }
type Rule = {
  rule_id: string
  name: string
  status: 'proposed' | 'active' | 'rejected' | 'disabled'
  source_incident_ids: string[]
  approved_by: string | null
  approved_at: string | null
  expression: { all: Condition[] }
}
type Manifest = { deployment_id: string; service: string; retry_attempts: number; retry_budget: number | null }
type Finding = { rule_id: string; message: string; source_incident_ids: string[] }
type Decision = {
  deployment_id: string
  decision: 'BLOCKED' | 'PASS'
  violations: Finding[]
  needs_review: Finding[]
}
type Preview = {
  rule_id: string
  would_block: string[]
  would_pass: string[]
  needs_review: string[]
  results: (Decision & { service: string })[]
}

function describe({ field, operator, value }: Condition) {
  const operators: Record<string, string> = {
    eq: '=', neq: '≠', gt: '>', gte: '≥', lt: '<', lte: '≤', exists: 'is present', not_exists: 'is missing',
  }
  return [field.replace(/_/g, ' '), operators[operator], value].filter(v => v != null).join(' ')
}

function PreviewTable({ report }: { report: Preview }) {
  return <div className="preview" aria-live="polite">
    <table>
      <caption>Backtest · {report.would_block.length} would block · {report.would_pass.length} would pass</caption>
      <thead><tr><th>Deployment</th><th>Result</th><th>Reason</th></tr></thead>
      <tbody>{report.results.map(row => <tr key={row.deployment_id}>
        <td>{row.service}<small>{row.deployment_id}</small></td>
        <td><strong className={row.decision}>{row.decision === 'PASS' ? 'Pass' : 'Block'}</strong></td>
        <td>{[...row.needs_review, ...row.violations].map(f => f.message).join(' · ') || 'Conditions did not match'}</td>
      </tr>)}</tbody>
    </table>
    {report.needs_review.length > 0 && <p role="alert">Resolve type errors before approval.</p>}
  </div>
}

function Result({ result }: { result: Decision }) {
  return <div role="status" className={'outcome ' + result.decision}>
    <strong>{result.decision === 'PASS' ? 'Deployment passes' : 'Deployment blocked'}</strong>
    <small>{result.deployment_id}</small>
    {result.decision === 'PASS' && <p>No active rule matched.</p>}
    {[...result.needs_review, ...result.violations].map(f => <div key={f.rule_id}>
      {result.needs_review.includes(f) && <b>Needs review</b>}
      <p>{f.message}</p>
      <b>Source · {f.source_incident_ids.join(', ')}</b>
      <small>{f.rule_id}</small>
    </div>)}
  </div>
}

export function Prevention({ initial, close }: { initial: string; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [rules, setRules] = useState<Rule[]>([])
  const [manifests, setManifests] = useState<Manifest[]>([])
  const [selected, setSelected] = useState(initial)
  const [deployment, setDeployment] = useState('')
  const [preview, setPreview] = useState<Preview | null>(null)
  const [result, setResult] = useState<Decision | null>(null)
  const [reviewer, setReviewer] = useState('')
  const [pending, setPending] = useState('Loading rules and deployments…')
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const rule = rules.find(r => r.rule_id === selected)
  const manifest = manifests.find(m => m.deployment_id === deployment)

  useEffect(() => { dialog.current?.showModal() }, [])
  useEffect(() => {
    let current = true
    setPending('Loading rules and deployments…')
    setResult(null)
    setPreview(null)
    setError('')
    Promise.all([api<Rule[]>('/preventive-rules'), api<Manifest[]>('/deployments')])
      .then(([items, examples]) => {
        if (!current) return
        setRules(items)
        setManifests(examples)
        setSelected(prev => prev || items[0]?.rule_id || '')
        setDeployment(examples[0]?.deployment_id || '')
      })
      .catch(e => { if (current) setError(e.message) })
      .finally(() => { if (current) setPending('') })
    return () => { current = false }
  }, [revision])

  async function run(label: string, action: () => Promise<void>) {
    if (pending) return
    setPending(label)
    setError('')
    try { await action() }
    catch (e) { setError((e as Error).message) }
    finally { setPending('') }
  }

  function backtest() {
    if (!rule) return
    setPreview(null)
    run('Checking historical deployments…', async () => {
      const report = await api<Preview>('/preventive-rules/' + encodeURIComponent(rule.rule_id) + '/backtest',
        { method: 'POST' })
      if (report.rule_id !== rule.rule_id || !report.results.length) throw new Error('Incomplete backtest')
      setPreview(report)
    })
  }

  function transition(status: 'active' | 'rejected' | 'disabled') {
    if (!rule || !reviewer.trim()) return
    const approve = status === 'active'
    if (approve && (!preview || preview.rule_id !== rule.rule_id || preview.needs_review.length)) return
    run('Saving review…', async () => {
      const saved = await api<Rule>('/preventive-rules/' + encodeURIComponent(rule.rule_id)
        + (approve ? '/approval' : '/status'), {
        method: 'POST',
        body: JSON.stringify(approve ? { approver: reviewer.trim() } : { actor: reviewer.trim(), status }),
      })
      setRules(prev => prev.map(item => item.rule_id === saved.rule_id ? saved : item))
      setResult(null)
      setReviewer('')
    })
  }

  function evaluate() {
    if (!manifest) return
    setResult(null)
    run('Evaluating deployment…', async () => {
      setResult(await api<Decision>('/deployments/evaluate', {
        method: 'POST', body: JSON.stringify({ deployment: manifest }),
      }))
    })
  }

  return <dialog ref={dialog} className="prevention" aria-labelledby="prevention-title"
    onCancel={e => { e.preventDefault(); if (!pending) close() }}>
    <div className="review-head">
      <div><span className="label">PREVENTION / LOCAL DEMO</span><h2 id="prevention-title">Deployment checks</h2></div>
      <button className="secondary" disabled={!!pending} onClick={close}>Close</button>
    </div>
    {error && <div role="alert" className="error">{error} <button className="secondary"
      onClick={() => setRevision(revision + 1)}>Reload checks</button></div>}
    {pending && <p role="status">{pending}</p>}
    <fieldset disabled={!!pending} className="review-grid">
      <section>
        <h3>Rule review</h3>
        {!rule && selected && !pending && !error &&
          <p role="alert">This proposal is unavailable. Close this window and use Deployment checks to view the saved rules.</p>}
        {!rule && !selected && !pending && !error && <p>Record a successful resolution and select the retry budget proposal to review a rule here.</p>}
        {rule && <>
          <label>Rule<select value={selected} onChange={e => {
            setSelected(e.target.value)
            setPreview(null)
            setReviewer('')
            setError('')
          }}>
            {rules.map(r => <option key={r.rule_id} value={r.rule_id}>
              {r.source_incident_ids.join(', ')} · {r.status} · {r.rule_id.slice(-8)}
            </option>)}
          </select></label>
          <div className="rule-summary">
            <div className="review-head"><strong>{rule.name}</strong>
              {rule.status === 'active' && (!rule.approved_by || !rule.approved_at)
                ? <span className="lesson-status failed">Missing approval</span>
                : <span className={'lesson-status ' + rule.status}>Rule {rule.status}</span>}</div>
            <small>{rule.rule_id}</small>
            <p>Block when all conditions match</p>
            <ul>{rule.expression.all.map((c, i) => <li key={i}>{describe(c)}</li>)}</ul>
            <b>Source · {rule.source_incident_ids.join(', ')}</b>
            {rule.approved_by && rule.approved_at &&
              <p>Approved by {rule.approved_by} on {new Date(rule.approved_at).toLocaleString()}</p>}
          </div>
          <p>Preview this rule alone. The backtest leaves enforcement unchanged.</p>
          <button className="secondary" onClick={backtest}>Run backtest</button>
          {preview && <PreviewTable report={preview} />}
          {(rule.status === 'active' || rule.status === 'proposed') && <div className="review-actions">
            <label>Reviewer name<input value={reviewer} maxLength={200} placeholder="Enter your name"
              onChange={e => setReviewer(e.target.value)} /></label>
            {rule.status === 'proposed' ? <>
              {!preview && <small>Run the backtest before approval.</small>}
              <button className="primary" disabled={!reviewer.trim() || !preview || !!preview.needs_review.length}
                onClick={() => transition('active')}>Approve rule</button>
              <button className="secondary" disabled={!reviewer.trim()} onClick={() => transition('rejected')}>Reject proposal</button>
            </> : <button className="secondary" disabled={!reviewer.trim()} onClick={() => transition('disabled')}>Disable rule</button>}
          </div>}
        </>}
      </section>
      <section>
        <h3>Enforcement</h3>
        <p>Check a synthetic deployment against all active rules. No deployment will run.</p>
        {manifest && <>
          <label>Deployment<select value={deployment} onChange={e => {
            setDeployment(e.target.value)
            setResult(null)
          }}>{manifests.map(m => <option key={m.deployment_id} value={m.deployment_id}>
              {m.service} · {m.deployment_id}
            </option>)}</select></label>
          <dl>
            <div><dt>Retry attempts</dt><dd>{manifest.retry_attempts}</dd></div>
            <div><dt>Retry budget</dt><dd>{manifest.retry_budget ?? 'Missing'}</dd></div>
          </dl>
          <details><summary>View manifest</summary><pre>{JSON.stringify(manifest, null, 2)}</pre></details>
          <button className="primary" onClick={evaluate}>Evaluate deployment</button>
          {result && <Result result={result} />}
        </>}
      </section>
    </fieldset>
  </dialog>
}

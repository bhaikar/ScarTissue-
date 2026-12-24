import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api } from './api'

type Kind = 'correction' | 'resolution'
type Status = 'pending' | 'failed' | 'retained'
type Lesson = {
  id: string
  kind: Kind
  memory_status: Status
  hindsight_document_id: string | null
  content_json: string
  created_at: string
  idempotency_key: string
}
type Rule = { rule_id: string; status: string }
type Receipt = { learning_record_id: string; memory_status: Status; proposed_rule?: Rule }

const retryCheck = { all: [
  { field: 'retry_attempts', operator: 'gt', value: 5 },
  { field: 'retry_budget', operator: 'not_exists' },
] }

function payload(form: HTMLFormElement, kind: Kind) {
  const data = new FormData(form)
  const text = (name: string) => String(data.get(name) || '').trim()
  const lines = (name: string) => text(name).split('\n').map(line => line.trim()).filter(Boolean)
  if (kind === 'correction') return {
    wrong_hypothesis: text('wrong_hypothesis'),
    corrected_fact: text('corrected_fact'),
    supporting_evidence: lines('evidence'),
    engineer_confidence: text('confidence'),
    supersedes: data.has('supersedes'),
  }
  return {
    root_cause: text('root_cause'),
    action_taken: text('action_taken'),
    outcome: text('outcome'),
    verification_evidence: lines('evidence'),
    applicability_conditions: lines('applies'),
    contradiction_conditions: lines('contradicts'),
    proposed_rule: data.has('propose') && text('outcome') === 'succeeded' ? retryCheck : null,
  }
}

function LessonForm({ kind, incident, hypothesis }: {
  kind: Kind; incident: string; hypothesis?: string
}) {
  const [outcome, setOutcome] = useState('succeeded')
  const example = incident === 'INC-101'
  if (kind === 'correction') return <>
    <label>Wrong hypothesis<input required minLength={3} name="wrong_hypothesis" defaultValue={hypothesis} /></label>
    <label>Corrected fact<textarea required minLength={5} name="corrected_fact" /></label>
    <label>Supporting evidence<textarea required name="evidence" placeholder="One observation per line" /></label>
    <label>Engineer confidence<select name="confidence" defaultValue="medium">
      <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option>
    </select></label>
    <label className="check"><input type="checkbox" name="supersedes" />Replace earlier guidance instead of narrowing it</label>
  </>
  return <>
    {example && <p className="sample-note">Review the editable INC-101 example before saving.</p>}
    <label>Confirmed root cause<input required name="root_cause" minLength={5}
      defaultValue={example ? 'Retry amplification after deployment' : ''} /></label>
    <label>Action taken<input required name="action_taken" minLength={5}
      defaultValue={example ? 'Disabled batch retries and rolled back deployment' : ''} /></label>
    <label>Outcome<select name="outcome" value={outcome} onChange={e => setOutcome(e.target.value)}>
      <option value="succeeded">Succeeded</option><option value="failed">Failed</option>
      <option value="partial">Partial</option>
    </select></label>
    <label>Verification evidence<textarea name="evidence" required placeholder="One observation per line"
      key={outcome} defaultValue={example && outcome === 'succeeded' ? 'Connection utilization returned below 60%\nCheckout p99 returned below 500ms' : ''} /></label>
    <label>Applies when<textarea name="applies" placeholder="Optional, one condition per line"
      defaultValue={example ? 'Retry attempts increased before saturation' : ''} /></label>
    <label>Contradicting conditions<textarea name="contradicts" placeholder="Optional, one condition per line"
      defaultValue={example ? 'Lock waits indicate a different cause' : ''} /></label>
    {outcome === 'succeeded' && <label className="check"><input name="propose" type="checkbox" />
      Propose a rule requiring a retry budget above five attempts. Approval is separate.</label>}
  </>
}

export function LearningPanel({ incident, hypothesis, onApproved }: {
  incident: string; hypothesis?: string; onApproved: () => void
}) {
  const base = '/incidents/' + incident
  const dialog = useRef<HTMLDialogElement>(null)
  const draft = useRef({ body: '', key: '' })
  const [kind, setKind] = useState<Kind | null>(null)
  const [rows, setRows] = useState<Lesson[] | null>(null)
  const [rules, setRules] = useState<Record<string, Rule>>({})
  const [pending, setPending] = useState('')
  const [error, setError] = useState('')
  const revision = useRef(0)

  async function refresh() {
    const request = ++revision.current
    const records = await api<Lesson[]>(base + '/learning-records')
    if (request === revision.current) setRows(records)
    return records
  }

  useEffect(() => {
    refresh().catch(e => setError(e.message))
    return () => { revision.current++ }
  }, [base])
  useEffect(() => { if (kind) dialog.current?.showModal() }, [kind])

  function close() {
    dialog.current?.close()
    draft.current = { body: '', key: '' }
    setKind(null)
  }

  async function save(path: string, body?: string) {
    if (pending) return
    setError('')
    setPending('Saving to local memory…')
    try {
      const saved = await api<Receipt>(base + path, { method: 'POST', body })
      if (saved.proposed_rule) setRules(prev => ({ ...prev, [saved.learning_record_id]: saved.proposed_rule! }))
      close()
      await refresh()
    } catch (e) {
      setError((e as Error).message)
      // On an ambiguous response, reconcile against the committed intent.
      try {
        const records = await refresh()
        const match = records.find(row => row.idempotency_key === draft.current.key)
        if (match) {
          close()
          if (match.memory_status === 'retained') setError('')
        }
      } catch {
        setError('Could not verify the write. Retry unchanged or refresh the timeline.')
      }
    } finally {
      setPending('')
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!kind || pending) return
    const fields = payload(event.currentTarget, kind)
    const body = JSON.stringify(fields)
    if (draft.current.body !== body) draft.current = { body, key: crypto.randomUUID() }
    save(kind === 'correction' ? '/corrections' : '/resolution',
      JSON.stringify({ ...fields, idempotency_key: draft.current.key }))
  }

  async function approve(id: string, rule: Rule) {
    setPending('Approving rule…')
    setError('')
    try {
      const approved = await api<Rule>('/preventive-rules/' + rule.rule_id + '/approval',
        { method: 'POST', body: JSON.stringify({ approver: 'demo-engineer' }) })
      setRules(prev => ({ ...prev, [id]: approved }))
      onApproved()
    } catch (e) { setError((e as Error).message) }
    finally { setPending('') }
  }

  const message = error ? <p className="error" role="alert">{error}</p> :
    pending && <p role="status">{pending}</p>

  return <section className="lessons" aria-label="Incident learning">
    <div className="lesson-heading"><div className="label">LEARNING · {incident}</div>
      <button className="refresh" disabled={!!pending} onClick={() => {
        setError('')
        refresh().catch(e => setError(e.message))
      }}>Refresh</button>
    </div>
    <div className="lesson-buttons">
      <button className="secondary" disabled={!!pending} onClick={() => { setError(''); setKind('correction') }}>Add correction</button>
      <button className="secondary" disabled={!!pending} onClick={() => { setError(''); setKind('resolution') }}>Record resolution</button>
    </div>
    {!kind && message}
    <div aria-live="polite">
      {!rows && !error && <p>Loading records…</p>}
      {rows?.length === 0 && <p>No learning records yet.</p>}
      {rows?.map(row => {
        const content = JSON.parse(row.content_json)
        const rule = rules[row.id]
        const retained = row.memory_status === 'retained'
        const retry = () => save('/learning-records/' + row.id + '/retry')
        return <article key={row.id} className="lesson">
          <div className="lesson-heading"><strong>{row.kind === 'correction' ? 'Correction' : 'Resolution'}</strong>
            <span className={'lesson-status ' + row.memory_status}>{row.memory_status}</span>
          </div>
          <p>{content.corrected_fact || content.action_taken}</p>
          <details><summary>{content.outcome || content.engineer_confidence + ' confidence'} · {row.created_at.slice(0, 16).replace('T', ' ')} UTC</summary>
            <p>{content.wrong_hypothesis || content.root_cause}</p>
            <p>{(content.supporting_evidence || content.verification_evidence).join(' · ')}</p>
            {row.kind === 'correction' && <p>{content.supersedes ? 'Supersedes' : 'Narrows'} earlier guidance</p>}
            {!!content.applicability_conditions?.length && <p>Applies when {content.applicability_conditions.join(' · ')}</p>}
            {!!content.contradiction_conditions?.length && <p>Exclude when {content.contradiction_conditions.join(' · ')}</p>}
          </details>
          {retained ? <code>{row.hindsight_document_id}</code> :
            <button className="secondary" disabled={!!pending} onClick={retry}>Retry retention</button>}
          {retained && content.proposed_rule && content.outcome === 'succeeded' && <>
            <pre>{JSON.stringify(content.proposed_rule, null, 2)}</pre>
            {!rule && <button className="secondary" disabled={!!pending} onClick={retry}>Check proposal</button>}
            {rule && <p>Rule {rule.status}</p>}
            {rule?.status === 'proposed' &&
              <button className="secondary" disabled={!!pending} onClick={() => approve(row.id, rule)}>Approve rule</button>}
          </>}
        </article>
      })}
    </div>
    <dialog ref={dialog} aria-labelledby="lesson-title" onCancel={e => {
      e.preventDefault()
      if (!pending) close()
    }}>
      {kind && <form onSubmit={submit}>
        <div className="label">{incident} · LOCAL DEMO</div>
        <h2 id="lesson-title">{kind === 'correction' ? 'Add engineer correction' : 'Record verified resolution'}</h2>
        <fieldset disabled={!!pending}>
          <LessonForm kind={kind} incident={incident} hypothesis={hypothesis} />
          {message}
          <footer><button type="button" className="secondary" onClick={close}>Cancel</button>
            <button type="submit" className="primary">Save {kind}</button></footer>
        </fieldset>
      </form>}
    </dialog>
  </section>
}

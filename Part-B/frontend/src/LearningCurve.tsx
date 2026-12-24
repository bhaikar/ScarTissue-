import { useEffect, useState } from 'react'
import { api } from './api'

type Point = { incidents_learned: number; scenarios_passed: number; scenarios_tested: number }
type Report = { source: 'offline_simulation'; points: Point[] }

function plot(points: Point[]) {
  const first = points[0]
  const last = points[points.length - 1]
  const x = (p: Point) => 44 + (p.incidents_learned - first.incidents_learned) /
    (last.incidents_learned - first.incidents_learned) * 400
  const y = (p: Point) => 178 - p.scenarios_passed / p.scenarios_tested * 156
  const path = points.map(p => x(p) + ',' + y(p)).join(' ')
  return <>
    <div className="curve-head"><h2>Learning curve</h2><span className="label">Offline simulation</span></div>
    <div className="score">{first.scenarios_passed}/{first.scenarios_tested} <span>→</span> {last.scenarios_passed}/{last.scenarios_tested}
      <small>scenarios passed</small>
    </div>
    <svg viewBox="0 0 465 214" role="img" aria-label="Scenario pass rate by incidents learned. Exact values in the table below.">
      {[0, 25, 50, 75, 100].map(t => <g key={t}>
        <text x="34" textAnchor="end" y={182 - t * 1.56}>{t}%</text>
        <path d={'M44 ' + (178 - t * 1.56) + 'h400'} stroke="#d9e4df" strokeDasharray="4 4"/>
      </g>)}
      <polygon points={'44,178 ' + path + ' 444,178'} fill="#26ac7922"/>
      <polyline points={path} fill="none" stroke="#13775a" strokeWidth="3"/>
      {points.map((p, index) => <g key={p.incidents_learned}>
        <circle cx={x(p)} cy={y(p)} r="4.5" fill="white" stroke="#13775a" strokeWidth="2.5">
          <title>{p.incidents_learned} learned · {p.scenarios_passed}/{p.scenarios_tested} passed</title>
        </circle>
        {(index % Math.ceil(points.length / 11) === 0 || p === last) &&
          <text textAnchor="middle" x={x(p)} y="201">{p.incidents_learned}</text>}
      </g>)}
    </svg>
    <div className="axis">Incidents learned</div>
    <p>This saved evaluation replays the same scenarios after each lesson. Changes in this session won’t move the curve.</p>
    <details>
      <summary>View results by step</summary>
      <table><thead><tr><th>Learned</th><th>Passed</th><th>Tested</th></tr></thead>
        <tbody>{points.map(p => <tr key={p.incidents_learned}>
          <td>{p.incidents_learned}</td><td>{p.scenarios_passed}</td><td>{p.scenarios_tested}</td>
        </tr>)}</tbody>
      </table>
    </details>
  </>
}

export function LearningCurve() {
  const [points, setPoints] = useState<Point[]>([])
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let active = true
    setFailed(false)
    api<Report>('/eval/learning-curve').then(report => {
      if (report.source !== 'offline_simulation' || !Array.isArray(report.points) || report.points.length < 2 ||
          !report.points.every((p, i, rows) => Number.isInteger(p.incidents_learned) &&
            p.incidents_learned > (i ? rows[i - 1].incidents_learned : -1) &&
            Number.isInteger(p.scenarios_passed) && Number.isInteger(p.scenarios_tested) &&
            p.scenarios_passed >= 0 && p.scenarios_tested > 0 && p.scenarios_passed <= p.scenarios_tested)) {
        throw Error('Invalid report')
      }
      if (active) setPoints(report.points)
    }).catch(() => { if (active) setFailed(true) })
    return () => { active = false }
  }, [attempt])

  return <section className="curve" aria-label="Offline evaluation">
    {failed ? <div role="alert">Offline evaluation unavailable. <button className="refresh"
      onClick={() => setAttempt(attempt + 1)}>Retry chart</button></div> :
      points.length ? plot(points) : <span role="status">Loading evaluation…</span>}
  </section>
}

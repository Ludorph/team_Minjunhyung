// EX-07 주간 리포트: 마지막 날 기준 7일 집계를 지난 7일과 비교하고 CSV로 내려받는다
import { useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { BarList, KeywordChart } from '../components/Badges.jsx'

const today = () => new Date().toLocaleDateString('sv-SE') // YYYY-MM-DD
const pct = (v) => (v === null || v === undefined ? '-' : `${(v * 100).toFixed(1)}%`)

// neutral: 건수 증감 자체가 좋고 나쁨이 아닌 항목(전체)은 색을 쓰지 않는다
function Delta({ now, prev, neutral }) {
  const d = now - prev
  if (d === 0) return <small className="muted">지난 주와 같음</small>
  return <small className={neutral ? 'muted' : d > 0 ? 'up' : 'down'}>지난 주 대비 {d > 0 ? '+' : ''}{d}</small>
}

export default function WeeklyReport() {
  const [end, setEnd] = useState(today)
  const [r, setR] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setError('')
    api.weeklyReport(end).then(setR).catch((e) => setError(e.message))
  }, [end])

  const download = async () => {
    try {
      const blob = await api.weeklyReportCsv(end)
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = `weekly_report_${end}.csv`
      a.click()
      URL.revokeObjectURL(a.href)
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <div>
      <div className="page-head">
        <h2>주간 리포트</h2>
        <div className="tools">
          <input type="date" value={end} max={today()} aria-label="마지막 날"
            onChange={(e) => e.target.value && setEnd(e.target.value)} />
          <button onClick={download} disabled={!r}>CSV 내려받기</button>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      {!r ? (
        !error && <p className="loading">불러오는 중</p>
      ) : (
        <>
          <p className="muted">
            기간 {r.start} ~ {r.end} (7일) · 작성 {new Date(r.generated_at).toLocaleString('ko-KR')} · 비교 대상은 직전 7일
          </p>
          <div className="stats">
            <div className="stat"><span>전체</span><b>{r.total}<small>건</small></b><Delta now={r.total} prev={r.prev_total} neutral /></div>
            <div className="stat"><span>부정 비율</span><b>{pct(r.negative_ratio)}</b>
              <Delta now={r.sentiment.NEGATIVE} prev={r.prev_sentiment.NEGATIVE} /></div>
            <div className="stat urgent"><span>긴급</span><b>{r.urgent_count}<small>건</small></b></div>
            <div className="stat"><span>처리 완료율</span><b>{pct(r.done_ratio)}</b></div>
          </div>
          <div className="grid">
            <section className="card">
              <div className="card-head"><h3>감정</h3></div>
              <BarList data={r.sentiment} />
            </section>
            <section className="card">
              <div className="card-head"><h3>주제</h3></div>
              {r.topics.length
                ? <BarList data={Object.fromEntries(r.topics.map((t) => [t.topic, t.count]))} />
                : <p className="empty">주제 데이터가 없습니다.</p>}
            </section>
            <section className="card">
              <div className="card-head"><h3>처리 상태</h3></div>
              <BarList data={r.status} />
            </section>
          </div>
          <section className="card">
            <div className="card-head"><h3>자주 나온 키워드 상위 5</h3></div>
            <KeywordChart rows={r.keywords} />
          </section>
          <section className="card">
            <div className="card-head"><h3>긴급 건 상위 5</h3></div>
            {r.top_urgent.length === 0 ? <p className="empty">이 기간의 긴급 건이 없습니다.</p> : (
              <ul className="plain">
                {r.top_urgent.map((u) => (
                  <li key={u.id}>
                    <a href={`#/feedbacks/${u.id}`}>
                      <b>{u.score.toFixed(1)}</b> {u.customer_name || '미확인'} · {u.content}
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  )
}

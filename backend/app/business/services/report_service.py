"""주간 리포트 자동 생성 (EX-07): 최근 7일 집계를 이전 7일과 비교한다."""
import csv
import io
from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.business.analyzers.topic_classifier import keyword_counts
from app.persistence.models import Feedback, SentimentLabel
from app.persistence.repositories import FeedbackRepository

PERIOD_DAYS = 7
SENTIMENT_LABELS = {"POSITIVE": "긍정", "NEUTRAL": "중립", "NEGATIVE": "부정"}
STATUS_LABELS = {"PENDING": "미처리", "IN_PROGRESS": "처리중", "DONE": "완료"}


def _count_sentiment(items: list[Feedback]) -> dict[str, int]:
    out = {s: 0 for s in SentimentLabel.ALL}
    for fb in items:
        if fb.sentiment:
            out[fb.sentiment.label] += 1
    return out


class ReportService:
    def __init__(self, db: Session):
        self.feedbacks = FeedbackRepository(db)

    def weekly(self, end: date | None = None) -> dict:
        """end 날짜를 마지막 날로 하는 7일 리포트. end 를 생략하면 오늘."""
        end = end or date.today()
        start = end - timedelta(days=PERIOD_DAYS - 1)
        lo, hi = datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)
        prev_lo = lo - timedelta(days=PERIOD_DAYS)
        items = [fb for fb in self.feedbacks.search(date_from=lo) if fb.written_at < hi]
        prev = [fb for fb in self.feedbacks.search(date_from=prev_lo) if prev_lo <= fb.written_at < lo]

        sentiment, prev_sentiment = _count_sentiment(items), _count_sentiment(prev)
        analyzed = sum(sentiment.values())
        status = {s: 0 for s in STATUS_LABELS}
        topics: dict[str, int] = {}
        for fb in items:
            status[fb.status] += 1
            for t in fb.topic_names:
                topics[t] = topics.get(t, 0) + 1
        urgent = sorted((fb for fb in items if fb.priority and fb.priority.is_urgent),
                        key=lambda fb: -float(fb.priority.score))
        return {
            "start": start, "end": end, "generated_at": datetime.now(),
            "total": len(items), "prev_total": len(prev),
            "sentiment": sentiment, "prev_sentiment": prev_sentiment,
            "negative_ratio": round(sentiment["NEGATIVE"] / analyzed, 3) if analyzed else None,
            "status": status,
            "done_ratio": round(status["DONE"] / len(items), 3) if items else None,
            "urgent_count": len(urgent),
            "topics": [{"topic": t, "count": n} for t, n in sorted(topics.items(), key=lambda x: -x[1])],
            "keywords": keyword_counts([fb.content for fb in items])[:5],
            "top_urgent": [{"id": fb.id, "customer_name": fb.customer.name if fb.customer else None,
                            "content": fb.content[:60], "score": float(fb.priority.score)} for fb in urgent[:5]],
        }

    @staticmethod
    def to_csv(r: dict) -> bytes:
        """리포트를 엑셀에서 열리는 CSV(UTF-8 BOM)로 바꾼다."""
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["FeedbackCare 주간 리포트", f"{r['start']} ~ {r['end']}"])
        w.writerow(["항목", "이번 주", "지난 주"])
        w.writerow(["전체 건수", r["total"], r["prev_total"]])
        for k, label in SENTIMENT_LABELS.items():
            w.writerow([f"감정 {label}", r["sentiment"][k], r["prev_sentiment"][k]])
        w.writerow(["긴급 건수", r["urgent_count"], ""])
        for k, label in STATUS_LABELS.items():
            w.writerow([f"처리 상태 {label}", r["status"][k], ""])
        w.writerow([])
        w.writerow(["주제", "건수"])
        w.writerows([t["topic"], t["count"]] for t in r["topics"])
        w.writerow([])
        w.writerow(["키워드", "주제", "횟수"])
        w.writerows([k["keyword"], k["topic"], k["count"]] for k in r["keywords"])
        return buf.getvalue().encode("utf-8-sig")

"""EX-07 주간 리포트, EX-08 키워드 분석."""
from datetime import date, datetime, timedelta

from app.business.analyzers.topic_classifier import keyword_counts

TODAY = date.today()


def test_keyword_counts_sorted_and_skips_zero():
    rows = keyword_counts(["배송이 늦고 배송 불량", "가격이 비싸다"])
    assert rows[0] == {"keyword": "배송", "topic": "배송", "count": 2}
    assert {r["keyword"] for r in rows} == {"배송", "불량", "가격", "비싸"}
    assert keyword_counts(["관련 없는 말"]) == []


def test_keywords_api(client, agent_headers):
    r = client.get("/api/dashboard/keywords?limit=3", headers=agent_headers)
    assert r.status_code == 200 and len(r.json()) <= 3
    counts = [k["count"] for k in r.json()]
    assert counts == sorted(counts, reverse=True)
    assert client.get("/api/dashboard/keywords?sentiment=BAD", headers=agent_headers).status_code == 422
    assert client.get("/api/dashboard/keywords").status_code == 401


def _add(client, headers, content, days_ago):
    r = client.post("/api/feedbacks", headers=headers, json={
        "content": content, "source": "EMAIL", "customer_name": "주간고객", "grade": "VIP",
        "written_at": (datetime.now() - timedelta(days=days_ago, minutes=5)).isoformat()})
    assert r.status_code == 201, r.text


def test_weekly_report_counts_this_and_previous_week(client, agent_headers):
    end = TODAY + timedelta(days=3650)  # 다른 테스트 데이터와 겹치지 않는 먼 미래 주간은 비어 있어야 한다
    empty = client.get(f"/api/dashboard/weekly-report?end={end}", headers=agent_headers).json()
    assert empty["total"] == 0 and empty["negative_ratio"] is None and empty["done_ratio"] is None

    for d in (0, 1):
        _add(client, agent_headers, "상품이 불량이라 너무 실망했습니다 배송도 늦었어요", d)
    _add(client, agent_headers, "정말 만족스럽고 빠른 배송 감사합니다", 2)
    _add(client, agent_headers, "상품이 불량이라 너무 실망했습니다", 9)  # 지난 주
    r = client.get(f"/api/dashboard/weekly-report?end={TODAY}", headers=agent_headers).json()
    assert r["total"] >= 3 and r["prev_total"] >= 1
    assert r["sentiment"]["NEGATIVE"] >= 2 and r["sentiment"]["POSITIVE"] >= 1
    assert r["start"] == str(TODAY - timedelta(days=6))
    assert 0 < r["negative_ratio"] < 1
    assert sum(r["status"].values()) == r["total"]
    assert any(t["topic"] == "품질" for t in r["topics"])
    assert r["keywords"] and r["keywords"][0]["count"] >= 1


def test_weekly_report_csv_download(client, agent_headers):
    r = client.get(f"/api/dashboard/weekly-report.csv?end={TODAY}", headers=agent_headers)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert f"weekly_report_{TODAY}.csv" in r.headers["content-disposition"]
    assert r.content.startswith(b"\xef\xbb\xbf")  # 엑셀용 BOM
    assert "전체 건수" in r.content.decode("utf-8-sig")
    assert client.get("/api/dashboard/weekly-report.csv").status_code == 401


def test_keywords_default_is_top_ten(client, agent_headers):
    text = "배송이 늦고 포장이 엉망 불량 고장 가격 비싸 환불 상담 불친절 응대 품질 최악 실망"
    for _ in range(3):
        _add(client, agent_headers, text, 0)
    rows = client.get("/api/dashboard/keywords?sentiment=NEGATIVE", headers=agent_headers).json()
    assert len(rows) == 10


def test_weekly_report_matches_db_aggregation(client, agent_headers):
    """EX-07 수용 기준: 리포트 수치와 DB 집계(피드백 목록)가 일치."""
    r = client.get(f"/api/dashboard/weekly-report?end={TODAY}", headers=agent_headers).json()
    start = datetime.combine(date.fromisoformat(r["start"]), datetime.min.time())
    end = start + timedelta(days=7)
    items = [i for i in client.get("/api/feedbacks", headers=agent_headers).json()
             if start <= datetime.fromisoformat(i["written_at"]) < end]
    assert r["total"] == len(items)
    for label in ("POSITIVE", "NEUTRAL", "NEGATIVE"):
        assert r["sentiment"][label] == sum(1 for i in items if i["sentiment"] and i["sentiment"]["label"] == label)
    assert r["urgent_count"] == sum(1 for i in items if "긴급" in i["tags"])
    assert r["status"]["PENDING"] == sum(1 for i in items if i["status"] == "PENDING")

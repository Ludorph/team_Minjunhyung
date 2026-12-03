"""EX-04 반복 불만 태그: 같은 고객이 최근 30일 안에 부정 피드백 3건 이상."""
from datetime import datetime, timedelta

from app.business.priority.decorators import RepeatComplaintTagDecorator, decorate

NEGATIVE = "상품이 불량이라 너무 실망했습니다"
POSITIVE = "정말 만족스럽고 빠른 배송 감사합니다"


def test_decorator_adds_repeat_tag_last():
    assert decorate(None, "VIP", repeat_complaint=True).tags() == ["VIP", "반복 불만"]
    assert decorate(None, None).tags() == []
    assert RepeatComplaintTagDecorator.tag == "반복 불만"


def _add(client, headers, name, content, days_ago=0):
    r = client.post("/api/feedbacks", headers=headers, json={
        "content": content, "source": "EMAIL", "customer_name": name, "grade": "REGULAR",
        "written_at": (datetime.now() - timedelta(days=days_ago)).isoformat()})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _tags(client, headers, fid):
    return client.get(f"/api/feedbacks/{fid}", headers=headers).json()["tags"]


def test_three_negative_in_30_days_gets_tag(client, agent_headers):
    ids = [_add(client, agent_headers, "반복고객A", NEGATIVE) for _ in range(3)]
    assert all("반복 불만" in _tags(client, agent_headers, i) for i in ids)
    listed = {i["id"]: i["tags"] for i in client.get("/api/feedbacks", headers=agent_headers).json()}
    assert all("반복 불만" in listed[i] for i in ids)


def test_two_negative_is_not_enough(client, agent_headers):
    ids = [_add(client, agent_headers, "반복고객B", NEGATIVE) for _ in range(2)]
    assert all("반복 불만" not in _tags(client, agent_headers, i) for i in ids)


def test_old_negatives_do_not_count(client, agent_headers):
    ids = [_add(client, agent_headers, "반복고객C", NEGATIVE, days_ago=40) for _ in range(3)]
    assert all("반복 불만" not in _tags(client, agent_headers, i) for i in ids)


def test_positive_feedback_of_repeat_customer_has_no_tag(client, agent_headers):
    for _ in range(3):
        _add(client, agent_headers, "반복고객D", NEGATIVE)
    pos = _add(client, agent_headers, "반복고객D", POSITIVE)
    assert "반복 불만" not in _tags(client, agent_headers, pos)

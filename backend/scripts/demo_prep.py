"""시연 준비 도구: 공개 데모(또는 로컬 서버)의 상태를 점검하고, 분석 정확도 화면용 정답 30건을 올린다.

실제 HTTP 로 서버를 호출하므로 서버가 떠 있어야 한다. DB 를 직접 건드리지 않는다.
backend 폴더에서 실행한다.
  python -m scripts.demo_prep check [--base-url 주소] [--expect-demo 20]
  python -m scripts.demo_prep gold  [--base-url 주소] [--gold ../data/eval/gold_v1.csv]

gold 는 정답 표본(gold_v1.csv)의 문장을 피드백으로 올려 분석한 뒤, 관리자 계정으로 정답 라벨을 등록한다.
그러면 관리자 화면의 "분석 정확도"가 표본 30건 기준으로 채워진다. 이미 정답이 있으면 --force 없이는 멈춘다.
"""
import argparse
import csv
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "https://feedbackcare-5irv.onrender.com"
DEFAULT_GOLD = ROOT / "data" / "eval" / "gold_v1.csv"
ACCOUNTS = {"agent": ("agent1", "agent1234"), "admin": ("admin1", "admin1234")}  # 과제용 공개 테스트 계정
LIMIT_QUERY = 2.0  # NFR-02: 조회 2초 이내


def login(client: httpx.Client, role: str) -> None:
    login_id, password = ACCOUNTS[role]
    r = client.post("/api/auth/login", json={"login_id": login_id, "password": password})
    if r.status_code != 200:
        sys.exit(f"{login_id} 로그인 실패 (HTTP {r.status_code}). 계정·주소를 확인하세요.")
    client.headers["Authorization"] = f"Bearer {r.json()['token']}"


def make_client(base_url: str) -> httpx.Client:
    # 무료 서버가 절전에서 깨어나는 시간을 감안해 넉넉히 기다린다
    return httpx.Client(base_url=base_url.rstrip("/"), timeout=120)


def report(ok: bool, text: str) -> bool:
    print(("[OK]   " if ok else "[주의] ") + text)
    return ok


def check(base_url: str, expect_demo: int) -> int:
    """점검 결과를 출력하고, 주의 항목 수를 돌려준다 (0 이면 시연 준비 완료)."""
    problems = 0
    with make_client(base_url) as c:
        t0 = time.perf_counter()
        r = c.get("/api/health")
        waited = time.perf_counter() - t0
        wake = f"{waited:.1f}초, 절전에서 깨어난 시간 포함"
        problems += not report(r.status_code == 200, f"서버 응답 {r.status_code} ({wake})")
        login(c, "agent")
        report(True, "담당자 계정(agent1) 로그인")
        t0 = time.perf_counter()
        items = c.get("/api/feedbacks").json()
        dt = time.perf_counter() - t0
        problems += not report(dt <= LIMIT_QUERY, f"목록 조회 {dt:.2f}초 (기준 {LIMIT_QUERY:g}초)")
        problems += not report(len(items) >= expect_demo, f"피드백 {len(items)}건 (기대 {expect_demo}건 이상)")
        analyzers = Counter((i["sentiment"] or {}).get("analyzer") or "미분석" for i in items)
        print(f"       분석 방식: {dict(analyzers)}")
        problems += not report(analyzers.get("RULE", 0) == 0 and analyzers.get("미분석", 0) == 0,
                               "모든 건이 AI(LLM)로 분석됨 (규칙 기반 대체나 미분석이 없어야 함)")
        urgent = sum(1 for i in items if "긴급" in (i.get("tags") or []))
        problems += not report(urgent >= 1, f"긴급 태그 {urgent}건 (시연에서 보여 줄 건이 있어야 함)")
        open_count = sum(1 for i in items if i["status"] == "PENDING")
        report(open_count == len(items), f"미처리 {open_count}건 / 전체 {len(items)}건 (시연 전에는 모두 미처리 권장)")
        login(c, "admin")
        report(True, "관리자 계정(admin1) 로그인")
        acc = c.get("/api/dashboard/accuracy").json()
        n = acc["sample_size"]
        problems += not report(n >= 30, f"정확도 화면 정답 표본 {n}건 (목표 30건 이상)")
        if n:
            print(f"       감정 일치율 {acc['sentiment_accuracy']:.1%}, 주제 일치율 {acc['topic_accuracy']:.1%}")
    print("\n점검 결과:", "시연 준비 완료" if problems == 0 else f"주의 {problems}건")
    return problems


def wait_batch(c: httpx.Client, batch: dict, timeout: float = 600) -> None:
    t0 = time.perf_counter()
    while True:
        s = c.get(f"/api/feedbacks/batches/{batch['batch_id']}").json()
        if s["analyzed_rows"] >= batch["saved_rows"]:
            return
        if time.perf_counter() - t0 > timeout:
            sys.exit("분석이 제한 시간 안에 끝나지 않았습니다.")
        time.sleep(1)


def gold(base_url: str, gold_path: Path, force: bool) -> None:
    with open(gold_path, encoding="utf-8-sig", newline="") as f:
        rows = [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]
    with make_client(base_url) as c:
        login(c, "admin")
        before = c.get("/api/dashboard/accuracy").json()["sample_size"]
        if before and not force:
            sys.exit(f"이미 정답 {before}건이 있습니다. 다시 올리려면 --force 를 붙이세요(중복 피드백이 생깁니다).")
        # 시연 화면에서 긴급 건이 되지 않도록 작성 시각을 지금으로 한다 (고객·등급 없음 → 미확인 등급)
        now = datetime.now()
        lines = ["customer_name,grade,source,written_at,content"]
        for i, r in enumerate(rows):
            at = (now - timedelta(minutes=len(rows) - i)).strftime("%Y-%m-%d %H:%M")
            lines.append(f',,REVIEW,{at},"{r["content"].replace(chr(34), chr(34) * 2)}"')
        data = "\n".join(lines).encode("utf-8")
        r = c.post("/api/feedbacks/upload", files={"file": ("gold_demo.csv", data, "text/csv")})
        if r.status_code != 202:
            sys.exit(f"업로드 실패 (HTTP {r.status_code}): {r.text[:200]}")
        batch = r.json()
        print(f"업로드: {batch['saved_rows']}건 저장, 오류 {batch['error_rows']}건. 분석을 기다립니다...")
        wait_batch(c, batch)
        saved = [i for i in c.get("/api/feedbacks").json() if i["batch_id"] == batch["batch_id"]]
        by_content = {i["content"].strip(): i["id"] for i in saved}
        done = missing = 0
        for r in rows:
            fid = by_content.get(r["content"])
            topic = r["gold_topics"].split(",")[0].split(";")[0].strip()
            if fid is None:
                missing += 1
                print(f"  [주의] {r['id']} 피드백을 찾지 못함")
                continue
            resp = c.put(f"/api/feedbacks/{fid}/gold-label", json={"label": r["gold_label"], "topic": topic})
            if resp.status_code == 204:
                done += 1
            else:
                missing += 1
                print(f"  [주의] {r['id']} 정답 등록 실패 (HTTP {resp.status_code})")
        acc = c.get("/api/dashboard/accuracy").json()
    print(f"정답 등록 {done}건, 실패 {missing}건")
    print(f"화면 기준: 표본 {acc['sample_size']}건, 감정 {acc['sentiment_accuracy']:.1%}, "
          f"주제 {acc['topic_accuracy']:.1%}")
    print("참고: 화면의 주제 일치는 정답 주제가 분석된 주제 목록에 들어 있으면 일치로 계산해,")
    print("      보고서(대표 주제 기준)보다 같거나 높을 수 있습니다.")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="시연 준비 도구")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("check", help="시연 전 상태 점검")
    p1.add_argument("--base-url", default=DEFAULT_URL)
    p1.add_argument("--expect-demo", type=int, default=20, help="최소 기대 피드백 건수")
    p2 = sub.add_parser("gold", help="정답 30건 업로드·등록")
    p2.add_argument("--base-url", default=DEFAULT_URL)
    p2.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    p2.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if args.cmd == "check":
        sys.exit(1 if check(args.base_url, args.expect_demo) else 0)
    gold(args.base_url, args.gold, args.force)


if __name__ == "__main__":
    main()

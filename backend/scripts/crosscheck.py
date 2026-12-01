r"""교차 라벨링 일치도 계산 (NFR-01 라벨 신뢰도). 민준형이 독립적으로 라벨링한 시트를 정답(gold_v1)과 비교한다.

사용 (backend 폴더):
  .venv\Scripts\python -m scripts.crosscheck --sheet ../data/eval/crosscheck_sheet_minjun_done.csv
시트 id(X01~)와 정답 id(G..)의 대응은 crosscheck_map.csv 에 있다. 표본이 10건 안팎이라 kappa 는 참고 수치다.
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from scripts.evaluate_accuracy import check_labels, cohen_kappa, read_csv, split_topics

EVAL = Path(__file__).resolve().parents[2] / "data" / "eval"


def build_pairs(sheet: list[dict[str, str]], mapping: list[dict[str, str]],
                gold: list[dict[str, str]]) -> list[dict[str, str]]:
    """시트 한 행마다 (정답 라벨, 민준형 라벨)을 한 줄로 묶는다."""
    gold_by_id = {g["id"]: g for g in gold}
    gid = {m["sheet_id"]: m for m in mapping}
    rows = []
    for r in sheet:
        m = gid[r["id"]]
        g = gold_by_id[m["gold_id"]]
        rows.append({
            "id": r["id"], "gold_id": m["gold_id"], "case_type": m["case_type"], "content": g["content"].strip(),
            "label_a": g["gold_label"], "intensity_a": g["gold_intensity"], "topics_a": g["gold_topics"],
            "label_b": r["gold_label"], "intensity_b": r["gold_intensity"], "topics_b": r["gold_topics"],
            "note_b": r.get("note", ""),
        })
    return rows


def summarize(rows: list[dict[str, str]]) -> dict:
    n = len(rows)
    a, b = [r["label_a"] for r in rows], [r["label_b"] for r in rows]
    label_same = sum(x == y for x, y in zip(a, b, strict=True))
    top_same = sum(split_topics(r["topics_a"])[0] == split_topics(r["topics_b"])[0] for r in rows)
    diffs = [abs(float(r["intensity_a"]) - float(r["intensity_b"])) for r in rows
             if r["label_a"] == r["label_b"] == "NEGATIVE" and r["intensity_a"] and r["intensity_b"]]
    return {"n": n, "label_same": label_same, "kappa": cohen_kappa(a, b), "top_same": top_same,
            "intensity_mae": sum(diffs) / len(diffs) if diffs else None, "intensity_n": len(diffs)}


def report(rows: list[dict[str, str]], res: dict) -> str:
    n = res["n"]
    verdict = "충족" if res["kappa"] >= 0.6 else "미달"
    lines = [
        "# 교차 라벨링 일치도 (NFR-01 라벨 신뢰도)", "",
        f"- 측정 시각: {datetime.now():%Y-%m-%d %H:%M}",
        f"- 표본: {n}건 (정답: 김한서, 교차 라벨: 민준형, 서로 독립 작성)",
        f"- 감정 일치: {res['label_same']}/{n} ({res['label_same'] / n:.0%}), Cohen's kappa **{res['kappa']:.2f}** "
        f"(목표 0.6 → {verdict}, 표본이 작아 참고 수치)",
        f"- 대표 주제 일치: {res['top_same']}/{n} ({res['top_same'] / n:.0%})",
    ]
    if res["intensity_mae"] is not None:
        lines.append(f"- 둘 다 NEGATIVE인 {res['intensity_n']}건의 강도 평균 차이: {res['intensity_mae']:.2f}")
    head = "| id | 정답 id | 유형 | 문장 | 정답(김한서) | 교차(민준형) | 민준형 메모 |"
    lines += ["", "## 갈린 문항", "", head, "|---|---|---|---|---|---|---|"]
    n_diff = 0
    for r in rows:
        ta, tb = split_topics(r["topics_a"])[0], split_topics(r["topics_b"])[0]
        if r["label_a"] != r["label_b"] or ta != tb:
            n_diff += 1
            lines.append(f"| {r['id']} | {r['gold_id']} | {r['case_type']} | {r['content']} | "
                         f"{r['label_a']}/{r['topics_a']} | {r['label_b']}/{r['topics_b']} | {r['note_b']} |")
    if not n_diff:
        lines.append("| (없음) | | | | | | |")
    lines += ["", "해석: 갈린 문항은 정답 오류가 아니라 가이드의 모호한 기준일 수 있다. 어느 쪽이 가이드와 맞는지 "
              "문장 근거로 정하고, 정답을 바꾸면 gold_v1.csv 의 note 에 이력을 남기고 재측정한다."]
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="교차 라벨링 일치도 계산")
    ap.add_argument("--sheet", type=Path, required=True, help="민준형이 채워 보낸 시트 CSV")
    ap.add_argument("--map", type=Path, default=EVAL / "crosscheck_map.csv")
    ap.add_argument("--gold", type=Path, default=EVAL / "gold_v1.csv")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    _, sheet = read_csv(args.sheet)
    _, mapping = read_csv(args.map)
    _, gold = read_csv(args.gold)
    rows = build_pairs(sheet, mapping, gold)
    problems = check_labels(rows, "_b")
    if problems:
        sys.exit("민준형 시트의 라벨 칸을 확인하세요:\n  " + "\n  ".join(p.replace("_b", "") for p in problems[:20]))
    text = report(rows, summarize(rows))
    print(text)
    out = args.out or EVAL / f"crosscheck_report_{datetime.now():%Y%m%d_%H%M}.md"
    out.write_text(text, encoding="utf-8")
    print(f"보고서 저장: {out}")


if __name__ == "__main__":
    main()

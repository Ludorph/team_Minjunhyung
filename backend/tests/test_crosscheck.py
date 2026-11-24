"""교차 라벨링 일치도 계산 로직 테스트 (파일 없이 순수 계산)."""
import pytest

from scripts.crosscheck import build_pairs, summarize


def test_build_pairs_and_summarize():
    gold = [
        {"id": "G01", "case_type": "mixed", "content": "문장1", "gold_label": "NEGATIVE",
         "gold_intensity": "0.5", "gold_topics": "배송;품질"},
        {"id": "G02", "case_type": "clear_positive", "content": "문장2", "gold_label": "POSITIVE",
         "gold_intensity": "", "gold_topics": "품질"},
    ]
    mapping = [{"sheet_id": "X01", "gold_id": "G02", "case_type": "clear_positive"},
               {"sheet_id": "X02", "gold_id": "G01", "case_type": "mixed"}]
    sheet = [{"id": "X01", "gold_label": "POSITIVE", "gold_intensity": "", "gold_topics": "품질", "note": ""},
             {"id": "X02", "gold_label": "NEGATIVE", "gold_intensity": "0.7", "gold_topics": "품질;배송",
              "note": "고민"}]
    rows = build_pairs(sheet, mapping, gold)
    assert rows[0]["gold_id"] == "G02" and rows[1]["label_a"] == "NEGATIVE"
    res = summarize(rows)
    assert res["n"] == 2 and res["label_same"] == 2 and res["top_same"] == 1  # 대표 주제: 배송 ≠ 품질
    assert res["kappa"] == pytest.approx(1.0)
    assert res["intensity_mae"] == pytest.approx(0.2) and res["intensity_n"] == 1

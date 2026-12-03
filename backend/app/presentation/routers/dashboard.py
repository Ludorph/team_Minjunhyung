"""대시보드(S02) / 분석 정확도(S07, 관리자 전용) API."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.business.services.dashboard_service import DashboardService
from app.business.services.report_service import ReportService
from app.persistence.models import SentimentLabel, User
from app.presentation.deps import get_current_user, get_db, require_admin
from app.presentation.schemas import AccuracyReport, DashboardSummary, KeywordCount, WeeklyReport

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def summary(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return DashboardService(db).summary()


@router.get("/keywords", response_model=list[KeywordCount])
def keywords(sentiment: str | None = Query(None, description="POSITIVE/NEUTRAL/NEGATIVE, 생략하면 전체"),
             limit: int = Query(10, ge=1, le=50),
             db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """EX-08 키워드 분석: 주제 키워드 사전 기준 등장 횟수 상위."""
    if sentiment and sentiment not in SentimentLabel.ALL:
        raise HTTPException(422, "sentiment 는 POSITIVE/NEUTRAL/NEGATIVE 중 하나여야 합니다")
    return DashboardService(db).keywords(sentiment, limit)


@router.get("/weekly-report", response_model=WeeklyReport)
def weekly_report(end: date | None = Query(None, description="마지막 날(YYYY-MM-DD), 생략하면 오늘"),
                  db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """EX-07 주간 리포트: end 를 마지막 날로 한 7일 집계와 이전 7일 비교."""
    return ReportService(db).weekly(end)


@router.get("/weekly-report.csv")
def weekly_report_csv(end: date | None = Query(None), db: Session = Depends(get_db),
                      _: User = Depends(get_current_user)):
    svc = ReportService(db)
    r = svc.weekly(end)
    name = f"weekly_report_{r['end']}.csv"
    return Response(svc.to_csv(r), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/accuracy", response_model=AccuracyReport)
def accuracy(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return DashboardService(db).accuracy()

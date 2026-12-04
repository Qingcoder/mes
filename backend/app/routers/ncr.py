"""不良处置（NCR）接口：列表、统计、建单与处置闭环。"""
from datetime import datetime
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from .. import auth, deps, models, schemas

router = APIRouter(
    prefix="/api/ncrs", tags=["不良处置"],
    dependencies=[Depends(auth.current_account)],
)

get_db = deps.get_db


def _require_manage(db: Session, account: models.Account) -> str:
    codes = {r.perm_code for r in db.query(models.RolePermission).filter_by(role_code=account.role).all()}
    if account.role != "admin" and "quality:manage" not in codes:
        raise HTTPException(403, "当前账号无不良处置权限")
    return account.username


def _wo_no(db: Session, wo_id: Any) -> str:
    if not wo_id:
        return ""
    wo = db.query(models.WorkOrder).filter(models.WorkOrder.id == wo_id).first()
    return wo.wo_no if wo else ""


def _out(db: Session, row: models.Ncr) -> Dict[str, Any]:
    return {
        "id": row.id,
        "ncr_no": row.ncr_no,
        "sn": row.sn,
        "wo_id": row.wo_id,
        "wo_no": _wo_no(db, row.wo_id),
        "station": row.station or "",
        "fail_code": row.fail_code or "",
        "status": row.status,
        "disposition": row.disposition or "",
        "note": row.note or "",
        "operator": row.operator or "",
        "reviewer": row.reviewer or "",
        "created_at": row.created_at.isoformat() if row.created_at else "",
        "closed_at": row.closed_at.isoformat() if row.closed_at else "",
    }


@router.get("")
def list_ncrs(
    status: str = "",
    keyword: str = "",
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    _require_manage(db, account)
    query = db.query(models.Ncr)
    if status and status != "all":
        query = query.filter(models.Ncr.status == status)
    key = (keyword or "").strip()
    if key:
        like = f"%{key}%"
        query = query.filter(
            models.Ncr.ncr_no.like(like) | models.Ncr.sn.like(like)
        )
    rows = query.order_by(models.Ncr.created_at.desc()).all()
    return [_out(db, row) for row in rows]


@router.get("/stats")
def ncr_stats(
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, int]:
    _require_manage(db, account)
    result = {key: 0 for key in ("open", "rework", "scrap", "closed")}
    for row in db.query(models.Ncr.status, func.count(models.Ncr.id)).group_by(models.Ncr.status).all():
        if row[0] in result:
            result[row[0]] = int(row[1])
    return result


@router.post("", status_code=201)
def create_ncr(
    body: schemas.NcrIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    actor = _require_manage(db, account)
    sn = (body.sn or "").strip().upper()
    if not sn:
        raise HTTPException(400, "SN 不能为空")
    if db.query(models.Ncr).filter(models.Ncr.sn == sn, models.Ncr.status.notin_(["closed", "scrap"])).first():
        raise HTTPException(400, "该 SN 已有未闭环的不良处置单")

    unit = db.query(models.Unit).filter(models.Unit.sn == sn).first()
    last_record = (
        db.query(models.StationRecord)
        .filter(models.StationRecord.unit_id == unit.id)
        .order_by(models.StationRecord.created_at.desc())
        .first()
        if unit else None
    )
    today = datetime.utcnow().strftime("%Y%m%d")
    prefix = f"NCR-{today}-"
    seq = db.query(models.Ncr).filter(models.Ncr.ncr_no.like(prefix + "%")).count() + 1
    row = models.Ncr(
        ncr_no=f"{prefix}{seq:03d}",
        sn=sn,
        wo_id=unit.wo_id if unit else None,
        station=(last_record.station if last_record else (unit.current_station if unit else "")) or "",
        fail_code=(last_record.fail_code if last_record else "") or "",
        status="open",
        note=body.note or "",
        operator=actor,
        reviewer="待分配",
        created_at=datetime.utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _out(db, row)


class NcrNoteIn(BaseModel):
    note: str = ""


class NcrBatchStatusIn(BaseModel):
    ids: List[int] = []
    sns: List[str] = []
    status: str
    note: str = ""


@router.post("/batch-status")
def batch_update_status(
    body: NcrBatchStatusIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """按处置单勾选或 SN 清单批量改状态。"""
    actor = _require_manage(db, account)
    status = (body.status or "").strip()
    if status not in ("open", "rework", "scrap", "closed"):
        raise HTTPException(400, "目标状态只能是待评审、返修中、已报废或已闭环")
    ids = [int(value) for value in body.ids if str(value).strip()]
    sns = [str(value).strip().upper() for value in body.sns if str(value).strip()]
    if not ids and not sns:
        raise HTTPException(400, "请选择处置单或导入 SN 清单")
    query = db.query(models.Ncr)
    clauses = []
    if ids:
        clauses.append(models.Ncr.id.in_(ids))
    if sns:
        clauses.append(models.Ncr.sn.in_(sns))
    rows = query.filter(or_(*clauses)).all() if len(clauses) > 1 else query.filter(clauses[0]).all()
    found_ids = {row.id for row in rows}
    missing = [value for value in ids if value not in found_ids]
    missing += [sn for sn in sns if sn not in {row.sn for row in rows}]
    for row in rows:
        row.status = status
        row.reviewer = actor
        if body.note:
            row.note = ((row.note or "") + "\n" + body.note).strip()
        if status == "closed":
            row.closed_at = datetime.utcnow()
        else:
            row.closed_at = None
    db.commit()
    return {"updated": len(rows), "missing": missing}


@router.put("/{ncr_id}/note")
def update_ncr_note(
    ncr_id: int,
    body: NcrNoteIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _require_manage(db, account)
    row = db.query(models.Ncr).filter(models.Ncr.id == ncr_id).first()
    if not row:
        raise HTTPException(404, "处置单不存在")
    row.note = body.note
    db.commit()
    db.refresh(row)
    return _out(db, row)


@router.post("/{ncr_id}/dispose")
def dispose_ncr(
    ncr_id: int,
    body: schemas.NcrDisposeIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    actor = _require_manage(db, account)
    row = db.query(models.Ncr).filter(models.Ncr.id == ncr_id).first()
    if not row:
        raise HTTPException(404, "处置单不存在")
    disposition = (body.disposition or "").strip()
    status_map = {"rework": "rework", "scrap": "scrap", "concession": "closed"}
    if disposition not in status_map:
        raise HTTPException(400, "处置方式只能是返修、报废或让步放行")
    row.disposition = disposition
    row.status = status_map[disposition]
    if body.note is not None:
        row.note = body.note
    row.reviewer = actor
    if disposition == "concession":
        row.closed_at = datetime.utcnow()
    db.commit()
    db.refresh(row)
    return _out(db, row)

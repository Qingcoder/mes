"""SN 批量标状态与批量改派：先预览、后执行、留痕、履历不删。"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional

from .. import auth, deps, models, permission_guard, personnel_store

get_db = deps.get_db

router = APIRouter(
    prefix="/api/sn-ops",
    tags=["SN 批量作业"],
    dependencies=[Depends(auth.current_account)],
)

MANUAL_MARKS = {"frozen": "质量冻结", "pending_review": "待判定", "concession": "让步接收", "rework_assign": "返工指定"}
EXCLUDE_STATES = {"packed"}


class MarkIn(BaseModel):
    sns: List[str]
    mark: str
    reason: str = ""


class BatchReassignIn(BaseModel):
    sns: List[str]
    newWoId: int
    station: str = ""
    reason: str = ""


def _require_manage(db, account: models.Account) -> str:
    codes = set(personnel_store.effective_permissions(db, account.username, account.role))
    if account.role != "admin" and "method:manage" not in codes and "wo:create" not in codes:
        raise HTTPException(403, "当前账号无批量处置权限")
    return account.username


@router.get("/list")
def list_units(
    state: str = "",
    wo_id: int = 0,
    station: str = "",
    keyword: str = "",
    limit: int = 100,
    account: models.Account = Depends(auth.current_account),
    db=Depends(get_db),
):
    _require_manage(db, account)
    query = db.query(models.Unit)
    if state:
        query = query.filter(models.Unit.state == state)
    if wo_id:
        query = query.filter(models.Unit.wo_id == wo_id)
    if station:
        query = query.filter(models.Unit.current_station == station)
    if keyword:
        query = query.filter(models.Unit.sn.like(f"%{keyword}%"))
    rows = query.order_by(models.Unit.id.desc()).limit(min(max(limit, 1), 500)).all()
    wo_map = {w.id: w.wo_no for w in db.query(models.WorkOrder).all()}
    return {"items": [{
        "id": u.id, "sn": u.sn, "state": u.state,
        "woId": u.wo_id, "woNo": wo_map.get(u.wo_id, ""),
        "station": u.current_station or "", "frozen": bool(u.frozen),
        "boxNo": u.box_no or "", "excluded": u.state in EXCLUDE_STATES,
    } for u in rows]}


@router.post("/mark")
def batch_mark(body: MarkIn, account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    actor = _require_manage(db, account)
    if body.mark not in MANUAL_MARKS:
        raise HTTPException(400, f"不支持的标注类型：{body.mark}")
    if not body.reason.strip():
        raise HTTPException(400, "标注原因不能为空")
    done, failed = [], []
    for sn in body.sns:
        unit = db.query(models.Unit).filter(models.Unit.sn == sn).first()
        if not unit:
            failed.append({"sn": sn, "reason": "SN 不存在"}); continue
        if unit.state in EXCLUDE_STATES:
            failed.append({"sn": sn, "reason": "已装箱 SN 不可标注"}); continue
        if body.mark == "frozen":
            unit.frozen = True
            unit.frozen_station = unit.current_station
        else:
            failed.append({"sn": sn, "reason": "该标注需对接 NCR/返工单，当前仅支持质量冻结"}); continue
        done.append(sn)
    db.commit()
    if done:
        permission_guard.write_audit(db, actor, "sn.batch.mark", ",".join(done[:20]), f"{MANUAL_MARKS[body.mark]}：{body.reason[:80]}", commit=True)
    return {"updated": len(done), "done": done, "failed": failed}


@router.post("/reassign")
def batch_reassign(body: BatchReassignIn, account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    actor = _require_manage(db, account)
    if not body.reason.strip():
        raise HTTPException(400, "改派原因不能为空")
    wo = db.query(models.WorkOrder).get(body.newWoId)
    if not wo:
        raise HTTPException(404, "目标工单不存在")
    if body.station and body.station not in (wo.stations or []):
        raise HTTPException(400, "接手站不在目标工单站点序列中")
    done, failed = [], []
    for sn in body.sns:
        unit = db.query(models.Unit).filter(models.Unit.sn == sn).first()
        if not unit:
            failed.append({"sn": sn, "reason": "SN 不存在"}); continue
        if unit.state in EXCLUDE_STATES:
            failed.append({"sn": sn, "reason": "已装箱 SN 不可改派"}); continue
        if unit.frozen:
            failed.append({"sn": sn, "reason": "SN 已冻结，需先解冻"}); continue
        old_wo = db.query(models.WorkOrder).get(unit.wo_id)
        unit.wo_id = wo.id
        if body.station:
            unit.current_station = body.station
        unit.state = "pending"
        done.append({"sn": sn, "from": old_wo.wo_no if old_wo else ""})
    db.commit()
    if done:
        permission_guard.write_audit(db, actor, "sn.batch.reassign", ",".join(x["sn"] for x in done[:20]), f"→{wo.wo_no}：{body.reason[:80]}", commit=True)
    return {"updated": len(done), "done": done, "failed": failed, "targetWo": wo.wo_no}

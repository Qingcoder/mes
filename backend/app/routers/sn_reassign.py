"""在制 SN 跨流程改派：切换工单/流程并保留原过站履历。"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .. import auth, deps, models, permission_guard, personnel_store

get_db = deps.get_db

router = APIRouter(
    prefix="/api/sn",
    tags=["SN 改派"],
    dependencies=[Depends(auth.current_account)],
)


class ReassignIn(BaseModel):
    sn: str
    newWoId: int
    station: str = ""
    reason: str = ""


def _require_manage(db, account: models.Account) -> str:
    codes = set(personnel_store.effective_permissions(db, account.username, account.role))
    if account.role != "admin" and "method:manage" not in codes and "wo:create" not in codes:
        raise HTTPException(403, "当前账号无改派权限")
    return account.username


@router.post("/reassign")
def reassign(body: ReassignIn, account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    actor = _require_manage(db, account)
    unit = db.query(models.Unit).filter(models.Unit.sn == body.sn.strip()).first()
    if not unit:
        raise HTTPException(404, "SN 不存在")
    new_wo = db.query(models.WorkOrder).get(body.newWoId)
    if not new_wo:
        raise HTTPException(404, "目标工单不存在")
    old_wo = db.query(models.WorkOrder).get(unit.wo_id)
    if not body.reason.strip():
        raise HTTPException(400, "改派原因不能为空")
    if body.station and body.station not in (new_wo.stations or []):
        raise HTTPException(400, "接手站不在目标工单站点序列中")

    before = {
        "wo": old_wo.wo_no if old_wo else "",
        "woId": unit.wo_id,
        "flow": old_wo.stations if old_wo else [],
        "station": unit.current_station,
        "state": unit.state,
    }
    unit.wo_id = new_wo.id
    if body.station:
        unit.current_station = body.station
    unit.state = "pending"
    db.commit()

    after = {
        "wo": new_wo.wo_no,
        "woId": new_wo.id,
        "flow": new_wo.stations or [],
        "station": unit.current_station,
        "state": unit.state,
    }
    permission_guard.write_audit(
        db, actor, "sn.reassign", body.sn.strip(),
        f"{before['wo']}→{after['wo']} · {body.reason.strip()[:80]}",
        commit=True,
    )
    return {"ok": True, "sn": unit.sn, "before": before, "after": after}

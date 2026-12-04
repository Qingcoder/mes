"""站点删除规则：区分业务引用（阻断）与配置挂靠（不阻断）。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .. import auth, deps, models, permission_guard, personnel_store, process_design_store, relation_store

get_db = deps.get_db

router = APIRouter(
    prefix="/api/stations",
    tags=["站点删除"],
    dependencies=[Depends(auth.current_account)],
)


class DeleteIn(BaseModel):
    reason: str = ""


def _require_manage(db, account: models.Account) -> str:
    codes = set(personnel_store.effective_permissions(db, account.username, account.role))
    if account.role != "admin" and "method:manage" not in codes:
        raise HTTPException(403, "当前账号无工艺管理权限")
    return account.username


def _find_station(config, code):
    for s in config.get("stations", []):
        if str(s.get("code") or "").upper() == code.upper():
            return s
    return None


def _references(db, code):
    """业务引用：工单路线 / 在制 SN / 过站履历 / 未闭环 NCR。配置挂靠不计入阻断。"""
    active_wos = [wo.wo_no for wo in db.query(models.WorkOrder).all()
                  if wo.status not in ("finished", "closed") and code in (wo.stations or [])]
    units = db.query(models.Unit).filter(models.Unit.current_station == code).count()
    records = db.query(models.StationRecord).filter(models.StationRecord.station == code).count()
    ncrs = db.query(models.Ncr).filter(models.Ncr.station == code, models.Ncr.status != "closed").count()
    return {"activeWorkOrders": active_wos, "units": units, "records": records, "openNcrs": ncrs}


@router.get("/{code}/delete-check")
def delete_check(code: str, account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    _require_manage(db, account)
    config = process_design_store.load_config()
    station = _find_station(config, code)
    if not station:
        raise HTTPException(404, "站点不存在")
    refs = _references(db, code.upper())
    return {
        "station": {"code": station.get("code"), "name": station.get("name") or "", "enabled": station.get("enabled", True)},
        "references": refs,
        "canHardDelete": not refs["activeWorkOrders"] and not refs["units"] and not refs["records"] and not refs["openNcrs"],
        "canArchive": bool(refs["records"] or refs["openNcrs"]),
        "configRelations": {
            "products": station.get("relatedProducts") or [],
            "equipment": station.get("relatedEquipment") or [],
            "persons": station.get("relatedPersons") or [],
        },
    }


@router.delete("/{code}")
def delete_station(code: str, body: DeleteIn = DeleteIn(), account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    actor = _require_manage(db, account)
    config = process_design_store.load_config()
    station = _find_station(config, code)
    if not station:
        raise HTTPException(404, "站点不存在")
    refs = _references(db, code.upper())
    if refs["activeWorkOrders"] or refs["units"] or refs["openNcrs"]:
        raise HTTPException(409, {
            "message": "站点存在业务引用，不能硬删",
            "references": refs,
        })
    if refs["records"]:
        # 有历史履历：停用归档，不物理删除
        station["enabled"] = False
        process_design_store.save_config(config, db, actor)
        permission_guard.write_audit(db, actor, "station.archive", code.upper(), body.reason or "有历史履历，停用归档", commit=True)
        return {"ok": True, "mode": "archive", "code": code.upper(), "reason": "已有过站履历，已停用归档"}
    # 无引用：硬删 + 级联解除配置挂靠
    config["stations"] = [s for s in config.get("stations", []) if str(s.get("code") or "").upper() != code.upper()]
    process_design_store.save_config(config, db, actor)
    try:
        relation_store.remove_source("station", code.upper())
    except Exception:
        pass
    permission_guard.write_audit(db, actor, "station.delete", code.upper(), body.reason or "无引用，硬删", commit=True)
    return {"ok": True, "mode": "delete", "code": code.upper()}


@router.post("/{code}/enable")
def set_enabled(code: str, enabled: bool, account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    actor = _require_manage(db, account)
    config = process_design_store.load_config()
    station = _find_station(config, code)
    if not station:
        raise HTTPException(404, "站点不存在")
    station["enabled"] = enabled
    process_design_store.save_config(config, db, actor)
    permission_guard.write_audit(db, actor, "station.enable" if enabled else "station.disable", code.upper(), "", commit=True)
    return {"ok": True, "code": code.upper(), "enabled": enabled}

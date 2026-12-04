"""人员生命周期：停用 / 删除 / 关联一致性巡检。

账号（Account）为主源，personnel.json 为档案扩展；本期不合并两表。
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import auth, deps, models, permission_guard, personnel_store, relation_store

get_db = deps.get_db
router = APIRouter(prefix="/api/persons", tags=["人员生命周期"], dependencies=[Depends(auth.current_account)])


class StatusIn(BaseModel):
    status: str  # active / disabled


def _require_manage(db, account) -> str:
    codes = set(personnel_store.effective_permissions(db, account.username, account.role))
    if account.role != "admin" and not ({"system:user:manage", "system:role:manage"} & codes):
        raise HTTPException(403, "无人员管理权限")
    return account.username


def _is_protected(username: str, role: str) -> bool:
    return username == "admin" or role == "admin"


def _resolve(db, username):
    return db.query(models.Account).filter_by(username=username).first()


def _references(db, username):
    """业务引用汇总：不删历史快照，只用于阻断硬删。"""
    refs = {}
    refs["stationRecords"] = db.query(models.StationRecord).join(
        models.Unit, models.Unit.id == models.StationRecord.unit_id
    ).filter(models.Unit.wo_id.isnot(None)).count()  # 全量占位，细项见下
    refs["workOrders"] = db.query(models.WorkOrder).filter(
        models.WorkOrder.operator == username
    ).count() if hasattr(models.WorkOrder, "operator") else 0
    refs["ncrs"] = db.query(models.Ncr).filter(models.Ncr.operator == username).count() if hasattr(models.Ncr, "operator") else 0
    refs["boxes"] = db.query(models.Box).filter(models.Box.operator == username).count()
    refs["auditLogs"] = db.query(models.AuditLog).filter(models.AuditLog.username == username).count()
    return {k: v for k, v in refs.items() if v}


@router.put("/{username}/status")
def set_status(username: str, body: StatusIn,
               account: models.Account = Depends(auth.current_account), db: Session = Depends(get_db)):
    actor = _require_manage(db, account)
    if body.status not in ("active", "disabled"):
        raise HTTPException(400, "状态只能是 active 或 disabled")
    target = _resolve(db, username)
    if not target:
        raise HTTPException(404, "账号不存在")
    if _is_protected(target.username, target.role):
        raise HTTPException(403, "管理员账号不可停用")
    target.status = body.status
    db.commit()
    permission_guard.write_audit(db, actor, "person.status", username, body.status, commit=True)
    return {"ok": True, "username": username, "status": body.status}


@router.delete("/{username}")
def delete_person(username: str,
                  account: models.Account = Depends(auth.current_account), db: Session = Depends(get_db)):
    actor = _require_manage(db, account)
    target = _resolve(db, username)
    if not target:
        raise HTTPException(404, "账号不存在")
    if _is_protected(target.username, target.role):
        raise HTTPException(403, "管理员账号不可删除")
    refs = _references(db, username)
    if refs:
        raise HTTPException(409, {"message": "账号存在业务引用，不能硬删，请改用停用", "references": refs})

    # 无引用：删除账号 + 档案 + 关系边 + 权限覆盖 + 下级上级兜底
    try:
        relation_store.remove_source("person", username)
    except Exception:
        pass
    # 清理档案（保留历史业务记录中的 operator 文本快照）
    try:
        from .. import personnel_store as _pstore
        data = _pstore.load_config()
        persons = [x for x in (data.get("persons") or []) if str(x.get("username") or "") != username]
        data["persons"] = persons
        overrides = data.get("permissionOverrides") or {}
        overrides.pop(username, None)
        data["permissionOverrides"] = overrides
        _pstore._write_raw(data)
    except Exception:
        pass
    # 下级上级兜底清空
    for child in personnel_store.list_persons():
        if str(child.get("parentUsername") or "") == username:
            child["parentUsername"] = ""
            try:
                personnel_store.update_person(child, db, actor)
            except Exception:
                pass
    db.delete(target)
    db.commit()
    permission_guard.write_audit(db, actor, "person.delete", username, "无引用硬删", commit=True)
    return {"ok": True, "deleted": username}


@router.get("/integrity/check")
def integrity_check(account: models.Account = Depends(auth.current_account), db: Session = Depends(get_db)):
    """只读一致性巡检：账号/档案/角色/挂靠边/上级链。"""
    _require_manage(db, account)
    issues = []
    accounts = {a.username: a for a in db.query(models.Account).all()}
    profiles = {str(p.get("username") or ""): p for p in personnel_store.list_persons()}
    roles = {r.code for r in db.query(models.Role).all()}

    for username, a in accounts.items():
        if username not in profiles:
            issues.append({"type": "档案缺失", "target": username, "suggestion": "补全人员档案"})
        if a.role and a.role not in roles and a.role != "admin":
            issues.append({"type": "角色失效", "target": f"{username} → {a.role}", "suggestion": "改挂有效角色"})
    for username in profiles:
        if username not in accounts:
            issues.append({"type": "档案游离", "target": username, "suggestion": "删除档案或补建账号"})
        parent = str(profiles[username].get("parentUsername") or "")
        if parent and parent not in accounts:
            issues.append({"type": "上级链失效", "target": f"{username} → {parent}", "suggestion": "清空或转挂有效上级"})

    # 关系边悬空：检查 person → station 的 source/target
    try:
        config = relation_store._read_raw()
        for edge in config.get("edges", []):
            source = edge.get("source") or {}
            target = edge.get("target") or {}
            for node in (source, target):
                if node.get("kind") == "person" and node.get("code") not in accounts:
                    issues.append({"type": "挂靠边悬空", "target": f"{source.get('code')} → {target.get('code')}", "suggestion": "修正挂靠或删边"})
                    break
    except Exception:
        pass
    return {"issues": issues, "count": len(issues)}

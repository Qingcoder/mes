"""变更追溯：从审计日志聚合配置变更历史。"""
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import auth, deps, models, personnel_store

get_db = deps.get_db

router = APIRouter(
    prefix="/api/change-trace",
    tags=["变更追溯"],
    dependencies=[Depends(auth.current_account)],
)

ACTION_LABELS = {
    "process.design.save": "流程站点保存",
    "product.create": "产品新建",
    "product.rename": "产品编辑",
    "product.sn.import": "SN 导入",
    "relation.bind": "关联绑定",
    "relation.unbind": "关联解绑",
    "wo.flow.change": "工单流程变更",
    "flow.template.save": "流程模板保存",
    "flow.template.version": "模板新版本",
}


def _require_view(db: Session, account: models.Account) -> None:
    codes = set(personnel_store.effective_permissions(db, account.username, account.role))
    if account.role != "admin" and "method:manage" not in codes and "wo:view" not in codes:
        from fastapi import HTTPException
        raise HTTPException(403, "当前账号无变更追溯权限")


@router.get("")
def list_changes(
    action: str = "",
    target: str = "",
    operator: str = "",
    days: int = 30,
    limit: int = 100,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
):
    _require_view(db, account)
    query = db.query(models.AuditLog)
    since = datetime.utcnow() - timedelta(days=max(1, min(days, 365)))
    query = query.filter(models.AuditLog.ts >= since)
    if action:
        query = query.filter(models.AuditLog.action.like(f"%{action}%"))
    if target:
        query = query.filter(models.AuditLog.target.like(f"%{target}%"))
    if operator:
        query = query.filter(models.AuditLog.username.like(f"%{operator}%"))
    rows = query.order_by(models.AuditLog.ts.desc()).limit(min(max(limit, 1), 500)).all()
    items = []
    for row in rows:
        detail = str(row.detail or "")
        items.append({
            "id": row.id,
            "action": row.action,
            "actionLabel": ACTION_LABELS.get(row.action, row.action),
            "target": row.target or "",
            "operator": row.username or "",
            "ts": row.ts.isoformat() if isinstance(row.ts, datetime) else str(row.ts),
            "detail": detail[:300],
            "version": detail.split("V")[-1][:8] if "V" in detail else "",
        })
    return {"items": items, "total": len(items)}

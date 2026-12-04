"""流程模板管理：可复用工艺路线的读写接口。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, List

from .. import auth, deps, flow_template_store, models, permission_guard, personnel_store

get_db = deps.get_db

router = APIRouter(
    prefix="/api/flow-templates",
    tags=["流程模板"],
    dependencies=[Depends(auth.current_account)],
)


class TemplateIn(BaseModel):
    id: str = ""
    name: str = ""
    family: str = ""
    enabled: bool = True
    source: str = ""
    stations: List[Any] = []
    failCodes: List[Any] = []
    params: List[Any] = []
    relatedEquipment: List[Any] = []
    relatedPersons: List[Any] = []


def _require_manage(db, account: models.Account) -> str:
    codes = set(personnel_store.effective_permissions(db, account.username, account.role))
    if account.role != "admin" and "method:manage" not in codes:
        raise HTTPException(403, "当前账号无工艺管理权限")
    return account.username


@router.get("")
def list_templates(account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    _require_manage(db, account)
    return {"items": flow_template_store.list_templates()}


@router.post("", status_code=201)
def save_template(body: TemplateIn, account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    actor = _require_manage(db, account)
    try:
        row = flow_template_store.save_template(body.model_dump(), actor)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    permission_guard.write_audit(db, actor, "flow.template.save", row["id"], row["name"], commit=True)
    return row


@router.post("/{tpl_id}/new-version", status_code=201)
def new_version(tpl_id: str, account: models.Account = Depends(auth.current_account), db=Depends(get_db)):
    actor = _require_manage(db, account)
    try:
        row = flow_template_store.save_as_new_version(tpl_id, actor)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    permission_guard.write_audit(db, actor, "flow.template.version", row["id"], f"V{row['version']}", commit=True)
    return row

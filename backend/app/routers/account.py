"""当前登录账号的个人资料与密码维护。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import auth, deps, models, personnel_store, permission_guard, relation_store, process_design_store

get_db = deps.get_db

router = APIRouter(
    prefix="/api/account", tags=["当前账号"],
    dependencies=[Depends(auth.current_account)],
)


class ProfileIn(BaseModel):
    name: str = ""
    avatar: str = ""


class PasswordIn(BaseModel):
    currentPassword: str = ""
    newPassword: str = ""


def _profile(account: models.Account) -> dict:
    return {
        "username": account.username,
        "name": account.name or account.username,
        "role": account.role or "",
        "avatar": account.avatar or "",
    }


@router.get("/scope")
def account_scope(
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
):
    """当前账号可操作的站点与产品：来自人员关系边与在制工单，用于手机端切换上下文。"""
    from .. import product_profiles_store

    username = account.username
    configured = process_design_store.load_config()

    # 超管 / 管理角色例外：直接返回全部启用站点，不走人员挂靠边交集，也不 fallback 到他人挂靠。
    # 普通操作员：relatedStations ∩ 在制工单站点 ∩ 启用站点。
    role = str(account.role or "").strip()
    is_manager = role == "admin" or str(role).upper() in {
        "RB-063", "RB-004", "SUPERVISOR", "QUALITY", "MANAGER",
    } or "manage" in str(role).lower()
    person_rel = relation_store.relations_for("person", username, db)
    stations = []
    allowed = set()
    if not is_manager:
        # 普通操作员严格按人员挂靠边 ∩ 启用站点；不把在制工单站点补进可见集合。
        for item in person_rel.get("relatedStations", []) or []:
            allowed.add(str(item.get("code") or "").upper())

    for station in configured.get("stations", []):
        code = str(station.get("code") or "").upper()
        if station.get("enabled") is False:
            continue  # 只排除停用站，repair/warehouse 对超管保留可见
        if not code or (not is_manager and code not in allowed):
            continue
        pending = sum(
            1 for unit in db.query(models.Unit).all()
            if unit.current_station == station.get("code") and unit.state in ("pending", "passed", "rework")
        )
        stations.append({
            "code": station.get("code"),
            "name": station.get("name") or code,
            "type": station.get("type") or "",
            "todoCount": pending,
        })

    # 产品：账号关联 + 在制工单产品
    products = []
    product_codes = set()
    for item in person_rel.get("relatedProducts", []) or []:
        product_codes.add(str(item.get("code") or "").upper())
    for row in db.query(models.WorkOrder).filter(models.WorkOrder.status.in_(["released", "running"])).all():
        if row.product:
            product_codes.add(str(row.product).strip().upper())
    profile_by_key = {}
    for profile in product_profiles_store.list_profiles():
        profile_by_key[str(profile.get("code") or "").upper()] = profile
        profile_by_key[str(profile.get("name") or "").strip().upper()] = profile
    # 超管 / 管理角色：站点已全量放行，产品也必须全量，否则手机端“选产品”为空、进不了作业。
    if is_manager:
        for profile in product_profiles_store.list_profiles():
            code = str(profile.get("code") or "").strip().upper()
            if code:
                product_codes.add(code)
    for key in sorted(product_codes):
        if not key:
            continue
        profile = profile_by_key.get(key) or {}
        products.append({
            "code": profile.get("code") or key,
            "name": profile.get("name") or key,
            "todoCount": sum(
                1 for wo in db.query(models.WorkOrder).filter(models.WorkOrder.status.in_(["released", "running"])).all()
                if str(wo.product or "").strip().upper() == key
            ),
        })
    work_order_scope = []
    for row in db.query(models.WorkOrder).filter(models.WorkOrder.status.in_(["released", "running"])).all():
        for code in (row.stations or []):
            work_order_scope.append({"station": str(code), "product": str(row.product or "")})
    return {"stations": stations, "products": products, "workOrders": work_order_scope}


@router.get("/profile")
def profile(account: models.Account = Depends(auth.current_account)):
    return _profile(account)


@router.put("/profile")
def update_profile(
    body: ProfileIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
):
    actor = account.username
    target = db.query(models.Account).filter_by(username=actor).first()
    if not target:
        raise HTTPException(404, "当前账号不存在")
    name = str(body.name or target.name or actor).strip()
    avatar = str(body.avatar or "").strip()
    if not name:
        raise HTTPException(400, "姓名不能为空")
    if len(name) > 64:
        raise HTTPException(400, "姓名不能超过 64 字符")
    if len(avatar) > 4:
        raise HTTPException(400, "头像标识不能超过 4 字符")
    target.name = name
    target.avatar = avatar
    db.commit()
    personnel_store.sync_name(actor, name, actor)
    permission_guard.write_audit(db, actor, "account.profile.update", actor, name, commit=True)
    return _profile(target)


@router.post("/password")
def change_password(
    body: PasswordIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
):
    actor = account.username
    target = db.query(models.Account).filter_by(username=actor).first()
    if not target:
        raise HTTPException(404, "当前账号不存在")
    current = str(body.currentPassword or "")
    new = str(body.newPassword or "").strip()
    if not auth.verify_password(current, target.password or ""):
        raise HTTPException(400, "当前密码不正确")
    if len(new) < 6:
        raise HTTPException(400, "新密码至少 6 位")
    if auth.verify_password(new, target.password or ""):
        raise HTTPException(400, "新密码不能与当前密码相同")
    target.password = auth.hash_password(new)
    db.commit()
    permission_guard.write_audit(db, actor, "account.password.change", actor, "", commit=True)
    return {"ok": True, "message": "密码已修改，下次登录请使用新密码"}

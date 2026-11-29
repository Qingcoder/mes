"""首站收货建档接口：脱离计划工单的新件建档、已有件复核、旧标换标与首检判定。"""
from datetime import datetime
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import auth, deps, models, process_design_store, product_profiles_store, sn_replace
from ..permission_guard import write_audit

router = APIRouter(
    prefix="/api/first-station", tags=["首站收货建档"],
    dependencies=[Depends(auth.current_account)],
)

get_db = deps.get_db
FIRST_STATION = "OP10"


class SnIn(BaseModel):
    sn: str


class CreateIn(BaseModel):
    sn: str
    productCode: str = ""
    batch: str = ""
    remark: str = ""


class BatchCreateIn(BaseModel):
    productCode: str = ""
    batch: str = ""
    sns: List[str] = []


class ReplaceIn(BaseModel):
    oldSn: str
    newSn: str
    reason: str = ""
    remark: str = ""


class JudgeIn(BaseModel):
    sn: str
    result: str
    failCode: str = ""
    remark: str = ""


def _require_station(db: Session, account: models.Account) -> str:
    codes = {r.perm_code for r in db.query(models.RolePermission).filter_by(role_code=account.role).all()}
    if account.role != "admin" and "station:op" not in codes:
        raise HTTPException(403, "当前账号无过站作业权限")
    return account.username


def _main_flow() -> List[Dict[str, str]]:
    config = process_design_store.load_config()
    main_group = next((g for g in config.get("groups", []) if g.get("id") == "grp_main_flow"), {})
    rows = [
        row for row in config.get("stations", [])
        if row.get("enabled", True) and (not main_group or row.get("groupId") == main_group.get("id"))
    ]
    rows.sort(key=lambda row: int(row.get("order") or 0))
    flow = [
        {"code": str(row.get("code") or ""), "name": str(row.get("name") or row.get("code") or "")}
        for row in rows if row.get("code")
    ]
    return flow or [{"code": "OP10", "name": "夹爪测试"}, {"code": "OP20", "name": "外参标定"}]


def _product_name(product_code: str) -> str:
    for row in product_profiles_store.list_profiles():
        if str(row.get("code") or "") == product_code:
            return str(row.get("name") or product_code)
    return product_code or "未指定产品"


def _suggest_product(sn: str) -> str:
    """SN 前缀规则暂不启用，型号统一由现场选择。"""
    return ""


def _receiving_wo(db: Session, product_code: str, batch: str) -> models.WorkOrder:
    safe_batch = (batch or "未分批").strip()[:32]
    wo_no = f"RCV-{product_code or 'GEN'}-{safe_batch}".upper()[:64]
    wo = db.query(models.WorkOrder).filter(models.WorkOrder.wo_no == wo_no).first()
    if wo:
        return wo
    wo = models.WorkOrder(
        wo_no=wo_no,
        product=_product_name(product_code),
        batch=batch or "未分批",
        plan_qty=0,
        location="戴盟公司",
        stations=[item["code"] for item in _main_flow()],
        flows=[{"key": "receiving", "name": "首站收货建档", "stations": [item["code"] for item in _main_flow()]}],
        pack_qty=1,
        status="running",
        rev=0,
        created_at=datetime.utcnow(),
    )
    db.add(wo)
    db.flush()
    return wo


def _wo_info(db: Session, wo_id: Any) -> Dict[str, Any]:
    wo = db.get(models.WorkOrder, wo_id) if wo_id else None
    if not wo:
        return {"wo_no": "", "product": "", "batch": ""}
    return {"wo_no": wo.wo_no, "product": wo.product or "", "batch": wo.batch or ""}


def _unit_out(db: Session, unit: models.Unit) -> Dict[str, Any]:
    info = _wo_info(db, unit.wo_id)
    state_map = {
        "pending": "待过站", "passed": "已通过", "station_done": "已通过",
        "completed": "已完工", "failed": "不良", "fail": "不良",
        "rework": "维修中", "hold": "待处理", "packed": "已装箱",
    }
    return {
        "sn": unit.sn,
        "state": unit.state,
        "stateText": state_map.get(unit.state, unit.state or "待测试"),
        "station": unit.current_station or FIRST_STATION,
        "originSn": unit.origin_sn or unit.sn,
        "replacedCount": int(unit.replaced_count or 0),
        "product": info["product"],
        "productCode": "",
        "batch": info["batch"],
        "woNo": info["wo_no"],
        "createdAt": unit.created_at.isoformat() if unit.created_at else "",
        "history": sn_replace.unit_history(db, unit),
    }


@router.get("/context")
def context(
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _require_station(db, account)
    products = [
        {"code": str(row.get("code") or ""), "name": str(row.get("name") or "")}
        for row in product_profiles_store.list_profiles() if row.get("code")
    ]
    repair_rows = [
        row for row in process_design_store.load_config().get("stations", [])
        if row.get("type") == "repair" and row.get("enabled", True)
    ]
    wo = db.query(models.WorkOrder).filter(
        models.WorkOrder.status.in_(["released", "running"])
    ).order_by(models.WorkOrder.id.desc()).first()
    return {
        "operator": account.username,
        "operator_name": account.name or account.username,
        "wo": {
            "wo_no": wo.wo_no if wo else "",
            "product": wo.product if wo else "",
            "batch": wo.batch if wo else "",
        },
        "flow": _main_flow(),
        "products": products,
        "repair": {"code": str(repair_rows[0].get("code") or "R100"), "name": str(repair_rows[0].get("name") or "维修站")} if repair_rows else {"code": "R100", "name": "维修站"},
        "stats": {
            "received": db.query(models.Unit).filter(models.Unit.current_station == FIRST_STATION).count(),
            "pending": db.query(models.Unit).filter(models.Unit.current_station == FIRST_STATION, models.Unit.state == "pending").count(),
        },
    }


@router.post("/resolve")
def resolve_sn(
    body: SnIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _require_station(db, account)
    sn = sn_replace.normalize_sn(body.sn)
    if not sn_replace.valid_sn(sn):
        raise HTTPException(400, "序列号格式不正确：应为 16 位大写字母或数字")
    unit = sn_replace.find_unit_by_sn(db, sn)
    if unit:
        if unit.sn != sn:
            return {"branch": "replace", "unit": _unit_out(db, unit), "oldSn": sn}
        return {"branch": "existing", "unit": _unit_out(db, unit)}
    return {"branch": "new", "sn": sn, "suggestedProduct": _suggest_product(sn)}


@router.post("/create", status_code=201)
def create_unit(
    body: CreateIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    actor = _require_station(db, account)
    sn = sn_replace.normalize_sn(body.sn)
    if not sn_replace.valid_sn(sn):
        raise HTTPException(400, "序列号格式不正确：应为 16 位大写字母或数字")
    if db.query(models.Unit).filter(models.Unit.sn == sn).first():
        raise HTTPException(400, "该序列号已建档")
    product_code = str(body.productCode or "").strip()
    if not product_code:
        raise HTTPException(400, "请选择产品型号")
    wo = _receiving_wo(db, product_code, str(body.batch or "").strip())
    unit = models.Unit(
        sn=sn, wo_id=wo.id, current_station=FIRST_STATION, state="pending",
        origin_sn=sn, replaced_count=0, created_at=datetime.utcnow(),
    )
    db.add(unit)
    db.flush()
    db.add(models.StationRecord(
        unit_id=unit.id, station=FIRST_STATION, result="receive",
        remark=str(body.remark or "").strip()[:256], operator=actor, source_type="scan",
    ))
    write_audit(db, actor, "first_station.create", sn, f"product={product_code}; batch={wo.batch}", commit=False)
    db.commit()
    db.refresh(unit)
    return _unit_out(db, unit)


@router.post("/batch-create")
def batch_create(
    body: BatchCreateIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    actor = _require_station(db, account)
    product_code = str(body.productCode or "").strip()
    if not product_code:
        raise HTTPException(400, "请选择产品型号")
    results: List[Dict[str, Any]] = []
    seen = set()
    created = 0
    for raw in body.sns:
        sn = sn_replace.normalize_sn(raw)
        if not sn_replace.valid_sn(sn):
            results.append({"sn": sn or str(raw), "status": "格式无效"})
            continue
        if sn in seen:
            results.append({"sn": sn, "status": "清单内重复"})
            continue
        seen.add(sn)
        if db.query(models.Unit).filter(models.Unit.sn == sn).first() or sn_replace.find_unit_by_sn(db, sn):
            results.append({"sn": sn, "status": "与在制重复"})
            continue
        wo = _receiving_wo(db, product_code, str(body.batch or "").strip())
        unit = models.Unit(sn=sn, wo_id=wo.id, current_station=FIRST_STATION, state="pending", origin_sn=sn, created_at=datetime.utcnow())
        db.add(unit)
        db.flush()
        db.add(models.StationRecord(unit_id=unit.id, station=FIRST_STATION, result="receive", operator=actor, source_type="import"))
        results.append({"sn": sn, "status": "有效"})
        created += 1
    write_audit(db, actor, "first_station.batch_create", product_code, f"created={created}", commit=False)
    db.commit()
    return {"created": created, "rows": results}


@router.post("/replace", status_code=201)
def replace_sn(
    body: ReplaceIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    actor = _require_station(db, account)
    old_sn = sn_replace.normalize_sn(body.oldSn)
    new_sn = sn_replace.normalize_sn(body.newSn)
    if not sn_replace.valid_sn(new_sn):
        raise HTTPException(400, "新序列号需为 16 位大写字母或数字")
    if new_sn == old_sn:
        raise HTTPException(400, "新序列号不能与旧序列号相同")
    unit = sn_replace.find_unit_by_sn(db, old_sn)
    if not unit:
        raise HTTPException(404, "旧序列号不存在")
    if db.query(models.Unit).filter(models.Unit.sn == new_sn).first():
        raise HTTPException(400, "新序列号已被占用")
    if db.query(models.SnReplacement).filter((models.SnReplacement.new_sn == new_sn) | (models.SnReplacement.old_sn == new_sn)).first():
        raise HTTPException(400, "新序列号已在替换链中使用")
    previous = unit.sn
    unit.sn = new_sn
    unit.origin_sn = unit.origin_sn or previous
    unit.replaced_count = int(unit.replaced_count or 0) + 1
    unit.current_station = FIRST_STATION
    db.add(models.SnReplacement(
        unit_id=unit.id, wo_id=unit.wo_id, old_sn=previous, new_sn=new_sn,
        station=FIRST_STATION, reason=str(body.reason or "").strip()[:256], operator=actor,
    ))
    db.add(models.StationRecord(unit_id=unit.id, station=FIRST_STATION, result="replace", source_type="replace", operator=actor, remark=str(body.remark or "").strip()[:256]))
    write_audit(db, actor, "sn.replace", new_sn, f"old={previous}; reason={body.reason or ''}", commit=False)
    db.commit()
    db.refresh(unit)
    return _unit_out(db, unit)


@router.post("/judge")
def judge(
    body: JudgeIn,
    account: models.Account = Depends(auth.current_account),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    actor = _require_station(db, account)
    sn = sn_replace.normalize_sn(body.sn)
    unit = sn_replace.find_unit_by_sn(db, sn)
    if not unit:
        raise HTTPException(404, "序列号不存在")
    if unit.current_station != FIRST_STATION:
        raise HTTPException(400, "该件已通过本站，请到对应工序站操作")
    result = body.result
    if result not in ("pass", "fail"):
        raise HTTPException(400, "判定结果无效")
    fail_code = str(body.failCode or "").strip()
    if result == "fail" and not fail_code:
        raise HTTPException(400, "请选择不良代码")
    unit.state = "passed" if result == "pass" else "failed"
    if result == "pass":
        flow_codes = [item["code"] for item in _main_flow()]
        index = flow_codes.index(FIRST_STATION) if FIRST_STATION in flow_codes else 0
        unit.current_station = flow_codes[index + 1] if index + 1 < len(flow_codes) else flow_codes[-1]
    else:
        unit.current_station = "R100"
        unit.fail_code = fail_code
    db.add(models.StationRecord(
        unit_id=unit.id, station=FIRST_STATION, result=result, fail_code=fail_code or None,
        remark=str(body.remark or "").strip()[:256], operator=actor, source_type="station",
    ))
    if result == "fail":
        db.add(models.Ncr(
            ncr_no=f"NCR-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{unit.id:03d}",
            sn=unit.sn, wo_id=unit.wo_id, station=FIRST_STATION, fail_code=fail_code,
            status="open", note=str(body.remark or "").strip()[:256], operator=actor, reviewer="待分配",
            created_at=datetime.utcnow(),
        ))
    write_audit(db, actor, f"first_station.{result}", unit.sn, fail_code, commit=False)
    db.commit()
    db.refresh(unit)
    return _unit_out(db, unit)

"""戴盟 MES 生产管理平台 · 后端 API
启动：uvicorn app.main:app --reload --port 8007
接口文档：http://127.0.0.1:8007/docs
"""
import os
import re
import socket
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, event, func
from sqlalchemy.orm import sessionmaker, Session

from . import auth, deps, models, permission_registry, relation_store
from .permission_guard import write_audit
from .schemas import (
    LoginIn, LoginOut, AccountQrLoginIn, WOIn, SNImportIn, StationIn, PackIn, SnReplaceIn,
    WOLine, UnitLine, RecordLine, BoxLine,
)

# ---- 数据库：SQLite 起步，改这一个 URL 即可迁 PostgreSQL ----
DB_URL = os.getenv("MES_DB_URL", "sqlite:///./mes.db")
engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if "sqlite" in DB_URL else {})
if "sqlite" in DB_URL:
    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, conn_record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
models.Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with SessionLocal() as db:
        seed(db)
    yield


_CORS_ORIGINS = [item.strip() for item in os.getenv("MES_CORS_ORIGINS", "").split(",") if item.strip()]
app = FastAPI(title="戴盟 MES 生产管理平台 API", version="V1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS or ["*"], allow_credentials=bool(_CORS_ORIGINS),
    allow_methods=["*"], allow_headers=["*"],
)

from .routers import unified, roles, search, collection, access, custom_sites, domain_config, persons, module_skeleton, function_tree, process_design, defect_codes, product_profiles, environment, equipment, account, sn_library, quality_dashboard, ncr, first_station, flow_template, change_trace, sn_reassign, person_lifecycle, station_delete, sn_batch_ops  # noqa: E402  扩展路由需在主应用创建后注册
app.include_router(unified.router)
app.include_router(roles.router)
app.include_router(search.router)
app.include_router(collection.router)
app.include_router(access.router)
app.include_router(custom_sites.router)
app.include_router(domain_config.router)
app.include_router(persons.router)
app.include_router(module_skeleton.router)
app.include_router(function_tree.router)
app.include_router(process_design.router)
app.include_router(defect_codes.router)
app.include_router(product_profiles.router)
app.include_router(environment.router)
app.include_router(equipment.router)
app.include_router(account.router)
app.include_router(sn_library.router)
app.include_router(quality_dashboard.router)
app.include_router(ncr.router)
app.include_router(first_station.router)
app.include_router(flow_template.router)
app.include_router(change_trace.router)
app.include_router(sn_reassign.router)
app.include_router(person_lifecycle.router)
app.include_router(station_delete.router)
app.include_router(sn_batch_ops.router)


get_db = deps.get_db


# ---- RBAC：权限点目录与角色默认权限（新建角色自动继承，无需手工勾选）----
PERMISSIONS = [
    (p["code"], p["name"], p["module"])
    for p in permission_registry.permission_rows()
]

ROLE_PERMS = {
    "admin": [c for c, _, _ in PERMISSIONS],
}
# 新建自定义角色默认按一线作业岗授权，不含主管/查看/管理类权限。
DEFAULT_ROLE_PERMS = ["station:op", "rework:op", "pack:op"]

# 岗位权限包：新建角色可按需从模板起步，再由管理员微调。
ROLE_TEMPLATE_PERMS = {
    "作业岗": ["station:op", "rework:op", "pack:op"],
    "主管岗": ["dashboard:view", "wo:view", "wo:create", "sn:import", "query:view"],
    "质量岗": ["quality:manage", "query:view", "sn:freeze"],
    "管理岗": [
        "person:manage", "machine:manage", "material:manage", "method:manage",
        "environment:manage", "system:user:manage", "system:role:manage", "system:access:manage",
    ],
}


def _grant_perms(db: Session, role_code: str, perm_codes):
    """幂等补齐角色权限：只新增缺失项，不删除已有授权。"""
    existing = {r.perm_code for r in db.query(models.RolePermission).filter_by(role_code=role_code).all()}
    for pcode in perm_codes:
        if pcode not in existing:
            db.add(models.RolePermission(role_code=role_code, perm_code=pcode))


def ensure_default_permissions(db: Session):
    """幂等补齐权限点、admin 角色与管理员权限；保留已创建的自定义角色。"""
    known = {p.code for p in db.query(models.Permission).all()}
    for code, name, module in PERMISSIONS:
        if code not in known:
            db.add(models.Permission(code=code, name=name, module=module))

    if not db.query(models.Role).filter_by(code="admin").first():
        db.add(models.Role(code="admin", name="系统管理员", builtin=True))

    _grant_perms(db, "admin", ROLE_PERMS["admin"])

    # 修复既有操作员角色：一线账号不应持有建单/导入/查询/看板/管理类权限。
    operator_role = db.query(models.Role).filter_by(code="role_001").first()
    if operator_role:
        stale_perms = {
            "person:manage", "machine:manage", "material:manage",
            "method:manage", "environment:manage",
            "wo:view", "wo:create", "sn:import", "query:view", "dashboard:view",
        }
        db.query(models.RolePermission).filter(
            models.RolePermission.role_code == "role_001",
            models.RolePermission.perm_code.in_(stale_perms),
        ).delete(synchronize_session=False)
        _grant_perms(db, "role_001", DEFAULT_ROLE_PERMS)

    # 工单站点序列统一使用站点编码，避免中文名与编码混用导致过滤不稳定。
    from . import process_design_store
    name_to_code = {}
    for station in process_design_store.load_config().get("stations", []):
        code = str(station.get("code") or "").strip()
        name = str(station.get("name") or "").strip()
        if code and name:
            name_to_code[name] = code

    def _station_code(value: Any) -> str:
        text = str(value or "").strip()
        return name_to_code.get(text, text)

    for wo in db.query(models.WorkOrder).all():
        old_stations = list(wo.stations or [])
        new_stations = [_station_code(item) for item in old_stations]
        flows = []
        for flow in (wo.flows or []):
            item = dict(flow)
            item["stations"] = [_station_code(s) for s in (item.get("stations") or [])]
            flows.append(item)
        if new_stations != old_stations or flows != (wo.flows or []):
            wo.stations = new_stations
            wo.flows = flows
            db.add(wo)

    module_perm_codes = [code for code, _, module in PERMISSIONS if module == "模块"]
    for role in db.query(models.Role).all():
        current = {r.perm_code for r in db.query(models.RolePermission).filter_by(role_code=role.code).all()}
        if current.intersection({"system:access:manage", "system:user:manage", "system:role:manage"}):
            _grant_perms(db, role.code, module_perm_codes)
        elif role.code == "admin":
            _grant_perms(db, role.code, module_perm_codes)

    fallback_role = None
    for code in ("operator", "viewer"):
        if db.query(models.Role).filter_by(code=code).first():
            fallback_role = code
            break
    if not fallback_role:
        first = db.query(models.Role).filter(models.Role.code != "admin").first()
        fallback_role = first.code if first else None

    for a in db.query(models.Account).all():
        if not a.role and fallback_role:
            a.role = fallback_role
        if not a.avatar:
            a.avatar = (a.name or a.username or "?")[:1]


def permissions_of(db: Session, role_code: str) -> List[str]:
    return [r.perm_code for r in db.query(models.RolePermission).filter_by(role_code=role_code).all()]


def _migrate_sn_replace_columns(db: Session) -> None:
    """幂等补齐 SN 替换链需要的列（create_all 不会给已有表加列）。"""
    from sqlalchemy import text
    columns = {row[1] for row in db.execute(text("PRAGMA table_info(units)")).fetchall()}
    if "origin_sn" not in columns:
        db.execute(text("ALTER TABLE units ADD COLUMN origin_sn VARCHAR(64)"))
    if "replaced_count" not in columns:
        db.execute(text("ALTER TABLE units ADD COLUMN replaced_count INTEGER DEFAULT 0"))
    db.execute(text("CREATE INDEX IF NOT EXISTS ix_units_origin_sn ON units (origin_sn)"))
    db.commit()


def _migrate_wo_flows_column(db: Session) -> None:
    """幂等补齐工单流程组合列（create_all 不会给已有表加列）。"""
    from sqlalchemy import text
    columns = {row[1] for row in db.execute(text("PRAGMA table_info(wos)")).fetchall()}
    if "flows" not in columns:
        db.execute(text("ALTER TABLE wos ADD COLUMN flows JSON"))
    db.execute(text("UPDATE wos SET flows = '[]' WHERE flows IS NULL"))
    db.commit()


def merge_flow_stations(flows: List[Any]) -> List[str]:
    """把多条流程的站点序列按给定顺序合并：顺序拼接，重复站点保留首次出现。"""
    merged: List[str] = []
    seen = set()
    for flow in flows or []:
        stations = flow.get("stations") if isinstance(flow, dict) else flow
        for raw in stations or []:
            name = str(raw or "").strip()
            if not name or name in seen:
                continue
            seen.add(name)
            merged.append(name)
    return merged


def normalize_flows(flows: List[Any]) -> List[Dict[str, Any]]:
    """规整流程组合明细：只保留 key/name/stations 三项，避免脏数据进库。"""
    result: List[Dict[str, Any]] = []
    for flow in flows or []:
        if not isinstance(flow, dict):
            continue
        stations = [str(item or "").strip() for item in (flow.get("stations") or [])]
        stations = [item for item in stations if item]
        if not stations:
            continue
        result.append({
            "key": str(flow.get("key") or "").strip(),
            "name": str(flow.get("name") or "").strip(),
            "stations": stations,
        })
    return result


def _migrate_station_record_remark(db: Session) -> None:
    """幂等补齐过站记录的备注列（create_all 不会给已有表加列）。"""
    from sqlalchemy import text
    columns = {row[1] for row in db.execute(text("PRAGMA table_info(station_records)")).fetchall()}
    if "remark" not in columns:
        db.execute(text("ALTER TABLE station_records ADD COLUMN remark VARCHAR(256)"))
    db.commit()


def _migrate_box_pack_fields(db: Session) -> None:
    """箱表迁移：补齐新列；wo_id 由 NOT NULL 改为可空需重建表。

    解耦口径：箱级不再绑定单一工单，改存 product；工单追溯下放到箱内每条 SN。
    注意：重建 boxes 时先摘掉 box_items，否则 SQLite 会把其外键一并改名为临时表。
    """
    from sqlalchemy import text as _text

    columns = {row[1]: row for row in db.execute(_text("PRAGMA table_info(boxes)")).fetchall()}
    if not columns:
        return

    for col, ddl in [
        ("operator", "operator VARCHAR(64)"),
        ("customer", "customer VARCHAR(128)"),
        ("product", "product VARCHAR(64)"),
        ("customer_code", "customer_code VARCHAR(64)"),
        ("attachments", "attachments TEXT"),
        ("remark", "remark VARCHAR(256)"),
    ]:
        if col not in columns:
            db.execute(_text(f"ALTER TABLE boxes ADD COLUMN {ddl}"))
    db.commit()

    rows = db.execute(_text("PRAGMA table_info(boxes)")).fetchall()
    wo_col = next((r for r in rows if r[1] == "wo_id"), None)
    need_rebuild = bool(wo_col) and int(wo_col[3] or 0) == 1

    if need_rebuild:
        cols = [r[1] for r in rows]
        db.commit()
        db.execute(_text("PRAGMA foreign_keys=OFF"))
        db.execute(_text("DROP TABLE IF EXISTS box_items"))
        db.execute(_text("ALTER TABLE boxes RENAME TO boxes_legacy"))
        db.execute(_text("""
            CREATE TABLE boxes (
                id INTEGER NOT NULL PRIMARY KEY,
                box_no VARCHAR(64) NOT NULL,
                wo_id INTEGER,
                product VARCHAR(64),
                qty INTEGER,
                status VARCHAR(32),
                operator VARCHAR(64),
                customer VARCHAR(128),
                customer_code VARCHAR(64),
                attachments TEXT,
                remark VARCHAR(256),
                created_at DATETIME,
                closed_at DATETIME,
                FOREIGN KEY(wo_id) REFERENCES wos (id),
                UNIQUE (box_no)
            )
        """))
        keep = [c for c in [
            "id", "box_no", "wo_id", "product", "qty", "status", "operator",
            "customer", "customer_code", "attachments", "remark", "created_at", "closed_at",
        ] if c in cols]
        db.execute(_text(
            f"INSERT INTO boxes ({', '.join(keep)}) SELECT {', '.join(keep)} FROM boxes_legacy"))
        db.execute(_text("DROP TABLE boxes_legacy"))
        db.execute(_text("CREATE UNIQUE INDEX IF NOT EXISTS ix_boxes_box_no ON boxes (box_no)"))
        db.commit()
        db.execute(_text("PRAGMA foreign_keys=ON"))

    # 箱内明细表：若外键指向已删除的临时表，先重建
    existing = db.execute(_text(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='box_items'")).fetchone()
    if existing and "boxes_legacy" in (existing[0] or ""):
        db.execute(_text("DROP TABLE box_items"))
    db.execute(_text("""
        CREATE TABLE IF NOT EXISTS box_items (
            id INTEGER NOT NULL PRIMARY KEY,
            box_id INTEGER NOT NULL,
            source VARCHAR(16),
            unit_id INTEGER,
            sn VARCHAR(64),
            name VARCHAR(128),
            spec VARCHAR(128),
            qty INTEGER,
            status VARCHAR(32),
            remark VARCHAR(256),
            created_at DATETIME,
            FOREIGN KEY(box_id) REFERENCES boxes (id),
            FOREIGN KEY(unit_id) REFERENCES units (id)
        )
    """))
    db.execute(_text("CREATE INDEX IF NOT EXISTS ix_box_items_box_id ON box_items (box_id)"))
    db.commit()


def _migrate_account_status(db: Session) -> None:
    """幂等补齐账号状态列。"""
    from sqlalchemy import text as _text
    cols = {row[1] for row in db.execute(_text("PRAGMA table_info(accounts)")).fetchall()}
    if "status" not in cols:
        db.execute(_text("ALTER TABLE accounts ADD COLUMN status VARCHAR(16) DEFAULT 'active'"))
        db.execute(_text("UPDATE accounts SET status='active' WHERE status IS NULL"))
        db.commit()


def _migrate_unit_freeze_fields(db: Session) -> None:
    """幂等补齐单位表冻结列（create_all 不会给已有表加列）。"""
    from sqlalchemy import text
    columns = {row[1] for row in db.execute(text("PRAGMA table_info(units)")).fetchall()}
    if "frozen" not in columns:
        db.execute(text("ALTER TABLE units ADD COLUMN frozen BOOLEAN DEFAULT 0"))
    if "frozen_station" not in columns:
        db.execute(text("ALTER TABLE units ADD COLUMN frozen_station VARCHAR(64)"))
    db.commit()


def seed(db: Session):
    _migrate_sn_replace_columns(db)
    _migrate_wo_flows_column(db)
    _migrate_station_record_remark(db)
    _migrate_box_pack_fields(db)
    _migrate_account_status(db)
    _migrate_unit_freeze_fields(db)
    ensure_default_permissions(db)
    if db.query(models.Account).count() == 0:
        db.add(models.Account(username="admin", password="123456", name="系统管理员", role="admin"))
    if db.query(models.Product).count() == 0:
        for code, name in [
            ("BACKPACK", "V2.9 无本体数采背包"),
            ("GRIPPER", "V2.9 无本体数采夹爪"),
            ("TELEOP", "三代遥操-背包版本"),
            ("BRACKET", "三代遥操-支架板"),
        ]:
            db.add(models.Product(code=code, name=name))
    # 清理早期演示不良单，避免设计稿与真实账号、站点、不良码口径冲突。
    db.query(models.Ncr).filter(models.Ncr.ncr_no.like("NCR-20261128-%")).delete(synchronize_session=False)
    db.commit()


def require_auth(account: models.Account = Depends(auth.current_account)):
    return account


def require_perm(code: str):
    """主链路接口权限守卫：管理员放行，其余账号按生效权限点校验。"""
    def dependency(
        account: models.Account = Depends(auth.current_account),
        db: Session = Depends(get_db),
    ):
        if account.role == "admin":
            return account
        from . import personnel_store
        effective = set(personnel_store.effective_permissions(db, account.username, account.role))
        if code not in effective:
            names = {c: n for c, n, _ in PERMISSIONS}
            label = names.get(code, code)
            raise HTTPException(403, f"当前账号无「{label}」权限")
        return account
    return dependency


# ---- 登录 ----
@app.post("/api/login", response_model=LoginOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    a = db.query(models.Account).filter_by(username=(body.username or "").strip()).first()
    if not a or not auth.verify_password(body.password, a.password):
        return LoginOut(ok=False, msg="账号或密码错误")
    if getattr(a, "status", "active") == "disabled":
        return LoginOut(ok=False, msg="账号已停用，请联系管理员")
    if auth.needs_rehash(a.password):
        a.password = auth.hash_password(body.password)
        db.commit()
    return LoginOut(
        ok=True, token=auth.create_token(a.username, a.role),
        username=a.username, name=a.name, role=a.role,
    )


@app.post("/api/account/qr-login", response_model=LoginOut)
def account_qr_login(body: AccountQrLoginIn, db: Session = Depends(get_db)):
    """账户二维码登录：二维码即凭证，手机端扫码确认后换取令牌。"""
    username = (body.username or "").strip()
    a = db.query(models.Account).filter_by(username=username).first()
    if not a:
        return LoginOut(ok=False, msg="二维码对应账号不存在")
    write_audit(db, a.username, "account.qr_login", a.username, "账户码登录", commit=True)
    return LoginOut(
        ok=True, token=auth.create_token(a.username, a.role),
        username=a.username, name=a.name or a.username, role=a.role,
    )


# ---- 扫码登录（设备授权模式）：PC 建会话显示码 → 手机已登录扫确认 → PC 轮询拿 token ----
import secrets
import time
from fastapi import Query as _Query

_QR_TTL = 300  # 5 分钟
_qr_sessions: dict = {}  # sid -> {status, created, user}


def _port_listening(host: str, port: int, timeout: float = 0.25) -> bool:
    """探测本机端口是否真的在监听，避免下发打不开的地址。"""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


@app.get("/api/lan-info")
def lan_info():
    """返回可用于手机访问的局域网地址，登录页/二维码生成时使用。"""
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip != "127.0.0.1" and not ip.startswith("169.254.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    # 用本机回环探测 8443 是否真在监听，未监听则不下发 HTTPS 地址
    secure_ok = _port_listening("127.0.0.1", 8443)
    secure_base = f"https://{ips[0]}:8443" if (ips and secure_ok) else ""
    return {
        "ips": ips,
        "loginUrls": [f"http://{ip}:8007/login" for ip in ips],
        "recommended": f"http://{ips[0]}:8007" if ips else "",
        "secureBase": secure_base,
        "secureLoginUrls": [f"https://{ip}:8443/m/login" for ip in ips] if secure_ok else [],
        "secureAvailable": secure_ok,
        "httpBase": f"http://{ips[0]}:8007" if ips else "",
        "note": "" if secure_ok else "未检测到 8443 的 HTTPS 服务，已降级为 HTTP；此模式下实时预览扫码不可用，请用拍照识别或相册。",
    }


def _qr_cleanup():
    now = time.time()
    for k in [k for k, v in _qr_sessions.items() if now - v["created"] > _QR_TTL]:
        _qr_sessions.pop(k, None)


@app.post("/api/qr/create")
def qr_create():
    _qr_cleanup()
    sid = secrets.token_urlsafe(18)
    _qr_sessions[sid] = {"status": "pending", "created": time.time(), "user": None}
    return {"sid": sid, "ttl": _QR_TTL}


@app.get("/api/qr/status")
def qr_status(sid: str = _Query(...)):
    _qr_cleanup()
    s = _qr_sessions.get(sid)
    if not s:
        return {"status": "expired"}
    user = s.get("user")
    if s["status"] == "confirmed" and user:
        user = dict(user, token=auth.create_token(user["username"], user.get("role", "")))
    return {"status": s["status"], "user": user}


@app.post("/api/qr/confirm")
def qr_confirm(sid: str = _Query(...), account: models.Account = Depends(require_auth)):
    """手机端调用：把当前令牌账号作为扫码确认者绑定到会话。"""
    _qr_cleanup()
    s = _qr_sessions.get(sid)
    if not s or s["status"] != "pending":
        raise HTTPException(400, "二维码无效或已过期")
    a = account
    s["user"] = {
        "username": a.username,
        "name": a.name or a.username,
        "role": a.role or "",
    }
    s["status"] = "confirmed"
    return {"ok": True, "name": s["user"]["name"], "role": s["user"]["role"]}


# ---- 产品（建单下拉）----
@app.get("/api/products")
def products(db: Session = Depends(get_db), _=Depends(require_auth)):
    from .product_profiles_store import list_profiles
    rows = {p.code: {"code": p.code, "name": p.name} for p in db.query(models.Product).all()}
    for profile in list_profiles():
        code = str(profile.get("code", "")).strip().upper()
        if code:
            rows[code] = {"code": code, "name": str(profile.get("name") or code)}
    return sorted(rows.values(), key=lambda r: r["code"])


# ---- 工单 ----
def _next_wo_no(db: Session) -> str:
    prefix = f"WO-{datetime.now().strftime('%Y%m%d')}-"
    rows = db.query(models.WorkOrder.wo_no).filter(models.WorkOrder.wo_no.like(prefix + "%")).all()
    used = []
    for (value,) in rows:
        suffix = str(value or "")[len(prefix):]
        if suffix.isdigit():
            used.append(int(suffix))
    return f"{prefix}{max(used) + 1 if used else 1:03d}"


@app.get("/api/wos/next-no", dependencies=[Depends(require_auth)])
def next_wo_no(db: Session = Depends(get_db)):
    return {"wo_no": _next_wo_no(db)}


@app.get("/api/relation-options", dependencies=[Depends(require_auth)])
def relation_options(db: Session = Depends(get_db)):
    return relation_store.options(db)


@app.post("/api/wos", response_model=WOLine, dependencies=[Depends(require_perm("wo:create"))])
def create_wo(body: WOIn, db: Session = Depends(get_db)):
    wo_no = _next_wo_no(db)
    # 流程组合：多选流程 → 按选择顺序合并站点序列；未传 flows 时保持单流程老行为。
    flows = normalize_flows(body.flows)
    stations = merge_flow_stations(flows) if flows else [str(item or "").strip() for item in (body.stations or []) if str(item or "").strip()]
    if not stations:
        raise HTTPException(400, "请选择至少一条流程")
    # 产品必须已有档案：产品↔站点的关联写在产品档案里，无档案则关联无处落地。
    from . import product_profiles_store
    product_code = relation_store.resolve_relation_code("product", body.productCode or body.product, db)
    profile_codes = {str(item.get("code") or "").strip().upper() for item in product_profiles_store.list_profiles()}
    if product_code.strip().upper() not in profile_codes:
        raise HTTPException(400, f"产品 {body.product} 还没有产品档案，请先在「产品资料」创建档案后再建单")
    wo = models.WorkOrder(
        wo_no=wo_no, product=body.product, batch=body.batch,
        plan_qty=0, location=body.location or "戴盟公司",
        stations=stations, flows=flows, pack_qty=body.pack_qty or 1,
        status="released", rev=0,
    )
    db.add(wo); db.commit(); db.refresh(wo)
    desired = {
        # 产品按编码精确关联（同名产品存在时不会挂错对象）
        "relatedProducts": [{"code": product_code}],
        "relatedStations": [{"code": relation_store.resolve_relation_code("station", value, db)} for value in stations],
    }
    relation_store.apply_full_selection("workOrder", wo.wo_no, desired, db)
    relation_store.sync_all(db)
    return relation_store.enrich_work_order(WOLine.from_orm(wo).dict(), db)


@app.get("/api/wos", response_model=List[WOLine], dependencies=[Depends(require_perm("wo:view"))])
def list_wos(db: Session = Depends(get_db)):
    return [relation_store.enrich_work_order(WOLine.from_orm(wo).dict(), db)
            for wo in db.query(models.WorkOrder).order_by(models.WorkOrder.id.desc()).all()]


@app.get("/api/wos/flow-options", dependencies=[Depends(require_auth)])
def wo_flow_options():
    """工单建单可选的工艺站点流程，不要求工艺管理权限。"""
    from . import process_design_store
    try:
        config = process_design_store.load_config()
    except Exception:
        return {"templates": []}
    stations = [
        station for station in config.get("stations", [])
        if station.get("enabled") is not False and station.get("type") != "repair"
    ]
    templates = []
    for group in sorted(config.get("groups", []), key=lambda item: int(item.get("order") or 0)):
        names = [
            str(station.get("name") or station.get("code") or "").strip()
            for station in sorted(
                [station for station in stations if station.get("groupId") == group.get("id")],
                key=lambda item: int(item.get("order") or 0),
            )
            if str(station.get("name") or station.get("code") or "").strip()
        ]
        if names:
            templates.append({
                "key": "config:" + str(group.get("id") or ""),
                "name": str(group.get("name") or "工艺流程"),
                "stations": names,
            })
    return {"templates": templates}


@app.get("/api/wos/{wo_id}", dependencies=[Depends(require_auth)])
def get_wo(wo_id: int, db: Session = Depends(get_db)):
    wo = db.get(models.WorkOrder,wo_id)
    if not wo:
        raise HTTPException(404, "工单不存在")
    return {
        "wo": relation_store.enrich_work_order(WOLine.from_orm(wo).dict(), db),
        "sns": [UnitLine.from_orm(u) for u in wo.sns],
    }


# ---- SN 导入 ----
@app.post("/api/wos/{wo_id}/sns", dependencies=[Depends(require_perm("sn:import"))])
def import_sns(wo_id: int, body: SNImportIn, db: Session = Depends(get_db)):
    wo = db.get(models.WorkOrder,wo_id)
    if not wo:
        raise HTTPException(404, "工单不存在")
    normalized = [str(s).strip().upper() for s in body.sns if str(s).strip()]
    if not normalized:
        raise HTTPException(400, "导入清单为空")
    if len(normalized) > 1000:
        raise HTTPException(400, "单次最多导入 1000 条 SN")
    invalid = [s for s in normalized if not re.fullmatch(r"[A-Z0-9]{16}", s)]
    if invalid:
        preview = "、".join(invalid[:5])
        more = f" 等 {len(invalid)} 条" if len(invalid) > 5 else ""
        raise HTTPException(400, f"SN 格式错误：{preview}{more}；要求 16 位大写字母或数字")
    unique: List[str] = []
    seen_in_batch = set()
    skipped: List[str] = []
    for sn in normalized:
        if sn in seen_in_batch:
            # 同批次重复：幂等跳过，但要回报给前端（前端要展示 skipped 清单）
            skipped.append(sn)
            continue
        seen_in_batch.add(sn)
        unique.append(sn)
    added = 0
    for sn in unique:
        if db.query(models.Unit).filter_by(sn=sn).first():
            skipped.append(sn)   # 幂等：库里已存在的 SN 跳过
            continue
        db.add(models.Unit(sn=sn, wo_id=wo_id, state="pending"))
        added += 1
    db.flush()
    wo.plan_qty = db.query(models.Unit).filter_by(wo_id=wo_id).count()
    db.commit()
    return {"added": added, "skipped": skipped, "invalid": 0, "total": len(unique), "planQty": wo.plan_qty}


# ---- 过站（核心：状态机收敛在服务层）----
def _sync_replaced_sn_to_master(old_sn: str, new_sn: str, wo) -> bool:
    """替换后的新 SN 登记到产品资料总表，旧 SN 保留作为历史来源。"""
    from . import product_profiles_store
    try:
        product_name = str(getattr(wo, "product", "") or "").strip()
        target = None
        for profile in product_profiles_store.list_profiles():
            if str(profile.get("code") or "").upper() == product_name.upper():
                target = profile
                break
            if str(profile.get("name") or "").strip() == product_name:
                target = profile
                break
        if not target:
            return False
        code = str(target.get("code") or "")
        existing = {
            str(item).strip().upper()
            for side in (target.get("sides") or [])
            for item in (side.get("sns") or [])
        }
        if new_sn in existing:
            return True
        product_profiles_store.add_sns(code, [new_sn])
        return True
    except Exception:
        return False


@app.post("/api/station/replace-sn", dependencies=[Depends(require_auth)])
def replace_sn(body: SnReplaceIn, db: Session = Depends(get_db)):
    """工站替换 SN：同一台设备换新标，数量不变，过站记录接续。"""
    from . import sn_replace

    old_sn = sn_replace.normalize_sn(body.sn)
    new_sn = sn_replace.normalize_sn(body.new_sn)
    if not sn_replace.valid_sn(new_sn):
        raise HTTPException(400, "新 SN 需为 16 位大写字母或数字")
    if new_sn == old_sn:
        raise HTTPException(400, "新 SN 与原 SN 相同")
    unit = sn_replace.find_unit_by_sn(db, old_sn)
    if not unit:
        raise HTTPException(404, "SN 不存在")
    if unit.sn == new_sn:
        raise HTTPException(400, "该设备已使用此 SN")
    if db.query(models.Unit).filter_by(sn=new_sn).first():
        raise HTTPException(400, "新 SN 已被其他设备使用")
    if db.query(models.SnReplacement).filter_by(new_sn=new_sn).first():
        raise HTTPException(400, "新 SN 已被替换使用过")
    if db.query(models.SnReplacement).filter_by(old_sn=new_sn).first():
        # 已被换下的旧 SN 只能作历史来源，不能再当新标投入使用
        raise HTTPException(400, "新 SN 已被替换过，不能重新投入使用")

    wo = db.get(models.WorkOrder, unit.wo_id)
    stations = list(wo.stations or []) if wo else []
    station_code = body.station or unit.current_station or ""
    if station_code and stations and station_code not in stations:
        raise HTTPException(400, f"站点 {station_code} 不在本工单序列中")

    old_value = unit.sn
    records = list(unit.records)
    origin = unit.origin_sn or old_value
    unit.sn = new_sn
    unit.origin_sn = origin
    unit.replaced_count = int(unit.replaced_count or 0) + 1
    if station_code:
        unit.current_station = station_code
    db.add(models.SnReplacement(
        unit_id=unit.id, wo_id=unit.wo_id, old_sn=old_value, new_sn=new_sn,
        station=station_code, reason=str(body.reason or "").strip()[:256],
        operator=body.operator or "system",
    ))
    db.add(models.StationRecord(
        unit_id=unit.id, station=station_code, result="replace",
        source_type="replace", operator=body.operator or "system",
    ))
    write_audit(
        db, body.operator or "system", "sn.replace", new_sn,
        f"old_sn={old_value}; new_sn={new_sn}; station={station_code}; reason={str(body.reason or '').strip()[:120]}",
    )
    db.commit()
    db.refresh(unit)
    _sync_replaced_sn_to_master(old_value, new_sn, wo)
    return {
        "ok": True,
        "oldSn": old_value,
        "newSn": new_sn,
        "unit": UnitLine.from_orm(unit),
        "wo_no": wo.wo_no if wo else "",
        "chain": sn_replace.chain_for_unit(db, unit),
        "msg": f"已替换 SN：{old_value} → {new_sn}",
    }


@app.post("/api/station", dependencies=[Depends(require_perm("station:op"))])
def station(body: StationIn, db: Session = Depends(get_db)):
    u = db.query(models.Unit).filter_by(sn=body.sn).first()
    if not u:
        raise HTTPException(404, "SN 不存在")
    if u.frozen and body.station != (u.frozen_station or u.current_station):
        raise HTTPException(400, f"SN 已冻结在 {u.frozen_station or u.current_station} 站，需质量人员解锁后才能过站")
    wo = db.get(models.WorkOrder,u.wo_id)
    stations = wo.stations or []

    # 校验 1：站点必须在本单序列里
    if body.station not in stations:
        raise HTTPException(400, f"站点 {body.station} 不在本工单序列中")
    # 校验 2：不能跳站——最后一站必须是当前站或之前已过
    idx = stations.index(body.station)
    done = {r.station for r in u.records if r.result == "pass"}
    for s in stations[:idx]:
        if s not in done:
            raise HTTPException(400, f"不能跳站：请先完成 {s}")
    # 校验 3：重复提交幂等——本站已通过就不再记
    if body.station in done:
        write_audit(db, body.operator or "system", "station.skip", body.sn,
                    f"wo={wo.wo_no}; station={body.station}; reason=already_passed", commit=True)
        return {"ok": True, "msg": "本站已通过（幂等跳过）", "state": u.state}

    result = body.result
    u.current_station = body.station
    repair_payload = {}
    if result == "pass":
        u.state = "station_done" if idx == len(stations) - 1 else "passed"
        u.fail_code = None
    elif result == "fail":
        from . import process_design_store, defect_code_store
        design = process_design_store.load_config()
        configured = next((
            item for item in design.get("stations", [])
            if str(item.get("code") or "").upper() == str(body.station or "").upper()
            or str(item.get("name") or "") == str(body.station or "")
        ), None)
        fail_codes = [str(item.get("code") or "").strip() for item in (configured or {}).get("failCodes", [])]
        fail_code = str(body.fail_code or "").strip()
        if fail_codes and fail_code not in fail_codes:
            generic_codes = {str(row.get("code") or "").strip() for row in defect_code_store.list_codes()}
            if fail_code not in generic_codes:
                raise HTTPException(400, "请选择当前站别已配置的不良代码")
        repair_id = str((design.get("settings") or {}).get("repairStationId") or "")
        repair_station = next(
            (item for item in design.get("stations", []) if str(item.get("id") or "") == repair_id),
            None,
        )
        if not repair_station:
            repair_station = next((item for item in design.get("stations", []) if item.get("type") == "repair"), {})
        repair_value = str(repair_station.get("name") or repair_station.get("code") or "")
        repair_payload = {
            "id": str(repair_station.get("code") or repair_value or "R100"),
            "name": str(repair_station.get("name") or "维修站"),
        }
        u.state = "failed"
        u.fail_code = fail_code
        u.current_station = repair_value or body.station
    else:
        raise HTTPException(400, "result 只能是 pass 或 fail")

    db.add(models.StationRecord(
        unit_id=u.id, station=body.station, result=result,
        fail_code=body.fail_code, remark=(body.remark or "").strip()[:256] or None,
        operator=body.operator,
        source_type="station",
    ))
    write_audit(db, body.operator or "system", f"station.{result}", body.sn,
                f"wo={wo.wo_no}; station={body.station}; fail_code={body.fail_code or ''}; repair={u.current_station if result == 'fail' else ''}")
    db.commit()
    return {
        "ok": True, "state": u.state, "currentStation": u.current_station,
        "repairStation": repair_payload,
        "msg": "不良已转入维修站" if result == "fail" and repair_payload else "过站成功",
    }


# ---- 返修回当前站 ----
@app.post("/api/sn/{sn}/freeze", dependencies=[Depends(require_perm("sn:freeze"))])
def freeze_sn(sn: str, db: Session = Depends(get_db)):
    """质量冻结：SN 固定在当前站别，解锁前不能流转到下一站或装箱。"""
    code = (sn or "").strip().upper()
    u = db.query(models.Unit).filter_by(sn=code).first()
    if not u:
        raise HTTPException(404, "SN 不存在")
    u.frozen = True
    u.frozen_station = u.current_station or ""
    write_audit(db, "system", "sn.freeze", code, f"station={u.frozen_station}", commit=True)
    return {"ok": True, "sn": code, "frozen": True, "frozenStation": u.frozen_station}


@app.post("/api/sn/{sn}/unfreeze", dependencies=[Depends(require_perm("sn:freeze"))])
def unfreeze_sn(sn: str, db: Session = Depends(get_db)):
    code = (sn or "").strip().upper()
    u = db.query(models.Unit).filter_by(sn=code).first()
    if not u:
        raise HTTPException(404, "SN 不存在")
    u.frozen = False
    u.frozen_station = None
    write_audit(db, "system", "sn.unfreeze", code, "", commit=True)
    return {"ok": True, "sn": code, "frozen": False, "frozenStation": ""}


@app.post("/api/wos/{wo_id}/sns/{sn}/rework", dependencies=[Depends(require_perm("rework:op"))])
def rework(wo_id: int, sn: str, db: Session = Depends(get_db)):
    u = db.query(models.Unit).filter_by(sn=sn, wo_id=wo_id).first()
    if not u:
        raise HTTPException(404, "SN 不存在")
    u.state = "rework"
    u.fail_code = None
    # 返修回到"当初判定不良的那个站"重测：fail 时当前站已被改写成维修站，
    # 这里从过站记录里取回失败站，否则返修后 SN 会一直停在维修站、过不了原站。
    failed_station = next((r.station for r in reversed(u.records) if r.result == "fail" and r.station), "")
    back_station = failed_station or u.current_station or ""
    u.current_station = back_station
    db.add(models.StationRecord(
        unit_id=u.id, station=back_station, result="rework",
        operator="system", source_type="station",
    ))
    write_audit(db, "system", "rework", sn, f"wo_id={wo_id}; station={back_station}")
    db.commit()
    return {"ok": True, "state": u.state, "currentStation": back_station, "msg": f"已回到 {back_station} 站重测"}


# ---- 包装出库 · 站点化 ----
@app.get("/api/pack/customers", dependencies=[Depends(require_perm("pack:op"))])
def pack_customers(db: Session = Depends(get_db)):
    """历史客户：从封箱记录去重聚合，最近使用在前。首次为空。"""
    rows = (
        db.query(models.Box.customer, models.Box.customer_code, func.max(models.Box.created_at))
        .filter(models.Box.customer.isnot(None), models.Box.customer != "")
        .group_by(models.Box.customer, models.Box.customer_code)
        .order_by(func.max(models.Box.created_at).desc())
        .limit(100)
        .all()
    )
    return {"items": [{"name": c or "", "code": code or ""} for c, code, _ in rows]}


@app.get("/api/pack/attachments-template", dependencies=[Depends(require_perm("pack:op"))])
def pack_attachments_template(product: str = "", db: Session = Depends(get_db)):
    """随箱附件模板：库里已有产品带默认清单；非库产品返回空，由包装员自填。"""
    from . import product_profiles_store
    code = (product or "").strip()
    profile = None
    if code:
        try:
            profile = product_profiles_store.find_product_by_code(code)
        except Exception:
            profile = None
    if not profile:
        return {"fromLibrary": False, "product": code, "items": []}
    items = profile.get("packAttachments") or []
    if not items:
        items = [{"name": "合格证", "checked": True, "note": ""},
                 {"name": "说明书", "checked": True, "note": ""}]
    return {"fromLibrary": True, "product": code, "items": items}


@app.get("/api/pack/queue", dependencies=[Depends(require_perm("pack:op"))])
def pack_queue(product: str = "", limit: int = 200, db: Session = Depends(get_db)):
    """待选配队列：本流程已过完站、未装箱的 SN，按产品归集。"""
    query = db.query(models.Unit).filter(
        models.Unit.state == "station_done", models.Unit.box_no.is_(None))
    if product:
        wo_ids = [w.id for w in db.query(models.WorkOrder).filter(
            models.WorkOrder.product == product).all()]
        query = query.filter(models.Unit.wo_id.in_(wo_ids or [0]))
    units = query.order_by(models.Unit.id.desc()).limit(min(max(limit, 1), 500)).all()
    wo_map = {w.id: w for w in db.query(models.WorkOrder).all()}
    return {"items": [{
        "sn": u.sn,
        "state": u.state,
        "woNo": wo_map[u.wo_id].wo_no if u.wo_id in wo_map else "",
        "product": wo_map[u.wo_id].product if u.wo_id in wo_map else "",
        "frozen": bool(u.frozen),
    } for u in units]}


@app.post("/api/pack/close", dependencies=[Depends(require_perm("pack:op"))])
def pack(body: PackIn, db: Session = Depends(get_db)):
    """封箱出库：本流程 SN + 流程外物品混合入箱，记录来源与状态，不做强拦截。"""
    import json as _json

    if not body.box_no.strip():
        raise HTTPException(400, "箱号不能为空")
    if db.query(models.Box).filter_by(box_no=body.box_no.strip()).first():
        raise HTTPException(409, f"箱号 {body.box_no} 已存在")
    if not body.sns and not body.externals:
        raise HTTPException(400, "箱内至少需要一件物品（本流程 SN 或流程外物品）")

    units = db.query(models.Unit).filter(models.Unit.sn.in_(body.sns)).all() if body.sns else []
    if len(units) != len(set(body.sns or [])):
        raise HTTPException(400, "有 SN 不存在")
    if any(u.box_no for u in units):
        raise HTTPException(400, "有 SN 已装入其他箱")
    state_map = {u.sn: u.state for u in units}

    product = (body.product or "").strip()
    if not product and units:
        first_wo = db.get(models.WorkOrder, units[0].wo_id)
        product = (first_wo.product if first_wo else "") or ""

    box = models.Box(
        box_no=body.box_no.strip(),
        wo_id=units[0].wo_id if units else None,
        product=product,
        qty=len(units) + sum(max(1, int(x.qty or 1)) for x in body.externals),
        status="closed",
        operator=body.operator or "",
        customer=(body.customer or "").strip(),
        customer_code=(body.customer_code or "").strip(),
        attachments=_json.dumps([a.model_dump() for a in body.attachments], ensure_ascii=False),
        remark=(body.remark or "").strip(),
        closed_at=datetime.utcnow(),
    )
    db.add(box)
    db.flush()

    for u in units:
        db.add(models.BoxItem(box_id=box.id, source="unit", unit_id=u.id, sn=u.sn,
                              qty=1, status=u.state, remark=""))
        u.state = "packed"
        u.box_no = box.box_no
        wo = db.get(models.WorkOrder, u.wo_id)
        write_audit(db, body.operator or "system", "pack.close", u.sn,
                    f"box={box.box_no}; wo={wo.wo_no if wo else ''}; state={state_map.get(u.sn)}")
    for item in body.externals:
        db.add(models.BoxItem(box_id=box.id, source="external", name=item.name,
                              spec=item.spec, qty=max(1, int(item.qty or 1)),
                              status="external", remark=item.remark or "未过本流程"))
        write_audit(db, body.operator or "system", "pack.external", box.box_no,
                    f"{item.name}/{item.spec} x{item.qty}")

    for wo_id in {u.wo_id for u in units}:
        wo = db.get(models.WorkOrder, wo_id)
        if wo and wo.plan_qty:
            packed = db.query(func.count(models.Unit.id)).filter(
                models.Unit.wo_id == wo.id, models.Unit.state == "packed"
            ).scalar() or 0
            if packed >= wo.plan_qty:
                wo.status = "finished"
    db.commit()
    return {"ok": True, "box_no": box.box_no, "qty": box.qty,
            "units": len(units), "externals": len(body.externals)}


# ---- 查询 ----
@app.get("/api/query/sn/{sn}", dependencies=[Depends(require_perm("query:view"))])
def query_sn(sn: str, db: Session = Depends(get_db)):
    from . import sn_replace

    u = sn_replace.find_unit_by_sn(db, sn)
    if not u:
        raise HTTPException(404, "SN 不存在")
    wo = db.get(models.WorkOrder,u.wo_id)
    return {
        "unit": UnitLine.from_orm(u),
        "wo_no": wo.wo_no if wo else None,
        "records": [RecordLine.from_orm(r) for r in u.records],
        "chain": sn_replace.chain_for_unit(db, u),
        "history": sn_replace.unit_history(db, u),
    }


@app.get("/api/query/wo/{wo_id}", dependencies=[Depends(require_perm("query:view"))])
def query_wo(wo_id: int, db: Session = Depends(get_db)):
    wo = db.get(models.WorkOrder,wo_id)
    if not wo:
        raise HTTPException(404, "工单不存在")
    units = wo.sns
    return {
        "wo": WOLine.from_orm(wo),
        "total": len(units),
        "station_done": sum(1 for u in units if u.state in ("station_done", "packed")),
        "failed": sum(1 for u in units if u.state == "failed"),
        "packed": sum(1 for u in units if u.state == "packed"),
    }


@app.get("/api/query/box/{box_no}", dependencies=[Depends(require_perm("query:view"))])
def query_box(box_no: str, db: Session = Depends(get_db)):
    box = db.query(models.Box).filter_by(box_no=box_no).first()
    if not box:
        raise HTTPException(404, "箱号不存在")
    import json as _json
    wo = db.get(models.WorkOrder, box.wo_id) if box.wo_id else None
    items = db.query(models.BoxItem).filter_by(box_id=box.id).all()
    try:
        attachments = _json.loads(box.attachments or "[]")
    except Exception:
        attachments = []
    detail_items = []
    for it in items:
        item_wo_no = ""
        if it.unit_id:
            unit = db.get(models.Unit, it.unit_id)
            if unit and unit.wo_id:
                item_wo = db.get(models.WorkOrder, unit.wo_id)
                item_wo_no = item_wo.wo_no if item_wo else ""
        detail_items.append({
            "source": it.source, "sn": it.sn or "", "name": it.name or "",
            "spec": it.spec or "", "qty": it.qty, "status": it.status or "",
            "remark": it.remark or "", "woNo": item_wo_no,
        })
    return {
        "box": {
            "id": box.id, "box_no": box.box_no, "wo_no": wo.wo_no if wo else None,
            "product": box.product or "", "qty": box.qty, "status": box.status,
            "operator": box.operator or "", "customer": box.customer or "",
            "customerCode": box.customer_code or "", "remark": box.remark or "",
            "attachments": attachments,
            "createdAt": box.created_at.isoformat() if box.created_at else None,
            "closedAt": box.closed_at.isoformat() if box.closed_at else None,
        },
        "items": detail_items,
        "sns": [u.sn for u in db.query(models.Unit).filter_by(box_no=box_no).all()],
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "platform": "戴盟 MES 生产管理平台"}


# ---- 静态前端：构建产物同端口托管，手机访问 http://<局域网IP>:8007 即可 ----
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

_DIST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))
_NO_CACHE = {"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
             "Pragma": "no-cache", "Expires": "0"}

if os.path.isdir(_DIST):
    _assets = os.path.join(_DIST, "assets")
    if os.path.isdir(_assets):
        class _NoCacheStaticFiles(StaticFiles):
            async def get_response(self, path, scope):
                response = await super().get_response(path, scope)
                response.headers.update(_NO_CACHE)
                return response
        app.mount("/assets", _NoCacheStaticFiles(directory=_assets), name="assets")

    # 入口页禁止缓存：重新构建前端后浏览器能立刻拿到新版本，避免旧 index.html
    # 引用已被覆盖的旧 JS 文件名导致 "Failed to fetch" / 停留在旧界面。

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "接口不存在")
        root = os.path.realpath(_DIST)
        target = os.path.realpath(os.path.join(root, full_path))
        try:
            inside = os.path.commonpath([root, target]) == root
        except ValueError:
            inside = False
        if full_path and inside and os.path.isfile(target):
            return FileResponse(target, headers=_NO_CACHE)
        return FileResponse(os.path.join(_DIST, "index.html"), headers=_NO_CACHE)

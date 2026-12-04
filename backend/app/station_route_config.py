"""站点作业路由配置。

与前端 `frontend/src/router/routeConfig.ts` 的 `STATION_ROUTE_CONFIG` 按路由 path 关联。
配置只描述站点流程，不包含任何操作人角色字段；角色仅用于功能权限校验，不参与站点配置。
"""
from typing import Any, Dict, Optional

STATION_ROUTE_CONFIGS: Dict[str, Dict[str, Any]] = {
    "/station": {
        "flowStations": ["OP10", "OP20", "OP30", "PK10"],
        "repairStation": {"id": "R100", "name": "维修站"},
        "assignPolicy": "first",
        "snPoolScope": "workOrder",
        "failCodeScope": "station",
    },
    "/station/op": {
        "flowStations": ["OP10", "OP20", "OP30", "PK10"],
        "repairStation": {"id": "R100", "name": "维修站"},
        "assignPolicy": "first",
        "snPoolScope": "workOrder",
        "failCodeScope": "station",
    },
    "/station/rework": {
        "flowStations": ["OP10", "OP20", "OP30", "PK10"],
        "repairStation": {"id": "R100", "name": "维修站"},
        "assignPolicy": "first",
        "snPoolScope": "workOrder",
        "failCodeScope": "station",
    },
    "/station-op": {
        "flowStations": ["OP10", "OP20", "OP30", "PK10"],
        "repairStation": {"id": "R100", "name": "维修站"},
        "assignPolicy": "first",
        "snPoolScope": "workOrder",
        "failCodeScope": "station",
    },
}


def get_station_route_config(path: str) -> Optional[Dict[str, Any]]:
    key = (path or "").strip()
    if key in STATION_ROUTE_CONFIGS:
        return STATION_ROUTE_CONFIGS[key]
    # /station-op/OP10 等动态子路由沿用 /station-op 配置
    if key.startswith("/station-op/"):
        return STATION_ROUTE_CONFIGS.get("/station-op")
    if key.startswith("/station/"):
        return STATION_ROUTE_CONFIGS.get("/station/op")
    return None


def validate_station_route_configs() -> None:
    forbidden = {"role", "role_code", "roleCode"}
    for path, cfg in STATION_ROUTE_CONFIGS.items():
        if forbidden.intersection(cfg or {}):
            raise RuntimeError(f"[station-route-config] {path} 不应包含角色字段")

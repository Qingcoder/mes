"""流程模板存储：可复用工艺路线模板。使用独立 JSON，原子写入。"""
import json
import os
import threading
from datetime import datetime
from typing import Any, Dict, List

DATA_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "flow_templates.json")
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def _read() -> Dict[str, Any]:
    if not os.path.exists(DATA_FILE):
        return {"templates": []}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"templates": []}


def _write(config: Dict[str, Any]) -> None:
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)


def list_templates() -> List[Dict[str, Any]]:
    with _LOCK:
        return _read().get("templates", [])


def save_template(payload: Dict[str, Any], actor: str) -> Dict[str, Any]:
    with _LOCK:
        config = _read()
        items = config.setdefault("templates", [])
        tpl_id = str(payload.get("id") or "")
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValueError("模板名称不能为空")
        stations = payload.get("stations") or []
        if not isinstance(stations, list) or not stations:
            raise ValueError("模板至少需要一个站点")
        row = next((x for x in items if x.get("id") == tpl_id), None)
        if not row:
            versions = [int(x.get("version") or 1) for x in items if x.get("name") == name]
            row = {
                "id": "tpl_" + datetime.utcnow().strftime("%Y%m%d%H%M%S"),
                "name": name,
                "version": max(versions, default=0) + 1,
                "createdBy": actor,
                "createdAt": _now(),
            }
            items.append(row)
        row.update({
            "name": name,
            "family": str(payload.get("family") or ""),
            "enabled": bool(payload.get("enabled", True)),
            "source": str(payload.get("source") or ""),
            "stations": stations,
            "failCodes": payload.get("failCodes") or [],
            "params": payload.get("params") or [],
            "relatedEquipment": payload.get("relatedEquipment") or [],
            "relatedPersons": payload.get("relatedPersons") or [],
            "updatedBy": actor,
            "updatedAt": _now(),
        })
        _write(config)
        return row


def save_as_new_version(tpl_id: str, actor: str) -> Dict[str, Any]:
    with _LOCK:
        config = _read()
        items = config.setdefault("templates", [])
        source = next((x for x in items if x.get("id") == tpl_id), None)
        if not source:
            raise ValueError("模板不存在")
        clone = dict(source)
        clone["id"] = "tpl_" + datetime.utcnow().strftime("%Y%m%d%H%M%S")
        clone["version"] = int(source.get("version") or 1) + 1
        clone["createdBy"] = actor
        clone["createdAt"] = _now()
        clone["updatedBy"] = actor
        clone["updatedAt"] = _now()
        source["enabled"] = False
        items.append(clone)
        _write(config)
        return clone

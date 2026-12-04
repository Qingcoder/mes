"""流程图口径模板（来源：戴盟MES设计稿/新建 DOCX 文档.docx）。

夹爪测试站 → OK 去外参标定站 / 不 OK 去维修站
维修站 → 维修 OK 回原测试站；外观/打胶 OK 跳过功能检测去外参
外参标定站 → OK 去数采站 / 不良去维修站或夹爪测试站
数采站 → 合格入库包装 / 不良待分析

仅作为 DAG 编排的初始边模板，不自动覆盖现有配置。
"""
from typing import Any, Dict, List

FLOW_EDGES: List[Dict[str, Any]] = [
    {"id": "tpl_clamp_ok", "source": "OP10", "target": "OP20",
     "condition": {"type": "result", "expr": "OK", "label": "夹爪测试合格"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
    {"id": "tpl_clamp_fail", "source": "OP10", "target": "R100",
     "condition": {"type": "result", "expr": "NG", "label": "夹爪测试不良"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
    {"id": "tpl_repair_back", "source": "R100", "target": "OP10",
     "condition": {"type": "result", "expr": "OK", "label": "维修OK回测试站"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
    {"id": "tpl_repair_appearance", "source": "R100", "target": "OP20",
     "condition": {"type": "manual", "expr": "APPEARANCE_OK", "label": "外观/打胶OK，跳过功能检测去外参"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
    {"id": "tpl_ext_ok", "source": "OP20", "target": "OP30",
     "condition": {"type": "result", "expr": "OK", "label": "外参标定合格"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
    {"id": "tpl_ext_fail_repair", "source": "OP20", "target": "R100",
     "condition": {"type": "manual", "expr": "FAIL_TO_REPAIR", "label": "外参不良去维修站"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
    {"id": "tpl_ext_fail_clamp", "source": "OP20", "target": "OP10",
     "condition": {"type": "manual", "expr": "FAIL_TO_CLAMP", "label": "外参不良回夹爪测试站"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
    {"id": "tpl_daq_ok", "source": "OP30", "target": "PK10",
     "condition": {"type": "result", "expr": "OK", "label": "数采合格入库包装"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
    {"id": "tpl_daq_hold", "source": "OP30", "target": "R100",
     "condition": {"type": "manual", "expr": "ANALYZE", "label": "数采不良待分析"},
     "scope": {"level": "flow", "productCode": ""}, "joinRule": "any"},
]


def flow_edges(codes: set[str] | None = None) -> List[Dict[str, Any]]:
    """返回模板边；若给定站点编码集合，只保留两端都存在的边。"""
    if not codes:
        return [dict(e) for e in FLOW_EDGES]
    upper = {str(c or "").upper() for c in codes}
    return [dict(e) for e in FLOW_EDGES
            if str(e["source"]).upper() in upper and str(e["target"]).upper() in upper]

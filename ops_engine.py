"""Operable floor open/linkage rules and alerts."""

from __future__ import annotations

from typing import Any

from models import INACTIVE_FLOORS, OPERATIONAL_FLOOR_CAPACITY, is_operational_floor

RULES = [
    {
        "id": "link_f19_when_f17_high",
        "name": "17楼高峰联动19楼",
        "condition": "F17 实时到场 >= 75% 物理容量",
        "action": "open_floor",
        "target_floor": "F19",
    },
    {
        "id": "f17_core_only_low",
        "name": "17楼低负载核心区",
        "condition": "F17 实时到场 < 40% 物理容量",
        "action": "restrict_zones",
        "target_floor": "F17",
    },
    {
        "id": "f15_sales_only",
        "name": "15楼销售专区",
        "condition": "always",
        "action": "dedicated",
        "target_floor": "F15",
    },
    {
        "id": "energy_low_occupancy",
        "name": "低到场节能",
        "condition": "floor onsite < 20% physical capacity",
        "action": "energy_saving",
    },
]


def _realtime_load(floor: dict[str, Any]) -> float:
    physical = floor.get("physical_capacity") or OPERATIONAL_FLOOR_CAPACITY.get(floor["id"], floor.get("capacity", 0))
    if floor["id"] in INACTIVE_FLOORS:
        return 0.0
    if physical <= 0:
        return 0.0
    return round((floor.get("onsite", 0) / physical) * 100, 1)


def evaluate_ops(floors: list[dict[str, Any]], seats: list[dict[str, Any]]) -> dict[str, Any]:
    del seats  # ledger seats used for portfolio stats elsewhere
    floor_map = {f["id"]: f for f in floors}
    alerts: list[dict[str, Any]] = []
    recommendations: list[dict[str, Any]] = []

    f17 = floor_map.get("F17")
    f19 = floor_map.get("F19")

    if f17:
        load17 = _realtime_load(f17)
        if load17 >= 75:
            alerts.append(
                {
                    "level": "warning",
                    "code": "F17_HIGH_LOAD",
                    "message": f"17楼实时到场 {f17.get('onsite', 0)}/{f17.get('physical_capacity', 28)} 人（{load17}%），建议引导至 19 楼。",
                    "floor_id": "F17",
                }
            )
            recommendations.append(
                {
                    "floor_id": "F19",
                    "action": "open_floor",
                    "priority": "P2",
                    "reason": "17楼实时到场达到联动阈值（≥75% 物理容量）",
                    "suggested_open_rate": 100,
                }
            )
        elif load17 < 40 and f17.get("onsite", 0) > 0:
            recommendations.append(
                {
                    "floor_id": "F17",
                    "action": "restrict_zones",
                    "priority": "P1",
                    "reason": f"17楼实时到场 {load17}% 较低，可收缩开放区域节能。",
                }
            )

    if f19:
        load19 = _realtime_load(f19)
        if load19 > 50:
            alerts.append(
                {
                    "level": "info",
                    "code": "F19_BUSY",
                    "message": f"19楼实时到场 {f19.get('onsite', 0)}/{f19.get('physical_capacity', 28)} 人（{load19}%）。",
                    "floor_id": "F19",
                }
            )

    recommendations.append(
        {
            "floor_id": "F15",
            "action": "dedicated_sales",
            "priority": "P3",
            "reason": "15楼为销售功能专区，台账客户与共享到场分开统计。",
        }
    )

    for floor in floors:
        if floor["id"] in INACTIVE_FLOORS:
            continue
        load = _realtime_load(floor)
        customers = floor.get("customer_count", floor.get("lease_active", 0))
        if floor.get("physical_capacity", 0) > 0 and load < 20 and floor.get("onsite", 0) == 0:
            alerts.append(
                {
                    "level": "info",
                    "code": "ENERGY_SAVE",
                    "message": f"{floor['name']} 签约客户 {customers} 人，当前无实时到场，建议节能模式。",
                    "floor_id": floor["id"],
                }
            )

    return {
        "rules": RULES,
        "alerts": alerts,
        "recommendations": recommendations,
        "floor_metrics": [
            {
                "floor_id": f["id"],
                "name": f["name"],
                "onsite_load_pct": _realtime_load(f),
                "customer_count": f.get("customer_count", f.get("lease_active", 0)),
                "physical_capacity": f.get("physical_capacity", f.get("capacity", 0)),
                "status": f["status"],
            }
            for f in floors
        ],
    }

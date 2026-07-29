"""Load workstation ledger from 工位台账_最终版.csv."""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "工位台账_最终版.csv"

LEASE_PRIORITY = {
    "租期中": 5,
    "未起租": 4,
    "待交付": 3,
    "信息不全": 2,
    "已到期": 1,
    "": 0,
}

LEASE_TO_SEAT_STATUS = {
    "租期中": "occupied",
    "未起租": "booked",
    "待交付": "booked",
    "已到期": "available",
    "信息不全": "available",
    "": "available",
}

FLOOR_META: dict[str, dict[str, Any]] = {
    "3": {
        "name": "3楼储备层",
        "bookable": False,
        "status": "暂未投用",
        "energy_mode": "未开放",
        "physical_capacity": 60,
        "inactive": True,
    },
    "11": {
        "name": "11楼创业空间层",
        "bookable": False,
        "status": "暂未投用",
        "energy_mode": "未开放",
        "physical_capacity": 30,
        "inactive": True,
    },
    "15": {
        "name": "15楼销售功能专区",
        "bookable": False,
        "status": "专区开放",
        "energy_mode": "预约开启",
        "physical_capacity": 14,
    },
    "17": {
        "name": "17楼主共享办公层",
        "bookable": True,
        "status": "主开放",
        "energy_mode": "标准模式",
        "physical_capacity": 28,
    },
    "19": {
        "name": "19楼办公与接待层",
        "bookable": True,
        "status": "联动开放",
        "energy_mode": "弹性模式",
        "physical_capacity": 34,
    },
}

ZONE_LABELS = {
    "K": "开放工位区",
    "V": "VIP工位区",
}


def _normalize_row(row: dict[str, str]) -> dict[str, str]:
    return {k: (v or "").strip() for k, v in row.items()}


def _seat_code(row: dict[str, str]) -> str:
    return (row.get("工位编号") or row.get("座位号") or "").strip()


def _floor_num(row: dict[str, str]) -> str:
    floor = row.get("楼层", "").strip()
    if floor.isdigit():
        return floor
    code = _seat_code(row)
    match = re.match(r"(\d+)-", code)
    return match.group(1) if match else ""


def _zone_type(seat_code: str) -> str:
    match = re.match(r"\d+-([A-Z]+)", seat_code)
    return match.group(1) if match else "K"


def _pick_best_order(orders: list[dict[str, str]]) -> dict[str, str]:
    return max(
        orders,
        key=lambda r: (
            LEASE_PRIORITY.get(r.get("租约状态", ""), 0),
            r.get("起租时间", ""),
            r.get("报单时间", ""),
        ),
    )


def load_ledger_rows(path: Path | None = None) -> list[dict[str, str]]:
    csv_path = path or CSV_PATH
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        return [_normalize_row(row) for row in csv.DictReader(handle)]


def compute_customer_metrics(leases: list[dict[str, Any]]) -> dict[str, Any]:
    all_ids: set[str] = set()
    by_floor: dict[str, set[str]] = defaultdict(set)
    for lease in leases:
        customer_id = lease.get("customer_id", "")
        floor_id = lease.get("floor_id", "")
        if customer_id:
            all_ids.add(customer_id)
            if floor_id:
                by_floor[floor_id].add(customer_id)
    return {
        "customer_total": len(all_ids),
        "by_floor": {floor_id: len(ids) for floor_id, ids in by_floor.items()},
    }


def build_ledger_dataset(path: Path | None = None) -> dict[str, Any]:
    rows = load_ledger_rows(path)
    seat_orders: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    leases: list[dict[str, Any]] = []
    order_counts: dict[str, int] = defaultdict(int)

    for row in rows:
        floor = _floor_num(row)
        seat_code = _seat_code(row)
        order_id = row.get("订单号", "")
        if not order_id:
            continue

        order_counts[order_id] += 1
        suffix = order_counts[order_id]
        lease_id = order_id if suffix == 1 else f"{order_id}#{suffix}"

        lease = {
            "id": lease_id,
            "order_id": order_id,
            "fulfillment_id": row.get("履约单号", ""),
            "customer_id": row.get("客户ID", ""),
            "customer_name": row.get("客户名称", ""),
            "company_name": row.get("公司名称", ""),
            "advisor": row.get("服务顾问", ""),
            "package_name": row.get("套餐名称", ""),
            "order_time": row.get("报单时间", ""),
            "lease_start": row.get("起租时间", ""),
            "lease_end": row.get("租期结束时间", ""),
            "actual_lease_end": row.get("实际租期结束", ""),
            "audit_status": row.get("租约审核状态", ""),
            "audit_pass_time": row.get("审核通过时间", ""),
            "delivery_status": row.get("交付状态", ""),
            "lease_status": row.get("租约状态", ""),
            "floor_num": floor,
            "floor_id": f"F{floor}" if floor else "",
            "seat_label": row.get("座位号", ""),
            "seat_sort": row.get("座位排序值", ""),
            "seat_code": seat_code,
            "system_seat_code": row.get("系统工位编码", ""),
            "seat_address": row.get("工位地址", ""),
            "repeat_purchase": row.get("是否重复购买", ""),
            "repeat_type": row.get("重复购买类型", ""),
            "move_in_date": row.get("入驻日期", ""),
            "stamp_date": row.get("厘印日期", ""),
            "data_source": row.get("数据来源", ""),
            "data_completeness": row.get("数据完整度", ""),
            "follow_up_note": row.get("跟进备注", ""),
        }
        leases.append(lease)

        if floor and seat_code and floor.isdigit():
            seat_orders[(floor, seat_code)].append(row)

    seats: list[dict[str, Any]] = []
    floor_stats: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for (floor, seat_code), orders in sorted(seat_orders.items(), key=lambda x: (int(x[0][0]), x[0][1])):
        best = _pick_best_order(orders)
        lease_status = best.get("租约状态", "")
        zone_key = _zone_type(seat_code)
        floor_id = f"F{floor}"
        meta = FLOOR_META.get(floor, {})
        seat = {
            "id": seat_code,
            "floor_id": floor_id,
            "name": seat_code,
            "zone": ZONE_LABELS.get(zone_key, "开放工位区"),
            "zone_code": f"{floor_id}-{zone_key}",
            "resource_type": "VIP工位" if zone_key == "V" else "开放工位",
            "status": lease_status or "未分配",
            "price": 0,
            "seats": 1,
            "seat_kind": "ledger",
            "lease_status": lease_status,
            "tenant_name": best.get("客户名称", ""),
            "company_name": best.get("公司名称", ""),
            "package_name": best.get("套餐名称", ""),
            "lease_start": best.get("起租时间", ""),
            "lease_end": best.get("租期结束时间", ""),
            "delivery_status": best.get("交付状态", ""),
            "primary_order_id": best.get("订单号", ""),
        }
        seats.append(seat)
        floor_stats[floor][lease_status] += 1
        floor_stats[floor]["total"] += 1
        if lease_status == "租期中":
            floor_stats[floor]["active"] += 1

    customer_metrics = compute_customer_metrics(leases)

    floors: list[dict[str, Any]] = []
    for floor in sorted(FLOOR_META.keys(), key=int):
        stats = floor_stats.get(floor, {})
        meta = FLOOR_META[floor]
        physical = meta.get("physical_capacity", 0)
        lease_in_term = stats.get("租期中", 0)
        customer_total = customer_metrics["by_floor"].get(f"F{floor}", 0)
        floors.append(
            {
                "id": f"F{floor}",
                "name": meta["name"],
                "capacity": physical,
                "physical_capacity": physical,
                "inactive": meta.get("inactive", False),
                "customer_count": customer_total,
                "customer_total": customer_total,
                "lease_in_term": lease_in_term,
                "open_rate": 0,
                "onsite": 0,
                "energy_mode": meta["energy_mode"],
                "status": meta["status"],
                "bookable": meta["bookable"],
                "layout_zones": [
                    f"签约客户 {customer_total} 人",
                    f"租期中 {lease_in_term}",
                    f"待交付 {stats.get('待交付', 0)}",
                ] if not meta.get("inactive") else ["暂未投用 · 不计入可用工位"],
                "lease_active": lease_in_term,
                "lease_pending": stats.get("待交付", 0) + stats.get("未起租", 0),
                "lease_expired": stats.get("已到期", 0),
            }
        )

    lease_status_counts = defaultdict(int)
    for lease in leases:
        status = lease.get("lease_status") or "未知"
        lease_status_counts[status] += 1

    return {
        "floors": floors,
        "seats": seats,
        "leases": leases,
        "stats": {
            "lease_rows": len(leases),
            "unique_seats": len(seats),
            "customer_total": customer_metrics["customer_total"],
            "customers_by_floor": customer_metrics["by_floor"],
            "lease_status_counts": dict(lease_status_counts),
            "source_file": str(CSV_PATH.name),
        },
    }

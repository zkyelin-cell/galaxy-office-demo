"""SQLite persistence for Galaxy Tower demo."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from booking_engine import floor_availability, get_time_config
from models import (
    BOOKABLE_FLOORS,
    INACTIVE_FLOORS,
    OPERATIONAL_FLOOR_CAPACITY,
    TOTAL_AVAILABLE_SEATS,
    compute_available_seats,
    is_operational_floor,
    operational_capacity,
)
from ledger_loader import build_ledger_dataset, compute_customer_metrics

BASE_DIR = Path(__file__).resolve().parent


def _is_vercel_runtime() -> bool:
    """True only inside a live serverless invocation, not during Vercel build."""
    return bool(os.environ.get("VERCEL") and os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))


def get_db_path() -> Path:
    """Local dev uses data/galaxy.db; Vercel runtime copies bundled DB to /tmp."""
    if _is_vercel_runtime():
        tmp_db = Path("/tmp/galaxy.db")
        if not tmp_db.exists():
            bundled = BASE_DIR / "data" / "galaxy.db"
            if bundled.exists():
                shutil.copy2(bundled, tmp_db)
        return tmp_db
    db_path = BASE_DIR / "data" / "galaxy.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS floors (
            id TEXT PRIMARY KEY,
            payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS seats (
            id TEXT PRIMARY KEY,
            floor_id TEXT NOT NULL,
            payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS bookings (
            id TEXT PRIMARY KEY,
            payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS access_events (
            id TEXT PRIMARY KEY,
            payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS leases (
            id TEXT PRIMARY KEY,
            floor_id TEXT,
            payload TEXT NOT NULL
        );
        """
    )



def _needs_reseed(conn: sqlite3.Connection) -> bool:
    version = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    if not version or version["value"] != "5":
        return True
    row = conn.execute("SELECT COUNT(*) AS c FROM seats").fetchone()
    if not row or row["c"] == 0:
        return True
    sample = conn.execute("SELECT payload FROM seats LIMIT 1").fetchone()
    if not sample:
        return True
    seat = json.loads(sample["payload"])
    return seat.get("seat_kind") != "ledger"


def _clear_all(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DELETE FROM access_events;
        DELETE FROM bookings;
        DELETE FROM leases;
        DELETE FROM seats;
        DELETE FROM floors;
        DELETE FROM meta;
        """
    )
    conn.commit()


def seed_if_empty(conn: sqlite3.Connection) -> None:
    if _needs_reseed(conn):
        _clear_all(conn)
    else:
        row = conn.execute("SELECT COUNT(*) AS c FROM seats").fetchone()
        if row and row["c"] > 0:
            return

    today = datetime.now().strftime("%Y-%m-%d")
    dataset = build_ledger_dataset()
    floors = dataset["floors"]
    seats = dataset["seats"]
    leases = dataset["leases"]

    for floor in floors:
        conn.execute("INSERT INTO floors(id, payload) VALUES (?, ?)", (floor["id"], json.dumps(floor, ensure_ascii=False)))
    for seat in seats:
        conn.execute(
            "INSERT INTO seats(id, floor_id, payload) VALUES (?, ?, ?)",
            (seat["id"], seat["floor_id"], json.dumps(seat, ensure_ascii=False)),
        )
    for lease in leases:
        conn.execute(
            "INSERT INTO leases(id, floor_id, payload) VALUES (?, ?, ?)",
            (lease["id"], lease.get("floor_id", ""), json.dumps(lease, ensure_ascii=False)),
        )

    conn.execute("INSERT INTO meta(key, value) VALUES ('schema_version', ?)", ("5",))
    conn.execute("INSERT INTO meta(key, value) VALUES ('data_source', ?)", (dataset["stats"]["source_file"],))
    conn.execute("INSERT INTO meta(key, value) VALUES ('next_booking_id', ?)", ("900001",))
    conn.execute("INSERT INTO meta(key, value) VALUES ('next_event_id', ?)", ("1",))
    conn.commit()


def _rows(table: str, conn: sqlite3.Connection, order: str = "id") -> list[dict[str, Any]]:
    return [json.loads(row["payload"]) for row in conn.execute(f"SELECT payload FROM {table} ORDER BY {order}")]


def load_state(conn: sqlite3.Connection) -> dict[str, Any]:
    next_booking = conn.execute("SELECT value FROM meta WHERE key = 'next_booking_id'").fetchone()
    next_event = conn.execute("SELECT value FROM meta WHERE key = 'next_event_id'").fetchone()
    data_source = conn.execute("SELECT value FROM meta WHERE key = 'data_source'").fetchone()
    return {
        "floors": _rows("floors", conn),
        "seats": _rows("seats", conn),
        "bookings": _rows("bookings", conn, "id DESC"),
        "leases": _rows("leases", conn, "id DESC"),
        "events": _rows("access_events", conn, "id DESC"),
        "next_booking_id": int(next_booking["value"]) if next_booking else 900001,
        "next_event_id": int(next_event["value"]) if next_event else 100,
        "data_source": data_source["value"] if data_source else "",
    }


def save_json(conn: sqlite3.Connection, table: str, item_id: str, payload: dict[str, Any], extra: dict[str, Any] | None = None) -> None:
    if extra:
        sets = ", ".join(f"{k} = ?" for k in extra)
        values = list(extra.values()) + [json.dumps(payload, ensure_ascii=False), item_id]
        conn.execute(f"UPDATE {table} SET {sets}, payload = ? WHERE id = ?", values)
    else:
        conn.execute(f"UPDATE {table} SET payload = ? WHERE id = ?", (json.dumps(payload, ensure_ascii=False), item_id))
    conn.commit()


def insert_json(conn: sqlite3.Connection, table: str, item_id: str, payload: dict[str, Any], extra: dict[str, Any] | None = None) -> None:
    if extra:
        cols = ["id"] + list(extra.keys()) + ["payload"]
        vals = [item_id] + list(extra.values()) + [json.dumps(payload, ensure_ascii=False)]
        conn.execute(f"INSERT INTO {table}({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", vals)
    else:
        conn.execute(f"INSERT INTO {table}(id, payload) VALUES (?, ?)", (item_id, json.dumps(payload, ensure_ascii=False)))
    conn.commit()


def save_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, value))
    conn.commit()


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def parse_date_range(start_date: str = "", end_date: str = "") -> tuple[str, str]:
    today = today_str()
    start = start_date or today
    end = end_date or start
    if start > end:
        start, end = end, start
    return start, end


def booking_in_date_range(booking: dict[str, Any], start_date: str, end_date: str) -> bool:
    booking_date = booking.get("date") or booking.get("created_at", "")[:10]
    return start_date <= booking_date <= end_date


def event_in_date_range(event: dict[str, Any], start_date: str, end_date: str) -> bool:
    event_date = (event.get("timestamp") or "")[:10]
    return start_date <= event_date <= end_date


def lease_in_date_range(lease: dict[str, Any], start_date: str, end_date: str, field: str = "lease_start") -> bool:
    value = (lease.get(field) or "")[:10]
    if not value:
        return True
    return start_date <= value <= end_date


def _parse_lease_date(value: str) -> datetime | None:
    raw = (value or "")[:10]
    if len(raw) < 10:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d")
    except ValueError:
        return None


def _expiry_urgency(days_left: int) -> str:
    if days_left <= 30:
        return "critical"
    if days_left <= 60:
        return "warning"
    return "info"


def query_expiring_customers(
    conn: sqlite3.Connection,
    floor_id: str = "",
    days: int = 90,
    keyword: str = "",
    limit: int = 200,
) -> dict[str, Any]:
    state = load_state(conn)
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    active_statuses = {"租期中", "未起租"}
    key_lower = keyword.lower().strip()

    candidates: list[dict[str, Any]] = []
    for lease in state["leases"]:
        if lease.get("lease_status") not in active_statuses:
            continue
        if floor_id and lease.get("floor_id") != floor_id:
            continue
        end_dt = _parse_lease_date(lease.get("lease_end") or lease.get("actual_lease_end", ""))
        if not end_dt:
            continue
        days_left = (end_dt - today).days
        if days_left < 0 or days_left > days:
            continue
        if key_lower:
            haystack = " ".join([
                lease.get("customer_name", ""),
                lease.get("company_name", ""),
                lease.get("package_name", ""),
                lease.get("advisor", ""),
                lease.get("customer_id", ""),
                lease.get("seat_code", ""),
                lease.get("follow_up_note", ""),
            ]).lower()
            if key_lower not in haystack:
                continue
        candidates.append({
            **lease,
            "lease_end_date": end_dt.strftime("%Y-%m-%d"),
            "days_left": days_left,
            "urgency": _expiry_urgency(days_left),
        })

    candidates.sort(key=lambda x: (x["days_left"], x.get("lease_end_date", "")))

    # 同一客户保留最近到期的一条
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for lease in candidates:
        key = lease.get("customer_id") or lease.get("customer_name") or lease.get("id")
        if key in seen:
            continue
        seen.add(key)
        items.append(lease)

    summary = {"critical": 0, "warning": 0, "info": 0}
    for item in items:
        summary[item["urgency"]] = summary.get(item["urgency"], 0) + 1

    return {
        "total": len(items),
        "days_window": days,
        "summary": summary,
        "items": items[:limit],
    }


def sync_seat_statuses(conn: sqlite3.Connection) -> None:
    state = load_state(conn)
    for seat in state["seats"]:
        if seat.get("seat_kind") != "ledger":
            continue
        seat["status"] = seat.get("lease_status") or "未分配"
        save_json(conn, "seats", seat["id"], seat, {"floor_id": seat["floor_id"]})


def sync_floor_onsite(conn: sqlite3.Connection, target_date: str | None = None) -> None:
    state = load_state(conn)
    date = target_date or today_str()
    is_today = date == today_str()
    for floor in state["floors"]:
        day_bookings = [
            b for b in state["bookings"]
            if b["floor_id"] == floor["id"] and b["date"] == date
        ]
        if is_today:
            using = len([b for b in day_bookings if b["status"] == "使用中"])
            reserved = len([b for b in day_bookings if b["status"] == "已预约"])
        else:
            using = len([b for b in day_bookings if b["status"] in {"使用中", "已完成"}])
            reserved = len([b for b in day_bookings if b["status"] == "已预约"])
        floor["onsite"] = using
        floor["reserved"] = reserved
        save_json(conn, "floors", floor["id"], floor)


def build_dashboard(conn: sqlite3.Connection, date: str = "") -> dict[str, Any]:
    view_date = date or today_str()
    sync_floor_onsite(conn, view_date)
    sync_seat_statuses(conn)
    state = load_state(conn)
    day_bookings = [b for b in state["bookings"] if b["date"] == view_date]
    is_today = view_date == today_str()
    total_capacity = operational_capacity()
    operational_floors = [f for f in state["floors"] if is_operational_floor(f["id"])]
    total_onsite = sum(f.get("onsite", 0) for f in operational_floors)
    total_reserved = sum(f.get("reserved", 0) for f in operational_floors)
    available_seats = compute_available_seats(total_onsite, total_reserved)
    in_use = total_capacity - available_seats
    utilization = round((in_use / total_capacity) * 100, 1) if total_capacity else 0
    total_minutes = sum(
        b.get("duration_minutes", 0)
        for b in day_bookings
        if b["status"] in {"已预约", "使用中", "已完成"}
    )

    hourly = {f"{h:02d}:00": 0 for h in range(9, 22)}
    for booking in day_bookings:
        if booking["status"] in {"已预约", "使用中", "已完成"}:
            hour_key = f"{booking.get('start_time', '09:00')[:2]}:00"
            if hour_key in hourly:
                hourly[hour_key] += 1

    customer_metrics = compute_customer_metrics(state["leases"])
    floor_details: list[dict[str, Any]] = []
    for floor in state["floors"]:
        floor_seats = [s for s in state["seats"] if s["floor_id"] == floor["id"]]
        lease_counts: dict[str, int] = {}
        for seat in floor_seats:
            status = seat.get("lease_status") or "未知"
            lease_counts[status] = lease_counts.get(status, 0) + 1
        floor_details.append({
            **floor,
            "customer_count": customer_metrics["by_floor"].get(floor["id"], floor.get("customer_count", 0)),
            "lease_breakdown": lease_counts,
        })

    lease_active = len([l for l in state["leases"] if l.get("lease_status") == "租期中"])
    lease_pending = len([l for l in state["leases"] if l.get("lease_status") in {"待交付", "未起租"}])

    return {
        "view_date": view_date,
        "is_today": is_today,
        "total_capacity": total_capacity,
        "physical_capacity": total_capacity,
        "available_seats": available_seats,
        "in_use_seats": in_use,
        "total_onsite": total_onsite,
        "utilization_pct": utilization,
        "today_orders": len(day_bookings),
        "today_minutes": total_minutes,
        "today_checkins": len([
            e for e in state["events"]
            if e["event_type"] == "checkin" and e["timestamp"].startswith(view_date)
        ]),
        "hourly": hourly,
        "floors": floor_details,
        "ledger_seat_count": len(state["seats"]),
        "lease_total": len(state["leases"]),
        "lease_active": lease_active,
        "lease_pending": lease_pending,
        "customer_total": customer_metrics["customer_total"],
        "data_source": state.get("data_source", ""),
    }


def get_time_config_payload() -> dict[str, Any]:
    return get_time_config()


def get_floor_availability_list(
    conn: sqlite3.Connection,
    date: str,
    start_time: str,
    end_time: str,
) -> list[dict[str, Any]]:
    state = load_state(conn)
    result = []
    for floor in state["floors"]:
        if not floor.get("bookable"):
            continue
        avail = floor_availability(floor["id"], date, start_time, end_time, state["bookings"])
        avail["name"] = floor["name"]
        avail["status"] = floor["status"]
        result.append(avail)
    return result


def build_ops_overview(conn: sqlite3.Connection, date: str = "") -> dict[str, Any]:
    view_date = date or today_str()
    sync_floor_onsite(conn, view_date)
    sync_seat_statuses(conn)
    state = load_state(conn)
    day_bookings = [b for b in state["bookings"] if b["date"] == view_date]
    is_today = view_date == today_str()

    from ops_engine import evaluate_ops

    ops = evaluate_ops(state["floors"], state["seats"])
    alert_by_floor = {a["floor_id"]: a["level"] for a in ops["alerts"]}

    customer_metrics = compute_customer_metrics(state["leases"])
    floor_details: list[dict[str, Any]] = []
    for floor in state["floors"]:
        metrics = next((m for m in ops["floor_metrics"] if m["floor_id"] == floor["id"]), {})
        floor_details.append({
            **floor,
            **metrics,
            "customer_count": customer_metrics["by_floor"].get(floor["id"], floor.get("customer_count", 0)),
            "alert_level": alert_by_floor.get(floor["id"]),
        })

    using_now = [b for b in day_bookings if b["status"] == "使用中"] if is_today else []
    reserved = [b for b in day_bookings if b["status"] == "已预约"]
    if not is_today:
        using_now = [b for b in day_bookings if b["status"] in {"使用中", "已完成"}]
    total_capacity = operational_capacity()
    operational_floors = [f for f in state["floors"] if is_operational_floor(f["id"])]
    total_onsite = sum(f.get("onsite", 0) for f in operational_floors)
    total_reserved = sum(f.get("reserved", 0) for f in operational_floors)
    available_seats = compute_available_seats(total_onsite, total_reserved)
    in_use = total_capacity - available_seats
    utilization = round((in_use / total_capacity) * 100, 1) if total_capacity else 0

    critical_count = len([a for a in ops["alerts"] if a["level"] == "critical"])
    warning_count = len([a for a in ops["alerts"] if a["level"] == "warning"])
    if critical_count:
        health, health_label = "critical", "需立即处理"
    elif warning_count:
        health, health_label = "warning", "需关注"
    elif ops["alerts"]:
        health, health_label = "info", "运行正常（有提示）"
    else:
        health, health_label = "normal", "运行正常"

    status_breakdown: dict[str, int] = {}
    for booking in day_bookings:
        status_breakdown[booking["status"]] = status_breakdown.get(booking["status"], 0) + 1

    hourly = {f"{h:02d}:00": 0 for h in range(9, 22)}
    for booking in day_bookings:
        if booking["status"] in {"已预约", "使用中", "已完成"}:
            hour_key = f"{booking.get('start_time', '09:00')[:2]}:00"
            if hour_key in hourly:
                hourly[hour_key] += 1

    active_orders = sorted(
        using_now + reserved,
        key=lambda b: (0 if b["status"] == "使用中" else 1, b.get("start_time", "")),
    )[:20]

    day_events = [e for e in state["events"] if event_in_date_range(e, view_date, view_date)]

    expiring = query_expiring_customers(conn, days=90, limit=20)
    expiring_alerts: list[dict[str, Any]] = []
    if expiring["summary"].get("critical", 0):
        expiring_alerts.append({
            "level": "warning",
            "code": "LEASE_EXPIRING_CRITICAL",
            "message": f"30 天内即将到期客户 {expiring['summary']['critical']} 人，请优先跟进续租。",
            "floor_id": "ALL",
        })
    if expiring["summary"].get("warning", 0):
        expiring_alerts.append({
            "level": "info",
            "code": "LEASE_EXPIRING_SOON",
            "message": f"60 天内即将到期客户 {expiring['summary']['warning']} 人，建议提前触达。",
            "floor_id": "ALL",
        })

    merged_alerts = expiring_alerts + ops["alerts"]
    merged_warning = warning_count + len(expiring_alerts)

    return {
        "view_date": view_date,
        "is_today": is_today,
        "summary": {
            "health": health,
            "health_label": health_label,
            "total_capacity": total_capacity,
            "physical_capacity": total_capacity,
            "available_seats": available_seats,
            "in_use_seats": in_use,
            "total_onsite": total_onsite,
            "utilization_pct": utilization,
            "today_orders": len(day_bookings),
            "using_now": len(using_now),
            "reserved": len(reserved),
            "alert_count": len(merged_alerts),
            "critical_count": critical_count,
            "warning_count": merged_warning,
            "bookable_floors": len([f for f in state["floors"] if f.get("bookable")]),
            "lease_total": len(state["leases"]),
            "lease_active": len([l for l in state["leases"] if l.get("lease_status") == "租期中"]),
            "lease_pending": len([l for l in state["leases"] if l.get("lease_status") in {"待交付", "未起租"}]),
            "customer_total": compute_customer_metrics(state["leases"])["customer_total"],
            "ledger_seat_count": len(state["seats"]),
            "data_source": state.get("data_source", ""),
            "expiring_total": expiring["total"],
            "expiring_critical": expiring["summary"].get("critical", 0),
            "expiring_warning": expiring["summary"].get("warning", 0),
            "expiring_info": expiring["summary"].get("info", 0),
        },
        "floors": floor_details,
        "alerts": merged_alerts,
        "recommendations": ops["recommendations"],
        "active_orders": active_orders,
        "expiring_customers": expiring["items"],
        "expiring_summary": expiring["summary"],
        "expiring_days_window": expiring["days_window"],
        "recent_events": day_events[:15],
        "status_breakdown": status_breakdown,
        "hourly": hourly,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def query_ledger(
    conn: sqlite3.Connection,
    floor_id: str = "",
    lease_status: str = "",
    delivery_status: str = "",
    keyword: str = "",
    limit: int = 200,
    lease_start_from: str = "",
    lease_start_to: str = "",
) -> dict[str, Any]:
    state = load_state(conn)
    leases = state["leases"]
    if floor_id:
        leases = [l for l in leases if l.get("floor_id") == floor_id]
    if lease_status:
        leases = [l for l in leases if l.get("lease_status") == lease_status]
    if delivery_status:
        leases = [l for l in leases if l.get("delivery_status") == delivery_status]
    if lease_start_from or lease_start_to:
        start, end = parse_date_range(lease_start_from, lease_start_to)
        leases = [l for l in leases if lease_in_date_range(l, start, end, "lease_start")]
    if keyword:
        key = keyword.lower()
        leases = [
            l for l in leases
            if key in (l.get("customer_name") or "").lower()
            or key in (l.get("company_name") or "").lower()
            or key in (l.get("seat_code") or "").lower()
            or key in (l.get("id") or "").lower()
        ]

    status_counts: dict[str, int] = {}
    for lease in state["leases"]:
        status = lease.get("lease_status") or "未知"
        status_counts[status] = status_counts.get(status, 0) + 1

    return {
        "total": len(leases),
        "all_total": len(state["leases"]),
        "status_counts": status_counts,
        "items": leases[:limit],
        "data_source": state.get("data_source", ""),
    }


def _norm(value: str) -> str:
    return (value or "").strip()


def _same_customer_name(a: str, b: str) -> bool:
    return _norm(a) == _norm(b) and bool(_norm(a))


def build_customer_profile(
    conn: sqlite3.Connection,
    booking_id: str = "",
    lease_id: str = "",
    phone: str = "",
    customer_id: str = "",
    customer_name: str = "",
    date_from: str = "",
    date_to: str = "",
) -> dict[str, Any]:
    state = load_state(conn)
    start_date, end_date = parse_date_range(date_from, date_to) if (date_from or date_to) else ("", "")
    anchor_booking = next((b for b in state["bookings"] if b["id"] == booking_id), None) if booking_id else None
    anchor_lease = next((l for l in state["leases"] if l["id"] == lease_id), None) if lease_id else None

    resolved_phone = _norm(phone or (anchor_booking or {}).get("phone", ""))
    resolved_customer_id = _norm(customer_id or (anchor_lease or {}).get("customer_id", ""))
    resolved_name = _norm(
        customer_name
        or (anchor_booking or {}).get("customer_name")
        or (anchor_lease or {}).get("customer_name", "")
    )

    ledger_leases: list[dict[str, Any]] = []
    if resolved_customer_id:
        ledger_leases = [l for l in state["leases"] if l.get("customer_id") == resolved_customer_id]
    elif resolved_name:
        ledger_leases = [l for l in state["leases"] if _same_customer_name(l.get("customer_name", ""), resolved_name)]
    if anchor_lease and anchor_lease not in ledger_leases:
        ledger_leases = [anchor_lease] + ledger_leases

    if not resolved_name and ledger_leases:
        resolved_name = _norm(ledger_leases[0].get("customer_name", ""))
    if not resolved_customer_id and ledger_leases:
        resolved_customer_id = _norm(ledger_leases[0].get("customer_id", ""))

    scan_bookings: list[dict[str, Any]] = []
    if resolved_phone:
        scan_bookings = [b for b in state["bookings"] if b.get("phone") == resolved_phone]
    if resolved_name:
        by_name = [b for b in state["bookings"] if _same_customer_name(b.get("customer_name", ""), resolved_name)]
        seen = {b["id"] for b in scan_bookings}
        scan_bookings.extend(b for b in by_name if b["id"] not in seen)
    if anchor_booking and anchor_booking not in scan_bookings:
        scan_bookings = [anchor_booking] + scan_bookings
    if start_date and end_date:
        scan_bookings = [b for b in scan_bookings if booking_in_date_range(b, start_date, end_date)]
    scan_bookings.sort(key=lambda b: (b.get("date", ""), b.get("start_time", "")), reverse=True)

    seat_assignments: list[dict[str, Any]] = []
    if resolved_name:
        seat_assignments = [s for s in state["seats"] if _same_customer_name(s.get("tenant_name", ""), resolved_name)]
    elif resolved_customer_id:
        names = {_norm(l.get("customer_name", "")) for l in ledger_leases if l.get("customer_name")}
        seat_assignments = [s for s in state["seats"] if _norm(s.get("tenant_name", "")) in names]

    company_names = list({
        v for v in [
            (anchor_booking or {}).get("company_name"),
            (anchor_lease or {}).get("company_name"),
            *[b.get("company_name") for b in scan_bookings],
            *[l.get("company_name") for l in ledger_leases],
        ] if v
    })

    business_scopes = list({b.get("business_scope") for b in scan_bookings if b.get("business_scope")})
    packages = list({l.get("package_name") for l in ledger_leases if l.get("package_name")})
    advisors = list({l.get("advisor") for l in ledger_leases if l.get("advisor")})
    follow_up_notes = [l.get("follow_up_note") for l in ledger_leases if l.get("follow_up_note")]

    return {
        "customer_name": resolved_name or (scan_bookings[0]["customer_name"] if scan_bookings else "") or (ledger_leases[0]["customer_name"] if ledger_leases else ""),
        "phone": resolved_phone or (scan_bookings[0].get("phone") if scan_bookings else ""),
        "customer_id": resolved_customer_id or (ledger_leases[0].get("customer_id") if ledger_leases else ""),
        "company_names": company_names,
        "date_from": start_date or None,
        "date_to": end_date or None,
        "service_needs": {
            "business_scopes": business_scopes,
            "packages": packages,
            "advisors": advisors,
            "follow_up_notes": follow_up_notes,
            "summary": _build_service_summary(business_scopes, packages, follow_up_notes),
        },
        "scan_bookings": scan_bookings,
        "ledger_leases": ledger_leases,
        "seat_assignments": seat_assignments,
    }


def _build_service_summary(business_scopes: list[str], packages: list[str], follow_up_notes: list[str]) -> str:
    parts: list[str] = []
    if business_scopes:
        parts.append(f"扫码填写主营业务：{'；'.join(business_scopes)}")
    if packages:
        parts.append(f"台账套餐服务：{'；'.join(packages[:3])}" + ("…" if len(packages) > 3 else ""))
    if follow_up_notes:
        parts.append(f"跟进备注：{follow_up_notes[0][:80]}" + ("…" if len(follow_up_notes[0]) > 80 else ""))
    return " · ".join(parts) if parts else "暂无服务需求记录"


def get_floor_customers(
    conn: sqlite3.Connection,
    floor_id: str,
    limit: int = 100,
    keyword: str = "",
    lease_status: str = "",
) -> dict[str, Any]:
    state = load_state(conn)
    grouped: dict[str, dict[str, Any]] = {}
    key_lower = keyword.lower().strip()
    for lease in state["leases"]:
        if lease.get("floor_id") != floor_id:
            continue
        if lease_status and lease.get("lease_status") != lease_status:
            continue
        if key_lower:
            haystack = " ".join([
                lease.get("customer_name", ""),
                lease.get("company_name", ""),
                lease.get("package_name", ""),
                lease.get("customer_id", ""),
                lease.get("follow_up_note", ""),
            ]).lower()
            if key_lower not in haystack:
                continue
        key = lease.get("customer_id") or lease.get("customer_name") or lease.get("id")
        if key not in grouped:
            grouped[key] = {
                "customer_id": lease.get("customer_id", ""),
                "customer_name": lease.get("customer_name", ""),
                "company_name": lease.get("company_name", ""),
                "package_name": lease.get("package_name", ""),
                "lease_status": lease.get("lease_status", ""),
                "seat_code": lease.get("seat_code", ""),
                "follow_up_note": lease.get("follow_up_note", ""),
                "advisor": lease.get("advisor", ""),
            }
    items = list(grouped.values())[:limit]
    return {"floor_id": floor_id, "total": len(grouped), "items": items}

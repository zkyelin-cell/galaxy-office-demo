"""Booking lifecycle and time-range conflict detection."""

from __future__ import annotations

import random
import string
from datetime import datetime
from typing import Any

from models import BOOKABLE_FLOORS, BUSINESS_CLOSE, BUSINESS_OPEN, OPERATIONAL_FLOOR_CAPACITY, TIME_STEP_MINUTES

ACTIVE_BOOKING_STATUSES = {"已预约", "使用中"}
TERMINAL_STATUSES = {"已完成", "已取消", "爽约"}
EXTEND_MINUTES = 30


def time_to_minutes(value: str) -> int:
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def minutes_to_time(value: int) -> str:
    return f"{value // 60:02d}:{value % 60:02d}"


def make_slot(date: str, start_time: str, end_time: str) -> str:
    return f"{date} {start_time}-{end_time}"


def validate_time_range(start_time: str, end_time: str) -> int:
    start_m = time_to_minutes(start_time)
    end_m = time_to_minutes(end_time)
    open_m = time_to_minutes(BUSINESS_OPEN)
    close_m = time_to_minutes(BUSINESS_CLOSE)

    if start_m % TIME_STEP_MINUTES != 0 or end_m % TIME_STEP_MINUTES != 0:
        raise ValueError("时间须为 5 分钟整数倍")
    duration = end_m - start_m
    if duration < TIME_STEP_MINUTES:
        raise ValueError("最短预约 5 分钟")
    if start_m < open_m or end_m > close_m:
        raise ValueError(f"须在 {BUSINESS_OPEN}-{BUSINESS_CLOSE} 内")
    return duration


def ranges_overlap(start_a: str, end_a: str, start_b: str, end_b: str) -> bool:
    a0, a1 = time_to_minutes(start_a), time_to_minutes(end_a)
    b0, b1 = time_to_minutes(start_b), time_to_minutes(end_b)
    return a0 < b1 and b0 < a1


def generate_access_code() -> str:
    return "".join(random.choices(string.digits, k=6))


def count_floor_bookings_for_range(
    floor_id: str,
    date: str,
    start_time: str,
    end_time: str,
    bookings: list[dict[str, Any]],
    exclude_booking_id: str | None = None,
) -> int:
    count = 0
    for booking in bookings:
        if booking["id"] == exclude_booking_id:
            continue
        if booking["status"] in TERMINAL_STATUSES:
            continue
        if booking["floor_id"] != floor_id or booking["date"] != date:
            continue
        b_start = booking.get("start_time") or "09:00"
        b_end = booking.get("end_time") or "21:00"
        if ranges_overlap(start_time, end_time, b_start, b_end):
            count += 1
    return count


def floor_has_capacity(
    floor_id: str,
    date: str,
    start_time: str,
    end_time: str,
    bookings: list[dict[str, Any]],
    exclude_booking_id: str | None = None,
) -> bool:
    capacity = OPERATIONAL_FLOOR_CAPACITY.get(floor_id, 0)
    if capacity <= 0:
        return False
    used = count_floor_bookings_for_range(floor_id, date, start_time, end_time, bookings, exclude_booking_id)
    return used < capacity


def floor_availability(
    floor_id: str,
    date: str,
    start_time: str,
    end_time: str,
    bookings: list[dict[str, Any]],
) -> dict[str, Any]:
    capacity = OPERATIONAL_FLOOR_CAPACITY.get(floor_id, 0)
    used = count_floor_bookings_for_range(floor_id, date, start_time, end_time, bookings)
    remaining = max(0, capacity - used)
    return {
        "floor_id": floor_id,
        "physical_capacity": capacity,
        "booked_count": used,
        "remaining": remaining,
        "available": remaining > 0,
    }


def create_booking_payload(
    booking_id: str,
    customer_name: str,
    phone: str,
    company_name: str,
    business_scope: str,
    floor_id: str,
    date: str,
    start_time: str,
    end_time: str,
    bookings: list[dict[str, Any]],
) -> dict[str, Any]:
    duration = validate_time_range(start_time, end_time)
    if not customer_name.strip():
        raise ValueError("请填写姓名")
    if not phone.strip():
        raise ValueError("请填写手机号")
    if not company_name.strip():
        raise ValueError("请填写公司名称")
    if not business_scope.strip():
        raise ValueError("请填写主营业务")
    if floor_id not in BOOKABLE_FLOORS:
        raise ValueError("该楼层不支持扫码预约")
    if not floor_has_capacity(floor_id, date, start_time, end_time, bookings):
        raise ValueError("该时段楼层名额已满，请选择其他时段或楼层")
    return {
        "id": booking_id,
        "customer_name": customer_name.strip(),
        "phone": phone.strip(),
        "company_name": company_name.strip(),
        "business_scope": business_scope.strip(),
        "floor_id": floor_id,
        "seat_id": f"SCAN-{floor_id}",
        "seat_name": "共享工位",
        "date": date,
        "start_time": start_time,
        "end_time": end_time,
        "duration_minutes": duration,
        "slot": make_slot(date, start_time, end_time),
        "status": "已预约",
        "access_code": generate_access_code(),
        "checkin_at": "",
        "checkout_at": "",
        "booking_type": "扫码预约",
        "source": "C端扫码",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def checkin_booking(booking: dict[str, Any]) -> dict[str, Any]:
    if booking["status"] not in {"已预约", "使用中"}:
        raise ValueError("booking not checkinable")
    booking["status"] = "使用中"
    booking["checkin_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return booking


def checkout_booking(booking: dict[str, Any]) -> dict[str, Any]:
    if booking["status"] != "使用中":
        raise ValueError("booking not in use")
    booking["status"] = "已完成"
    booking["checkout_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return booking


def extend_booking(booking: dict[str, Any]) -> dict[str, Any]:
    if booking["status"] != "使用中":
        raise ValueError("booking not extendable")
    end_m = time_to_minutes(booking["end_time"]) + EXTEND_MINUTES
    close_m = time_to_minutes(BUSINESS_CLOSE)
    if end_m > close_m:
        raise ValueError("续时后超出当日开放时间")
    booking["end_time"] = minutes_to_time(end_m)
    booking["duration_minutes"] = time_to_minutes(booking["end_time"]) - time_to_minutes(booking["start_time"])
    booking["slot"] = make_slot(booking["date"], booking["start_time"], booking["end_time"])
    return booking


def cancel_booking(booking: dict[str, Any]) -> dict[str, Any]:
    if booking["status"] in {"已完成", "已取消"}:
        raise ValueError("booking not cancellable")
    booking["status"] = "已取消"
    return booking


def get_time_config() -> dict[str, Any]:
    return {
        "open": BUSINESS_OPEN,
        "close": BUSINESS_CLOSE,
        "step_minutes": TIME_STEP_MINUTES,
        "min_duration_minutes": TIME_STEP_MINUTES,
    }

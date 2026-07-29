"""Domain models for Galaxy Tower shared office demo."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

TIME_STEP_MINUTES = 5
BUSINESS_OPEN = "09:00"
BUSINESS_CLOSE = "21:00"

# 3楼、11楼暂未投用，不计入可用工位池（兼容 F3 / F03 两种编码）
INACTIVE_FLOORS = {"F03", "F3", "F11"}

# 业务口径：总可用工位 166（已排除 3/11 层）；当前基准可用 79（随扫码到场动态减少）
TOTAL_AVAILABLE_SEATS = 166
BASELINE_IN_USE_SEATS = TOTAL_AVAILABLE_SEATS - 79  # 87

BOOKABLE_FLOORS = {"F17", "F19"}

# 各层物理工位（与 registry 一致；F03/F11 仅展示不计入运营容量）
PHYSICAL_FLOOR_CAPACITY: dict[str, int] = {
    "F03": 60,
    "F3": 60,
    "F11": 30,
    "F15": 14,
    "F17": 28,
    "F19": 34,
}

OPERATIONAL_FLOOR_CAPACITY: dict[str, int] = {
    floor_id: cap
    for floor_id, cap in PHYSICAL_FLOOR_CAPACITY.items()
    if floor_id not in INACTIVE_FLOORS
}

# 兼容旧字段名
PHYSICAL_CAPACITY = TOTAL_AVAILABLE_SEATS


def operational_capacity() -> int:
    return TOTAL_AVAILABLE_SEATS


def compute_available_seats(total_onsite: int = 0, reserved: int = 0) -> int:
    """目前可用 = 总可用 - 基准占用 - 当日扫码到场 - 待签到。"""
    used = BASELINE_IN_USE_SEATS + total_onsite + reserved
    return max(0, TOTAL_AVAILABLE_SEATS - used)


def is_operational_floor(floor_id: str) -> bool:
    return floor_id not in INACTIVE_FLOORS


@dataclass
class Floor:
    id: str
    name: str
    capacity: int
    open_rate: int
    onsite: int
    energy_mode: str
    status: str
    bookable: bool
    layout_zones: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Seat:
    id: str
    floor_id: str
    name: str
    zone: str
    zone_code: str
    resource_type: str
    status: str
    price: int
    seats: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Booking:
    id: str
    customer_name: str
    phone: str
    floor_id: str
    seat_id: str
    seat_name: str
    date: str
    start_time: str
    end_time: str
    duration_minutes: int
    slot: str
    status: str
    access_code: str = ""
    checkin_at: str = ""
    checkout_at: str = ""
    booking_type: str = "扫码预约"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

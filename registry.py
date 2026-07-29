"""Generate the full Galaxy Tower resource registry (166 seats)."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class ResourceSpec:
    id: str
    floor_id: str
    name: str
    zone: str
    zone_code: str
    resource_type: str
    status: str
    price: int
    seats: int


def _desks(
    floor_id: str,
    floor_label: str,
    zone_code: str,
    zone_name: str,
    count: int,
    start_index: int,
    price: int,
    default_status: str = "available",
) -> list[ResourceSpec]:
    prefix = floor_id.replace("F", "")
    items: list[ResourceSpec] = []
    for i in range(count):
        seq = start_index + i
        rid = f"R{prefix}{zone_code}{seq:03d}"
        display = f"{floor_label}-{zone_code}{seq:02d}"
        items.append(
            ResourceSpec(
                id=rid,
                floor_id=floor_id,
                name=display,
                zone=zone_name,
                zone_code=f"{floor_id}-{zone_code}",
                resource_type="开放工位",
                status=default_status,
                price=price,
                seats=1,
            )
        )
    return items


def _rooms(
    floor_id: str,
    floor_label: str,
    zone_code: str,
    zone_name: str,
    seats_each: list[int],
    start_index: int,
    price: int,
    default_status: str = "available",
) -> list[ResourceSpec]:
    prefix = floor_id.replace("F", "")
    items: list[ResourceSpec] = []
    for i, seat_count in enumerate(seats_each):
        seq = start_index + i
        rid = f"R{prefix}{zone_code}{seq:03d}"
        display = f"{floor_label}-{zone_code}{seq:02d}"
        items.append(
            ResourceSpec(
                id=rid,
                floor_id=floor_id,
                name=display,
                zone=zone_name,
                zone_code=f"{floor_id}-{zone_code}",
                resource_type="独立房间",
                status=default_status,
                price=price,
                seats=seat_count,
            )
        )
    return items


def _meeting(
    floor_id: str,
    floor_label: str,
    zone_code: str,
    zone_name: str,
    seats: int,
    price: int,
    default_status: str = "available",
) -> ResourceSpec:
    prefix = floor_id.replace("F", "")
    rid = f"R{prefix}{zone_code}001"
    return ResourceSpec(
        id=rid,
        floor_id=floor_id,
        name=f"{floor_label}-{zone_code}01",
        zone=zone_name,
        zone_code=f"{floor_id}-{zone_code}",
        resource_type="会议室",
        status=default_status,
        price=price,
        seats=seats,
    )


def build_resource_registry() -> list[dict]:
    specs: list[ResourceSpec] = []

    # F17 — 8 + 4 + 16 = 28
    specs.extend(_rooms("F17", "17楼", "R", "独立房间区", [2, 2, 2, 2], 1, 168))
    specs.append(_meeting("F17", "17楼", "M", "会议室", 4, 128))
    specs.extend(_desks("F17", "17楼", "A", "工位与会议桌区", 16, 1, 39))

    # F19 — 6 + 28 = 34
    specs.extend(_rooms("F19", "19楼", "R", "独立房间区", [2, 2, 2], 1, 158))
    specs.extend(_desks("F19", "19楼", "O", "开放工位区", 28, 1, 45))

    # F15 — 4 + 10 = 14
    specs.extend(_rooms("F15", "15楼", "R", "独立房间", [4], 1, 128))
    specs.extend(_desks("F15", "15楼", "P", "公共办公区", 10, 1, 49))

    # F03 — 60
    specs.extend(_desks("F03", "3楼", "O", "开放工位区", 60, 1, 29, default_status="offline"))

    # F11 — 22 + 8 = 30
    specs.extend(
        _rooms("F11", "11楼", "R", "独立房间区", [3, 3, 3, 3, 2, 2, 3, 3], 1, 168, default_status="offline")
    )
    specs.extend(_desks("F11", "11楼", "O", "开放工位区", 8, 1, 39, default_status="offline"))

    resources = [asdict(item) for item in specs]
    total_seats = sum(item["seats"] for item in resources)
    if total_seats != 166:
        raise ValueError(f"Registry seat total {total_seats} != 166")
    return resources


def apply_demo_statuses(resources: list[dict]) -> None:
    """Seed base statuses; final state is synced from bookings at runtime."""
    by_id = {item["id"]: item for item in resources}
    for i in range(1, 13):
        by_id[f"R17A{i:03d}"]["status"] = "occupied"
    for i in range(13, 17):
        by_id[f"R17A{i:03d}"]["status"] = "booked"
    by_id["R17R001"]["status"] = "occupied"
    by_id["R17R002"]["status"] = "booked"
    for i in range(1, 6):
        by_id[f"R19O{i:03d}"]["status"] = "occupied"
    for i in range(6, 11):
        by_id[f"R19O{i:03d}"]["status"] = "booked"
    by_id["R15P001"]["status"] = "occupied"

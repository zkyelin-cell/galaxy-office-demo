"""Shared HTTP API handlers for local server and Vercel serverless."""

from __future__ import annotations

import json
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

from booking_engine import (
    cancel_booking,
    checkin_booking,
    checkout_booking,
    create_booking_payload,
    extend_booking,
    validate_time_range,
)
from ledger_loader import compute_customer_metrics
from ops_engine import evaluate_ops
from storage import (
    booking_in_date_range,
    build_customer_profile,
    build_dashboard,
    build_ops_overview,
    connect,
    event_in_date_range,
    get_floor_availability_list,
    get_floor_customers,
    get_time_config_payload,
    init_schema,
    insert_json,
    load_state,
    parse_date_range,
    query_expiring_customers,
    query_ledger,
    save_json,
    save_meta,
    seed_if_empty,
    sync_floor_onsite,
    sync_seat_statuses,
)


def json_response(handler: BaseHTTPRequestHandler, data: object, status: int = 200) -> None:
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def read_json(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length", 0))
    if length == 0:
        return {}
    return json.loads(handler.rfile.read(length).decode("utf-8"))


class GalaxyAPIHandler(BaseHTTPRequestHandler):
    """API routes only — static assets are served separately on Vercel."""

    def log_message(self, fmt: str, *args) -> None:
        print(f"[{datetime.now():%H:%M:%S}] {self.address_string()} {fmt % args}")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api/"):
            self.send_error(404)
            return
        self._handle_api_get(path, parse_qs(parsed.query))

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api/"):
            self.send_error(404)
            return
        self._handle_api_post(path)

    def _handle_api_get(self, path: str, qs: dict) -> None:
        conn = connect()
        try:
            init_schema(conn)
            seed_if_empty(conn)

            if path == "/api/floors":
                state = load_state(conn)
                json_response(self, state["floors"])
                return

            if path in {"/api/time-config", "/api/sessions"}:
                json_response(self, get_time_config_payload())
                return

            if path == "/api/floors/availability":
                date = qs.get("date", [datetime.now().strftime("%Y-%m-%d")])[0]
                start_time = qs.get("start", ["14:00"])[0]
                end_time = qs.get("end", ["18:00"])[0]
                try:
                    validate_time_range(start_time, end_time)
                except ValueError as exc:
                    json_response(self, {"error": str(exc)}, 400)
                    return
                json_response(self, get_floor_availability_list(conn, date, start_time, end_time))
                return

            if path == "/api/seats":
                json_response(self, {"error": "请使用 /api/floors/availability 查询楼层名额"}, 410)
                return

            if path == "/api/admin/dashboard":
                sync_floor_onsite(conn)
                sync_seat_statuses(conn)
                view_date = qs.get("date", [""])[0]
                json_response(self, build_dashboard(conn, view_date))
                return

            if path == "/api/admin/orders":
                state = load_state(conn)
                status = qs.get("status", [""])[0]
                floor = qs.get("floor", [""])[0]
                date_from = qs.get("date_from", [""])[0]
                date_to = qs.get("date_to", [""])[0]
                orders = state["bookings"]
                if status:
                    orders = [o for o in orders if o["status"] == status]
                if floor:
                    orders = [o for o in orders if o["floor_id"] == floor]
                if date_from or date_to:
                    start, end = parse_date_range(date_from, date_to)
                    orders = [o for o in orders if booking_in_date_range(o, start, end)]
                json_response(self, orders)
                return

            if path == "/api/admin/events":
                state = load_state(conn)
                date_from = qs.get("date_from", [""])[0]
                date_to = qs.get("date_to", [""])[0]
                events = state["events"]
                if date_from or date_to:
                    start, end = parse_date_range(date_from, date_to)
                    events = [e for e in events if event_in_date_range(e, start, end)]
                json_response(self, events[:50])
                return

            if path in {"/api/admin/resources", "/api/admin/expiring-customers"}:
                floor_id = qs.get("floor", [""])[0]
                days = int(qs.get("days", ["90"])[0])
                keyword = qs.get("q", [""])[0]
                limit = int(qs.get("limit", ["200"])[0])
                json_response(self, query_expiring_customers(conn, floor_id, days, keyword, limit))
                return

            if path == "/api/admin/resources-legacy":
                state = load_state(conn)
                floor = qs.get("floor", [""])[0]
                seats = state["seats"]
                if floor:
                    seats = [s for s in seats if s["floor_id"] == floor]
                json_response(self, {"resource_count": len(seats), "resources": seats})
                return

            if path == "/api/ops/evaluation":
                sync_floor_onsite(conn)
                sync_seat_statuses(conn)
                state = load_state(conn)
                json_response(self, evaluate_ops(state["floors"], state["seats"]))
                return

            if path == "/api/admin/ops-overview":
                view_date = qs.get("date", [""])[0]
                json_response(self, build_ops_overview(conn, view_date))
                return

            if path == "/api/admin/ledger":
                floor_id = qs.get("floor", [""])[0]
                lease_status = qs.get("lease_status", [""])[0]
                delivery_status = qs.get("delivery_status", [""])[0]
                keyword = qs.get("q", [""])[0]
                limit = int(qs.get("limit", ["200"])[0])
                lease_start_from = qs.get("lease_start_from", [""])[0]
                lease_start_to = qs.get("lease_start_to", [""])[0]
                json_response(
                    self,
                    query_ledger(
                        conn,
                        floor_id,
                        lease_status,
                        delivery_status,
                        keyword,
                        limit,
                        lease_start_from,
                        lease_start_to,
                    ),
                )
                return

            if path == "/api/admin/ledger-summary":
                state = load_state(conn)
                json_response(
                    self,
                    {
                        "data_source": state.get("data_source", ""),
                        "lease_total": len(state["leases"]),
                        "seat_total": len(state["seats"]),
                        "lease_active": len([l for l in state["leases"] if l.get("lease_status") == "租期中"]),
                        "lease_pending": len(
                            [l for l in state["leases"] if l.get("lease_status") in {"待交付", "未起租"}]
                        ),
                        "customer_total": compute_customer_metrics(state["leases"])["customer_total"],
                        "lease_expired": len([l for l in state["leases"] if l.get("lease_status") == "已到期"]),
                    },
                )
                return

            if path == "/api/admin/customer-profile":
                profile = build_customer_profile(
                    conn,
                    booking_id=qs.get("booking_id", [""])[0],
                    lease_id=qs.get("lease_id", [""])[0],
                    phone=qs.get("phone", [""])[0],
                    customer_id=qs.get("customer_id", [""])[0],
                    customer_name=qs.get("customer_name", [""])[0],
                    date_from=qs.get("date_from", [""])[0],
                    date_to=qs.get("date_to", [""])[0],
                )
                json_response(self, profile)
                return

            if path == "/api/admin/floor-customers":
                floor_id = qs.get("floor_id", [""])[0]
                if not floor_id:
                    json_response(self, {"error": "floor_id required"}, 400)
                    return
                json_response(
                    self,
                    get_floor_customers(
                        conn,
                        floor_id,
                        int(qs.get("limit", ["100"])[0]),
                        qs.get("q", [""])[0],
                        qs.get("lease_status", [""])[0],
                    ),
                )
                return

            if path == "/api/bookings":
                phone = qs.get("phone", [""])[0]
                state = load_state(conn)
                if phone:
                    orders = [b for b in state["bookings"] if b.get("phone") == phone]
                else:
                    orders = state["bookings"]
                json_response(self, orders)
                return

            json_response(self, {"error": "not found"}, 404)
        finally:
            conn.close()

    def _handle_api_post(self, path: str) -> None:
        conn = connect()
        try:
            init_schema(conn)
            seed_if_empty(conn)
            body = read_json(self)

            if path == "/api/bookings":
                state = load_state(conn)
                floor_id = body.get("floor_id", "")
                if not floor_id:
                    json_response(self, {"error": "floor_id required"}, 400)
                    return
                floor = next((f for f in state["floors"] if f["id"] == floor_id), None)
                if not floor or not floor.get("bookable"):
                    json_response(self, {"error": "该楼层不支持扫码预约"}, 400)
                    return
                date = body.get("date", datetime.now().strftime("%Y-%m-%d"))
                start_time = body.get("start_time", "14:00")
                end_time = body.get("end_time", "18:00")
                try:
                    booking = create_booking_payload(
                        f"B{state['next_booking_id']}",
                        body.get("customer_name", ""),
                        body.get("phone", ""),
                        body.get("company_name", ""),
                        body.get("business_scope", ""),
                        floor_id,
                        date,
                        start_time,
                        end_time,
                        state["bookings"],
                    )
                except ValueError as exc:
                    json_response(self, {"error": str(exc)}, 400)
                    return
                insert_json(conn, "bookings", booking["id"], booking)
                save_meta(conn, "next_booking_id", str(state["next_booking_id"] + 1))
                sync_floor_onsite(conn)
                json_response(self, booking, 201)
                return

            match = re.match(r"^/api/bookings/([^/]+)/(checkin|checkout|extend|cancel)$", path)
            if match:
                booking_id, action = match.groups()
                state = load_state(conn)
                booking = next((b for b in state["bookings"] if b["id"] == booking_id), None)
                if not booking:
                    json_response(self, {"error": "booking not found"}, 404)
                    return

                try:
                    if action == "checkin":
                        booking = checkin_booking(booking)
                        event_id = f"E{state['next_event_id']:03d}"
                        event = {
                            "id": event_id,
                            "booking_id": booking_id,
                            "customer_name": booking["customer_name"],
                            "company_name": booking.get("company_name", ""),
                            "business_scope": booking.get("business_scope", ""),
                            "floor_id": booking["floor_id"],
                            "seat_name": booking["seat_name"],
                            "event_type": "checkin",
                            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        }
                        insert_json(conn, "access_events", event_id, event)
                        save_meta(conn, "next_event_id", str(state["next_event_id"] + 1))
                    elif action == "checkout":
                        booking = checkout_booking(booking)
                        event_id = f"E{state['next_event_id']:03d}"
                        event = {
                            "id": event_id,
                            "booking_id": booking_id,
                            "customer_name": booking["customer_name"],
                            "company_name": booking.get("company_name", ""),
                            "business_scope": booking.get("business_scope", ""),
                            "floor_id": booking["floor_id"],
                            "seat_name": booking["seat_name"],
                            "event_type": "checkout",
                            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        }
                        insert_json(conn, "access_events", event_id, event)
                        save_meta(conn, "next_event_id", str(state["next_event_id"] + 1))
                    elif action == "extend":
                        booking = extend_booking(booking)
                    elif action == "cancel":
                        booking = cancel_booking(booking)
                except ValueError as exc:
                    json_response(self, {"error": str(exc)}, 400)
                    return

                save_json(conn, "bookings", booking_id, booking)
                sync_seat_statuses(conn)
                sync_floor_onsite(conn)
                json_response(self, booking)
                return

            if path == "/api/ops/apply":
                floor_id = body.get("floor_id", "")
                state = load_state(conn)
                floor = next((f for f in state["floors"] if f["id"] == floor_id), None)
                if not floor:
                    json_response(self, {"error": "floor not found"}, 404)
                    return
                suggested = body.get("suggested_open_rate")
                if suggested is not None:
                    floor["open_rate"] = int(suggested)
                    if floor_id == "F19":
                        floor["status"] = "联动开放"
                    elif floor_id == "F03":
                        floor["status"] = "备用开放"
                save_json(conn, "floors", floor_id, floor)
                json_response(self, floor)
                return

            json_response(self, {"error": "not found"}, 404)
        finally:
            conn.close()

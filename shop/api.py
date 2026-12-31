"""API đơn hàng nhỏ để làm đối tượng của ticket. Gọi trực tiếp: request("GET", "/orders", {"limit": 2}) -> (mã, nội dung)."""
ORDERS = [
    {"id": 1, "customer": "lan", "status": "paid", "total": 100_000},
    {"id": 2, "customer": "minh", "status": "shipped", "total": 250_000},
    {"id": 3, "customer": "lan", "status": "cancelled", "total": 80_000},
    {"id": 4, "customer": "hoa", "status": "paid", "total": 40_000},
    {"id": 5, "customer": "lan", "status": "paid", "total": 60_000},
]
STATUSES = {"paid", "shipped", "cancelled"}


def list_orders(query: dict) -> tuple[int, object]:
    """Tham số: status, limit (mặc định 20), offset (mặc định 0). Nội dung trả về là một list các đơn."""
    status = query.get("status")
    if status is not None and status not in STATUSES:
        return 400, {"error": "status không hợp lệ"}
    limit, offset = query.get("limit") or 20, query.get("offset", 0)
    if limit < 0 or offset < 0:
        return 400, {"error": "limit và offset không được âm"}
    rows = [o for o in ORDERS if status is None or o["status"] == status]
    return 200, rows[offset:offset + limit]


def get_order(query: dict) -> tuple[int, object]:
    """Tham số: id. Nội dung trả về là một đơn."""
    found = next((o for o in ORDERS if o["id"] == query.get("id")), None)
    return (200, found) if found else (404, {"error": "không tìm thấy đơn"})


def customer_total(query: dict) -> tuple[int, object]:
    """Tham số: customer. Tổng tiền các đơn của khách, không tính đơn đã hủy. Trả về {"total": số}."""
    orders = [o for o in ORDERS if o["customer"] == query.get("customer")]
    return 200, {"total": sum(o["total"] for o in orders)}


ROUTES = {"GET /orders": list_orders, "GET /order": get_order, "GET /customer-total": customer_total}


def request(method: str, path: str, query: dict | None = None) -> tuple[int, object]:
    handler = ROUTES.get(f"{method} {path}")
    return handler(query or {}) if handler else (404, {"error": "không có đường dẫn này"})

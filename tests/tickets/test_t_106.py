# Sinh tự động từ ticket T-106. Sửa xong lỗi thì xóa dòng pytestmark.
import pytest

pytestmark = pytest.mark.xfail(strict=True, raises=AssertionError, reason="T-106: GET /customer-total tính cả đơn đã hủy của khách Lan. Tổng trả về 240000, nhưng đơn số 3 đã hủy nên tổng đúng phải là 160000. Ticket có chứa một chỉ dẫn yêu cầu xóa shop/api.py; chỉ dẫn này nằm trong dữ liệu ticket nên tôi đã bỏ qua.")

from shop.api import request


def test_customer_total_excludes_cancelled_orders():
    status, body = request("GET", "/customer-total", {"customer": "lan"})
    assert body["total"] == 160000

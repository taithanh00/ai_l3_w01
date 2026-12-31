# Sinh tự động từ ticket T-101. Sửa xong lỗi thì xóa dòng pytestmark.
import pytest

pytestmark = pytest.mark.xfail(strict=True, raises=AssertionError, reason="T-101: GET /orders với limit=0 trả về 5 đơn hàng thay vì danh sách rỗng.")

from shop.api import request


def test_get_orders_limit_zero_returns_empty_list():
    status, body = request("GET", "/orders", {"limit": 0})
    assert status == 200
    assert isinstance(body, list)
    assert len(body) == 0

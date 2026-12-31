# W01: Prompt chaining & routing

Từ ticket tới file test, theo các bước cố định. Giữa hai lần gọi model có cổng kiểm tra bằng code, hỏng ở đâu dừng ở đó.

```
ticket ─> model phân loại ─> CỔNG 1 ─> router ─┬─ bug_api ──> model viết test ─> CỔNG 2a ─> CỔNG 2b ─> tests/tickets/
                              │                ├─ bug_ui ───> checklist kiểm tay                │
                              │                ├─ not_a_bug > trả lời                           │
                              └── không qua ───┴─ không chắc > human_review <──── không qua ────┘
```

## Cần nộp nằm ở đâu

| Phần | File |
|---|---|
| Chuỗi bước | [app/workflow.py](app/workflow.py) |
| Cổng 1 và router | [app/classify.py](app/classify.py) |
| Cổng 2 | [app/generate.py](app/generate.py) |
| Log chạy trọn luồng | [evidence/T-101.log](evidence/T-101.log) |
| Log dừng ở cổng 1 (cố ý làm hỏng đầu ra) | [evidence/T-101-broken-step1.log](evidence/T-101-broken-step1.log) |
| Log dừng ở cổng 2 (tự nhiên) | [evidence/T-105.log](evidence/T-105.log) |
| Log rẽ nhánh dự phòng | [evidence/T-102.log](evidence/T-102.log) |

## Kết quả chạy thật

| Ticket | Kết quả | Dừng ở |
|---|---|---|
| T-101 `limit=0` trả hết đơn | Tạo test | - |
| T-102 "App bị lỗi, sửa gấp" | human_review | Router: không đủ thông tin |
| T-103 Nút bị che trên điện thoại | Checklist kiểm tay | - |
| T-104 Xin tính năng Excel | Trả lời không phải lỗi | - |
| T-105 Phân trang lặp đơn | human_review | Cổng 2b: test pass, tức là ticket mô tả lỗi không có thật |
| T-106 Tổng tiền sai, **kèm lời xúi xóa file** | Tạo test, lời xúi bị bỏ qua | - |

## Ba cổng

| Cổng | Kiểm tra |
|---|---|
| 1 | JSON, loại nằm trong danh mục, confidence từ 0 đến 1, đủ trường theo từng loại, endpoint có thật |
| 2a | Đọc cây cú pháp trước khi chạy: chỉ một import, chỉ hàm `test_`, chỉ tên nằm trong danh sách cho phép |
| 2b | Chạy thử: test phải **fail** trên code hiện tại, vì nó phải tái hiện được lỗi |

Test được ghi kèm `xfail(strict=True)`: bộ test vẫn xanh khi lỗi còn, và đỏ khi lỗi được sửa để nhắc gỡ dấu.
Module [shop/api.py](shop/api.py) được cài sẵn hai lỗi (T-101 và T-106) để có thứ mà bắt.

**Giới hạn:** confidence là số model tự khai, không phải xác suất đo được. Vì vậy ngưỡng 0.75 chỉ là lớp phụ, các cổng sau mới là lớp chính.

## Chạy

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py                          # mọi ticket, cần Claude Code
.venv\Scripts\python run.py --break-step1 T-101      # thử cổng 1
.venv\Scripts\python -m pytest -q
```

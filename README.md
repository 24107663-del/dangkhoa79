# Bài thực hành 04: Định danh (CSE703098)

Mô phỏng hệ thống ô tô kết nối mạng: mỗi xe có định danh duy nhất, địa chỉ truy cập thay đổi khi di chuyển giữa 4 nút mạng 3, 9, 17, 25.

## Yêu cầu và cách chạy
Python 3.8+, không cần thư viện ngoài.

```bash
python car_naming.py       # demo: CAR01 đi 3 -> 9 -> 17 -> 25 và bảng so sánh
python car_naming.py -i    # menu: xem, thêm, di chuyển, xóa, tìm xe
```

## Chức năng
- Quản lý xe: thêm, xóa, di chuyển, cập nhật địa chỉ.
- Tìm xe theo định danh bằng 6 cách: Broadcast, Multicast, Forwarding Pointers, Home-based, Chord, Hierarchical.
- In đường đi và số nút cần liên hệ.

## Quy ước
- Số liên hệ = số lượt liên hệ nút từ xa, không tính nút truy vấn. Một nút bị đi qua hai lần tính hai lượt.
- Xe nằm ngay tại nút truy vấn: 0.
- Multicast: hỏi nhóm của nút nguồn trước ({3,9} hoặc {17,25}), không thấy mới hỏi nhóm kia.
- Forwarding và Home-based: nút gốc là nút tạo xe.
- Chord: m = 5, khóa = SHA-1(mã xe) mod 32, chỉ dùng successor (không dùng Finger Table).
- Hierarchical: Root -> D1 {3,9}, D2 {17,25}; nút thư mục Root, D1, D2 được tính là nút liên hệ.

## Kết quả (số liên hệ trung bình, truy vấn từ cả 4 nút)

| Phương pháp | CAR01 ở nút 9 | ở nút 17 | ở nút 25 |
|---|---|---|---|
| Broadcast | 2,25 | 2,25 | 2,25 |
| Multicast | 1,75 | 1,75 | 1,75 |
| Forwarding | 1,25 | 1,75 | 2,25 |
| Home-based | 1,25 | 1,25 | 1,25 |
| Chord | 1,75 | 2,00 | 1,50 |
| Hierarchical | 2,50 | 2,50 | 2,50 |

Home-based cần ít liên hệ nhất trong mô hình 4 nút này; kết quả chưa đại diện cho mạng lớn.

# Trang tổng hợp sản phẩm Forma

Mỗi sản phẩm có một trang gom mọi thứ từ GitHub: thiết kế 3D (README, mọi bản phát hành, CHANGELOG, ảnh, mô hình 3D xoay được,
toàn bộ file in/CAD/mã nguồn), firmware (tài liệu mạch, sơ đồ, trạng thái), việc còn chờ, bài học, và **dòng thời gian thay đổi**
gộp cả hai repo, để cả nhóm biết cái gì vừa đổi.

```
python3 tao_trang.py        # → _site/index.html, _site/<slug>/index.html
```

Trang tự cập nhật mỗi 15 phút và mỗi lần push: https://forma-trang-san-pham.vercel.app/ (bản sao: https://devmindtan.github.io/forma-trang-san-pham/)

## Thêm sản phẩm mới

1. Chép `mau/san-pham-moi.toml` thành `san-pham/<slug>.toml`, sửa tên, repo, tài liệu.
2. Chạy `python3 tao_trang.py`. Nếu in ra `CẢNH BÁO — từ chưa có trong mau/tu-dien.toml`, thêm các từ đó vào từ điển rồi chạy lại.

## Quy tắc trình bày (bắt buộc)

- **Tiếng Việt có dấu cho mọi tên bộ phận.** Không hiện kiểu `cang_chan_*`, `ga_hong_trai`: luôn hiện "Cẳng chân", "Gá hông trái".
  Tên file gốc chỉ ghi nhỏ, màu nhạt, bên cạnh. Từ điển dùng chung: `mau/tu-dien.toml`.
- **Trực quan:** ảnh có chú thích, mô hình 3D xoay được, nhãn màu phân biệt Thiết kế / Firmware, mục dài thì thu gọn.
- Mọi link trỏ GitHub (không đường dẫn máy).
- Việc còn chờ nằm trong tab Tổng quan.
- Mỗi mục là một tab riêng (không xếp dọc một trang dài).

## Cấu trúc

| File | Vai trò |
|---|---|
| `tao_trang.py` | đọc repo (clone nhẹ vào `.nguon/`), dựng HTML |
| `mau/trang.html` | khung trang một sản phẩm |
| `mau/danh-sach.html` | trang danh sách sản phẩm |
| `mau/tu-dien.toml` | tên file → tiếng Việt |
| `mau/san-pham-moi.toml` | mẫu cấu hình sản phẩm mới |
| `san-pham/*.toml` | cấu hình từng sản phẩm |

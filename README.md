# ADM-Pro

Thiết kế và kiểm toán **áo đường mềm** theo **TCCS 38:2022/TCĐBVN**: nhập số liệu xe, nền đất, hai phương án kết cấu →
tính Ntk/Ntt/Ne, Eyc, kiểm toán độ võng đàn hồi, trượt trong nền đất, kéo uốn từng lớp → so sánh phương án →
xuất thuyết minh **Word (.docx)** theo form bài tập lớn (công thức là phương trình Word thật).

Ứng dụng là một trang web tĩnh (`public/`) cộng một API Python (`admpro/`) viết bằng WSGI thuần, không cần framework.

## Cấu trúc

```
.
├── admpro/               # Gói Python
│   ├── engine.py         #   động cơ tính (Burmister, Eyc, độ võng, trượt, kéo uốn…)
│   ├── burmister.py, stress2.py   # lời giải số hệ nhiều lớp
│   ├── rules.py          #   luật kiểm tra thiết kế / cảnh báo (theo hướng dẫn của thầy)
│   ├── present.py        #   dựng "khối" trình bày dùng chung cho web và Word
│   ├── mathmark.py       #   ngôn ngữ công thức → OMML (Word) + HTML
│   ├── report.py         #   xuất .docx
│   ├── service.py        #   lớp dịch vụ: chuẩn hoá số liệu, tính, dữ liệu tĩnh (không phụ thuộc web)
│   ├── wsgi.py           #   ứng dụng WSGI: API + phục vụ public/ khi tự chạy
│   ├── __main__.py       #   `python -m admpro` (máy chủ phát triển)
│   └── data/             #   JSON: số liệu mẫu, vật liệu, khoảng mô đun của thầy, loại đất
├── public/               # Giao diện tĩnh (index.html + assets/css + assets/js)
├── api/index.py          # Điểm vào cho Vercel
├── tests/                # pytest: đối chiếu ví dụ D.1 TCCS 38, API, bảo mật đường dẫn
├── vercel.json  Dockerfile  docker-compose.yml  Procfile
├── requirements.txt  requirements-dev.txt  pyproject.toml  .python-version
└── .github/workflows/ci.yml
```

## Chạy cục bộ

Cần Python 3.11+ (khuyến nghị 3.12).

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -m admpro            # http://127.0.0.1:8765  (thêm --no-browser để không tự mở trình duyệt)
```

Trên Windows có thể bấm đúp `Chay_ADM_Pro.bat`.

Kiểm tra chất lượng:

```powershell
ruff check .
pytest
```

## Triển khai

### Vercel (khuyến nghị cho bản demo/nộp bài)

1. Đẩy repo lên GitHub, vào Vercel → **Add New → Project** → chọn repo này. Không cần cấu hình thêm.
2. `vercel.json` đã khai báo: `public/` là thư mục tĩnh, mọi `/api/*` đi vào `api/index.py` (hàm Python),
   `maxDuration` 60 s. Phụ thuộc lấy từ `requirements.txt`, phiên bản Python từ `.python-version`.

Hoặc bằng CLI: `npm i -g vercel && vercel --prod`.

Lưu ý giới hạn của serverless: thân yêu cầu tối đa 4,5 MB, hệ tệp chỉ ghi được ở `/tmp`, một lần tính khoảng 1–2 s.

### Docker (Render, Railway, Fly.io, Cloud Run, VPS…)

```bash
docker build -t adm-pro .
docker run --rm -p 8000:8000 adm-pro        # http://localhost:8000
# hoặc
docker compose up --build
```

Ảnh chạy bằng `gunicorn` với người dùng không phải root, có `HEALTHCHECK` trên `/api/health`, nghe cổng `$PORT`.
Các nền tảng PaaS dùng buildpack (Heroku, Render không-Docker…) đọc `Procfile` + `requirements.txt` là chạy.

### Biến môi trường

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `PORT` | `8765` (cục bộ) / `8000` (Docker) | Cổng lắng nghe |
| `HOST` | `127.0.0.1` | Địa chỉ nghe khi chạy `python -m admpro` |
| `ADMPRO_DEBUG` | `0` | `1`: trả kèm stack trace trong lỗi API |
| `ADMPRO_MAX_BODY` | `2097152` | Giới hạn kích thước JSON gửi lên (byte) |
| `WEB_CONCURRENCY` | `2` | Số worker gunicorn |

## API

| Phương thức | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/api/health` | Kiểm tra sống: `{"status":"ok","version":…}` |
| GET | `/api/options`, `/api/defaults`, `/api/materials`, `/api/ranges`, `/api/soils`, `/api/k65` | Dữ liệu tĩnh cho giao diện |
| POST | `/api/class` | Quy đổi xe → cấp đường gợi ý |
| POST | `/api/calc` | Tính toán, trả kết quả + khối trình bày + danh sách lỗi/cảnh báo |
| POST | `/api/docx` | Xuất thuyết minh Word |

Số liệu vào là một JSON (`info`, `project`, `vehicles`, `alternatives`, `comparison`); xem mẫu ở `admpro/data/defaults.json`.
Lỗi số liệu trả `400` kèm `issues`.

## Dữ liệu riêng tư

`admpro/data/k65.json` (đề cá nhân theo danh sách lớp) có tên sinh viên nên **bị `.gitignore` chặn** và không vào ảnh Docker.
Thiếu tệp này, ô "Lấy số liệu theo đề cá nhân" trên giao diện tự ẩn. Cấu trúc mẫu: `admpro/data/k65.example.json`.
File Word mẫu (`*.docx`), PDF tiêu chuẩn cũng không được đưa vào repo.

## Ghi chú kỹ thuật

- Kết quả đã đối chiếu ví dụ D.1 của TCCS 38:2022 (Ne, Eyc, Etb', Ech, Etb_dc, σku) — xem `tests/test_engine.py`.
- Nội dung bảng mô đun trong `admpro/data/ranges.json` là số liệu thầy cho trên lớp, ưu tiên hơn Phụ lục C.
- Chưa có tệp `LICENSE`; hãy thêm giấy phép phù hợp trước khi công khai mã nguồn.

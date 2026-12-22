# ADM-Pro

Thiết kế và kiểm toán **áo đường mềm** theo **TCCS 38:2022/TCĐBVN**: nhập số liệu xe, nền đất, hai phương án kết cấu →
tính Ntk/Ntt/Ne, Eyc, kiểm toán độ võng đàn hồi, trượt trong nền đất, kéo uốn từng lớp → so sánh phương án →
xuất thuyết minh **Word (.docx)** theo form bài tập lớn (công thức là phương trình Word thật).

Ứng dụng là một trang web tĩnh (`public/`) cộng một API Python (`admpro/`) viết bằng WSGI thuần, không cần framework.
Người dùng **đăng nhập bằng mã** do giảng viên cấp; giảng viên quản lý mã, sinh viên và nhật ký ở trang **Quản trị** (`/admin/`).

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
│   ├── wsgi.py, web.py   #   ứng dụng WSGI, bộ định tuyến, Request/Response
│   ├── routes_*.py       #   các điểm cuối: core (tính toán), auth (đăng nhập), admin (quản trị)
│   ├── auth.py           #   mã đăng nhập, phiên (cookie ký), phân quyền, chống dò mã
│   ├── store.py          #   lưu trữ tài khoản/nhật ký: SQLite hoặc Postgres
│   ├── __main__.py       #   `python -m admpro` (máy chủ phát triển)
│   └── data/             #   JSON: số liệu mẫu, vật liệu, khoảng mô đun của thầy, loại đất
├── public/               # Giao diện tĩnh: index.html (tính toán), login.html, admin/ (quản trị), assets/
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

Trên Windows: bấm đúp `Chay_ADM_Pro.bat` để dùng trên máy (không đăng nhập, chỉ nghe 127.0.0.1); `Chay_ADM_Pro_co_dang_nhap.bat` để thử chế độ đăng nhập bằng mã và trang quản trị.

Lần đầu chạy, nếu chưa đặt `ADMPRO_ADMIN_CODE`, hệ thống tạo **mã quản trị tạm** và in ra console một lần
(`>>> Mã đăng nhập quản trị …`). Dữ liệu tài khoản nằm trong `instance/admpro.db` (SQLite, không đưa vào git).
Muốn chạy một mình không cần đăng nhập: `ADMPRO_AUTH=off`.

Kiểm tra chất lượng:

```powershell
ruff check .
pytest
```

## Đăng nhập và quản trị

- **Mã đăng nhập**: 10 ký tự chữ/số dạng `XXXXX-XXXXX`, không phân biệt hoa thường, bỏ các ký tự dễ nhầm (`0 O 1 I`). Mỗi người một mã.
  CSDL chỉ lưu **bản băm HMAC-SHA256** của mã, không lưu mã gốc; mã chỉ hiện **một lần** khi tạo hoặc đặt lại.
- **Phiên**: cookie `HttpOnly`, `SameSite=Lax` (thêm `Secure` khi chạy https), ký bằng `ADMPRO_SECRET`, hết hạn sau 12 giờ.
  Khoá tài khoản hoặc đặt lại mã làm mọi phiên đang mở của người đó mất hiệu lực ngay.
- **Chống dò mã**: sai quá `ADMPRO_MAX_FAILS` lần trong `ADMPRO_FAIL_WINDOW_MIN` phút thì chặn IP đó (HTTP 429);
  thông báo lỗi luôn chung chung. Yêu cầu ghi dữ liệu phải cùng nguồn (kiểm tra `Origin`) để chống CSRF.
- **Vai trò**: `student` dùng trang tính toán, chỉ thấy đề cá nhân của đúng STT mình; `admin` thấy tất cả và vào `/admin/`.
- **Trang Quản trị** (`/admin/`): tổng quan (số liệu sử dụng, biểu đồ 14 ngày), tạo/sửa/khoá/xoá tài khoản,
  **nhập danh sách hàng loạt** (dán từ Excel), đặt lại mã, hạn dùng, tải CSV, in phiếu mã, nhật ký đăng nhập/xuất Word.
- Quản trị viên gốc lấy từ `ADMPRO_ADMIN_CODE` (≥ 12 ký tự), không thể bị khoá hay xoá qua giao diện;
  luôn còn ít nhất một quản trị viên hoạt động.

## Triển khai

### Vercel (khuyến nghị cho bản demo/nộp bài)

1. Đẩy repo lên GitHub, vào Vercel → **Add New → Project** → chọn repo này.
2. **Tạo Postgres** (Vercel Storage / Neon / Supabase — gói miễn phí đủ dùng): ổ đĩa của Vercel là tạm thời nên SQLite không giữ được dữ liệu.
3. Đặt biến môi trường của project: `DATABASE_URL` (chuỗi kết nối Postgres), `ADMPRO_SECRET` (chuỗi ngẫu nhiên dài),
   `ADMPRO_ADMIN_CODE` (mã quản trị của bạn). Thiếu một trong ba, API đăng nhập trả lỗi 503 kèm hướng dẫn. Bảng được tự tạo ở lần gọi đầu.
4. `vercel.json` đã khai báo: `public/` là thư mục tĩnh, mọi `/api/*` đi vào `api/index.py` (hàm Python),
   `maxDuration` 60 s. Phụ thuộc lấy từ `requirements.txt`, phiên bản Python từ `.python-version`.

Hoặc bằng CLI: `npm i -g vercel && vercel --prod`.

Lưu ý giới hạn của serverless: thân yêu cầu tối đa 4,5 MB, hệ tệp chỉ ghi được ở `/tmp`, một lần tính khoảng 1–2 s.

### Docker (Render, Railway, Fly.io, Cloud Run, VPS…)

```bash
docker build -t adm-pro .
docker run --rm -p 8000:8000 -v admpro-data:/data \
  -e ADMPRO_SECRET=<chuỗi-ngẫu-nhiên-dài> -e ADMPRO_ADMIN_CODE=<mã-quản-trị-≥12-ký-tự> adm-pro   # http://localhost:8000
# hoặc: tạo .env từ .env.example rồi
docker compose up --build
```

Ảnh Docker chạy chế độ production (bắt buộc có `ADMPRO_SECRET`, `ADMPRO_ADMIN_CODE`), lưu SQLite ở volume `/data`;
đặt `DATABASE_URL` nếu muốn dùng Postgres. Khi đặt sau reverse proxy (nginx/Caddy/Render) hãy bật `ADMPRO_TRUST_PROXY=1`
để lấy đúng IP khách và nhận biết https.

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
| `ADMPRO_ADMIN_CODE` | tạo mã tạm khi chạy cục bộ | Mã quản trị gốc, ≥ 12 ký tự chữ/số; luôn đồng bộ theo biến này |
| `ADMPRO_SECRET` | tự sinh và lưu trong DB (cục bộ) | Khoá ký phiên; **bắt buộc ở production** |
| `ADMPRO_ENV` | — | `production` bật chế độ chặt (Docker mặc định bật; Vercel tự nhận) |
| `ADMPRO_AUTH` | `on` | `off` tắt đăng nhập (chỉ dùng khi chạy một mình cục bộ) |
| `ADMPRO_SESSION_HOURS` | `12` | Thời hạn phiên |
| `ADMPRO_MAX_FAILS` / `ADMPRO_FAIL_WINDOW_MIN` | `8` / `10` | Giới hạn sai mã theo IP |
| `ADMPRO_TRUST_PROXY` | `0` (Vercel: bật) | Tin `X-Forwarded-For/Proto` |
| `DATABASE_URL` | — | Chuỗi kết nối Postgres; bắt buộc trên Vercel |
| `ADMPRO_DB` | `instance/admpro.db` | Đường dẫn tệp SQLite |

## API

| Phương thức | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/api/health` | Kiểm tra sống (công khai): `{"status":"ok","version":…}` |
| POST | `/api/auth/login` · `/api/auth/logout` | Đăng nhập `{"code":…}` / đăng xuất |
| GET | `/api/auth/me` | Người dùng hiện tại |
| GET/POST/PATCH/DELETE | `/api/admin/users[/<id>]`, `/users/bulk`, `/users/<id>/reset-code` | Quản lý tài khoản (admin) |
| GET | `/api/admin/stats`, `/api/admin/events` | Thống kê, nhật ký (admin) |
| GET | `/api/options`, `/api/defaults`, `/api/materials`, `/api/ranges`, `/api/soils`, `/api/k65` | Dữ liệu tĩnh cho giao diện |
| POST | `/api/class` | Quy đổi xe → cấp đường gợi ý |
| POST | `/api/calc` | Tính toán, trả kết quả + khối trình bày + danh sách lỗi/cảnh báo |
| POST | `/api/docx` | Xuất thuyết minh Word |

Các điểm cuối còn lại cần đăng nhập (`401` nếu chưa, `403` nếu thiếu quyền). Số liệu vào là một JSON (`info`, `project`, `vehicles`, `alternatives`, `comparison`); xem mẫu ở `admpro/data/defaults.json`.
Lỗi số liệu trả `400` kèm `issues`.

## Dữ liệu riêng tư

`admpro/data/k65.json` (đề cá nhân theo danh sách lớp) có tên sinh viên nên **bị `.gitignore` chặn** và không vào ảnh Docker.
Thiếu tệp này, ô "Lấy số liệu theo đề cá nhân" trên giao diện tự ẩn. Cấu trúc mẫu: `admpro/data/k65.example.json`.
File Word mẫu (`*.docx`), PDF tiêu chuẩn cũng không được đưa vào repo.

## Ghi chú kỹ thuật

- Đường Postgres (`DATABASE_URL`) dùng cùng câu lệnh SQL chuẩn với SQLite nhưng **chưa được chạy thử** trên máy phát triển; Docker và Vercel cũng chưa được thử trên nền tảng thật.
- Mã chỉ lưu băm nên quản trị viên không xem lại được mã cũ, chỉ đặt mã mới.

- Kết quả đã đối chiếu ví dụ D.1 của TCCS 38:2022 (Ne, Eyc, Etb', Ech, Etb_dc, σku) — xem `tests/test_engine.py`.
- Nội dung bảng mô đun trong `admpro/data/ranges.json` là số liệu thầy cho trên lớp, ưu tiên hơn Phụ lục C.
- Chưa có tệp `LICENSE`; hãy thêm giấy phép phù hợp trước khi công khai mã nguồn.

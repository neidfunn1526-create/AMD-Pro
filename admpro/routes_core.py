"""Các điểm cuối tính toán (cần đăng nhập)."""
import logging
import traceback
from urllib.parse import quote

from . import __version__, service
from . import store as _store
from .web import DEBUG_TRACE, HttpError, Response, json_response

log = logging.getLogger("admpro")
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
CACHE = {"Cache-Control": "private, max-age=300"}


def health(req):
    return json_response(dict(status="ok", version=__version__))


def options(req):
    return Response(service.options_json(), headers=CACHE)


def data(req, name):
    body = service.data_bytes(name)
    if body is None:
        raise HttpError(404, "Không có điểm cuối này.")
    if name == "k65":                           # dữ liệu theo từng người → không được lưu đệm
        return Response(service.k65_for(req.user, body), headers={"Cache-Control": "no-store"})
    return Response(body, headers=CACHE)


def _guard(name, fn):
    try:
        return fn()
    except service.InputError as e:
        raise HttpError(400, str(e), issues=e.issues) from e
    except HttpError:
        raise
    except Exception as e:                      # lỗi tính toán: báo cho người dùng, ghi log đầy đủ
        log.exception("Lỗi khi xử lý /api/%s", name)
        raise HttpError(400, str(e), **(dict(trace=traceback.format_exc()) if DEBUG_TRACE else {})) from e


def classify(req):
    inp = req.json()
    return Response(_guard("class", lambda: service.classify(inp)), headers={"Cache-Control": "no-store"})


def calc(req):
    inp = req.json()
    return Response(_guard("calc", lambda: service.calc_json(inp)), headers={"Cache-Control": "no-store"})


def docx(req):
    inp = req.json()
    data_, fname = _guard("docx", lambda: service.docx_bytes(inp))
    if req.user and req.user["id"]:
        try:
            st = _store.get()
            st.bump_docx(req.user["id"])
            st.log("docx", req.user["id"], fname, req.ip)
        except Exception:            # nhật ký lỗi không được làm hỏng việc xuất file
            log.exception("Không ghi được nhật ký xuất Word")
    return Response(data_, 200, DOCX, {"Cache-Control": "no-store",
                                       "Content-Disposition": f"attachment; filename=\"BTL_ao_duong.docx\"; filename*=UTF-8''{quote(fname)}"})


def register(router):
    router.add("GET", "/api/health", health, "public")
    router.add("GET", "/api/options", options)
    router.add("GET", "/api/(?P<name>defaults|materials|ranges|soils|k65)", lambda r, name: data(r, name))
    router.add("POST", "/api/class", classify)
    router.add("POST", "/api/calc", calc)
    router.add("POST", "/api/docx", docx)

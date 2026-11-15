"""
Kiểm tra chạy thử (smoke test) toàn hệ thống qua HTTP: API, phân quyền (401/403/200), luồng model 1 + 2.
Chỉ dùng thư viện chuẩn. Chạy SAU khi backend đã lên (uvicorn backend.main:app --port 8000):

  python scripts/smoke_test.py [--base http://localhost:8000]
  # tuỳ chọn, để kiểm tra vai trò cao hơn (tạo sẵn tài khoản qua admin):
  SMOKE_ADMIN_USER=... SMOKE_ADMIN_PASS=... SMOKE_ANALYST_USER=... SMOKE_ANALYST_PASS=... python scripts/smoke_test.py

Lưu ý: script TẠO 1 tài khoản USER thử nghiệm và vài bản ghi dự đoán trong CSDL. Dùng CSDL phát triển.
Thoát mã 0 nếu mọi kiểm tra đạt, 1 nếu có lỗi.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

FIN = {"LIMIT_BAL": 120000, "SEX": 2, "EDUCATION": 2, "MARRIAGE": 1, "AGE": 34,
       "PAY_1": 0, "PAY_2": 0, "PAY_3": 0, "PAY_4": 0, "PAY_5": 0, "PAY_6": 0,
       "BILL_AMT1": 20000, "BILL_AMT2": 18000, "BILL_AMT3": 17000, "BILL_AMT4": 16000, "BILL_AMT5": 15000, "BILL_AMT6": 14000,
       "PAY_AMT1": 2000, "PAY_AMT2": 2000, "PAY_AMT3": 2000, "PAY_AMT4": 2000, "PAY_AMT5": 2000, "PAY_AMT6": 2000}
CTX = {"monthly_income": 20000000, "income_currency": "VND", "housing_status": "RENT", "monthly_rent": 5000000,
       "has_family": True, "household_size": 3, "num_dependents": 1, "household_living_expense_monthly": 5000000,
       "monthly_card_payment": 3000000, "owns_car": True, "car_financing": "INSTALLMENT", "monthly_car_payment": 3000000,
       "external_loans": [{"lender_type": "BANK", "outstanding_principal": 10000000, "monthly_payment": 2000000, "currency": "VND"}],
       "prior_loan_refusals": 1, "last_loan_date": "2026-01-15"}

results: list[tuple[str, bool, str]] = []


def call(base, method, path, body=None, token=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode() or "null"
            return r.status, json.loads(raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw
    except Exception as e:  # không kết nối được
        return 0, str(e)


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f"   [{detail}]" if detail and not cond else ""))


def expect(base, name, want, method, path, body=None, token=None):
    code, data = call(base, method, path, body, token)
    ok = code in (want if isinstance(want, (list, tuple, set)) else [want])
    check(name, ok, f"HTTP {code}, mong {want}: {str(data)[:140]}")
    return code, data


def login(base, user, pw):
    code, d = call(base, "POST", "/api/v1/auth/login", {"identifier": user, "password": pw})
    return d.get("access_token") if code == 200 and isinstance(d, dict) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    a = ap.parse_args()
    b = a.base.rstrip("/")

    code, _ = expect(b, "Backend đang chạy (GET /)", 200, "GET", "/")
    if code == 0:
        print("Không kết nối được backend. Hãy chạy uvicorn trước."); sys.exit(1)
    expect(b, "Schema khách hàng công khai", 200, "GET", "/api/v1/customers/schema")

    print("\n-- Chưa đăng nhập: các API nội bộ phải trả 401")
    for method, path in [("GET", "/api/v1/segments"), ("GET", "/api/v1/segments/analysis"), ("GET", "/api/v1/segments/pca-prediction"),
                         ("GET", "/api/v1/dashboard/summary"), ("GET", "/api/v1/operations/overview"), ("GET", "/api/v1/operations/audit"),
                         ("GET", "/api/v1/admin/users"), ("GET", "/api/v1/my-predictions"), ("GET", "/api/v1/predictions"),
                         ("GET", "/api/v1/admin/models/compare")]:
        expect(b, f"401 {path}", 401, method, path)
    expect(b, "401 POST /explain", 401, "POST", "/api/v1/explain", FIN)

    print("\n-- Dự đoán công khai (model 1)")
    code, r1 = expect(b, "POST /predict chỉ model 1", 200, "POST", "/api/v1/predict", {"financial": FIN})
    if code == 200:
        check("PD trong (0,1)", 0 < r1["probability_default"] < 1, r1["probability_default"])
        check("Có PD gốc UCI và mức rủi ro 1-5", r1.get("probability_default_uci") is not None and 1 <= r1["risk_level"]["level"] <= 5)
        check("Không có phần mở rộng thì không có ensemble", r1.get("ensemble") is None)
    print("\n-- Dự đoán có phần mở rộng (model 1 + 2)")
    code, r2 = expect(b, "POST /predict + applicant_context", 200, "POST", "/api/v1/predict", {"financial": FIN, "applicant_context": CTX})
    if code == 200:
        aff, ens = r2.get("affordability") or {}, r2.get("ensemble") or {}
        check("Có affordability với đủ kiểm tra ngưỡng", all(k in aff.get("checks", {}) for k in ("housing_ratio", "car_ratio", "obligations_ratio", "dti", "residual_per_member")))
        check("Ví dụ 20/5/5/3/3/2: tổng nghĩa vụ vượt 43%", aff.get("checks", {}).get("obligations_ratio") == "HIGH")
        check("Có ensemble PD1/PD2/PD cuối", ens.get("used") is True and ens.get("pd2") is not None, ens.get("reason"))
        if ens.get("used"):
            check("PD hiển thị = PD cuối", abs(r2["probability_default"] - ens["pd_final"]) < 1e-9)
        check("affects_model_pd=false giữ nguyên nguyên tắc", aff.get("affects_model_pd") is False)
    code, r3 = expect(b, "POST /predict + thiếu thu nhập -> chỉ model 1", 200, "POST", "/api/v1/predict",
                      {"financial": FIN, "applicant_context": {"housing_status": "RENT", "monthly_rent": 5000000}})
    if code == 200:
        check("Thiếu thu nhập: PD cuối = PD model 1", (r3.get("ensemble") or {}).get("used") is False)

    print("\n-- Kiểm tra đầu vào sai phải trả 422")
    expect(b, "422 tuổi 5", 422, "POST", "/api/v1/predict", {"financial": {**FIN, "AGE": 5}})
    expect(b, "422 không có xe nhưng khai góp xe", 422, "POST", "/api/v1/predict",
           {"financial": FIN, "applicant_context": {"owns_car": False, "car_financing": "INSTALLMENT"}})
    expect(b, "422 ngày vay tương lai", 422, "POST", "/api/v1/predict", {"financial": FIN, "applicant_context": {"last_loan_date": "2999-01-01"}})

    print("\n-- Tài khoản USER: được xem lịch sử của mình, bị 403 ở khu vực nội bộ")
    suffix = str(int(time.time()))
    user, pw = f"smoke{suffix}", "Smoke#Test12345"
    expect(b, "Đăng ký USER", 200, "POST", "/api/v1/auth/register", {"username": user, "email": f"{user}@example.com", "password": pw})
    tok = login(b, user, pw)
    check("Đăng nhập USER", tok is not None)
    if tok:
        expect(b, "USER: POST /predict ghi created_by", 200, "POST", "/api/v1/predict", {"financial": FIN}, tok)
        expect(b, "USER: GET /my-predictions", 200, "GET", "/api/v1/my-predictions", token=tok)
        for method, path in [("GET", "/api/v1/segments"), ("GET", "/api/v1/dashboard/summary"), ("GET", "/api/v1/operations/overview"),
                             ("GET", "/api/v1/operations/audit"), ("GET", "/api/v1/admin/users"), ("GET", "/api/v1/predictions"),
                             ("GET", "/api/v1/admin/models/compare")]:
            expect(b, f"USER bị 403 {path}", 403, method, path, token=tok)
        expect(b, "USER bị 403 POST /explain", 403, "POST", "/api/v1/explain", FIN, tok)
        print("\n-- Hồ sơ khách hàng: chỉ điền ô trống, không tạo khách hàng khác, đăng nhập bằng SĐT hoặc Gmail")
        phone = "09" + suffix[-8:]
        mail = f"kh{suffix}@example.com"
        code, p1 = expect(b, "PUT /customers/me thêm SĐT (tạo hồ sơ gắn tài khoản)", 200, "PUT", "/api/v1/customers/me", {"phone": phone}, tok)
        cid = ((p1 or {}).get("customer") or {}).get("id") if code == 200 else None
        code, p2 = expect(b, "PUT /customers/me thêm Gmail vào cùng hồ sơ", 200, "PUT", "/api/v1/customers/me", {"email": mail}, tok)
        if code == 200:
            check("Vẫn là cùng một khách hàng (không tạo mới)", cid is not None and p2["customer"]["id"] == cid and p2["customer"]["email"] == mail and p2["customer"]["phone"] == phone, p2)
        code, p3 = expect(b, "PUT /customers/me đổi SĐT đã có -> bỏ qua, không ghi đè", 200, "PUT", "/api/v1/customers/me", {"phone": "0900000000"}, tok)
        if code == 200:
            check("SĐT cũ giữ nguyên", p3["customer"]["phone"] == phone and any(x["field"] == "phone" for x in p3["skipped"]), p3)
        check("Đăng nhập bằng SĐT", login(b, phone, pw) is not None)
        check("Đăng nhập bằng Gmail trong hồ sơ", login(b, mail, pw) is not None)
        code, p4 = expect(b, "USER: dự đoán kèm SĐT lưu vào đúng hồ sơ của mình", 200, "POST", "/api/v1/predict",
                          {"identity": {"phone": phone, "full_name": "Khach Thu"}, "financial": FIN}, tok)
        code, p5 = call(b, "GET", "/api/v1/customers/me", token=tok)
        check("Họ tên được điền vào ô trống của hồ sơ, vẫn cùng khách hàng", code == 200 and p5["customer"]["id"] == cid and p5["customer"]["full_name"] == "Khach Thu", p5)
        expect(b, "USER không tự gán quyền ADMIN", [401, 403], "POST", "/api/v1/admin/users/1/roles", {"role": "ADMIN"}, tok)

    for label, ukey, pkey, allowed_audit in (("STAFF", "SMOKE_STAFF_USER", "SMOKE_STAFF_PASS", False), ("ANALYST", "SMOKE_ANALYST_USER", "SMOKE_ANALYST_PASS", False), ("ADMIN", "SMOKE_ADMIN_USER", "SMOKE_ADMIN_PASS", True)):
        u, p = os.getenv(ukey), os.getenv(pkey)
        if not (u and p):
            print(f"\n(bỏ qua {label}: chưa đặt {ukey}/{pkey})"); continue
        t = login(b, u, p)
        check(f"Đăng nhập {label}", t is not None)
        if not t:
            continue
        print(f"\n-- {label}")
        expect(b, f"{label}: /segments", 200, "GET", "/api/v1/segments", token=t)
        expect(b, f"{label}: /segments/analysis", [200, 404], "GET", "/api/v1/segments/analysis", token=t)
        expect(b, f"{label}: /segments/pca-prediction", [200, 404], "GET", "/api/v1/segments/pca-prediction", token=t)
        expect(b, f"{label}: /dashboard/summary", 200, "GET", "/api/v1/dashboard/summary", token=t)
        expect(b, f"{label}: /operations/overview", 200, "GET", "/api/v1/operations/overview", token=t)
        expect(b, f"{label}: POST /explain", 200, "POST", "/api/v1/explain", FIN, t)
        expect(b, f"{label}: /operations/audit", 200 if allowed_audit else 403, "GET", "/api/v1/operations/audit", token=t)
        expect(b, f"{label}: /admin/users", 200 if allowed_audit else 403, "GET", "/api/v1/admin/users", token=t)
        expect(b, f"{label}: /admin/models/compare", 403 if label == "STAFF" else 200, "GET", "/api/v1/admin/models/compare", token=t)

    bad = [n for n, ok, _ in results if not ok]
    print(f"\nTổng: {len(results)} kiểm tra, {len(results) - len(bad)} đạt, {len(bad)} lỗi.")
    for n in bad:
        print("  LỖI:", n)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

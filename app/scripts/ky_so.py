#!/usr/bin/env python3
"""Kiểm CHỮ KÝ SỐ (Ed25519) — khoá công khai của người bán nằm sẵn ở đây.

- KHOA_CAP_NHAT: kiểm gói cập nhật thật sự do người bán đóng (máy chủ bị chiếm cũng không giả được).
- KHOA_KICH_HOAT: kiểm thẻ kích hoạt do máy chủ / người bán cấp.
Khoá bí mật tương ứng KHÔNG BAO GIỜ nằm trong skill (xem quan_ly_ma.py).

1.2.23 (C-21): THIẾU thư viện `cryptography` (cài gói Python hỏng giữa chừng: ổ đầy, PyPI lỗi) KHÔNG còn bị coi là "sai chữ ký".
`kiem(..., bao_thieu=True)` / `mo_the(..., bao_thieu=True)` ném `ThieuThuVien` để nơi gọi báo đúng việc cần làm ("Tự sửa tất cả");
mặc định (bao_thieu=False) giữ hành vi cũ — trả False / None — nhưng in một dòng cảnh báo ra stderr thay vì im lặng.
"""
import base64, json, sys

KHOA_CAP_NHAT = "853W8n6ELPKLPHNh-6trcWhuHVGckKYSo3eBZiT6gU0"   # dòng Studio
KHOA_KICH_HOAT = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAtDX_-K6iAzlaetDaOpyf0Dmfa6BRcMrwdNEEFZ0dsEgEW3bnpvjom4g8ioiUCxWH02y_LyU4xWmNWn6jLRBeorqPQYq2-lXLNX7Hc3Bnm8Mb8Efl8b66mR221YSC6POX83aUMPM7G4DMWSNz-HS0dsiqyXeoCOsIUVDhnyniA-TREza55Genn9p_Mnnv-WwoTwGNctxWEl-BOTgWCxrJf_FmdH0s0vghayoOY9wPXMZrnzr18O3kpXoni4G2UkZTvKUL5wAsctwtieDnFRlELBlZcr_c7R1fJZFdUAHY71Zs1bdJqFnZLRNmEwLfFZhFpL-DHSF_KqjH7mkkSPhjLQIDAQAB"


def _b(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


THIEU_THU_VIEN = ("thiếu thư viện cryptography trong môi trường Python của Studio (lần cài gói chưa trọn) — mở Studio bấm "
                  "«Tự sửa tất cả» để cài lại thư viện. Đây KHÔNG phải gói bị sửa, không cần tải lại gói.")


class ThieuThuVien(RuntimeError):
    """không nạp được thư viện cryptography (thiếu / hỏng DLL) — lỗi MÔI TRƯỜNG, không phải chữ ký sai"""


_DA_BAO = []


def _bao_thieu(e):
    """in một lần mỗi tiến trình ra stderr (stderr có thể là None khi chạy bằng pythonw)"""
    if _DA_BAO:
        return
    _DA_BAO.append(1)
    try:
        if sys.stderr:
            print(f"ky_so: {THIEU_THU_VIEN} ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
    except Exception:
        pass


def _nap(ed25519: bool):
    """→ các hàm kiểm của cryptography; thiếu/hỏng thư viện → ThieuThuVien"""
    try:
        if ed25519:
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
            return Ed25519PublicKey
        from cryptography.hazmat.primitives.serialization import load_der_public_key
        from cryptography.hazmat.primitives.asymmetric import padding
        from cryptography.hazmat.primitives import hashes
        return load_der_public_key, padding, hashes
    except (ImportError, OSError) as e:                     # OSError: DLL/so của thư viện hỏng
        raise ThieuThuVien(f"{THIEU_THU_VIEN} ({type(e).__name__}: {e})") from e


def co_thu_vien():
    """→ (True, "") khi nạp được cryptography; (False, lời báo tiếng Việt) khi thiếu/hỏng"""
    try:
        _nap(True)
        _nap(False)
        return True, ""
    except ThieuThuVien as e:
        return False, str(e)


def kiem(khoa_b64, du_lieu: bytes, chu_ky: str, bao_thieu: bool = False) -> bool:
    """khoá 32 byte = Ed25519 (bản cập nhật, ký ở máy người bán) · khoá dài = RSA DER (thẻ kích hoạt, website ký bằng OpenSSL).
    Chữ ký sai / dữ liệu hỏng → False. Thiếu thư viện cryptography → bao_thieu=True: ném ThieuThuVien; mặc định: False + cảnh báo
    stderr (giữ hành vi cũ cho nơi gọi chưa phân biệt)."""
    if not khoa_b64 or not chu_ky:
        return False
    try:
        k = _b(khoa_b64)
        ck = _b(chu_ky)
    except Exception:
        return False
    try:
        ham = _nap(len(k) == 32)
    except ThieuThuVien as e:
        if bao_thieu:
            raise
        _bao_thieu(e.__cause__ or e)
        return False
    try:
        if len(k) == 32:
            ham.from_public_bytes(k).verify(ck, du_lieu)
        else:
            load_der_public_key, padding, hashes = ham
            load_der_public_key(k).verify(ck, du_lieu, padding.PKCS1v15(), hashes.SHA256())
        return True
    except Exception:
        return False


def chuan(obj) -> bytes:
    """dạng byte cố định của một dict để ký/kiểm (thứ tự khoá, không khoảng trắng)"""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def dong_goi_the(noi_dung: dict, ham_ky) -> str:
    """thẻ = base64(noi_dung).chu_ky"""
    b = chuan(noi_dung)
    return base64.urlsafe_b64encode(b).decode().rstrip("=") + "." + ham_ky(b)


def mo_the(the: str, bao_thieu: bool = False):
    """→ dict nội dung nếu chữ ký đúng, None nếu sai. bao_thieu=True: thiếu thư viện cryptography → ném ThieuThuVien
    (để ban_quyen báo "Tự sửa tất cả" thay vì "thẻ sai chữ ký")."""
    try:
        a, c = the.strip().split(".")
        b = _b(a)
        return json.loads(b) if kiem(KHOA_KICH_HOAT, b, c, bao_thieu=bao_thieu) else None
    except ThieuThuVien:
        raise
    except Exception:
        return None

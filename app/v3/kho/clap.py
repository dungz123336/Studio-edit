# -*- coding: utf-8 -*-
"""1.2.22 — "TAI" THẬT cho kho: CLAP (laion/clap-htsat-unfused, Apache-2.0; bản ONNX lượng tử Xenova/clap-htsat-unfused) chạy CPU bằng
onnxruntime. Đặt tiếng và câu chữ (tiếng Anh) vào CÙNG một không gian 512 chiều → so được "tiếng này có giống mô tả kia không" bằng
nghe thật, không đọc tên tệp. Máy chỉ ĐO độ gần; chọn tiếng nào vẫn là việc của AI.

    co_san() → bool                       # có đủ tệp mô hình chưa
    vec_tieng(duong) → np.ndarray(512) | None
    vec_chu(cau) → np.ndarray(512)
    nhan(vec, n=3) → [(nhãn tiếng Việt, độ gần)]   # gắn nghĩa bằng tai theo bộ nhãn tiếng thông dụng
Mô hình: <thư mục mo-hinh>/clap/ (config/preprocessor/tokenizer + onnx/audio_model_quantized.onnx, onnx/text_model_quantized.onnx).
"""
import os, sys, json, subprocess
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

SR, N_FFT, HOP, N_MEL, FMIN, FMAX, MAX_MAU = 48000, 1024, 480, 64, 50.0, 14000.0, 480000
_S = {}


def thu_muc():
    p = os.environ.get("STUDIO_CLAP") or os.path.join(os.path.dirname(chung.duong("kho_chi_muc")), "mo-hinh", "clap")
    return p


def co_san():
    d = thu_muc()
    return all(os.path.isfile(os.path.join(d, f)) for f in ("tokenizer.json", "onnx/audio_model_quantized.onnx", "onnx/text_model_quantized.onnx"))


def _phien(ten):
    if ten not in _S:
        import onnxruntime as ort
        o = ort.SessionOptions(); o.intra_op_num_threads = max(1, (os.cpu_count() or 4) // 2)
        _S[ten] = ort.InferenceSession(os.path.join(thu_muc(), "onnx", f"{ten}_model_quantized.onnx"), o, providers=["CPUExecutionProvider"])
    return _S[ten]


def _mel_slaney():
    """bộ lọc mel kiểu Slaney (đúng ClapFeatureExtractor khi truncation=rand_trunc) → (513, 64)"""
    if "mel" in _S:
        return _S["mel"]
    def hz_mel(f):
        f = np.asarray(f, dtype=np.float64)
        return np.where(f < 1000, 3 * f / 200, 15 + 27 * np.log(np.maximum(f, 1e-9) / 1000) / np.log(6.4))
    def mel_hz(m):
        m = np.asarray(m, dtype=np.float64)
        return np.where(m < 15, 200 * m / 3, 1000 * np.exp(np.log(6.4) * (m - 15) / 27))
    fft_f = np.linspace(0, SR / 2, N_FFT // 2 + 1)
    f_pt = mel_hz(np.linspace(hz_mel(FMIN), hz_mel(FMAX), N_MEL + 2))
    d = np.diff(f_pt)
    sl = f_pt[None, :] - fft_f[:, None]
    lo = -sl[:, :-2] / d[:-1]
    hi = sl[:, 2:] / d[1:]
    fb = np.maximum(0, np.minimum(lo, hi))
    fb *= (2.0 / (f_pt[2:N_MEL + 2] - f_pt[:N_MEL]))[None, :]
    _S["mel"] = fb.astype(np.float32)
    return _S["mel"]


def _doc(duong, giay=None):
    cmd = [chung.duong("ffmpeg"), "-v", "error", "-nostdin"] + (["-t", f"{giay:.1f}"] if giay else []) + \
          ["-i", duong, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=120, creationflags=(0x08000000 if os.name == "nt" else 0))
    return np.frombuffer(r.stdout, dtype="<f4").astype(np.float32)


def dac_trung(x):
    """sóng 48 kHz → log-mel (1, 1, 1001, 64): dài hơn 10 s lấy 10 s GIỮA (không ngẫu nhiên — chỉ mục ổn định); ngắn hơn lặp lại rồi đệm 0"""
    if len(x) > MAX_MAU:
        s = (len(x) - MAX_MAU) // 2
        x = x[s:s + MAX_MAU]
    elif len(x) < MAX_MAU:
        if len(x) == 0:
            x = np.zeros(1, dtype=np.float32)
        x = np.tile(x, MAX_MAU // len(x))
        x = np.pad(x, (0, MAX_MAU - len(x)))
    x = np.pad(x, (N_FFT // 2, N_FFT // 2), mode="reflect")
    win = np.hanning(N_FFT + 1)[:-1].astype(np.float32)
    n = 1 + (len(x) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(x[idx] * win, axis=1)) ** 2               # (khung, 513)
    mel = spec @ _mel_slaney()                                          # (khung, 64)
    return (10 * np.log10(np.maximum(mel, 1e-10))).astype(np.float32)[None, None]


def _chuan(v):
    v = np.asarray(v, dtype=np.float32).reshape(-1)
    return v / (np.linalg.norm(v) + 1e-9)


def vec_tieng(duong, giay=60.0):
    try:
        x = _doc(duong, giay)
    except Exception:
        return None
    if len(x) < SR * 0.02:
        return None
    out = _phien("audio").run(None, {"input_features": dac_trung(x)})[0]
    return _chuan(out[0])


def _tach():
    if "tok" not in _S:
        from tokenizers import Tokenizer
        _S["tok"] = Tokenizer.from_file(os.path.join(thu_muc(), "tokenizer.json"))
    return _S["tok"]


def vec_chu(cau):
    ids = _tach().encode(str(cau)).ids[:77]
    out = _phien("text").run(None, {"input_ids": np.array([ids], dtype=np.int64)})[0]
    return _chuan(out[0])


# bộ nhãn tiếng thông dụng khi dựng video (tiếng Anh cho mô hình → tiếng Việt cho AI/người dùng)
NHAN = [("whoosh, air swoosh", "vút/whoosh"), ("ui button click tick", "click"), ("pop, bubble pop", "pop/bật"),
        ("typing on a keyboard", "gõ phím"), ("camera shutter", "chụp ảnh"), ("bell, chime, ding", "chuông/ding"),
        ("notification sound", "thông báo"), ("a heavy cinematic impact hit sound effect", "impact/đập"), ("deep bass drop, sub boom", "bass drop/trầm"),
        ("rising sweep whoosh building tension before a drop", "riser/dồn lên"), ("glitch, digital noise", "glitch/nhiễu số"), ("cash register, coins", "tiền/xu"),
        ("applause, clapping", "vỗ tay"), ("laughter", "tiếng cười"), ("paper, page turn", "giấy/lật trang"), ("wood knock", "gõ gỗ"),
        ("glass, sparkle, shimmer", "lấp lánh"), ("scratch, record scratch", "scratch đĩa"), ("water, splash", "nước"),
        ("footsteps", "bước chân"), ("phone vibration, buzz", "rung/bzz"), ("electronic beep", "bíp"), ("magic sparkle", "phép thuật"),
        ("drum hit, snare", "trống"), ("tape stop, slow down", "tape stop"), ("reverse cymbal", "cymbal ngược"),
        ("upbeat pop music", "nhạc pop sôi động"), ("calm piano music", "nhạc piano nhẹ"), ("lofi hip hop beat", "nhạc lofi"),
        ("cinematic orchestral music", "nhạc điện ảnh"), ("electronic dance music", "nhạc điện tử"), ("acoustic guitar music", "nhạc guitar mộc"),
        ("dramatic violin music", "nhạc violin kịch tính"), ("corporate inspiring music", "nhạc truyền cảm hứng")]


def _vec_nhan():
    if "nhan" not in _S:
        _S["nhan"] = np.stack([vec_chu(e) for e, _ in NHAN])
    return _S["nhan"]


def nhan(vec, n=3):
    if vec is None:
        return []
    s = _vec_nhan() @ vec
    o = np.argsort(-s)[:n]
    return [(NHAN[i][1], round(float(s[i]), 3)) for i in o]

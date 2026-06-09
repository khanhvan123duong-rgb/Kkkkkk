from flask import Flask, render_template_string, request, session, redirect, jsonify, send_file, make_response
import json
import os
import random
import string
import time
import hashlib
import threading
import shutil
import urllib.request as _ureq
import urllib.parse
from datetime import datetime, timezone, timedelta

try:
    import requests as _req_tg
    _TG_OK = True
except ImportError:
    _req_tg = None
    _TG_OK = False

app = Flask(__name__)
app.secret_key = 'pingultimate_fake_lag_2026_bi_mat_khong_lo_xin_cam_on'
app.permanent_session_lifetime = timedelta(days=365)

# ============================================================
# CORS + OPTIONS HANDLER
# ============================================================
@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
    return response

@app.before_request
def handle_options():
    if request.method == 'OPTIONS':
        resp = make_response('', 204)
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
        return resp

# ============================================================
# HEALTH CHECK
# ============================================================
@app.route('/healthz')
def healthz():
    return jsonify({"status": "ok", "db": os.path.exists(DB_FILE)}), 200

# ============================================================
# AUTO PING — Keep Render alive (3 threads, staggered)
# ============================================================
def _keep_alive_worker():
    import time as _t
    _t.sleep(60)
    while True:
        _t.sleep(14 * 60)
        try:
            host = os.environ.get('RENDER_EXTERNAL_URL', '')
            if host:
                _ureq.urlopen(host.rstrip('/') + '/healthz', timeout=10)
        except Exception:
            pass

def _keep_alive_worker2():
    import time as _t2
    _t2.sleep(420)
    while True:
        _t2.sleep(14 * 60)
        try:
            host2 = os.environ.get('RENDER_EXTERNAL_URL', '')
            if host2:
                _ureq.urlopen(host2.rstrip('/') + '/healthz', timeout=10)
        except Exception:
            pass

def _keep_alive_worker3():
    import time as _t3
    _t3.sleep(270)
    while True:
        _t3.sleep(14 * 60)
        try:
            host3 = os.environ.get('RENDER_EXTERNAL_URL', '')
            if host3:
                _ureq.urlopen(host3.rstrip('/') + '/healthz', timeout=10)
        except Exception:
            pass

threading.Thread(target=_keep_alive_worker, daemon=True).start()
threading.Thread(target=_keep_alive_worker2, daemon=True).start()
threading.Thread(target=_keep_alive_worker3, daemon=True).start()

# ============================================================
# DATABASE SETUP
# ============================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = '/data' if os.path.isdir('/data') else BASE_DIR
DB_FILE = os.path.join(DATA_DIR, "database_keys.json")
os.makedirs(DATA_DIR, exist_ok=True)

VN_TZ = timezone(timedelta(hours=7))
LINK4M_API_KEY = '69cb3ea598c5fa4c2c4c414d'

# Rate limiter
_RATE_LIMITER = {}
_RATE_LOCK = threading.Lock()

ADMIN_USER_DEFAULT = 'hieu-vkhanh'
ADMIN_PASS_DEFAULT = '123'

# ============================================================
# HELPER FUNCTIONS
# ============================================================
def get_real_ip():
    if request.headers.get('CF-Connecting-IP'):
        return request.headers.get('CF-Connecting-IP')
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    return request.remote_addr

def load_db():
    if not os.path.exists(DB_FILE):
        return {"___ADMIN_CONFIG___": {"user": ADMIN_USER_DEFAULT, "pass": ADMIN_PASS_DEFAULT}}
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        try:
            data = json.load(f)
            if "___ADMIN_CONFIG___" not in data:
                data["___ADMIN_CONFIG___"] = {"user": ADMIN_USER_DEFAULT, "pass": ADMIN_PASS_DEFAULT}
            return data
        except Exception:
            return {"___ADMIN_CONFIG___": {"user": ADMIN_USER_DEFAULT, "pass": ADMIN_PASS_DEFAULT}}

def save_db(data):
    tmp = DB_FILE + '.tmp'
    bak = DB_FILE + '.bak'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        if os.path.exists(DB_FILE):
            shutil.copy2(DB_FILE, bak)
        os.replace(tmp, DB_FILE)
    except Exception:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass

def format_ts(ts):
    if not ts:
        return "Chưa cập nhật"
    return datetime.fromtimestamp(ts, VN_TZ).strftime('%d/%m/%Y %H:%M:%S')

def format_full_ts(ts):
    if not ts:
        return "Chưa kích hoạt"
    dt = datetime.fromtimestamp(ts, VN_TZ)
    days = ["Chủ Nhật", "Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"]
    day_str = days[int(dt.strftime('%w'))]
    return f"{day_str}, {dt.strftime('%d/%m/%Y %H:%M:%S')} (VN)"

def get_time_left_str(expiry_timestamp):
    if expiry_timestamp == -1:
        return "∞"
    now = time.time()
    diff = expiry_timestamp - now
    if diff <= 0:
        return "Hết hạn"
    days = int(diff // 86400)
    hours = int((diff % 86400) // 3600)
    minutes = int((diff % 3600) // 60)
    parts = []
    if days > 0:
        parts.append(f"{days} ngày")
    if hours > 0:
        parts.append(f"{hours} giờ")
    if minutes > 0:
        parts.append(f"{minutes} phút")
    return " ".join(parts) if parts else "Dưới 1 phút"

def check_rate_limit(ip, max_req=20, window=60):
    now = time.time()
    with _RATE_LOCK:
        times = _RATE_LIMITER.get(ip, [])
        times = [t for t in times if now - t < window]
        if len(times) >= max_req:
            _RATE_LIMITER[ip] = times
            return False
        times.append(now)
        _RATE_LIMITER[ip] = times
        return True

def shorten_with_link4m(long_url):
    try:
        for encoded_url in [urllib.parse.quote(long_url, safe=''), long_url]:
            api_url = f"https://link4m.co/api-shorten/v2?api={LINK4M_API_KEY}&url={encoded_url}"
            try:
                req = _ureq.Request(api_url, headers={'User-Agent': 'Mozilla/5.0'})
                resp = _ureq.urlopen(req, timeout=15)
                raw = resp.read().decode('utf-8', errors='replace')
                data = json.loads(raw)
                if data.get('status') == 'success':
                    su = data.get('shortenedUrl', '') or data.get('shorten_url', '')
                    if su and su.startswith('http'):
                        return su, None
                err_msg = data.get('message') or data.get('error') or str(data)
                return '', f"Link4m API lỗi: {err_msg}"
            except Exception:
                continue
        return '', "Không kết nối được Link4m API"
    except Exception as e:
        return '', f"Lỗi hệ thống: {str(e)}"

def get_vn_day_key():
    now_vn = datetime.now(VN_TZ)
    return now_vn.strftime('%Y-%m-%d')

def get_ip_daily_count(db, ip):
    day_key = get_vn_day_key()
    daily = db.get("___DAILY_KEY_COUNT___", {})
    ip_data = daily.get(ip, {})
    if ip_data.get('day') != day_key:
        return 0
    return ip_data.get('count', 0)

def increment_ip_daily_count(db, ip):
    day_key = get_vn_day_key()
    daily = db.get("___DAILY_KEY_COUNT___", {})
    ip_data = daily.get(ip, {})
    if ip_data.get('day') != day_key:
        ip_data = {'day': day_key, 'count': 0, 'times': []}
    ip_data['count'] = ip_data.get('count', 0) + 1
    ip_data.setdefault('times', []).append(time.time())
    daily[ip] = ip_data
    db["___DAILY_KEY_COUNT___"] = daily

def seconds_to_midnight_vn():
    now_vn = datetime.now(VN_TZ)
    midnight = (now_vn + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((midnight - now_vn).total_seconds())

# ============================================================
# BEFORE REQUEST — check admin session valid
# ============================================================
@app.before_request
def check_admin_changed():
    if request.method == 'OPTIONS':
        return
    if session.get('is_admin'):
        db = load_db()
        admin_cfg = db.get("___ADMIN_CONFIG___", {"user": ADMIN_USER_DEFAULT, "pass": ADMIN_PASS_DEFAULT})
        if session.get('admin_pass') != admin_cfg['pass'] or session.get('admin_user') != admin_cfg['user']:
            session.clear()

# ============================================================
# MAIN ROUTES
# ============================================================

@app.route('/', methods=['GET'])
def home():
    return render_template_string(HOME_TEMPLATE)

@app.route('/getkey-page')
def getkey_page():
    token = request.args.get('token', '')
    return render_template_string(GETKEY_RESULT_TEMPLATE, token=token)

@app.route('/admin-login')
def admin_login_page():
    if session.get('is_admin'):
        return redirect('/admin-panel')
    return render_template_string(ADMIN_LOGIN_TEMPLATE)

@app.route('/admin-panel')
def admin_panel_page():
    if not session.get('is_admin'):
        return redirect('/admin-login')
    return render_template_string(ADMIN_PANEL_TEMPLATE)

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ============================================================
# API: CREATE GETKEY LINK (Home page)
# ============================================================
@app.route('/api/create-getkey-link', methods=['POST'])
def api_create_getkey_link():
    ip = get_real_ip()
    if not check_rate_limit(ip, max_req=5, window=60):
        return jsonify({"status": "error", "message": "Quá nhiều yêu cầu! Thử lại sau 60 giây."}), 429

    device_fp = request.form.get('device_fp', '').strip()
    if not device_fp:
        return jsonify({"status": "error", "message": "Không nhận được fingerprint thiết bị!"})

    db = load_db()
    now = time.time()

    # Check daily limit (3 keys/day per IP)
    daily_count = get_ip_daily_count(db, ip)
    if daily_count >= 3:
        secs = seconds_to_midnight_vn()
        h = secs // 3600
        m = (secs % 3600) // 60
        s = secs % 60
        return jsonify({
            "status": "limit",
            "message": f"IP của bạn đã lấy đủ 3 key hôm nay!",
            "reset_seconds": secs,
            "reset_str": f"{h:02d}:{m:02d}:{s:02d}"
        })

    # Check if this IP+device already has a pending/valid token
    tokens = db.get("___GETKEY_TOKENS___", {})
    # Clean expired tokens (> 1 hour)
    tokens = {k: v for k, v in tokens.items() if now - v.get('created_at', 0) < 3600}

    # Check if same IP+device has an existing pending token (anti-spam)
    for tok, tinfo in tokens.items():
        if tinfo.get('ip') == ip and tinfo.get('device_fp') == device_fp and tinfo.get('status') == 'pending':
            # Return the existing link if < 10 min old
            if now - tinfo.get('created_at', 0) < 600:
                return jsonify({
                    "status": "success",
                    "link": tinfo.get('link4m_url', ''),
                    "reused": True,
                    "message": "Link đã được tạo. Bạn chưa hoàn thành."
                })

    # Create token
    token = ''.join(random.choices(string.ascii_uppercase + string.digits, k=24))
    host = os.environ.get('RENDER_EXTERNAL_URL', request.host_url.rstrip('/'))
    dest_url = f"{host}/getkey-page?token={token}"

    # Call link4m API (REAL, no fallback)
    short_url, err = shorten_with_link4m(dest_url)
    if not short_url:
        return jsonify({"status": "error", "message": f"Không tạo được link Link4m. {err}"}), 503

    # Save token
    tokens[token] = {
        "ip": ip,
        "device_fp": device_fp,
        "created_at": now,
        "status": "pending",
        "link4m_url": short_url,
        "is_admin": False
    }
    db["___GETKEY_TOKENS___"] = tokens

    # Update stats
    stats = db.get("___LINK_STATS___", {"total_links": 0})
    stats["total_links"] = stats.get("total_links", 0) + 1
    db["___LINK_STATS___"] = stats

    save_db(db)

    return jsonify({"status": "success", "link": short_url, "token": token, "reused": False})

# ============================================================
# API: CLAIM KEY after link4m bypass
# ============================================================
@app.route('/api/claim-key', methods=['POST'])
def api_claim_key():
    token = request.form.get('token', '').strip()
    device_fp = request.form.get('device_fp', '').strip()
    ip = get_real_ip()

    if not check_rate_limit(ip, max_req=10, window=60):
        return jsonify({"status": "error", "message": "Quá nhiều yêu cầu!"}), 429

    if not token:
        return jsonify({"status": "error", "message": "Token không hợp lệ!"})

    db = load_db()
    now = time.time()
    tokens = db.get("___GETKEY_TOKENS___", {})

    if token not in tokens:
        return jsonify({"status": "error", "message": "Link đã hết hạn hoặc không hợp lệ! Hãy lấy link mới."})

    tinfo = tokens[token]

    # Check token age (1 hour)
    if now - tinfo.get('created_at', 0) > 3600:
        return jsonify({"status": "error", "message": "Link đã hết hạn (quá 1 giờ)! Hãy lấy link mới."})

    # If already used — return existing key
    if tinfo.get('status') == 'used':
        existing_key = tinfo.get('key', '')
        if existing_key and existing_key in db:
            return jsonify({"status": "success", "key": existing_key, "reused": True,
                            "message": "Bạn đã nhận key này rồi!"})
        return jsonify({"status": "error", "message": "Link đã được sử dụng! Hãy lấy link mới."})

    is_admin_token = tinfo.get('is_admin', False)

    if not is_admin_token:
        # Anti-bypass: must be at least 20 seconds old
        elapsed = now - tinfo.get('created_at', now)
        if elapsed < 20:
            return jsonify({"status": "error",
                            "message": "⚠️ Bạn phải thực sự vượt link rút gọn! Không được bypass. Hãy lấy link mới và làm đúng."})

        # IP must match
        if tinfo.get('ip') != ip:
            return jsonify({"status": "error",
                            "message": "⚠️ IP khác với lúc tạo link! Không thể cấp key. Tắt VPN/Proxy và dùng cùng mạng."})

        # Device fingerprint must match
        stored_fp = tinfo.get('device_fp', '')
        if stored_fp and device_fp and stored_fp != device_fp:
            return jsonify({"status": "error",
                            "message": "⚠️ Thiết bị khác với lúc tạo link! Dùng cùng thiết bị/trình duyệt."})

        # Check daily limit again (race condition guard)
        daily_count = get_ip_daily_count(db, ip)
        if daily_count >= 3:
            secs = seconds_to_midnight_vn()
            h = secs // 3600
            m = (secs % 3600) // 60
            s = secs % 60
            return jsonify({
                "status": "limit",
                "message": f"IP đã đạt 3 key/ngày! Reset lúc 00:00 VN.",
                "reset_seconds": secs,
                "reset_str": f"{h:02d}:{m:02d}:{s:02d}"
            })

    # Generate key
    cfg = db.get("___FREE_CONFIG___", {"val": 12, "unit": "tiếng", "dev": 9999})
    key_name = f"FAKELAG-{''.join(random.choices(string.ascii_uppercase + string.digits, k=10))}"
    db[key_name] = {
        "duration_val": int(cfg.get('val', 12)),
        "duration_unit": cfg.get('unit', 'tiếng'),
        "max_devices": int(cfg.get('dev', 9999)),
        "status": "Chưa kích hoạt",
        "activated_time": None,
        "created_at": now,
        "used_devices": {},
        "creator_info": f"IP: {ip} | Device: {device_fp[:16] if device_fp else 'N/A'} | Token: {token[:8]}...",
        "client_ip": ip,
        "device_fp": device_fp
    }

    tokens[token]['status'] = 'used'
    tokens[token]['key'] = key_name
    db["___GETKEY_TOKENS___"] = tokens

    if not is_admin_token:
        increment_ip_daily_count(db, ip)

    # Update IP→key map
    ip_map = db.get("___IP_KEY_MAP___", {})
    ip_map[ip] = key_name
    db["___IP_KEY_MAP___"] = ip_map

    save_db(db)

    return jsonify({"status": "success", "key": key_name, "reused": False,
                    "duration": f"{cfg.get('val', 12)} {cfg.get('unit', 'tiếng')}"})

# ============================================================
# API: CHECK KEY STATUS (public, for tool integration)
# ============================================================
@app.route('/api/verify', methods=['POST', 'OPTIONS'])
def api_verify():
    if request.method == 'OPTIONS':
        return jsonify({"status": "ok"}), 200
    data = request.get_json(silent=True) or {}
    key = (data.get('key', '') or request.form.get('key', '')).strip()
    hwid = (data.get('hwid', '') or data.get('device_id', '') or
            request.form.get('hwid', '') or request.form.get('device_id', '')).strip()
    if not key or not hwid:
        return jsonify({"status": "error", "message": "Missing key or hwid"})
    db = load_db()
    if key not in db or key.startswith("___"):
        return jsonify({"status": "invalid", "message": "Key does not exist"})
    info = db[key]
    now = time.time()
    if isinstance(info.get('used_devices', []), list):
        new_devs = {}
        for d in info.get('used_devices', []):
            new_devs[d] = info.get('expiry_time', 0)
        info['used_devices'] = new_devs
    val, unit = info['duration_val'], info['duration_unit']
    sec = -1
    if unit == "phút": sec = val * 60
    elif unit == "tiếng": sec = val * 3600
    elif unit == "ngày": sec = val * 86400
    elif unit == "tháng": sec = val * 30 * 86400
    elif unit == "năm": sec = val * 365 * 86400
    is_permanent = (sec == -1)
    if info['status'] == "Hết hạn":
        return jsonify({"status": "expired", "message": "Key đã hết hạn", "time_left": "Hết hạn"})
    is_first = (info['status'] == "Chưa kích hoạt")
    if is_first:
        info['status'] = "Đã kích hoạt"
        info['activated_time'] = now
    if hwid in info['used_devices']:
        dev_exp = info['used_devices'][hwid]
        if dev_exp != -1 and now > dev_exp:
            _np = [e for e in info['used_devices'].values() if e != -1]
            is_full = len(info['used_devices']) >= info['max_devices']
            all_exp = len(_np) > 0 and all(now > e for e in _np)
            if is_full and all_exp:
                info['status'] = "Hết hạn"
            save_db(db)
            return jsonify({"status": "expired", "message": "Key đã hết hạn trên thiết bị này",
                            "expiry_timestamp": dev_exp, "expiry_str": format_ts(dev_exp)})
        save_db(db)
        return jsonify({"status": "success", "message": "Key hợp lệ",
                        "time_left": get_time_left_str(dev_exp), "expiry_timestamp": dev_exp,
                        "expiry_str": format_ts(dev_exp) if dev_exp != -1 else "Vĩnh Viễn",
                        "is_permanent": (dev_exp == -1), "is_new_device": False})
    else:
        if len(info['used_devices']) >= info['max_devices']:
            save_db(db)
            return jsonify({"status": "device_limit",
                            "message": f"Đã đạt giới hạn {info['max_devices']} thiết bị"})
        dev_exp = -1 if is_permanent else (now + sec)
        info['used_devices'][hwid] = dev_exp
        save_db(db)
        return jsonify({"status": "success", "message": "Thiết bị đã được đăng ký",
                        "time_left": get_time_left_str(dev_exp), "expiry_timestamp": dev_exp,
                        "expiry_str": format_ts(dev_exp) if dev_exp != -1 else "Vĩnh Viễn",
                        "is_permanent": is_permanent, "is_new_device": True, "activated_now": is_first})

@app.route('/api/check_expiry', methods=['GET', 'POST', 'OPTIONS'])
def api_check_expiry():
    if request.method == 'OPTIONS':
        return jsonify({"status": "ok"}), 200
    data = request.get_json(silent=True) or {}
    key = (data.get('key', '') or request.values.get('key', '')).strip()
    hwid = (data.get('hwid', '') or data.get('device_id', '') or
            request.values.get('hwid', '') or request.values.get('device_id', '')).strip()
    if not key:
        return jsonify({"status": "error", "message": "Thiếu tham số 'key'"}), 400
    if not hwid:
        return jsonify({"status": "error", "message": "Thiếu tham số 'hwid'"}), 400
    db = load_db()
    if key not in db or key.startswith("___"):
        return jsonify({"status": "invalid", "message": "Key không tồn tại"})
    info = db[key]
    now = time.time()
    devices = info.get('used_devices', {})
    if isinstance(devices, list):
        devices = {d: info.get('expiry_time', 0) for d in devices}
    key_status = info.get('status', 'Chưa kích hoạt')
    if key_status == "Hết hạn":
        return jsonify({"status": "expired", "message": "Key đã hết hạn", "key_status": "Hết hạn"})
    if key_status == "Chưa kích hoạt":
        return jsonify({"status": "not_activated", "message": "Key chưa kích hoạt", "key_status": "Chưa kích hoạt"})
    if hwid not in devices:
        return jsonify({"status": "device_not_found", "message": "Device chưa đăng ký trên key này"})
    dev_exp = devices[hwid]
    if dev_exp == -1:
        return jsonify({"status": "valid", "time_left": "∞", "expiry_timestamp": -1,
                        "expiry_str": "Vĩnh Viễn", "is_permanent": True})
    if now > dev_exp:
        return jsonify({"status": "expired", "message": "Key đã hết hạn",
                        "expiry_timestamp": dev_exp, "expiry_str": format_ts(dev_exp)})
    return jsonify({"status": "valid", "time_left": get_time_left_str(dev_exp),
                    "expiry_timestamp": dev_exp, "expiry_str": format_ts(dev_exp), "is_permanent": False})

# ============================================================
# ADMIN AUTH
# ============================================================
@app.route('/login', methods=['POST'])
def login():
    db = load_db()
    admin_cfg = db.get("___ADMIN_CONFIG___", {"user": ADMIN_USER_DEFAULT, "pass": ADMIN_PASS_DEFAULT})
    if request.form.get('user') == admin_cfg['user'] and request.form.get('pass') == admin_cfg['pass']:
        session.clear()
        session.permanent = True
        session['is_admin'] = True
        session['admin_user'] = admin_cfg['user']
        session['admin_pass'] = admin_cfg['pass']
        session.modified = True
        real_ip = get_real_ip()
        if real_ip:
            saved_owners = db.get('___OWNER_IPS___', [])
            if real_ip not in saved_owners:
                saved_owners.append(real_ip)
                db['___OWNER_IPS___'] = saved_owners
                save_db(db)
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Sai tài khoản hoặc mật khẩu!"})

@app.route('/api/change_admin', methods=['POST'])
def change_admin():
    db = load_db()
    admin_cfg = db.get("___ADMIN_CONFIG___", {"user": ADMIN_USER_DEFAULT, "pass": ADMIN_PASS_DEFAULT})
    if not session.get('is_admin') or session.get('admin_pass') != admin_cfg['pass']:
        return jsonify({"status": "error"}), 401
    new_u = request.form.get('u', '').strip()
    new_p = request.form.get('p', '').strip()
    if new_u and new_p:
        db["___ADMIN_CONFIG___"] = {"user": new_u, "pass": new_p}
        save_db(db)
        session['admin_user'] = new_u
        session['admin_pass'] = new_p
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Tài khoản và mật khẩu không được trống!"})

# ============================================================
# ADMIN APIs
# ============================================================
@app.route('/api/admin/stats', methods=['GET'])
def admin_stats():
    if not session.get('is_admin'):
        return jsonify({"status": "error"}), 401
    db = load_db()
    now = time.time()
    total = activated = expired = not_act = free_total = 0
    for k, v in db.items():
        if k.startswith("___") or not isinstance(v, dict):
            continue
        total += 1
        if k.startswith("FAKELAG-") or k.startswith("FREE-"):
            free_total += 1
        st = v.get('status', '')
        if st == 'Đã kích hoạt':
            activated += 1
        elif st == 'Hết hạn':
            expired += 1
        else:
            not_act += 1

    link_stats = db.get("___LINK_STATS___", {"total_links": 0})
    tokens = db.get("___GETKEY_TOKENS___", {})
    used_tokens = sum(1 for v in tokens.values() if v.get('status') == 'used')
    pending_tokens = sum(1 for v in tokens.values() if v.get('status') == 'pending')

    daily = db.get("___DAILY_KEY_COUNT___", {})
    today = get_vn_day_key()
    exceeded_today = sum(1 for ip_data in daily.values()
                         if ip_data.get('day') == today and ip_data.get('count', 0) >= 3)

    now_vn = datetime.now(VN_TZ).strftime('%d/%m/%Y %H:%M:%S')
    db_size = os.path.getsize(DB_FILE) / 1024 if os.path.exists(DB_FILE) else 0

    return jsonify({
        "total_keys": total,
        "activated": activated,
        "expired": expired,
        "not_activated": not_act,
        "free_keys": free_total,
        "total_links": link_stats.get("total_links", 0),
        "used_tokens": used_tokens,
        "pending_tokens": pending_tokens,
        "exceeded_today": exceeded_today,
        "time_vn": now_vn,
        "db_size_kb": round(db_size, 1),
        "host": os.environ.get('RENDER_EXTERNAL_URL', 'localhost')
    })

@app.route('/api/admin/list_keys', methods=['GET'])
def admin_list_keys():
    if not session.get('is_admin'):
        return jsonify([]), 401
    db = load_db()
    now = time.time()
    res = []
    for k, v in db.items():
        if k.startswith("___") or not isinstance(v, dict):
            continue
        if isinstance(v.get('used_devices', []), list):
            new_devs = {}
            for d in v.get('used_devices', []):
                new_devs[d] = v.get('expiry_time', 0)
            v['used_devices'] = new_devs
            save_db(db)
        if v['status'] == "Đã kích hoạt":
            is_full = len(v['used_devices']) >= v['max_devices']
            _np = [e for e in v['used_devices'].values() if e != -1]
            all_exp = len(_np) > 0 and all(now > e for e in _np)
            if is_full and all_exp:
                v['status'] = "Hết hạn"
                save_db(db)
        res.append({
            "key": k,
            "status": v['status'],
            "duration": f"{v['duration_val']} {v['duration_unit']}" if v['duration_unit'] != 'permanent' else "Vĩnh viễn",
            "devices": f"{len(v['used_devices'])}/{v['max_devices']}",
            "created_at": format_ts(v.get('created_at', 0)),
            "created_at_ts": v.get('created_at', 0),
            "activated_time": format_full_ts(v.get('activated_time')),
            "client_ip": v.get('client_ip', 'N/A'),
            "device_fp": v.get('device_fp', 'N/A'),
            "creator_info": v.get('creator_info', 'Admin'),
            "used_devices": v['used_devices']
        })
    res.sort(key=lambda x: x['created_at_ts'], reverse=True)
    return jsonify(res)

@app.route('/api/admin/delete_key/<key>', methods=['POST', 'GET'])
def admin_delete_key(key):
    if not session.get('is_admin'):
        return jsonify({"status": "error"}), 401
    db = load_db()
    if key in db:
        del db[key]
        ip_map = db.get("___IP_KEY_MAP___", {})
        to_rm = [ip for ip, k in ip_map.items() if k == key]
        for ip in to_rm:
            del ip_map[ip]
        db["___IP_KEY_MAP___"] = ip_map
        save_db(db)
    return jsonify({"status": "success"})

@app.route('/api/admin/reset_key/<key>', methods=['POST', 'GET'])
def admin_reset_key(key):
    if not session.get('is_admin'):
        return jsonify({"status": "error"}), 401
    db = load_db()
    if key in db:
        db[key]['status'] = "Chưa kích hoạt"
        db[key]['activated_time'] = None
        db[key]['used_devices'] = {}
        save_db(db)
    return jsonify({"status": "success"})

@app.route('/api/admin/daily_data', methods=['GET'])
def admin_daily_data():
    if not session.get('is_admin'):
        return jsonify({"status": "error"}), 401
    db = load_db()
    now = time.time()
    daily = db.get("___DAILY_KEY_COUNT___", {})
    today = get_vn_day_key()
    result = []
    for ip, ip_data in daily.items():
        if ip_data.get('day') != today:
            continue
        result.append({
            "ip": ip,
            "count": ip_data.get('count', 0),
            "times": [format_ts(t) for t in ip_data.get('times', [])],
            "exceeded": ip_data.get('count', 0) >= 3
        })
    result.sort(key=lambda x: x['count'], reverse=True)
    return jsonify(result)

@app.route('/api/admin/reset_daily/<ip_addr>', methods=['POST'])
def admin_reset_daily(ip_addr):
    if not session.get('is_admin'):
        return jsonify({"status": "error"}), 401
    db = load_db()
    daily = db.get("___DAILY_KEY_COUNT___", {})
    if ip_addr in daily:
        del daily[ip_addr]
        db["___DAILY_KEY_COUNT___"] = daily
        save_db(db)
    return jsonify({"status": "success"})

@app.route('/api/admin/gen_link', methods=['POST'])
def admin_gen_link():
    if not session.get('is_admin'):
        return jsonify({"status": "error"}), 401
    ip = get_real_ip()
    db = load_db()
    now = time.time()
    token = ''.join(random.choices(string.ascii_uppercase + string.digits, k=24))
    host = os.environ.get('RENDER_EXTERNAL_URL', request.host_url.rstrip('/'))
    dest_url = f"{host}/getkey-page?token={token}"
    short_url, err = shorten_with_link4m(dest_url)
    if not short_url:
        return jsonify({"status": "error", "message": f"Không tạo được link Link4m. {err}"}), 503
    tokens = db.get("___GETKEY_TOKENS___", {})
    tokens = {k: v for k, v in tokens.items() if now - v.get('created_at', 0) < 3600}
    tokens[token] = {"ip": ip, "device_fp": "", "created_at": now,
                     "status": "pending", "link4m_url": short_url, "is_admin": True}
    db["___GETKEY_TOKENS___"] = tokens
    stats = db.get("___LINK_STATS___", {"total_links": 0})
    stats["total_links"] = stats.get("total_links", 0) + 1
    db["___LINK_STATS___"] = stats
    save_db(db)
    return jsonify({"status": "success", "link": short_url, "token": token})

@app.route('/api/admin/free_config', methods=['GET', 'POST'])
def admin_free_config():
    if not session.get('is_admin'):
        return jsonify({"status": "error"}), 401
    db = load_db()
    if request.method == 'POST':
        db["___FREE_CONFIG___"] = {
            "val": request.form.get('val', '12'),
            "unit": request.form.get('unit', 'tiếng'),
            "dev": request.form.get('dev', '9999')
        }
        save_db(db)
        return jsonify({"status": "success"})
    cfg = db.get("___FREE_CONFIG___", {"val": "12", "unit": "tiếng", "dev": "9999"})
    return jsonify({"status": "success", **cfg})

# ============================================================
# HTML TEMPLATES
# ============================================================

HOME_TEMPLATE = '''<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>Ping Ultimate — Fake Lag Key</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  :root {
    --gold: #FFD700; --gold2: #FFA500; --dark: #0a0a12;
    --card: #13131f; --card2: #1a1a2e; --border: #2a2a4a;
    --text: #e8e8ff; --sub: #8888aa; --success: #00ff88;
    --danger: #ff4466; --purple: #7c3aed; --blue: #3b82f6;
  }
  body { background: var(--dark); color: var(--text); font-family: 'Segoe UI', sans-serif; min-height: 100vh; overflow-x: hidden; }

  /* LOADING VIP */
  #vip-loading {
    position: fixed; inset: 0; background: #000; z-index: 9999;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    transition: opacity 0.6s; gap: 18px;
  }
  .vip-logo { font-size: 52px; animation: pulse 1.2s infinite; }
  .vip-title { font-size: 22px; font-weight: 700; color: var(--gold); letter-spacing: 2px; }
  .vip-bar { width: 220px; height: 4px; background: #222; border-radius: 2px; overflow: hidden; }
  .vip-bar-fill { height: 100%; background: linear-gradient(90deg, var(--gold2), var(--gold)); border-radius: 2px; animation: load-bar 1.8s ease forwards; }
  @keyframes load-bar { from { width: 0; } to { width: 100%; } }
  @keyframes pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.12)} }

  /* HEADER */
  .header {
    background: linear-gradient(135deg, #0d0d1a 0%, #1a0a2e 100%);
    border-bottom: 1px solid var(--border); padding: 0 16px;
    display: flex; align-items: center; justify-content: space-between; height: 60px;
    position: sticky; top: 0; z-index: 100; backdrop-filter: blur(10px);
  }
  .header-logo { font-size: 18px; font-weight: 800; color: var(--gold); letter-spacing: 1px; }
  .header-logo span { color: var(--text); }
  .hamburger { cursor: pointer; display: flex; flex-direction: column; gap: 5px; padding: 6px; }
  .hamburger span { display: block; width: 24px; height: 3px; background: var(--gold); border-radius: 2px; transition: 0.3s; }
  .hamburger.open span:nth-child(1) { transform: rotate(45deg) translate(5px, 6px); }
  .hamburger.open span:nth-child(2) { opacity: 0; }
  .hamburger.open span:nth-child(3) { transform: rotate(-45deg) translate(5px, -6px); }

  /* SIDE MENU */
  .side-menu {
    position: fixed; top: 0; right: -280px; width: 280px; height: 100vh;
    background: linear-gradient(180deg, #0d0d1a 0%, #1a0a2e 100%);
    border-left: 1px solid var(--border); z-index: 200; padding: 80px 0 20px;
    transition: right 0.35s cubic-bezier(0.4,0,0.2,1);
  }
  .side-menu.open { right: 0; }
  .side-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.6); z-index: 150; display: none; }
  .side-overlay.open { display: block; }
  .menu-item {
    display: flex; align-items: center; gap: 14px; padding: 16px 24px;
    color: var(--text); text-decoration: none; font-size: 15px; font-weight: 500;
    border-bottom: 1px solid rgba(255,255,255,0.05); cursor: pointer;
    transition: background 0.2s, color 0.2s;
  }
  .menu-item:hover { background: rgba(255,215,0,0.08); color: var(--gold); }
  .menu-item .icon { font-size: 20px; width: 26px; text-align: center; }
  .menu-active { background: rgba(255,215,0,0.12); color: var(--gold); }

  /* MAIN CONTENT */
  .main { max-width: 480px; margin: 0 auto; padding: 20px 16px 40px; }

  /* HOME SECTION */
  #sec-home { display: block; }
  #sec-admin { display: none; }

  /* HERO */
  .hero-badge {
    text-align: center; margin: 20px 0 10px;
    background: linear-gradient(135deg, rgba(124,58,237,0.15), rgba(59,130,246,0.15));
    border: 1px solid rgba(124,58,237,0.3); border-radius: 16px; padding: 20px;
  }
  .hero-badge .crown { font-size: 48px; display: block; margin-bottom: 8px; }
  .hero-badge h1 { font-size: 20px; font-weight: 800; color: var(--gold); margin-bottom: 4px; }
  .hero-badge p { font-size: 13px; color: var(--sub); }

  /* BIG GET KEY BUTTON */
  .btn-getkey {
    width: 100%; padding: 18px; margin: 22px 0;
    background: linear-gradient(135deg, var(--purple) 0%, var(--blue) 100%);
    border: none; border-radius: 16px; color: #fff; font-size: 18px; font-weight: 800;
    cursor: pointer; letter-spacing: 0.5px; position: relative; overflow: hidden;
    box-shadow: 0 8px 32px rgba(124,58,237,0.4); transition: transform 0.2s, box-shadow 0.2s;
    display: flex; align-items: center; justify-content: center; gap: 10px;
  }
  .btn-getkey:hover { transform: translateY(-2px); box-shadow: 0 12px 40px rgba(124,58,237,0.5); }
  .btn-getkey:active { transform: translateY(0); }
  .btn-getkey .shine {
    position: absolute; top: 0; left: -75%; width: 50%; height: 100%;
    background: linear-gradient(90deg, transparent, rgba(255,255,255,0.15), transparent);
    animation: shine 3s infinite;
  }
  @keyframes shine { 0%{left:-75%} 100%{left:125%} }

  /* KEY CONFIG PANEL */
  #key-config-panel { display: none; animation: slideDown 0.3s ease; }
  @keyframes slideDown { from{opacity:0;transform:translateY(-12px)} to{opacity:1;transform:translateY(0)} }

  .config-card {
    background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    padding: 18px; margin-bottom: 14px;
  }
  .config-label { font-size: 12px; color: var(--sub); text-transform: uppercase;
    letter-spacing: 1px; margin-bottom: 10px; }
  .config-value {
    font-size: 22px; font-weight: 800; color: var(--gold);
    display: flex; align-items: center; gap: 10px;
  }
  .config-value .dot { width: 10px; height: 10px; background: var(--success); border-radius: 50%;
    box-shadow: 0 0 8px var(--success); animation: blink 1.5s infinite; }
  @keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.3} }

  .btn-confirm {
    width: 100%; padding: 16px; background: linear-gradient(135deg, #FFD700, #FFA500);
    border: none; border-radius: 12px; color: #000; font-size: 16px; font-weight: 800;
    cursor: pointer; letter-spacing: 0.5px; transition: transform 0.2s;
    box-shadow: 0 6px 24px rgba(255,165,0,0.4); display: flex; align-items: center;
    justify-content: center; gap: 8px;
  }
  .btn-confirm:hover { transform: translateY(-2px); }
  .btn-confirm:disabled { opacity: 0.6; cursor: not-allowed; transform: none; }

  /* LINK RESULT */
  #link-result { display: none; margin-top: 14px; animation: slideDown 0.3s ease; }
  .link-card {
    background: linear-gradient(135deg, rgba(0,255,136,0.05), rgba(59,130,246,0.05));
    border: 1px solid rgba(0,255,136,0.25); border-radius: 14px; padding: 18px;
  }
  .link-card h3 { font-size: 14px; font-weight: 700; color: var(--success); margin-bottom: 12px;
    display: flex; align-items: center; gap: 6px; }
  .link-box { background: rgba(0,0,0,0.3); border: 1px solid var(--border); border-radius: 10px;
    padding: 12px; font-size: 13px; word-break: break-all; color: #7dd3fc; margin-bottom: 12px; }
  .btn-copy {
    width: 100%; padding: 12px; background: linear-gradient(135deg, #1d4ed8, #3b82f6);
    border: none; border-radius: 10px; color: #fff; font-size: 14px; font-weight: 700;
    cursor: pointer; transition: transform 0.2s; display: flex; align-items: center;
    justify-content: center; gap: 6px;
  }
  .btn-copy:hover { transform: translateY(-1px); }
  .btn-copy.copied { background: linear-gradient(135deg, #059669, #10b981); }

  /* DAILY COUNTER */
  .daily-counter {
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px 16px; display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 14px;
  }
  .daily-left { font-size: 13px; color: var(--sub); }
  .daily-dots { display: flex; gap: 6px; }
  .daily-dot {
    width: 12px; height: 12px; border-radius: 50%; border: 2px solid var(--border);
    transition: 0.3s;
  }
  .daily-dot.used { background: var(--gold); border-color: var(--gold);
    box-shadow: 0 0 6px var(--gold); }

  /* LIMIT MESSAGE */
  .limit-msg {
    background: rgba(255,68,102,0.1); border: 1px solid rgba(255,68,102,0.3);
    border-radius: 12px; padding: 16px; text-align: center; display: none;
  }
  .limit-msg .countdown { font-size: 28px; font-weight: 800; color: var(--danger);
    font-family: monospace; margin: 8px 0; }

  /* LOADING SPINNER */
  .spinner {
    width: 22px; height: 22px; border: 3px solid rgba(255,255,255,0.3);
    border-top-color: #fff; border-radius: 50%; animation: spin 0.8s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }

  /* ADMIN SECTION in HOME */
  .admin-section { margin-top: 40px; padding-top: 30px; border-top: 1px solid var(--border); }
  .admin-section h2 { font-size: 16px; color: var(--sub); margin-bottom: 16px;
    text-transform: uppercase; letter-spacing: 1px; }
  .admin-card {
    background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    padding: 16px; margin-bottom: 12px; display: flex; align-items: center; gap: 14px;
  }
  .admin-avatar { width: 48px; height: 48px; border-radius: 50%;
    background: linear-gradient(135deg, var(--purple), var(--blue));
    display: flex; align-items: center; justify-content: center; font-size: 20px;
    flex-shrink: 0; }
  .admin-name { font-size: 15px; font-weight: 700; color: var(--text); }
  .admin-role { font-size: 12px; color: var(--sub); margin-top: 2px; }
  .btn-tg {
    margin-top: 8px; display: inline-flex; align-items: center; gap: 6px;
    padding: 6px 14px; background: #0088cc; border-radius: 20px;
    color: #fff; font-size: 13px; font-weight: 600; text-decoration: none;
    transition: background 0.2s;
  }
  .btn-tg:hover { background: #006fa6; }
  .group-link {
    background: linear-gradient(135deg, rgba(0,136,204,0.1), rgba(0,136,204,0.05));
    border: 1px solid rgba(0,136,204,0.3); border-radius: 12px; padding: 14px 16px;
    margin-top: 12px; display: flex; align-items: center; gap: 12px;
  }
  .group-link span { font-size: 14px; font-weight: 600; }
  .group-link a { color: #7dd3fc; font-size: 13px; text-decoration: none; }

  /* ADMIN LOGIN BUTTON */
  .btn-admin-go {
    width: 100%; padding: 14px; margin-top: 16px;
    background: rgba(255,255,255,0.05); border: 1px solid var(--border);
    border-radius: 12px; color: var(--sub); font-size: 14px; font-weight: 600;
    cursor: pointer; transition: 0.2s; display: flex; align-items: center;
    justify-content: center; gap: 8px;
  }
  .btn-admin-go:hover { background: rgba(255,255,255,0.08); color: var(--text); }

  /* TOAST */
  .toast {
    position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%) translateY(80px);
    background: #1a1a2e; border: 1px solid var(--border); border-radius: 12px;
    padding: 12px 20px; font-size: 14px; font-weight: 600; z-index: 9000;
    transition: transform 0.3s; white-space: nowrap;
  }
  .toast.show { transform: translateX(-50%) translateY(0); }
  .toast.success { border-color: var(--success); color: var(--success); }
  .toast.error { border-color: var(--danger); color: var(--danger); }
</style>
</head>
<body>

<!-- VIP LOADING -->
<div id="vip-loading">
  <div class="vip-logo">⚡</div>
  <div class="vip-title">PING ULTIMATE</div>
  <div class="vip-bar"><div class="vip-bar-fill"></div></div>
  <div style="font-size:13px;color:#555;">Đang tải hệ thống key...</div>
</div>

<!-- OVERLAY -->
<div class="side-overlay" id="overlay" onclick="closeMenu()"></div>

<!-- SIDE MENU -->
<div class="side-menu" id="sideMenu">
  <div class="menu-item menu-active" onclick="showSection('home'); closeMenu()">
    <span class="icon">🏠</span> Trang Chủ
  </div>
  <div class="menu-item" onclick="goAdmin()">
    <span class="icon">🔐</span> Admin
  </div>
  <div class="menu-item" onclick="window.open('https://t.me/PingUltimateGr','_blank'); closeMenu()">
    <span class="icon">💬</span> Nhóm Hỗ Trợ
  </div>
</div>

<!-- HEADER -->
<div class="header">
  <div class="header-logo">PING <span>ULTIMATE</span></div>
  <div class="hamburger" id="hamburger" onclick="toggleMenu()">
    <span></span><span></span><span></span>
  </div>
</div>

<!-- MAIN -->
<div class="main">

  <!-- HOME SECTION -->
  <div id="sec-home">
    <div class="hero-badge">
      <span class="crown">⚡</span>
      <h1>FAKE LAG KEY SYSTEM</h1>
      <p>Lấy key miễn phí mỗi ngày — tối đa 3 key/24h</p>
    </div>

    <!-- Daily counter -->
    <div class="daily-counter">
      <div>
        <div style="font-size:14px;font-weight:700;color:var(--text)">Key hôm nay</div>
        <div class="daily-left" id="daily-left-txt">Đang kiểm tra...</div>
      </div>
      <div class="daily-dots">
        <div class="daily-dot" id="dot1"></div>
        <div class="daily-dot" id="dot2"></div>
        <div class="daily-dot" id="dot3"></div>
      </div>
    </div>

    <!-- Limit message -->
    <div class="limit-msg" id="limit-msg">
      <div style="font-size:15px;font-weight:700;color:var(--danger)">⛔ Đã đạt giới hạn hôm nay!</div>
      <div class="countdown" id="countdown-timer">00:00:00</div>
      <div style="font-size:13px;color:var(--sub)">Reset lúc 00:00 giờ Việt Nam</div>
    </div>

    <!-- BIG GET KEY BUTTON -->
    <button class="btn-getkey" id="btn-getkey" onclick="toggleConfig()">
      <div class="shine"></div>
      <span>🔑</span>
      <span>GET KEY FAKE LAG</span>
    </button>

    <!-- CONFIG PANEL -->
    <div id="key-config-panel">
      <div class="config-card">
        <div class="config-label">Chọn Key App</div>
        <div class="config-value">
          <div class="dot"></div>
          FAKE LAG
        </div>
      </div>

      <div class="config-card">
        <div class="config-label">Thời hạn key</div>
        <div class="config-value" style="color:#7dd3fc;">
          ⏰ 12 Tiếng
        </div>
      </div>

      <button class="btn-confirm" id="btn-confirm" onclick="requestGetKey()">
        <span>✅</span> Xác Nhận & Tạo Link
      </button>
    </div>

    <!-- LINK RESULT -->
    <div id="link-result">
      <div class="link-card">
        <h3>✅ Link Get Key của bạn:</h3>
        <div class="link-box" id="link-display">—</div>
        <button class="btn-copy" id="btn-copy" onclick="copyLink()">
          <span>📋</span> Sao Chép Link
        </button>
        <div style="margin-top:12px;padding:10px;background:rgba(255,215,0,0.07);border-radius:8px;font-size:12px;color:var(--sub);line-height:1.6;">
          ⚠️ <b>Lưu ý:</b> Hoàn thành nhiệm vụ trong link rút gọn để nhận key. Phải dùng cùng IP và thiết bị!
        </div>
      </div>
    </div>

    <!-- ADMIN SECTION -->
    <div class="admin-section">
      <h2>Đội ngũ Admin</h2>

      <div class="admin-card">
        <div class="admin-avatar">👑</div>
        <div>
          <div class="admin-name">Hieu Mod Game</div>
          <div class="admin-role">ADMIN 1 • Quản trị viên</div>
          <a href="https://t.me/Hieumodgamez" target="_blank" class="btn-tg">
            ✈️ Telegram
          </a>
        </div>
      </div>

      <div class="admin-card">
        <div class="admin-avatar">🎯</div>
        <div>
          <div class="admin-name">Melon VPN — Van Khanh</div>
          <div class="admin-role">ADMIN 2 • Quản trị viên</div>
          <a href="https://t.me/anhnhoem002" target="_blank" class="btn-tg">
            ✈️ Telegram
          </a>
        </div>
      </div>

      <div class="group-link">
        <span>💬</span>
        <div>
          <div style="font-size:14px;font-weight:700;">Nhóm Group</div>
          <a href="https://t.me/PingUltimateGr" target="_blank">t.me/PingUltimateGr</a>
        </div>
      </div>

      <button class="btn-admin-go" onclick="goAdmin()">
        🔐 Admin Web →
      </button>
    </div>
  </div>

</div>

<!-- TOAST -->
<div class="toast" id="toast"></div>

<script>
let configVisible = false;
let currentLink = '';
let dailyCount = 0;
let countdownInterval = null;
let deviceFp = '';

// Generate device fingerprint
function genFingerprint() {
  const nav = navigator;
  const raw = [nav.userAgent, nav.language, screen.width + 'x' + screen.height,
    screen.colorDepth, nav.hardwareConcurrency, nav.platform,
    Intl.DateTimeFormat().resolvedOptions().timeZone].join('|');
  let hash = 0;
  for (let i = 0; i < raw.length; i++) {
    hash = ((hash << 5) - hash) + raw.charCodeAt(i);
    hash |= 0;
  }
  return 'FP' + Math.abs(hash).toString(16).toUpperCase().padStart(8, '0');
}

// Init
window.addEventListener('load', () => {
  deviceFp = localStorage.getItem('device_fp') || genFingerprint();
  localStorage.setItem('device_fp', deviceFp);

  // Hide loading
  setTimeout(() => {
    const loader = document.getElementById('vip-loading');
    loader.style.opacity = '0';
    setTimeout(() => loader.style.display = 'none', 600);
    initDailyCounter();
  }, 1800);
});

function initDailyCounter() {
  // Show dots based on daily count stored in localStorage (client-side hint only)
  const today = new Date().toLocaleDateString('vi-VN');
  const stored = JSON.parse(localStorage.getItem('daily_keys') || '{"date":"","count":0}');
  if (stored.date !== today) {
    localStorage.setItem('daily_keys', JSON.stringify({date: today, count: 0}));
    dailyCount = 0;
  } else {
    dailyCount = stored.count;
  }
  updateDailyUI();
}

function updateDailyUI() {
  const txt = document.getElementById('daily-left-txt');
  const remaining = 3 - dailyCount;
  txt.textContent = remaining > 0 ? `Còn ${remaining} key có thể lấy` : 'Đã hết key hôm nay';

  for (let i = 1; i <= 3; i++) {
    const dot = document.getElementById('dot' + i);
    dot.classList.toggle('used', i <= dailyCount);
  }

  if (dailyCount >= 3) {
    document.getElementById('btn-getkey').disabled = true;
    document.getElementById('btn-getkey').style.opacity = '0.5';
    showLimitMsg();
  }
}

function showLimitMsg() {
  document.getElementById('limit-msg').style.display = 'block';
  startCountdown();
}

function startCountdown() {
  if (countdownInterval) clearInterval(countdownInterval);
  function tick() {
    const now = new Date();
    const vn = new Date(now.getTime() + (7 * 3600000));
    const midnight = new Date(vn);
    midnight.setUTCHours(17, 0, 0, 0); // 17:00 UTC = 00:00 VN next day
    if (vn.getUTCHours() >= 17) midnight.setUTCDate(midnight.getUTCDate() + 1);
    const diff = midnight - now;
    const h = Math.floor(diff / 3600000);
    const m = Math.floor((diff % 3600000) / 60000);
    const s = Math.floor((diff % 60000) / 1000);
    document.getElementById('countdown-timer').textContent =
      String(h).padStart(2,'0') + ':' + String(m).padStart(2,'0') + ':' + String(s).padStart(2,'0');
    if (diff <= 0) {
      clearInterval(countdownInterval);
      dailyCount = 0;
      localStorage.setItem('daily_keys', JSON.stringify({date: new Date().toLocaleDateString('vi-VN'), count: 0}));
      updateDailyUI();
      document.getElementById('limit-msg').style.display = 'none';
    }
  }
  tick();
  countdownInterval = setInterval(tick, 1000);
}

function toggleMenu() {
  const ham = document.getElementById('hamburger');
  const menu = document.getElementById('sideMenu');
  const overlay = document.getElementById('overlay');
  ham.classList.toggle('open');
  menu.classList.toggle('open');
  overlay.classList.toggle('open');
}
function closeMenu() {
  document.getElementById('hamburger').classList.remove('open');
  document.getElementById('sideMenu').classList.remove('open');
  document.getElementById('overlay').classList.remove('open');
}

function showSection(sec) {
  document.getElementById('sec-home').style.display = sec === 'home' ? 'block' : 'none';
}

function goAdmin() {
  closeMenu();
  window.location.href = '/admin-login';
}

function toggleConfig() {
  if (dailyCount >= 3) { showToast('Bạn đã lấy đủ 3 key hôm nay!', 'error'); return; }
  configVisible = !configVisible;
  document.getElementById('key-config-panel').style.display = configVisible ? 'block' : 'none';
}

function requestGetKey() {
  const btn = document.getElementById('btn-confirm');
  btn.disabled = true;
  btn.innerHTML = '<div class="spinner"></div>&nbsp;Đang tạo link...';

  const fd = new FormData();
  fd.append('device_fp', deviceFp);

  fetch('/api/create-getkey-link', { method: 'POST', body: fd })
    .then(r => r.json())
    .then(data => {
      btn.disabled = false;
      btn.innerHTML = '<span>✅</span> Xác Nhận & Tạo Link';

      if (data.status === 'limit') {
        dailyCount = 3;
        const today = new Date().toLocaleDateString('vi-VN');
        localStorage.setItem('daily_keys', JSON.stringify({date: today, count: 3}));
        updateDailyUI();
        showLimitMsg();
        showToast(data.message, 'error');
        return;
      }
      if (data.status === 'error') {
        showToast(data.message || 'Lỗi không xác định!', 'error');
        return;
      }
      if (data.status === 'success') {
        currentLink = data.link;
        document.getElementById('link-display').textContent = data.link;
        document.getElementById('link-result').style.display = 'block';
        if (!data.reused) {
          const today = new Date().toLocaleDateString('vi-VN');
          const stored = JSON.parse(localStorage.getItem('daily_keys') || '{"date":"","count":0}');
          const newCount = stored.date === today ? stored.count + 1 : 1;
          localStorage.setItem('daily_keys', JSON.stringify({date: today, count: newCount}));
          dailyCount = newCount;
          updateDailyUI();
        }
        showToast('Link đã tạo! Hoàn thành nhiệm vụ để nhận key.', 'success');
        document.getElementById('link-result').scrollIntoView({behavior: 'smooth'});
      }
    })
    .catch(() => {
      btn.disabled = false;
      btn.innerHTML = '<span>✅</span> Xác Nhận & Tạo Link';
      showToast('Lỗi kết nối máy chủ!', 'error');
    });
}

function copyLink() {
  if (!currentLink) return;
  navigator.clipboard.writeText(currentLink).then(() => {
    const btn = document.getElementById('btn-copy');
    btn.classList.add('copied');
    btn.innerHTML = '<span>✅</span> Đã Sao Chép!';
    setTimeout(() => {
      btn.classList.remove('copied');
      btn.innerHTML = '<span>📋</span> Sao Chép Link';
    }, 2500);
    showToast('Đã sao chép link!', 'success');
  });
}

function showToast(msg, type = 'success') {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'toast ' + type + ' show';
  setTimeout(() => { t.className = 'toast'; }, 3000);
}
</script>
</body>
</html>
'''

# ============================================================
GETKEY_RESULT_TEMPLATE = '''<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Nhận Key — Ping Ultimate</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  :root { --gold:#FFD700; --gold2:#FFA500; --dark:#0a0a12; --card:#13131f;
    --border:#2a2a4a; --text:#e8e8ff; --sub:#8888aa; --success:#00ff88;
    --danger:#ff4466; --purple:#7c3aed; --blue:#3b82f6; }
  body { background:var(--dark); color:var(--text); font-family:'Segoe UI',sans-serif;
    min-height:100vh; display:flex; align-items:center; justify-content:center; padding:20px; }
  #vip-loading {
    position:fixed; inset:0; background:#000; z-index:9999;
    display:flex; flex-direction:column; align-items:center; justify-content:center;
    transition:opacity 0.6s; gap:18px;
  }
  .vip-logo { font-size:52px; animation:pulse 1.2s infinite; }
  .vip-title { font-size:22px; font-weight:700; color:var(--gold); letter-spacing:2px; }
  .vip-bar { width:220px; height:4px; background:#222; border-radius:2px; overflow:hidden; }
  .vip-bar-fill { height:100%; background:linear-gradient(90deg, var(--gold2), var(--gold)); border-radius:2px; animation:load-bar 2s ease forwards; }
  @keyframes load-bar { from{width:0} to{width:100%} }
  @keyframes pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.12)} }
  .card { background:var(--card); border:1px solid var(--border); border-radius:20px;
    padding:32px 24px; max-width:440px; width:100%; text-align:center; }
  .card .icon { font-size:60px; margin-bottom:16px; }
  .card h1 { font-size:22px; font-weight:800; color:var(--gold); margin-bottom:8px; }
  .card p { font-size:14px; color:var(--sub); line-height:1.6; margin-bottom:20px; }
  .key-box {
    background:rgba(0,255,136,0.05); border:1px solid rgba(0,255,136,0.3);
    border-radius:12px; padding:18px; margin:16px 0;
    font-size:20px; font-weight:800; letter-spacing:2px; color:var(--success); word-break:break-all;
  }
  .btn-copy {
    width:100%; padding:14px; background:linear-gradient(135deg,#1d4ed8,#3b82f6);
    border:none; border-radius:12px; color:#fff; font-size:15px; font-weight:700;
    cursor:pointer; transition:0.2s; margin-bottom:12px;
  }
  .btn-copy:hover { transform:translateY(-2px); }
  .btn-copy.copied { background:linear-gradient(135deg,#059669,#10b981); }
  .btn-home { display:inline-block; padding:12px 24px; background:rgba(255,255,255,0.06);
    border:1px solid var(--border); border-radius:12px; color:var(--sub); text-decoration:none;
    font-size:14px; font-weight:600; transition:0.2s; }
  .btn-home:hover { background:rgba(255,255,255,0.1); color:var(--text); }
  .error-box { background:rgba(255,68,102,0.1); border:1px solid rgba(255,68,102,0.3);
    border-radius:12px; padding:20px; }
  .error-box h1 { color:var(--danger); }
  .spinner { width:36px; height:36px; border:4px solid rgba(255,255,255,0.15);
    border-top-color:var(--gold); border-radius:50%; animation:spin 0.8s linear infinite; margin:0 auto 16px; }
  @keyframes spin { to{transform:rotate(360deg)} }
</style>
</head>
<body>

<div id="vip-loading">
  <div class="vip-logo">⚡</div>
  <div class="vip-title">PING ULTIMATE</div>
  <div class="vip-bar"><div class="vip-bar-fill"></div></div>
  <div style="font-size:13px;color:#555;">Đang xác thực và cấp key...</div>
</div>

<div class="card" id="main-card" style="display:none;">
  <div id="loading-state">
    <div class="spinner"></div>
    <h1 style="color:var(--gold);">Đang xử lý...</h1>
    <p>Vui lòng chờ trong giây lát</p>
  </div>
  <div id="success-state" style="display:none;">
    <div class="icon">🎉</div>
    <h1>Nhận Key Thành Công!</h1>
    <p>Key của bạn đã được tạo. Sao chép và dùng trong tool Fake Lag.</p>
    <div class="key-box" id="key-display">—</div>
    <button class="btn-copy" id="btn-copy" onclick="copyKey()">📋 Sao Chép Key</button>
    <br>
    <a href="/" class="btn-home">← Về Trang Chủ</a>
  </div>
  <div id="error-state" style="display:none;">
    <div class="error-box">
      <div class="icon" style="font-size:40px;">❌</div>
      <h1>Lỗi!</h1>
      <p id="error-msg" style="color:#ff6688;margin-top:8px;"></p>
    </div>
    <br>
    <a href="/" class="btn-home" style="margin-top:16px;">← Về Trang Chủ</a>
  </div>
</div>

<script>
const token = '{{ token }}';
const deviceFp = localStorage.getItem('device_fp') || '';

window.addEventListener('load', () => {
  setTimeout(() => {
    const loader = document.getElementById('vip-loading');
    loader.style.opacity = '0';
    setTimeout(() => {
      loader.style.display = 'none';
      document.getElementById('main-card').style.display = 'block';
      claimKey();
    }, 600);
  }, 2200);
});

function claimKey() {
  if (!token) {
    showError('Token không hợp lệ!');
    return;
  }
  const fd = new FormData();
  fd.append('token', token);
  fd.append('device_fp', deviceFp);
  fetch('/api/claim-key', { method: 'POST', body: fd })
    .then(r => r.json())
    .then(data => {
      document.getElementById('loading-state').style.display = 'none';
      if (data.status === 'success') {
        document.getElementById('success-state').style.display = 'block';
        document.getElementById('key-display').textContent = data.key;
      } else {
        showError(data.message || 'Lỗi không xác định!');
      }
    })
    .catch(() => showError('Lỗi kết nối máy chủ!'));
}

function showError(msg) {
  document.getElementById('loading-state').style.display = 'none';
  document.getElementById('error-state').style.display = 'block';
  document.getElementById('error-msg').textContent = msg;
}

function copyKey() {
  const key = document.getElementById('key-display').textContent;
  navigator.clipboard.writeText(key).then(() => {
    const btn = document.getElementById('btn-copy');
    btn.classList.add('copied');
    btn.textContent = '✅ Đã Sao Chép!';
    setTimeout(() => {
      btn.classList.remove('copied');
      btn.textContent = '📋 Sao Chép Key';
    }, 2500);
  });
}
</script>
</body>
</html>
'''

# ============================================================
ADMIN_LOGIN_TEMPLATE = '''<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Admin — Ping Ultimate</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  :root { --gold:#FFD700; --gold2:#FFA500; --dark:#0a0a12; --card:#13131f;
    --border:#2a2a4a; --text:#e8e8ff; --sub:#8888aa; --success:#00ff88;
    --danger:#ff4466; --purple:#7c3aed; }
  body { background:var(--dark); color:var(--text); font-family:'Segoe UI',sans-serif;
    min-height:100vh; display:flex; align-items:center; justify-content:center; padding:20px; }
  #vip-loading {
    position:fixed; inset:0; background:#000; z-index:9999;
    display:flex; flex-direction:column; align-items:center; justify-content:center;
    transition:opacity 0.6s; gap:18px;
  }
  .vip-logo { font-size:52px; animation:pulse 1.2s infinite; }
  .vip-title { font-size:22px; font-weight:700; color:var(--gold); letter-spacing:2px; }
  .vip-bar { width:220px; height:4px; background:#222; border-radius:2px; overflow:hidden; }
  .vip-bar-fill { height:100%; background:linear-gradient(90deg, var(--gold2), var(--gold)); border-radius:2px; animation:load-bar 2s ease forwards; }
  @keyframes load-bar { from{width:0} to{width:100%} }
  @keyframes pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.12)} }

  .login-card { background:var(--card); border:1px solid var(--border); border-radius:20px;
    padding:36px 28px; max-width:400px; width:100%; }
  .login-icon { text-align:center; font-size:48px; margin-bottom:12px; }
  .login-title { text-align:center; font-size:22px; font-weight:800; color:var(--gold);
    margin-bottom:4px; }
  .login-sub { text-align:center; font-size:13px; color:var(--sub); margin-bottom:28px; }
  .form-group { margin-bottom:16px; }
  label { font-size:12px; color:var(--sub); text-transform:uppercase; letter-spacing:1px;
    display:block; margin-bottom:8px; }
  input { width:100%; padding:14px; background:rgba(255,255,255,0.05);
    border:1px solid var(--border); border-radius:10px; color:var(--text);
    font-size:15px; outline:none; transition:0.2s; }
  input:focus { border-color:var(--gold); background:rgba(255,215,0,0.05); }
  .btn-login { width:100%; padding:16px; background:linear-gradient(135deg,var(--gold2),var(--gold));
    border:none; border-radius:12px; color:#000; font-size:16px; font-weight:800;
    cursor:pointer; transition:0.2s; margin-top:8px; }
  .btn-login:hover { transform:translateY(-2px); }
  .error-msg { background:rgba(255,68,102,0.1); border:1px solid rgba(255,68,102,0.3);
    border-radius:8px; padding:12px; font-size:13px; color:var(--danger);
    margin-top:16px; display:none; text-align:center; }
  .btn-back { display:block; text-align:center; margin-top:16px; color:var(--sub);
    text-decoration:none; font-size:13px; }
  .btn-back:hover { color:var(--text); }
  .spinner { width:20px; height:20px; border:3px solid rgba(0,0,0,0.2);
    border-top-color:#000; border-radius:50%; animation:spin 0.8s linear infinite; display:inline-block; }
  @keyframes spin { to{transform:rotate(360deg)} }
</style>
</head>
<body>
<div id="vip-loading">
  <div class="vip-logo">🔐</div>
  <div class="vip-title">ADMIN PANEL</div>
  <div class="vip-bar"><div class="vip-bar-fill"></div></div>
</div>

<div class="login-card" id="login-card" style="display:none;">
  <div class="login-icon">🛡️</div>
  <div class="login-title">ADMIN LOGIN</div>
  <div class="login-sub">Ping Ultimate — Quản trị viên</div>

  <div class="form-group">
    <label>Tài Khoản</label>
    <input type="text" id="inp-user" placeholder="Nhập tài khoản..." autocomplete="username">
  </div>
  <div class="form-group">
    <label>Mật Khẩu</label>
    <input type="password" id="inp-pass" placeholder="Nhập mật khẩu..." autocomplete="current-password"
      onkeydown="if(event.key==='Enter')doLogin()">
  </div>
  <button class="btn-login" id="btn-login" onclick="doLogin()">🔓 Đăng Nhập</button>
  <div class="error-msg" id="error-msg"></div>
  <a href="/" class="btn-back">← Về Trang Chủ</a>
</div>

<script>
window.addEventListener('load', () => {
  setTimeout(() => {
    const l = document.getElementById('vip-loading');
    l.style.opacity = '0';
    setTimeout(() => { l.style.display = 'none'; document.getElementById('login-card').style.display = 'block'; }, 600);
  }, 1800);
});

function doLogin() {
  const user = document.getElementById('inp-user').value.trim();
  const pass = document.getElementById('inp-pass').value.trim();
  if (!user || !pass) {
    showErr('Vui lòng nhập đầy đủ tài khoản và mật khẩu!');
    return;
  }
  const btn = document.getElementById('btn-login');
  btn.disabled = true;
  btn.innerHTML = '<div class="spinner"></div>';
  const fd = new FormData();
  fd.append('user', user); fd.append('pass', pass);
  fetch('/login', {method:'POST', body:fd})
    .then(r=>r.json())
    .then(data => {
      btn.disabled = false;
      btn.innerHTML = '🔓 Đăng Nhập';
      if (data.status === 'success') {
        window.location.href = '/admin-panel';
      } else {
        showErr(data.message || 'Sai thông tin đăng nhập!');
      }
    })
    .catch(() => {
      btn.disabled = false;
      btn.innerHTML = '🔓 Đăng Nhập';
      showErr('Lỗi kết nối!');
    });
}
function showErr(msg) {
  const e = document.getElementById('error-msg');
  e.textContent = '❌ ' + msg;
  e.style.display = 'block';
  setTimeout(() => e.style.display = 'none', 4000);
}
</script>
</body>
</html>
'''

# ============================================================
ADMIN_PANEL_TEMPLATE = '''<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Admin Panel — Ping Ultimate</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  :root { --gold:#FFD700; --gold2:#FFA500; --dark:#0a0a12; --card:#13131f; --card2:#1a1a2e;
    --border:#2a2a4a; --text:#e8e8ff; --sub:#8888aa; --success:#00ff88;
    --danger:#ff4466; --purple:#7c3aed; --blue:#3b82f6; }
  body { background:var(--dark); color:var(--text); font-family:'Segoe UI',sans-serif; }
  #vip-loading {
    position:fixed; inset:0; background:#000; z-index:9999;
    display:flex; flex-direction:column; align-items:center; justify-content:center;
    transition:opacity 0.6s; gap:18px;
  }
  .vip-logo { font-size:52px; animation:pulse 1.2s infinite; }
  .vip-title { font-size:22px; font-weight:700; color:var(--gold); letter-spacing:2px; }
  .vip-bar { width:220px; height:4px; background:#222; border-radius:2px; overflow:hidden; }
  .vip-bar-fill { height:100%; background:linear-gradient(90deg, var(--gold2), var(--gold)); border-radius:2px; animation:load-bar 2s ease forwards; }
  @keyframes load-bar { from{width:0} to{width:100%} }
  @keyframes pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.12)} }

  .header { background:linear-gradient(135deg,#0d0d1a,#1a0a2e); border-bottom:1px solid var(--border);
    padding:0 16px; height:60px; display:flex; align-items:center; justify-content:space-between;
    position:sticky; top:0; z-index:100; }
  .header-title { font-size:16px; font-weight:800; color:var(--gold); }
  .btn-logout { padding:8px 16px; background:rgba(255,68,102,0.15); border:1px solid rgba(255,68,102,0.3);
    border-radius:8px; color:var(--danger); font-size:13px; font-weight:600; cursor:pointer;
    text-decoration:none; transition:0.2s; }
  .btn-logout:hover { background:rgba(255,68,102,0.25); }

  /* TABS */
  .tabs { display:flex; background:var(--card); border-bottom:1px solid var(--border);
    overflow-x:auto; }
  .tab { padding:14px 20px; font-size:13px; font-weight:600; color:var(--sub); cursor:pointer;
    white-space:nowrap; border-bottom:2px solid transparent; transition:0.2s; }
  .tab:hover { color:var(--text); }
  .tab.active { color:var(--gold); border-bottom-color:var(--gold); }

  /* CONTENT */
  .content { padding:16px; max-width:900px; margin:0 auto; }
  .tab-pane { display:none; }
  .tab-pane.active { display:block; }

  /* STAT CARDS */
  .stats-grid { display:grid; grid-template-columns:repeat(2,1fr); gap:12px; margin-bottom:16px; }
  .stat-card { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:16px; }
  .stat-label { font-size:11px; color:var(--sub); text-transform:uppercase; letter-spacing:1px; }
  .stat-value { font-size:28px; font-weight:800; color:var(--gold); margin-top:4px; }
  .stat-sub { font-size:11px; color:var(--sub); margin-top:2px; }

  /* INFO ROW */
  .info-row { background:var(--card); border:1px solid var(--border); border-radius:12px;
    padding:14px 16px; margin-bottom:10px; display:flex; justify-content:space-between;
    align-items:center; flex-wrap:wrap; gap:8px; }
  .info-key { font-size:13px; color:var(--sub); }
  .info-val { font-size:14px; font-weight:600; color:var(--text); }

  /* KEY LIST */
  .key-item { background:var(--card); border:1px solid var(--border); border-radius:12px;
    padding:14px 16px; margin-bottom:10px; }
  .key-header { display:flex; justify-content:space-between; align-items:flex-start; gap:8px; }
  .key-name { font-size:14px; font-weight:700; color:var(--gold); word-break:break-all; }
  .badge { padding:3px 10px; border-radius:20px; font-size:11px; font-weight:700;
    white-space:nowrap; flex-shrink:0; }
  .badge-active { background:rgba(0,255,136,0.15); color:var(--success); border:1px solid rgba(0,255,136,0.3); }
  .badge-expired { background:rgba(255,68,102,0.15); color:var(--danger); border:1px solid rgba(255,68,102,0.3); }
  .badge-pending { background:rgba(255,215,0,0.15); color:var(--gold); border:1px solid rgba(255,215,0,0.3); }
  .key-meta { font-size:12px; color:var(--sub); margin-top:6px; line-height:1.8; }
  .key-actions { display:flex; gap:8px; margin-top:10px; }
  .btn-sm { padding:6px 14px; border-radius:8px; font-size:12px; font-weight:700;
    cursor:pointer; border:none; transition:0.2s; }
  .btn-del { background:rgba(255,68,102,0.15); color:var(--danger); border:1px solid rgba(255,68,102,0.3); }
  .btn-del:hover { background:rgba(255,68,102,0.3); }
  .btn-rst { background:rgba(255,215,0,0.1); color:var(--gold); border:1px solid rgba(255,215,0,0.3); }
  .btn-rst:hover { background:rgba(255,215,0,0.2); }

  /* API LIST */
  .api-card { background:var(--card); border:1px solid var(--border); border-radius:12px;
    padding:16px; margin-bottom:12px; }
  .api-method { display:inline-block; padding:2px 10px; border-radius:4px;
    font-size:11px; font-weight:700; margin-right:8px; }
  .get { background:rgba(0,255,136,0.15); color:var(--success); }
  .post { background:rgba(59,130,246,0.15); color:#7dd3fc; }
  .api-path { font-size:14px; font-weight:700; font-family:monospace; color:var(--text); }
  .api-desc { font-size:12px; color:var(--sub); margin-top:6px; }
  .api-params { margin-top:8px; font-size:12px; color:#7dd3fc; font-family:monospace;
    background:rgba(0,0,0,0.3); padding:8px 12px; border-radius:8px; white-space:pre-wrap; }

  /* GEN LINK */
  .gen-link-card { background:linear-gradient(135deg,rgba(124,58,237,0.1),rgba(59,130,246,0.1));
    border:1px solid rgba(124,58,237,0.3); border-radius:14px; padding:20px; margin-bottom:16px; }
  .gen-link-card h3 { font-size:16px; font-weight:700; color:var(--gold); margin-bottom:12px; }
  .btn-gen { padding:14px 24px; background:linear-gradient(135deg,var(--purple),var(--blue));
    border:none; border-radius:10px; color:#fff; font-size:14px; font-weight:700;
    cursor:pointer; transition:0.2s; width:100%; }
  .btn-gen:hover { transform:translateY(-1px); }
  .gen-result { margin-top:12px; display:none; }
  .gen-link-box { background:rgba(0,0,0,0.3); border:1px solid var(--border); border-radius:8px;
    padding:12px; font-size:13px; word-break:break-all; color:#7dd3fc; margin-bottom:8px; }
  .btn-copy-gen { padding:10px; background:#1d4ed8; border:none; border-radius:8px;
    color:#fff; font-size:13px; font-weight:600; cursor:pointer; width:100%; transition:0.2s; }
  .btn-copy-gen.copied { background:#059669; }

  /* DAILY TABLE */
  .daily-item { background:var(--card); border:1px solid var(--border); border-radius:10px;
    padding:12px 16px; margin-bottom:8px; display:flex; align-items:center;
    justify-content:space-between; gap:8px; flex-wrap:wrap; }
  .daily-ip { font-family:monospace; font-size:14px; color:var(--text); }
  .daily-count { font-size:20px; font-weight:800; color:var(--gold); }
  .daily-exceeded { color:var(--danger); }
  .btn-reset-ip { padding:6px 14px; background:rgba(255,68,102,0.1); border:1px solid rgba(255,68,102,0.3);
    border-radius:8px; color:var(--danger); font-size:12px; font-weight:600; cursor:pointer; }
  .btn-reset-ip:hover { background:rgba(255,68,102,0.2); }

  /* SETTINGS */
  .settings-card { background:var(--card); border:1px solid var(--border); border-radius:14px; padding:20px; margin-bottom:16px; }
  .settings-card h3 { font-size:15px; font-weight:700; color:var(--gold); margin-bottom:14px; }
  .form-row { display:flex; gap:10px; margin-bottom:12px; flex-wrap:wrap; }
  .form-inp { flex:1; min-width:100px; padding:10px 14px; background:rgba(255,255,255,0.05);
    border:1px solid var(--border); border-radius:8px; color:var(--text); font-size:14px; outline:none; }
  .form-inp:focus { border-color:var(--gold); }
  .btn-save { padding:10px 20px; background:linear-gradient(135deg,var(--gold2),var(--gold));
    border:none; border-radius:8px; color:#000; font-size:14px; font-weight:700; cursor:pointer; }

  .spinner { width:20px; height:20px; border:3px solid rgba(255,255,255,0.2);
    border-top-color:#fff; border-radius:50%; animation:spin 0.8s linear infinite; display:inline-block; }
  .spinner-dark { border:3px solid rgba(0,0,0,0.2); border-top-color:#000; }
  @keyframes spin { to{transform:rotate(360deg)} }
  .empty-msg { text-align:center; padding:32px; color:var(--sub); font-size:14px; }
  .search-bar { width:100%; padding:12px 16px; background:rgba(255,255,255,0.05);
    border:1px solid var(--border); border-radius:10px; color:var(--text); font-size:14px;
    outline:none; margin-bottom:14px; }
  .search-bar:focus { border-color:var(--gold); }
  .toast { position:fixed; bottom:24px; left:50%; transform:translateX(-50%) translateY(80px);
    background:#1a1a2e; border:1px solid var(--border); border-radius:12px;
    padding:12px 20px; font-size:14px; font-weight:600; z-index:9000; transition:0.3s; white-space:nowrap; }
  .toast.show { transform:translateX(-50%) translateY(0); }
  .toast.success { border-color:var(--success); color:var(--success); }
  .toast.error { border-color:var(--danger); color:var(--danger); }
</style>
</head>
<body>
<div id="vip-loading">
  <div class="vip-logo">🛡️</div>
  <div class="vip-title">ADMIN PANEL</div>
  <div class="vip-bar"><div class="vip-bar-fill"></div></div>
</div>

<div id="admin-content" style="display:none;">
<div class="header">
  <div class="header-title">🛡️ ADMIN PANEL — PING ULTIMATE</div>
  <a href="/logout" class="btn-logout">Đăng Xuất</a>
</div>

<div class="tabs">
  <div class="tab active" onclick="switchTab('overview')">📊 Tổng Quan</div>
  <div class="tab" onclick="switchTab('keys')">🔑 Quản Lý Key</div>
  <div class="tab" onclick="switchTab('daily')">📅 Ngày / IP</div>
  <div class="tab" onclick="switchTab('genlink')">🔗 Tạo Link</div>
  <div class="tab" onclick="switchTab('api')">⚙️ API & Settings</div>
</div>

<div class="content">

  <!-- OVERVIEW -->
  <div class="tab-pane active" id="pane-overview">
    <div class="stats-grid" id="stats-grid">
      <div class="stat-card"><div class="stat-label">Tổng Keys</div><div class="stat-value" id="st-total">—</div></div>
      <div class="stat-card"><div class="stat-label">Đang Hoạt Động</div><div class="stat-value" id="st-active" style="color:var(--success)">—</div></div>
      <div class="stat-card"><div class="stat-label">Hết Hạn</div><div class="stat-value" id="st-expired" style="color:var(--danger)">—</div></div>
      <div class="stat-card"><div class="stat-label">Chưa Kích Hoạt</div><div class="stat-value" id="st-pending" style="color:#7dd3fc">—</div></div>
      <div class="stat-card"><div class="stat-label">Link Đã Tạo</div><div class="stat-value" id="st-links">—</div></div>
      <div class="stat-card"><div class="stat-label">Key Đã Cấp</div><div class="stat-value" id="st-given">—</div></div>
      <div class="stat-card"><div class="stat-label">IP Đã Vượt Hạn</div><div class="stat-value" id="st-exceeded" style="color:var(--danger)">—</div><div class="stat-sub">hôm nay</div></div>
      <div class="stat-card"><div class="stat-label">DB Size</div><div class="stat-value" id="st-db" style="font-size:20px">—</div></div>
    </div>
    <div class="info-row"><div class="info-key">🕐 Giờ Việt Nam</div><div class="info-val" id="inf-time">—</div></div>
    <div class="info-row"><div class="info-key">🌐 Server Host</div><div class="info-val" id="inf-host">—</div></div>
  </div>

  <!-- KEYS -->
  <div class="tab-pane" id="pane-keys">
    <input type="text" class="search-bar" id="key-search" placeholder="🔍 Tìm key..." oninput="filterKeys()">
    <div id="keys-list"><div class="empty-msg"><div class="spinner"></div><br>Đang tải danh sách key...</div></div>
  </div>

  <!-- DAILY -->
  <div class="tab-pane" id="pane-daily">
    <div class="info-row">
      <div class="info-key">📅 Hôm nay (giờ VN)</div>
      <div class="info-val" id="daily-date">—</div>
    </div>
    <div id="daily-list"><div class="empty-msg"><div class="spinner"></div><br>Đang tải...</div></div>
  </div>

  <!-- GEN LINK -->
  <div class="tab-pane" id="pane-genlink">
    <div class="gen-link-card">
      <h3>🔗 Tạo Link Get Key (Admin Bypass)</h3>
      <p style="font-size:13px;color:var(--sub);margin-bottom:14px;">
        Tạo link Link4m thật để chia sẻ. Admin không bị giới hạn 3 key/ngày.
      </p>
      <button class="btn-gen" id="btn-gen-link" onclick="genAdminLink()">
        ⚡ Tạo Link Link4m Mới
      </button>
      <div class="gen-result" id="gen-result">
        <div class="gen-link-box" id="gen-link-display">—</div>
        <button class="btn-copy-gen" id="btn-copy-gen" onclick="copyGenLink()">📋 Sao Chép Link</button>
      </div>
    </div>
    <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px;">
      <div style="font-size:13px;color:var(--sub);line-height:1.8;">
        <b style="color:var(--text);">Hướng dẫn:</b><br>
        1. Nhấn "Tạo Link Link4m Mới"<br>
        2. Sao chép link và gửi cho người dùng<br>
        3. Người dùng vượt link4m → tự động nhận key<br>
        4. Key sẽ hiện ra sau khi hoàn thành nhiệm vụ
      </div>
    </div>
  </div>

  <!-- API SETTINGS -->
  <div class="tab-pane" id="pane-api">
    <div class="settings-card">
      <h3>⚙️ Cấu Hình Key Mặc Định</h3>
      <div class="form-row">
        <input type="number" class="form-inp" id="cfg-val" placeholder="Giá trị (vd: 12)" style="max-width:120px;">
        <select class="form-inp" id="cfg-unit" style="max-width:120px;">
          <option value="tiếng">Tiếng</option>
          <option value="ngày">Ngày</option>
          <option value="phút">Phút</option>
          <option value="tháng">Tháng</option>
        </select>
        <input type="number" class="form-inp" id="cfg-dev" placeholder="Số TB (vd: 9999)" style="max-width:120px;">
        <button class="btn-save" onclick="saveConfig()">Lưu</button>
      </div>
      <div style="font-size:12px;color:var(--sub);">Thời hạn và số thiết bị mặc định khi tạo key free.</div>
    </div>

    <div class="settings-card">
      <h3>🔑 Đổi Mật Khẩu Admin</h3>
      <div class="form-row">
        <input type="text" class="form-inp" id="new-user" placeholder="Tài khoản mới">
        <input type="password" class="form-inp" id="new-pass" placeholder="Mật khẩu mới">
        <button class="btn-save" onclick="changeAdmin()">Đổi</button>
      </div>
    </div>

    <div class="settings-card">
      <h3>📡 API Endpoints — Kết Nối Bên Ngoài</h3>

      <div class="api-card">
        <div><span class="api-method post">POST</span><span class="api-path">/api/verify</span></div>
        <div class="api-desc">Xác thực key + HWID. Kích hoạt lần đầu hoặc kiểm tra hạn dùng.</div>
        <div class="api-params">Body (JSON): { "key": "FAKELAG-XXX", "hwid": "DEVICE_ID" }
Response: { "status": "success"|"expired"|"invalid", "time_left": "...", "expiry_timestamp": ... }</div>
      </div>

      <div class="api-card">
        <div><span class="api-method post">POST/GET</span><span class="api-path">/api/check_expiry</span></div>
        <div class="api-desc">Kiểm tra hạn sử dụng key (chỉ đọc, không kích hoạt).</div>
        <div class="api-params">Params: key=FAKELAG-XXX&hwid=DEVICE_ID
Response: { "status": "valid"|"expired"|"not_activated", "time_left": "...", "expiry_timestamp": ... }</div>
      </div>

      <div class="api-card">
        <div><span class="api-method get">GET</span><span class="api-path">/healthz</span></div>
        <div class="api-desc">Health check — kiểm tra server còn sống.</div>
        <div class="api-params">Response: { "status": "ok", "db": true|false }</div>
      </div>

      <div style="margin-top:14px;padding:14px;background:rgba(255,215,0,0.05);border:1px solid rgba(255,215,0,0.2);border-radius:10px;font-size:12px;color:var(--sub);line-height:1.8;">
        <b style="color:var(--gold);">🔗 Link4m API Token:</b> <code style="color:#7dd3fc;">69cb3ea598c5fa4c2c4c414d</code><br>
        <b style="color:var(--gold);">🌐 Base URL:</b> <code id="base-url-display" style="color:#7dd3fc;">—</code>
      </div>
    </div>
  </div>

</div>
</div>
</div>

<div class="toast" id="toast"></div>

<script>
let allKeys = [];
let currentGenLink = '';

window.addEventListener('load', () => {
  setTimeout(() => {
    const l = document.getElementById('vip-loading');
    l.style.opacity = '0';
    setTimeout(() => {
      l.style.display = 'none';
      document.getElementById('admin-content').style.display = 'block';
      loadOverview();
      loadConfig();
      document.getElementById('base-url-display').textContent = window.location.origin;
      document.getElementById('daily-date').textContent = new Date().toLocaleDateString('vi-VN');
    }, 600);
  }, 1800);
});

function switchTab(tab) {
  document.querySelectorAll('.tab').forEach((t,i) => t.classList.remove('active'));
  document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
  const tabNames = ['overview','keys','daily','genlink','api'];
  const idx = tabNames.indexOf(tab);
  document.querySelectorAll('.tab')[idx].classList.add('active');
  document.getElementById('pane-' + tab).classList.add('active');
  if (tab === 'keys') loadKeys();
  if (tab === 'daily') loadDaily();
}

function loadOverview() {
  fetch('/api/admin/stats')
    .then(r => r.json())
    .then(d => {
      document.getElementById('st-total').textContent = d.total_keys;
      document.getElementById('st-active').textContent = d.activated;
      document.getElementById('st-expired').textContent = d.expired;
      document.getElementById('st-pending').textContent = d.not_activated;
      document.getElementById('st-links').textContent = d.total_links;
      document.getElementById('st-given').textContent = d.used_tokens;
      document.getElementById('st-exceeded').textContent = d.exceeded_today;
      document.getElementById('st-db').textContent = d.db_size_kb + ' KB';
      document.getElementById('inf-time').textContent = d.time_vn;
      document.getElementById('inf-host').textContent = d.host || window.location.origin;
    });
}

function loadKeys() {
  fetch('/api/admin/list_keys')
    .then(r => r.json())
    .then(data => {
      allKeys = data;
      renderKeys(data);
    });
}

function renderKeys(keys) {
  const el = document.getElementById('keys-list');
  if (!keys.length) { el.innerHTML = '<div class="empty-msg">Chưa có key nào.</div>'; return; }
  el.innerHTML = keys.map(k => {
    const badgeCls = k.status === 'Đã kích hoạt' ? 'badge-active' : k.status === 'Hết hạn' ? 'badge-expired' : 'badge-pending';
    return `<div class="key-item">
      <div class="key-header">
        <div class="key-name">${k.key}</div>
        <div class="badge ${badgeCls}">${k.status}</div>
      </div>
      <div class="key-meta">
        ⏰ ${k.duration} &nbsp;|&nbsp; 📱 ${k.devices} thiết bị &nbsp;|&nbsp; 📍 IP: ${k.client_ip}<br>
        🗓 Tạo: ${k.created_at} &nbsp;|&nbsp; ✅ Kích hoạt: ${k.activated_time}
      </div>
      <div class="key-actions">
        <button class="btn-sm btn-del" onclick="deleteKey('${k.key}')">🗑 Xóa</button>
        <button class="btn-sm btn-rst" onclick="resetKey('${k.key}')">↺ Reset</button>
      </div>
    </div>`;
  }).join('');
}

function filterKeys() {
  const q = document.getElementById('key-search').value.toLowerCase();
  const filtered = allKeys.filter(k =>
    k.key.toLowerCase().includes(q) ||
    k.client_ip.toLowerCase().includes(q) ||
    k.status.toLowerCase().includes(q)
  );
  renderKeys(filtered);
}

function deleteKey(key) {
  if (!confirm('Xóa key: ' + key + '?')) return;
  fetch('/api/admin/delete_key/' + encodeURIComponent(key), {method:'POST'})
    .then(r => r.json())
    .then(() => { showToast('Đã xóa key!', 'success'); loadKeys(); loadOverview(); });
}

function resetKey(key) {
  if (!confirm('Reset key về chưa kích hoạt: ' + key + '?')) return;
  fetch('/api/admin/reset_key/' + encodeURIComponent(key), {method:'POST'})
    .then(r => r.json())
    .then(() => { showToast('Đã reset key!', 'success'); loadKeys(); });
}

function loadDaily() {
  fetch('/api/admin/daily_data')
    .then(r => r.json())
    .then(data => {
      const el = document.getElementById('daily-list');
      if (!data.length) { el.innerHTML = '<div class="empty-msg">Chưa có dữ liệu hôm nay.</div>'; return; }
      el.innerHTML = data.map(d => `
        <div class="daily-item">
          <div>
            <div class="daily-ip">${d.ip}</div>
            <div style="font-size:12px;color:var(--sub);">Lần lấy: ${d.times.join(' | ')}</div>
          </div>
          <div style="display:flex;align-items:center;gap:10px;">
            <div class="daily-count ${d.exceeded ? 'daily-exceeded' : ''}">${d.count}/3 ${d.exceeded ? '⛔' : ''}</div>
            <button class="btn-reset-ip" onclick="resetIp('${d.ip}')">Reset</button>
          </div>
        </div>`).join('');
    });
}

function resetIp(ip) {
  if (!confirm('Reset giới hạn IP: ' + ip + '?')) return;
  const fd = new FormData();
  fetch('/api/admin/reset_daily/' + encodeURIComponent(ip), {method:'POST'})
    .then(r => r.json())
    .then(() => { showToast('Đã reset IP!', 'success'); loadDaily(); loadOverview(); });
}

function genAdminLink() {
  const btn = document.getElementById('btn-gen-link');
  btn.disabled = true;
  btn.innerHTML = '<div class="spinner"></div>&nbsp;Đang tạo...';
  fetch('/api/admin/gen_link', {method:'POST'})
    .then(r => r.json())
    .then(data => {
      btn.disabled = false;
      btn.innerHTML = '⚡ Tạo Link Link4m Mới';
      if (data.status === 'success') {
        currentGenLink = data.link;
        document.getElementById('gen-link-display').textContent = data.link;
        document.getElementById('gen-result').style.display = 'block';
        showToast('Link đã tạo thành công!', 'success');
      } else {
        showToast(data.message || 'Lỗi tạo link!', 'error');
      }
    })
    .catch(() => {
      btn.disabled = false;
      btn.innerHTML = '⚡ Tạo Link Link4m Mới';
      showToast('Lỗi kết nối!', 'error');
    });
}

function copyGenLink() {
  navigator.clipboard.writeText(currentGenLink).then(() => {
    const btn = document.getElementById('btn-copy-gen');
    btn.classList.add('copied');
    btn.textContent = '✅ Đã Sao Chép!';
    setTimeout(() => { btn.classList.remove('copied'); btn.textContent = '📋 Sao Chép Link'; }, 2500);
    showToast('Đã sao chép!', 'success');
  });
}

function loadConfig() {
  fetch('/api/admin/free_config')
    .then(r => r.json())
    .then(d => {
      document.getElementById('cfg-val').value = d.val || '12';
      document.getElementById('cfg-unit').value = d.unit || 'tiếng';
      document.getElementById('cfg-dev').value = d.dev || '9999';
    });
}

function saveConfig() {
  const fd = new FormData();
  fd.append('val', document.getElementById('cfg-val').value);
  fd.append('unit', document.getElementById('cfg-unit').value);
  fd.append('dev', document.getElementById('cfg-dev').value);
  fetch('/api/admin/free_config', {method:'POST', body:fd})
    .then(r => r.json())
    .then(() => showToast('Đã lưu cấu hình!', 'success'));
}

function changeAdmin() {
  const u = document.getElementById('new-user').value.trim();
  const p = document.getElementById('new-pass').value.trim();
  if (!u || !p) { showToast('Điền đầy đủ tài khoản và mật khẩu!', 'error'); return; }
  const fd = new FormData();
  fd.append('u', u); fd.append('p', p);
  fetch('/api/change_admin', {method:'POST', body:fd})
    .then(r => r.json())
    .then(d => {
      if (d.status === 'success') {
        showToast('Đã đổi thông tin admin!', 'success');
      } else {
        showToast(d.message || 'Lỗi!', 'error');
      }
    });
}

function showToast(msg, type = 'success') {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'toast ' + type + ' show';
  setTimeout(() => { t.className = 'toast'; }, 3000);
}
</script>
</body>
</html>
'''

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)

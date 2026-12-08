"""
WhatsApp Bulk Sender + AI Chatbot
---------------------------------
Uses the OFFICIAL WhatsApp Business Cloud API (Meta) so your number is not banned.

Features
  * Upload Excel (.xlsx) or CSV with phone numbers -> bulk send an approved template
  * Personalisation: {{1}}, {{2}} ... filled from Excel columns
  * Rate limiting, delivery / read status tracking, opt-out (STOP) handling
  * AI chatbot auto-replies to incoming messages (Claude or OpenAI)
  * Simple web dashboard: campaigns, contacts, live chats, bot settings

Run:  pip install -r requirements.txt
      cp .env.example .env   (fill in your keys)
      python app.py          -> open http://localhost:5000
"""
import csv
import io
import json
import os
import re
import sqlite3
import secrets
import threading
import time
from contextvars import ContextVar
from datetime import datetime, timedelta

import requests
from flask import Flask, jsonify, redirect, render_template, request, url_for, flash, session, g, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash

try:
    import openpyxl
except ImportError:  # CSV still works without it
    openpyxl = None


# ---------------------------------------------------------------- config
def load_env(path=".env"):
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()
WA_TOKEN = os.getenv("WA_ACCESS_TOKEN", "")
WA_PHONE_ID = os.getenv("WA_PHONE_NUMBER_ID", "")
WA_DISPLAY_NUMBER = re.sub(r"\D", "", os.getenv("WA_DISPLAY_NUMBER", ""))  # your business WhatsApp number, for join link
JOIN_WORD = os.getenv("JOIN_KEYWORD", "JOIN").strip().lower()
WA_WABA_ID = os.getenv("WA_BUSINESS_ACCOUNT_ID", "")     # needed to create / sync templates
WA_VERIFY_TOKEN = os.getenv("WA_VERIFY_TOKEN", "change-me")
GRAPH_VERSION = os.getenv("GRAPH_API_VERSION", "v21.0")
AI_PROVIDER = os.getenv("AI_PROVIDER", "anthropic").lower()   # anthropic | openai | none
ANTHROPIC_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
OPENAI_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
DEFAULT_COUNTRY_CODE = os.getenv("DEFAULT_COUNTRY_CODE", "91")
SEND_DELAY = float(os.getenv("SEND_DELAY_SECONDS", "1.0"))
DATA_DIR = os.getenv("DATA_DIR", "data")            # one database per customer account lives here
MASTER_DB = os.path.join(DATA_DIR, "master.db")     # super admin: accounts, serial keys, number index
os.makedirs(DATA_DIR, exist_ok=True)
TENANT = ContextVar("tenant", default=None)          # which customer account the current work belongs to
APP_TZ_NAME = os.getenv("APP_TIMEZONE", "Asia/Kolkata")
try:
    from zoneinfo import ZoneInfo
    APP_TZ = ZoneInfo(APP_TZ_NAME)
except Exception:                       # fall back to server local time
    APP_TZ = None

GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"
META_KEYS = {"meta_app_id": "META_APP_ID", "meta_app_secret": "META_APP_SECRET",
             "meta_config_id": "META_ES_CONFIG_ID"}       # Embedded Signup (QR / Coexistence)
OPT_OUT_WORDS = {"stop", "unsubscribe", "நிறுத்து", "வேண்டாம்"}
MB = 1024 * 1024
# What WhatsApp accepts (Cloud API): template headers = image / video / document; audio only in normal chat messages.
MEDIA_RULES = {
    "IMAGE": {"mimes": {"image/jpeg": ".jpg", "image/png": ".png"}, "max": 5 * MB},
    "VIDEO": {"mimes": {"video/mp4": ".mp4", "video/3gpp": ".3gp"}, "max": 16 * MB},
    "DOCUMENT": {"mimes": {"application/pdf": ".pdf", "application/msword": ".doc",
                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
                           "application/vnd.ms-excel": ".xls",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
                           "application/vnd.ms-powerpoint": ".ppt",
                           "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
                           "text/plain": ".txt"}, "max": 100 * MB},
    "AUDIO": {"mimes": {"audio/mpeg": ".mp3", "audio/mp4": ".m4a", "audio/aac": ".aac", "audio/amr": ".amr",
                        "audio/ogg": ".ogg"}, "max": 16 * MB},
}

app = Flask(__name__)
def _secret():
    if os.getenv("FLASK_SECRET"):
        return os.getenv("FLASK_SECRET")
    path = os.path.join(os.getenv("DATA_DIR", "data"), ".secret_key")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    return open(path).read().strip()


app.secret_key = _secret()
app.config["MAX_CONTENT_LENGTH"] = 110 * 1024 * 1024      # documents up to 100 MB
app.permanent_session_lifetime = timedelta(days=30)


# ---------------------------------------------------------------- database
def tenant_db_path(acc_id):
    return os.path.join(DATA_DIR, f"account_{int(acc_id)}.db")


def master():
    con = sqlite3.connect(MASTER_DB, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def db():
    acc = TENANT.get()
    if acc is None:
        raise RuntimeError("No customer account selected")
    con = sqlite3.connect(tenant_db_path(acc), check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS contacts(
        phone TEXT PRIMARY KEY, name TEXT, opted_out INTEGER DEFAULT 0,
        bot_paused INTEGER DEFAULT 0, created TEXT);
    CREATE TABLE IF NOT EXISTS campaigns(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, template TEXT, lang TEXT,
        status TEXT, total INTEGER, sent INTEGER DEFAULT 0, failed INTEGER DEFAULT 0,
        created TEXT);
    CREATE TABLE IF NOT EXISTS sends(
        id INTEGER PRIMARY KEY AUTOINCREMENT, campaign_id INTEGER, phone TEXT,
        params TEXT, wamid TEXT, status TEXT, error TEXT, updated TEXT);
    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, direction TEXT,
        body TEXT, ts TEXT);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS numbers(
        id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT, phone_number_id TEXT UNIQUE,
        display_number TEXT, waba_id TEXT, token TEXT, coex INTEGER DEFAULT 0,
        is_default INTEGER DEFAULT 0, quality TEXT, pin TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS templates(
        name TEXT, lang TEXT, category TEXT, status TEXT, components TEXT,
        auto_replies TEXT DEFAULT '{}', updated TEXT, PRIMARY KEY(name, lang));
    """)
    cols = [r[1] for r in con.execute("PRAGMA table_info(sends)")]
    if "button_reply" not in cols:
        con.execute("ALTER TABLE sends ADD COLUMN button_reply TEXT")
    if "tags" not in [r[1] for r in con.execute("PRAGMA table_info(contacts)")]:
        con.execute("ALTER TABLE contacts ADD COLUMN tags TEXT DEFAULT ''")
    for table, col in [("campaigns", "scheduled_at"), ("campaigns", "number_id"), ("messages", "via"),
                       ("templates", "waba_id"), ("templates", "media_path"), ("templates", "media_type"),
                       ("templates", "media_name"), ("campaigns", "media_id"), ("campaigns", "media_path"),
                       ("contacts", "dnd_at")]:
        if col not in [r[1] for r in con.execute(f"PRAGMA table_info({table})")]:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")

    defaults = {
        "bot_enabled": "1",
        "bot_prompt": (
            "You are a friendly WhatsApp assistant for our business. "
            "Reply briefly (2-4 sentences) in the same language the customer uses "
            "(Tamil or English). If you don't know something, say a team member will "
            "follow up. Never make up prices or medical advice.\n\n"
            "Business info:\n- Name: <your business>\n- Timings: <hours>\n"
            "- Address: <address>\n- Phone: <number>"
        ),
    }
    for k, v in defaults.items():
        con.execute("INSERT OR IGNORE INTO settings VALUES(?,?)", (k, v))
    con.commit()
    con.close()


def setting(key):
    con = db()
    row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    con.close()
    return row["value"] if row else ""


def now():
    return datetime.now(APP_TZ).strftime("%Y-%m-%d %H:%M:%S")


def pretty_time(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").strftime("%d %b %Y, %I:%M %p")
    except (TypeError, ValueError):
        return s or ""


app.jinja_env.filters["pretty"] = pretty_time
app.jinja_env.globals["number_label"] = lambda pid: number_label(pid)


@app.context_processor
def _globals():
    try:
        return {"numbers_count": len(all_numbers())}
    except Exception:
        return {"numbers_count": 0}


# ---------------------------------------------------------------- background work per account
def spawn(fn, *args, acc=None):
    """Run fn in a thread, inside the given (or current) customer account."""
    acc = TENANT.get() if acc is None else acc

    def runner():
        TENANT.set(acc)
        fn(*args)
    threading.Thread(target=runner, daemon=True).start()


def active_account_ids():
    con = master()
    rows = con.execute("SELECT id FROM accounts WHERE status='active' AND expires_at>?", (now(),)).fetchall()
    con.close()
    return [r["id"] for r in rows]


def scheduler_loop():
    """Every 20 s: in every active account, start campaigns whose scheduled time has arrived."""
    while True:
        for acc in active_account_ids():
            try:
                TENANT.set(acc)
                con = db()
                due = con.execute("SELECT id FROM campaigns WHERE status='scheduled' AND scheduled_at<=?",
                                  (now(),)).fetchall()
                for r in due:
                    con.execute("UPDATE campaigns SET status='queued' WHERE id=?", (r["id"],))
                    con.commit()
                    spawn(run_campaign, r["id"], acc=acc)
                con.close()
            except Exception as e:
                print("scheduler error:", acc, e)
        time.sleep(20)


def resume_interrupted():
    """If the app was restarted mid-send, continue those campaigns."""
    for acc in active_account_ids():
        TENANT.set(acc)
        init_db()
        con = db()
        rows = con.execute("SELECT id FROM campaigns WHERE status IN ('sending','queued')").fetchall()
        con.close()
        for r in rows:
            spawn(run_campaign, r["id"], acc=acc)


# ---------------------------------------------------------------- helpers
COUNTRY_CODES = [("91", "India"), ("971", "UAE"), ("966", "Saudi Arabia"), ("974", "Qatar"),
                 ("968", "Oman"), ("965", "Kuwait"), ("973", "Bahrain"), ("65", "Singapore"),
                 ("60", "Malaysia"), ("94", "Sri Lanka"), ("1", "USA / Canada"), ("44", "UK"),
                 ("61", "Australia")]


def normalize_phone(raw, cc=None, add_cc=True):
    """Clean a phone number. With add_cc, numbers that lack the country code get it.
    '9876543210', '09876543210', '+91 98765 43210', '919876543210' -> '919876543210'"""
    cc = DEFAULT_COUNTRY_CODE if cc is None else re.sub(r"\D", "", str(cc))
    raw = str(raw or "").strip()
    if raw.endswith(".0"):
        raw = raw[:-2]
    has_plus = raw.startswith("+") or raw.startswith("00")
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("00"):
        digits = digits[2:]
    digits = digits.lstrip("0")
    if add_cc and cc and not has_plus:
        local_len = 10 if cc == "91" else None
        if local_len and len(digits) == local_len:
            digits = cc + digits
        elif not local_len and not digits.startswith(cc) and len(digits) <= 10:
            digits = cc + digits
    if cc == "91" and digits.startswith("91") and len(digits) != 12 and not has_plus and add_cc:
        return None                            # malformed Indian number
    return digits if 10 <= len(digits) <= 15 and not (add_cc and len(digits) == 10 and cc == "91") else None


def read_sheet(file_storage):
    """Return list of dict rows from .xlsx or .csv upload."""
    name = file_storage.filename.lower()
    data = file_storage.read()
    rows = []
    if name.endswith(".csv"):
        text = data.decode("utf-8-sig", errors="ignore")
        rows = list(csv.DictReader(io.StringIO(text)))
    elif name.endswith((".xlsx", ".xlsm")):
        if not openpyxl:
            raise RuntimeError("openpyxl not installed: pip install openpyxl")
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers = [str(h or "").strip() for h in next(it)]
        for r in it:
            if any(c not in (None, "") for c in r):
                rows.append({headers[i]: ("" if v is None else v) for i, v in enumerate(r) if i < len(headers)})
    else:
        raise RuntimeError("Please upload .xlsx or .csv")
    return rows


def find_col(headers, *names):
    low = {h.lower().strip(): h for h in headers}
    for n in names:
        if n in low:
            return low[n]
    return None


def fmt_cell(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


# ---------------------------------------------------------------- WhatsApp API
def cfg(key):
    """Meta app settings belong to the seller (super admin): master settings, else .env"""
    return msetting(key) or os.getenv(META_KEYS.get(key, key.upper()), "")


def get_number(pid=None):
    """The sending number: the one asked for, else the default one."""
    con = db()
    row = None
    if pid:
        row = con.execute("SELECT * FROM numbers WHERE phone_number_id=?", (str(pid),)).fetchone()
    if not row:
        row = con.execute("SELECT * FROM numbers ORDER BY is_default DESC, id LIMIT 1").fetchone()
    con.close()
    if not row:
        return None
    n = dict(row)
    n["token"] = n["token"] or ""
    n["waba_id"] = n["waba_id"] or ""
    return n


def all_numbers():
    con = db()
    rows = [dict(r) for r in con.execute("SELECT * FROM numbers ORDER BY is_default DESC, id")]
    con.close()
    return rows


def number_label(pid):
    n = get_number(pid) if pid else None
    return (n["label"] + (f" (+{n['display_number']})" if n.get("display_number") else "")) if n else ""


def wa_post(payload, pid=None):
    n = get_number(pid)
    if not n or not n["token"]:
        return False, "No WhatsApp number connected. Add one in the Numbers page."
    try:
        r = requests.post(f"{GRAPH}/{n['phone_number_id']}/messages", json=payload, timeout=30,
                          headers={"Authorization": f"Bearer {n['token']}"})
        j = r.json()
        if r.ok and "messages" in j:
            return True, j["messages"][0]["id"]
        return False, j.get("error", {}).get("message", r.text)[:300]
    except Exception as e:
        return False, str(e)[:300]


def get_template(name, lang):
    con = db()
    row = con.execute("SELECT * FROM templates WHERE name=? AND lang=?", (name, lang)).fetchone()
    if not row:
        row = con.execute("SELECT * FROM templates WHERE name=?", (name,)).fetchone()
    con.close()
    return row


def template_buttons(tpl_row):
    if not tpl_row:
        return []
    for comp in json.loads(tpl_row["components"] or "[]"):
        if comp.get("type", "").upper() == "BUTTONS":
            return comp.get("buttons", [])
    return []


def send_template(phone, template, lang, params, cid=0, pid=None, media=None):
    """params: list (body vars) or dict {body:[], header:[], url:'', code:''}."""
    if isinstance(params, list):
        params = {"body": params}
    comps = []
    if media:                                              # {"kind": "image"|"video"|"document", "id": "...", "filename": ...}
        obj = {"id": media["id"]}
        if media["kind"] == "document" and media.get("filename"):
            obj["filename"] = media["filename"]
        comps.append({"type": "header", "parameters": [{"type": media["kind"], media["kind"]: obj}]})
    if params.get("header"):
        comps.append({"type": "header",
                      "parameters": [{"type": "text", "text": p} for p in params["header"]]})
    if params.get("body"):
        comps.append({"type": "body",
                      "parameters": [{"type": "text", "text": p} for p in params["body"]]})
    for i, b in enumerate(template_buttons(get_template(template, lang))):
        t = b.get("type", "").upper()
        if t == "QUICK_REPLY":   # payload tells us which campaign + button was pressed
            comps.append({"type": "button", "sub_type": "quick_reply", "index": str(i),
                          "parameters": [{"type": "payload", "payload": f"c{cid}|{i}|{b.get('text','')}"}]})
        elif t == "URL" and "{{1}}" in b.get("url", ""):
            comps.append({"type": "button", "sub_type": "url", "index": str(i),
                          "parameters": [{"type": "text", "text": params.get("url") or "-"}]})
        elif t == "COPY_CODE":
            comps.append({"type": "button", "sub_type": "copy_code", "index": str(i),
                          "parameters": [{"type": "coupon_code",
                                          "coupon_code": params.get("code") or b.get("example", "CODE")}]})
    payload = {"messaging_product": "whatsapp", "to": phone, "type": "template",
               "template": {"name": template, "language": {"code": lang}}}
    if comps:
        payload["template"]["components"] = comps
    return wa_post(payload, pid)


def graph(method, path, token=None, **kw):
    token = token or (get_number() or {}).get("token")
    if not token:
        return False, {"error": {"message": "No access token. Connect a number in the Numbers page."}}
    try:
        r = requests.request(method, f"{GRAPH}/{path}", timeout=30,
                             headers={"Authorization": f"Bearer {token}"}, **kw)
        return r.ok, r.json()
    except Exception as e:
        return False, {"error": {"message": str(e)}}


def media_dir():
    d = os.path.join(DATA_DIR, "media", f"account_{int(TENANT.get())}")
    os.makedirs(d, exist_ok=True)
    return d


def check_media(kind, file_storage):
    """Validate an uploaded file for a media kind. Returns (bytes, mime, error)."""
    rules = MEDIA_RULES[kind]
    mime = (file_storage.mimetype or "").split(";")[0].lower()
    name = (file_storage.filename or "").lower()
    if mime not in rules["mimes"]:                      # some phones send a generic type: trust the extension
        mime = next((m for m, ext in rules["mimes"].items() if name.endswith(ext)), mime)
    if mime not in rules["mimes"]:
        return None, None, f"{kind.title()}: this file type is not allowed by WhatsApp."
    data = file_storage.read(rules["max"] + 1)
    if len(data) > rules["max"]:
        return None, None, f"{kind.title()} must be under {rules['max'] // MB} MB."
    if kind == "IMAGE" and not (data.startswith(b"\x89PNG") or data.startswith(b"\xff\xd8\xff")):
        return None, None, "Image must be JPG or PNG."
    return data, mime, None


def save_media(data, mime, prefix):
    ext = next((e for r in MEDIA_RULES.values() for m, e in r["mimes"].items() if m == mime), ".bin")
    pth = os.path.join(media_dir(), f"{prefix}-{int(time.time() * 1000)}{ext}")
    with open(pth, "wb") as out:
        out.write(data)
    return pth


def mime_of(path):
    ext = os.path.splitext(path)[1].lower()
    return next((m for r in MEDIA_RULES.values() for m, e in r["mimes"].items() if e == ext), "application/octet-stream")


def resumable_upload(data, mime, filename, token):
    """Meta Resumable Upload API -> header_handle used as the sample when creating a media template."""
    app_id = cfg("meta_app_id")
    if not (app_id and token):
        return None, "Meta App ID (Super Admin → Settings) and a connected number are needed for media templates."
    try:
        r = requests.post(f"{GRAPH}/{app_id}/uploads", timeout=60, params={
            "file_name": filename, "file_length": len(data), "file_type": mime, "access_token": token})
        sid = r.json().get("id")
        if not sid:
            return None, r.json().get("error", {}).get("message", "upload session failed")
        r2 = requests.post(f"{GRAPH}/{sid}", timeout=300, data=data,
                           headers={"Authorization": f"OAuth {token}", "file_offset": "0"})
        h = r2.json().get("h")
        return (h, None) if h else (None, r2.json().get("error", {}).get("message", "upload failed"))
    except Exception as e:
        return None, str(e)


def upload_media_for_number(path, pid):
    """Upload a file to a phone number's media store -> media id (valid 30 days)."""
    n = get_number(pid)
    if not n or not n["token"]:
        return None, "No connected number"
    try:
        with open(path, "rb") as fh:
            r = requests.post(f"{GRAPH}/{n['phone_number_id']}/media", timeout=300,
                              headers={"Authorization": f"Bearer {n['token']}"},
                              data={"messaging_product": "whatsapp"},
                              files={"file": (os.path.basename(path), fh, mime_of(path))})
        mid = r.json().get("id")
        return (mid, None) if mid else (None, r.json().get("error", {}).get("message", "media upload failed"))
    except Exception as e:
        return None, str(e)


def template_header_format(tpl_row):
    if not tpl_row:
        return None
    for comp in json.loads(tpl_row["components"] or "[]"):
        if comp.get("type", "").upper() == "HEADER":
            return comp.get("format", "TEXT").upper()
    return None


def build_template(form):
    """Turn the builder form into Meta's template JSON. Returns (payload, auto_replies, error)."""
    name = re.sub(r"[^a-z0-9_]", "_", form.get("name", "").strip().lower())
    body = form.get("body", "").strip()
    if not name or not body:
        return None, None, "Template name and message body are required."
    comps = []
    htype = form.get("header_type", "text").lower()
    htext = form.get("header", "").strip()
    if htype in ("image", "video", "document"):
        comps.append({"type": "HEADER", "format": htype.upper(), "example": {"header_handle": ["__MEDIA__"]}})
    elif htext:
        h = {"type": "HEADER", "format": "TEXT", "text": htext[:60]}
        if "{{1}}" in htext:
            h["example"] = {"header_text": [form.get("header_example", "").strip() or "Kumar"]}
        comps.append(h)
    nvars = len(set(re.findall(r"\{\{(\d+)\}\}", body)))
    b = {"type": "BODY", "text": body[:1024]}
    if nvars:
        ex = [x.strip() for x in form.get("body_examples", "").split(",") if x.strip()]
        ex = (ex + ["sample"] * nvars)[:nvars]
        b["example"] = {"body_text": [ex]}
    comps.append(b)
    if form.get("footer", "").strip():
        comps.append({"type": "FOOTER", "text": form["footer"].strip()[:60]})

    types, texts, values = form.getlist("btn_type"), form.getlist("btn_text"), form.getlist("btn_value")
    replies = form.getlist("btn_reply")
    quick, other, auto = [], [], {}
    for i, t in enumerate(types):
        text = (texts[i] if i < len(texts) else "").strip()[:25]
        val = (values[i] if i < len(values) else "").strip()
        rep = (replies[i] if i < len(replies) else "").strip()
        if not t or (not text and t not in ("COPY_CODE", "DND")):
            continue
        if t == "QUICK_REPLY":
            quick.append({"type": "QUICK_REPLY", "text": text})
            if rep:
                auto[text] = rep
        elif t == "DND":                                   # "Don't disturb" quick reply -> opt-out + filter
            quick.append({"type": "QUICK_REPLY", "text": text or "🚫 Don't disturb"})
            auto["__dnd__"] = text or "🚫 Don't disturb"
            auto[auto["__dnd__"]] = rep or "சரி, இனி உங்களுக்கு இந்த messages அனுப்ப மாட்டோம். 🙏"
        elif t == "PHONE_NUMBER":
            other.append({"type": "PHONE_NUMBER", "text": text, "phone_number": "+" + (normalize_phone(val) or val.lstrip("+"))})
        elif t == "WHATSAPP":
            other.append({"type": "URL", "text": text, "url": f"https://wa.me/{normalize_phone(val) or val}"})
        elif t == "URL":
            btn = {"type": "URL", "text": text, "url": val}
            if "{{1}}" in val:
                btn["example"] = [val.replace("{{1}}", "sample")]
            other.append(btn)
        elif t == "COPY_CODE":
            other.append({"type": "COPY_CODE", "example": val or "OFFER10"})
    buttons = quick + other               # Meta wants quick replies grouped together
    if len(buttons) > 10:
        return None, None, "Maximum 10 buttons."
    if sum(1 for x in other if x["type"] == "URL") > 2:
        return None, None, "Maximum 2 link buttons (URL + WhatsApp together)."
    if sum(1 for x in other if x["type"] == "PHONE_NUMBER") > 1:
        return None, None, "Only 1 call button allowed."
    if buttons:
        comps.append({"type": "BUTTONS", "buttons": buttons})
    payload = {"name": name, "language": form.get("lang", "en"),
               "category": form.get("category", "MARKETING"), "components": comps}
    return payload, auto, None


def send_text(phone, text, pid=None):
    return wa_post({"messaging_product": "whatsapp", "to": phone,
                    "type": "text", "text": {"body": text[:4096]}}, pid)


def wabas():
    """Every WhatsApp Business Account we know, with a token for it."""
    seen = {}
    for n in all_numbers():
        w = n["waba_id"]
        if w and w not in seen:
            seen[w] = {"waba_id": w, "token": n["token"], "label": n["label"]}
    return list(seen.values())


# ---------------------------------------------------------------- contact import (phone / VCF / Google)
def parse_vcf(text):
    """vCard (.vcf) export from Android / iPhone / Google Contacts -> [(name, phone, [groups])]"""
    out = []
    for card in re.split(r"(?i)BEGIN:VCARD", text)[1:]:
        card = re.sub(r"\r?\n[ \t]", "", card)          # unfold long lines
        name, phones, groups = "", [], []
        for line in card.splitlines():
            key, _, val = line.partition(":")
            k = key.split(";")[0].upper()
            if k == "FN":
                name = val.strip()
            elif k == "N" and not name:
                parts = val.split(";")
                name = " ".join(p for p in (parts[1:2] + parts[:1]) if p).strip()
            elif k.endswith("TEL"):
                phones.append(val.strip())
            elif k in ("CATEGORIES", "X-GROUP-MEMBERSHIP"):
                groups += [g.strip() for g in val.split(",") if g.strip()]
        for ph in phones:
            out.append((name, ph, groups))
    return out


def parse_google_csv(text):
    """Google Contacts export (contacts.csv) -> [(name, phone, [labels])]"""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        name = (r.get("Name") or " ".join(x for x in [r.get("First Name"), r.get("Last Name")] if x)
                or r.get("Given Name") or "").strip()
        labels = r.get("Labels") or r.get("Group Membership") or ""
        groups = [g.replace("* ", "").strip() for g in labels.split(":::")
                  if g.strip() and "myContacts" not in g and "starred" not in g.lower()]
        for k, v in r.items():
            if k and re.match(r"Phone \d+ - Value", k) and v:
                for ph in v.split(":::"):
                    out.append((name, ph.strip(), groups))
    return out


def save_contacts(items, cc, add_cc, extra_tag=""):
    """items: [(name, phone, [groups])]. Returns (added, updated, invalid)."""
    con = db()
    added = updated = invalid = 0
    for name, raw, groups in items:
        ph = normalize_phone(raw, cc, add_cc)
        if not ph:
            invalid += 1
            continue
        tags = [g for g in groups if g] + ([extra_tag] if extra_tag else [])
        row = con.execute("SELECT tags, name FROM contacts WHERE phone=?", (ph,)).fetchone()
        if row:
            merged = sorted(set(filter(None, (row["tags"] or "").split(","))) | set(tags))
            con.execute("UPDATE contacts SET tags=?, name=COALESCE(NULLIF(name,''), ?) WHERE phone=?",
                        (",".join(merged), name, ph))
            updated += 1
        else:
            con.execute("INSERT INTO contacts(phone,name,created,tags) VALUES(?,?,?,?)",
                        (ph, name, now(), ",".join(sorted(set(tags)))))
            added += 1
    con.commit()
    con.close()
    return added, updated, invalid


def all_groups():
    con = db()
    counts = {}
    for r in con.execute("SELECT tags FROM contacts WHERE opted_out=0"):
        for t in filter(None, (r["tags"] or "").split(",")):
            if t != "DND":
                counts[t] = counts.get(t, 0) + 1
    con.close()
    return sorted(counts.items())


def contacts_as_rows(group):
    con = db()
    if group:
        rows = con.execute("SELECT phone, name FROM contacts WHERE opted_out=0 AND ','||tags||',' LIKE ?",
                           (f"%,{group},%",)).fetchall()
    else:
        rows = con.execute("SELECT phone, name FROM contacts WHERE opted_out=0").fetchall()
    con.close()
    if not rows:
        raise RuntimeError("No contacts in that group yet.")
    return [{"phone": "+" + r["phone"], "name": r["name"] or ""} for r in rows]


# ---------------------------------------------------------------- campaign worker
def run_campaign(cid):
    con = db()
    camp = con.execute("SELECT * FROM campaigns WHERE id=?", (cid,)).fetchone()
    con.execute("UPDATE campaigns SET status='sending' WHERE id=?", (cid,))
    con.commit()
    pending = con.execute("SELECT * FROM sends WHERE campaign_id=? AND status='queued'", (cid,)).fetchall()
    media = None
    tpl = get_template(camp["template"], camp["lang"])
    fmt = template_header_format(tpl)
    if fmt in ("IMAGE", "VIDEO", "DOCUMENT") and pending:
        mid = camp["media_id"]
        path = camp["media_path"] or (tpl["media_path"] if tpl else None)
        if not mid:
            if not path or not os.path.exists(path):
                con.execute("UPDATE campaigns SET status='paused' WHERE id=?", (cid,))
                con.execute("UPDATE sends SET status='failed', error='Template media file missing — re-upload in the campaign' "
                            "WHERE campaign_id=? AND status='queued'", (cid,))
                con.commit()
                con.close()
                return
            mid, err = upload_media_for_number(path, camp["number_id"])
            if not mid:
                con.execute("UPDATE campaigns SET status='paused' WHERE id=?", (cid,))
                con.commit()
                con.close()
                print("media upload failed:", err)
                return
            con.execute("UPDATE campaigns SET media_id=? WHERE id=?", (mid, cid))
            con.commit()
        media = {"kind": fmt.lower(), "id": mid,
                 "filename": (tpl["media_name"] if tpl and not camp["media_path"] else os.path.basename(path or "")) or None}
    for s in pending:
        if con.execute("SELECT status FROM campaigns WHERE id=?", (cid,)).fetchone()["status"] in ("paused", "cancelled"):
            break
        dnd = con.execute("SELECT opted_out FROM contacts WHERE phone=?", (s["phone"],)).fetchone()
        if dnd and dnd["opted_out"]:                       # pressed "Don't disturb" / STOP after queueing
            con.execute("UPDATE sends SET status='skipped', error='Do not disturb', updated=? WHERE id=?", (now(), s["id"]))
            con.commit()
            continue
        if not account_active(TENANT.get()):
            con.execute("UPDATE campaigns SET status='paused' WHERE id=?", (cid,))
            con.commit()
            break
        ok, res = send_template(s["phone"], camp["template"], camp["lang"], json.loads(s["params"]), cid,
                                camp["number_id"], media)
        if ok:
            con.execute("UPDATE sends SET status='sent', wamid=?, updated=? WHERE id=?", (res, now(), s["id"]))
            con.execute("UPDATE campaigns SET sent=sent+1 WHERE id=?", (cid,))
        else:
            con.execute("UPDATE sends SET status='failed', error=?, updated=? WHERE id=?", (res, now(), s["id"]))
            con.execute("UPDATE campaigns SET failed=failed+1 WHERE id=?", (cid,))
        con.commit()
        time.sleep(SEND_DELAY)
    st = con.execute("SELECT status FROM campaigns WHERE id=?", (cid,)).fetchone()["status"]
    if st not in ("paused", "cancelled"):
        con.execute("UPDATE campaigns SET status='done' WHERE id=?", (cid,))
    con.commit()
    con.close()


# ---------------------------------------------------------------- AI chatbot
def history(phone, limit=12):
    con = db()
    rows = con.execute("SELECT direction, body FROM messages WHERE phone=? ORDER BY id DESC LIMIT ?",
                       (phone, limit)).fetchall()
    con.close()
    msgs = []
    for r in reversed(rows):
        role = "user" if r["direction"] == "in" else "assistant"
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += "\n" + r["body"]
        else:
            msgs.append({"role": role, "content": r["body"]})
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    return msgs


def ai_reply(phone):
    system = setting("bot_prompt")
    if setting("brand_name"):
        system = f"You are the official WhatsApp assistant of {setting('brand_name')}. Always speak as {setting('brand_name')}.\n\n" + system
    msgs = history(phone)
    if not msgs:
        return None
    try:
        if AI_PROVIDER == "anthropic" and ANTHROPIC_KEY:
            r = requests.post("https://api.anthropic.com/v1/messages", timeout=60, headers={
                "x-api-key": ANTHROPIC_KEY, "anthropic-version": "2023-06-01",
                "content-type": "application/json"},
                json={"model": ANTHROPIC_MODEL, "max_tokens": 400, "system": system, "messages": msgs})
            return "".join(b.get("text", "") for b in r.json().get("content", [])).strip() or None
        if AI_PROVIDER == "openai" and OPENAI_KEY:
            r = requests.post("https://api.openai.com/v1/chat/completions", timeout=60,
                              headers={"Authorization": f"Bearer {OPENAI_KEY}"},
                              json={"model": OPENAI_MODEL, "max_tokens": 400,
                                    "messages": [{"role": "system", "content": system}] + msgs})
            return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print("AI error:", e)
    return None


def record_button(con, phone, text, payload, context_id):
    """Save which button a customer pressed; return the auto-reply set for it, if any."""
    row = None
    if context_id:
        row = con.execute("SELECT * FROM sends WHERE wamid=?", (context_id,)).fetchone()
    if not row and payload and payload.startswith("c"):
        cid = payload[1:].split("|")[0]
        if cid.isdigit():
            row = con.execute("SELECT * FROM sends WHERE campaign_id=? AND phone=? ORDER BY id DESC",
                              (int(cid), phone)).fetchone()
    if not row:
        return None, False
    con.execute("UPDATE sends SET button_reply=?, updated=? WHERE id=?", (text, now(), row["id"]))
    con.commit()
    camp = con.execute("SELECT template, lang FROM campaigns WHERE id=?", (row["campaign_id"],)).fetchone()
    tpl = get_template(camp["template"], camp["lang"]) if camp else None
    if tpl:
        autos = json.loads(tpl["auto_replies"] or "{}")
        return autos.get(text), autos.get("__dnd__") == text
    return None, False


def set_dnd(con, phone, on=True):
    row = con.execute("SELECT tags FROM contacts WHERE phone=?", (phone,)).fetchone()
    tags = set(filter(None, ((row["tags"] if row else "") or "").split(",")))
    (tags.add if on else tags.discard)("DND")
    con.execute("UPDATE contacts SET opted_out=?, dnd_at=?, tags=? WHERE phone=?",
                (1 if on else 0, now() if on else None, ",".join(sorted(tags)), phone))
    con.commit()


def handle_incoming(phone, name, text, payload=None, context_id=None, via=None):
    con = db()
    con.execute("INSERT OR IGNORE INTO contacts(phone,name,created) VALUES(?,?,?)", (phone, name, now()))
    con.execute("INSERT INTO messages(phone,direction,body,ts,via) VALUES(?,?,?,?,?)",
                (phone, "in", ("🔘 " + text) if payload else text, now(), via))
    con.commit()
    contact = con.execute("SELECT * FROM contacts WHERE phone=?", (phone,)).fetchone()
    button_auto, is_dnd = record_button(con, phone, text, payload, context_id) if payload else (None, False)
    if is_dnd:
        set_dnd(con, phone, True)                        # filtered out of every future campaign

    if button_auto:
        reply = button_auto
    elif text.strip().lower() in OPT_OUT_WORDS:
        set_dnd(con, phone, True)
        reply = "You have been unsubscribed. இனி செய்திகள் அனுப்பப்படாது. Reply START to subscribe again."
    elif text.strip().lower() == JOIN_WORD:
        tags = (set(filter(None, (contact["tags"] or "").split(","))) | {"Joined"}) - {"DND"}
        con.execute("UPDATE contacts SET opted_out=0, dnd_at=NULL, tags=? WHERE phone=?", (",".join(sorted(tags)), phone))
        con.commit()
        reply = (f"நன்றி! நீங்கள் {setting('brand_name') or 'எங்கள்'} WhatsApp updates-க்கு சேர்ந்துவிட்டீர்கள். "
                 "Reply STOP to unsubscribe anytime.")
    elif text.strip().lower() == "start":
        set_dnd(con, phone, False)
        reply = "Subscribed again. நன்றி!"
    elif setting("bot_enabled") == "1" and not contact["bot_paused"] and account_active(TENANT.get()):
        reply = ai_reply(phone)
    else:
        reply = None
    con.close()

    if reply:
        ok, _ = send_text(phone, reply, via)          # answer from the number they wrote to
        if ok:
            c = db()
            c.execute("INSERT INTO messages(phone,direction,body,ts,via) VALUES(?,?,?,?,?)",
                      (phone, "out", reply, now(), via))
            c.commit()
            c.close()


# ---------------------------------------------------------------- coexistence webhooks
def _msg_text(m):
    t = m.get("type")
    if t == "text":
        return (m.get("text") or {}).get("body", "")
    return f"[{t}]"


def coex_event(field, v, via):
    """Messages the business sends from the phone app, old chat history, contacts sync."""
    con = db()
    try:
        if field == "smb_message_echoes":
            for m in v.get("message_echoes", []):
                to = m.get("to")
                if to:
                    con.execute("INSERT INTO messages(phone,direction,body,ts,via) VALUES(?,?,?,?,?)",
                                (to, "out", "📱 " + _msg_text(m), now(), via))
        elif field == "history":
            biz = re.sub(r"\D", "", (v.get("metadata") or {}).get("display_phone_number", ""))
            for h in v.get("history", []):
                for th in h.get("threads", []):
                    cust = th.get("id")
                    for m in th.get("messages", []):
                        frm = m.get("from")
                        out = bool(biz) and frm == biz
                        ts = datetime.fromtimestamp(int(m.get("timestamp", 0)), APP_TZ).strftime("%Y-%m-%d %H:%M:%S") \
                            if m.get("timestamp") else now()
                        con.execute("INSERT OR IGNORE INTO contacts(phone,name,created) VALUES(?,?,?)", (cust, "", now()))
                        con.execute("INSERT INTO messages(phone,direction,body,ts,via) VALUES(?,?,?,?,?)",
                                    (cust, "out" if out else "in", _msg_text(m), ts, via))
        elif field == "smb_app_state_sync":
            for c in v.get("state_sync", []):
                ct = c.get("contact") or {}
                ph = normalize_phone(ct.get("phone_number", ""), add_cc=False)
                if ph and c.get("action", "add") != "remove":
                    con.execute("INSERT OR IGNORE INTO contacts(phone,name,created,tags) VALUES(?,?,?,?)",
                                (ph, ct.get("full_name") or ct.get("first_name") or "", now(), "Business app"))
        elif field == "account_update" and v.get("event") == "PARTNER_REMOVED":
            pid = (v.get("phone_number") or via or "")
            con.execute("UPDATE numbers SET quality='DISCONNECTED' WHERE phone_number_id=? OR display_number=?",
                        (pid, re.sub(r"\D", "", str(pid))))
        con.commit()
    except Exception as e:
        print("coex webhook error:", e)
    finally:
        con.close()


# ---------------------------------------------------------------- webhook
@app.get("/webhook")
def verify():
    if request.args.get("hub.mode") == "subscribe" and request.args.get("hub.verify_token") == WA_VERIFY_TOKEN:
        return request.args.get("hub.challenge", ""), 200
    return "forbidden", 403


@app.post("/webhook")
def webhook():
    data = request.get_json(silent=True) or {}
    for entry in data.get("entry", []):
        for ch in entry.get("changes", []):
            v = ch.get("value", {})
            via = (v.get("metadata") or {}).get("phone_number_id")
            field = ch.get("field", "messages")
            acc = account_for_number(via)
            if acc is None:
                continue                                  # number not connected to any account
            TENANT.set(acc)
            if field in ("smb_message_echoes", "history", "account_update", "smb_app_state_sync"):
                coex_event(field, v, via)
                continue
            names = {c["wa_id"]: c.get("profile", {}).get("name", "") for c in v.get("contacts", [])}
            for m in v.get("messages", []):
                phone = m.get("from")
                payload, ctx = None, (m.get("context") or {}).get("id")
                if m.get("type") == "text":
                    text = m["text"]["body"]
                elif m.get("type") == "button":            # quick-reply button on a template
                    text = m["button"].get("text", "")
                    payload = m["button"].get("payload") or text
                elif m.get("type") == "interactive":
                    i = m["interactive"]
                    rep = i.get("button_reply") or i.get("list_reply") or {}
                    text, payload = rep.get("title", ""), rep.get("id") or rep.get("title", "")
                else:
                    text = f"[{m.get('type')} received]"
                spawn(handle_incoming, phone, names.get(phone, ""), text, payload, ctx, via, acc=acc)
            for s in v.get("statuses", []):
                con = db()
                err = (s.get("errors") or [{}])[0].get("title")
                con.execute("UPDATE sends SET status=?, error=COALESCE(?, error), updated=? WHERE wamid=?",
                            (s.get("status"), err, now(), s.get("id")))
                con.commit()
                con.close()
    return "ok", 200


# ---------------------------------------------------------------- dashboard
@app.get("/")
def home():
    if not all_numbers():          # step 1 first: nothing can be sent before a number is connected
        return redirect(url_for("numbers_page"))
    con = db()
    stats = {
        "contacts": con.execute("SELECT COUNT(*) FROM contacts").fetchone()[0],
        "opted_out": con.execute("SELECT COUNT(*) FROM contacts WHERE opted_out=1").fetchone()[0],
        "sent": con.execute("SELECT COUNT(*) FROM sends WHERE status IN ('sent','delivered','read')").fetchone()[0],
        "read": con.execute("SELECT COUNT(*) FROM sends WHERE status='read'").fetchone()[0],
        "failed": con.execute("SELECT COUNT(*) FROM sends WHERE status='failed'").fetchone()[0],
    }
    camps = con.execute("SELECT * FROM campaigns ORDER BY id DESC LIMIT 20").fetchall()
    tpls = con.execute("SELECT * FROM templates ORDER BY updated DESC").fetchall()
    con.close()
    configured = bool(all_numbers())
    return render_template("index.html", page="home", stats=stats, camps=camps, configured=configured,
                           tpls=tpls, tpl_fmt={f"{t['name']}|{t['lang']}": template_header_format(t) or "" for t in tpls},
                           numbers=all_numbers(), groups=all_groups(), codes=COUNTRY_CODES, default_cc=DEFAULT_COUNTRY_CODE, ai=AI_PROVIDER if (ANTHROPIC_KEY or OPENAI_KEY) else "none")


@app.post("/campaign")
def create_campaign():
    f = request.files.get("file")
    template = request.form.get("template", "").strip()
    lang = request.form.get("lang", "en").strip() or "en"
    name = request.form.get("name", "").strip() or f"Campaign {now()}"
    var_cols = [c.strip() for c in request.form.get("var_cols", "").split(",") if c.strip()]
    header_col = request.form.get("header_col", "").strip()
    url_col = request.form.get("url_col", "").strip()
    code_col = request.form.get("code_col", "").strip()
    add_cc = request.form.get("add_cc") == "1"
    cc = re.sub(r"\D", "", request.form.get("cc", DEFAULT_COUNTRY_CODE)) or DEFAULT_COUNTRY_CODE
    if "|" in template:                       # dropdown value "name|lang"
        template, lang = template.split("|", 1)
    group = request.form.get("group", "").strip()
    number_id = request.form.get("number_id", "").strip() or (get_number() or {}).get("phone_number_id")
    if not template or (request.form.get("audience") != "group" and not (f and f.filename)):
        flash("Choose a template and an Excel file (or a saved contact group).")
        return redirect(url_for("home"))
    try:
        if request.form.get("audience") == "group":
            rows = contacts_as_rows(group)
            add_cc = False                          # saved contacts already include country code
        else:
            rows = read_sheet(f)
    except Exception as e:
        flash(str(e))
        return redirect(url_for("home"))
    if not rows:
        flash("No rows found in file.")
        return redirect(url_for("home"))

    headers = list(rows[0].keys())
    pcol = find_col(headers, "phone", "mobile", "number", "whatsapp", "phone number", "mobile number")
    ncol = find_col(headers, "name", "customer", "customer name")
    if not pcol:
        flash(f"No phone column found. Columns seen: {', '.join(headers)}. Name one 'phone'.")
        return redirect(url_for("home"))
    missing = [c for c in var_cols + [header_col, url_col, code_col] if c and c not in headers]
    if missing:
        flash(f"Variable columns not found: {', '.join(missing)}")
        return redirect(url_for("home"))

    con = db()
    opted = {r[0] for r in con.execute("SELECT phone FROM contacts WHERE opted_out=1")}
    seen, queue, skipped, cc_added = set(), [], 0, 0
    for r in rows:
        raw_ph = fmt_cell(r.get(pcol, ""))
        ph = normalize_phone(raw_ph, cc, add_cc)
        if not ph or ph in seen or ph in opted:
            skipped += 1
            continue
        if ph != re.sub(r"\D", "", raw_ph).lstrip("0"):
            cc_added += 1
        seen.add(ph)
        params = {"body": [fmt_cell(r.get(c, "")) or "-" for c in var_cols]}
        if header_col:
            params["header"] = [fmt_cell(r.get(header_col, "")) or "-"]
        if url_col:
            params["url"] = fmt_cell(r.get(url_col, ""))
        if code_col:
            params["code"] = fmt_cell(r.get(code_col, ""))
        nm = fmt_cell(r.get(ncol, "")) if ncol else ""
        con.execute("INSERT OR IGNORE INTO contacts(phone,name,created) VALUES(?,?,?)", (ph, nm, now()))
        queue.append((ph, json.dumps(params)))

    sched = ""
    if request.form.get("when") == "later":
        raw = request.form.get("schedule_at", "").strip()          # "YYYY-MM-DDTHH:MM"
        try:
            sched = datetime.strptime(raw, "%Y-%m-%dT%H:%M").strftime("%Y-%m-%d %H:%M:00")
        except ValueError:
            con.close()
            flash("Please choose a valid schedule date and time.")
            return redirect(url_for("home"))
        if sched <= now():
            con.close()
            flash("Schedule time is in the past. Choose a future date and time.")
            return redirect(url_for("home"))

    camp_media = None
    fmt = template_header_format(get_template(template, lang))
    mf = request.files.get("campaign_media")
    if fmt in ("IMAGE", "VIDEO", "DOCUMENT") and mf and mf.filename:
        data, mime, err = check_media(fmt, mf)
        if err:
            con.close()
            flash(err)
            return redirect(url_for("home"))
        camp_media = save_media(data, mime, "campaign")
    cur = con.execute("INSERT INTO campaigns(name,template,lang,status,total,created,scheduled_at,number_id,media_path) "
                      "VALUES(?,?,?,?,?,?,?,?,?)",
                      (name, template, lang, "scheduled" if sched else "queued", len(queue), now(), sched or None,
                       number_id, camp_media))
    cid = cur.lastrowid
    con.executemany("INSERT INTO sends(campaign_id,phone,params,status,updated) VALUES(?,?,?,'queued',?)",
                    [(cid, p, pr, now()) for p, pr in queue])
    con.commit()
    con.close()
    info = f"{len(queue)} numbers queued, {skipped} skipped (invalid / duplicate / opted-out)."
    if add_cc and cc_added:
        info += f" +{cc} added to {cc_added} numbers."
    if sched:
        flash(f"Campaign scheduled for {pretty_time(sched)} ({APP_TZ_NAME}). {info} "
              "Keep the app running — it sends automatically at that time.")
    else:
        spawn(run_campaign, cid)
        flash(f"Campaign started: {info}")
    return redirect(url_for("campaign", cid=cid))


@app.get("/campaign/<int:cid>")
def campaign(cid):
    con = db()
    camp = con.execute("SELECT * FROM campaigns WHERE id=?", (cid,)).fetchone()
    sends = con.execute("SELECT * FROM sends WHERE campaign_id=? ORDER BY id", (cid,)).fetchall()
    votes = con.execute("""SELECT button_reply, COUNT(*) n FROM sends WHERE campaign_id=?
        AND button_reply IS NOT NULL GROUP BY button_reply ORDER BY n DESC""", (cid,)).fetchall()
    con.close()
    btns = [b.get("text") for b in template_buttons(get_template(camp["template"], camp["lang"]))
            if b.get("type") == "QUICK_REPLY"]
    counts = {v["button_reply"]: v["n"] for v in votes}
    results = [(b, counts.pop(b, 0)) for b in btns] + list(counts.items())
    answered = sum(n for _, n in results)
    tpl = get_template(camp["template"], camp["lang"])
    rate = msetting("rate_" + ((tpl["category"] or "marketing").lower() if tpl else "marketing"))
    try:
        cost = round(float(rate) * (camp["sent"] or camp["total"] or 0), 2) if rate else None
    except ValueError:
        cost = None
    return render_template("index.html", page="campaign", camp=camp, sends=sends, results=results,
                           answered=answered, cost=cost, rate=rate, media_fmt=template_header_format(tpl))


# ---------------------------------------------------------------- templates (buttons / polls)
@app.get("/templates")
def templates_page():
    con = db()
    tpls = con.execute("SELECT * FROM templates ORDER BY updated DESC").fetchall()
    con.close()
    parsed = [dict(t, comps=json.loads(t["components"] or "[]"),
                   autos=json.loads(t["auto_replies"] or "{}")) for t in tpls]
    return render_template("index.html", page="templates", tpls=parsed, waba=bool(wabas()), wabas=wabas())


@app.post("/templates")
def create_template():
    payload, auto, err = build_template(request.form)
    if err:
        flash(err)
        return redirect(url_for("templates_page"))
    ws = wabas()
    w = next((x for x in ws if x["waba_id"] == request.form.get("waba_id")), ws[0] if ws else None)
    media_path = media_type = media_name = None
    hdr = next((c for c in payload["components"] if c["type"] == "HEADER" and c.get("format") != "TEXT"), None)
    if hdr:
        media_type = hdr["format"]
        f = request.files.get("header_media")
        if not f or not f.filename:
            flash(f"{media_type.title()} header: please choose the file.")
            return redirect(url_for("templates_page"))
        data, mime, err = check_media(media_type, f)
        if err:
            flash(err)
            return redirect(url_for("templates_page"))
        media_path, media_name = save_media(data, mime, payload["name"]), os.path.basename(f.filename)[:120]
        handle, err = resumable_upload(data, mime, media_name, w["token"] if w else None)
        if not handle:
            hdr["example"]["header_handle"] = ["pending"]
            ok, res = False, {"error": {"message": f"Media upload to Meta failed: {err}"}}
        else:
            hdr["example"]["header_handle"] = [handle]
    if hdr and hdr["example"]["header_handle"] == ["pending"]:
        pass
    elif w:
        ok, res = graph("POST", f"{w['waba_id']}/message_templates", token=w["token"], json=payload)
    else:
        ok, res = False, {"error": {"message": "No WhatsApp Business Account connected (Numbers page)."}}
    status = res.get("status", "PENDING") if ok else "NOT SUBMITTED"
    con = db()
    con.execute("INSERT OR REPLACE INTO templates(name,lang,category,status,components,auto_replies,updated,waba_id,"
                "media_path,media_type,media_name) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (payload["name"], payload["language"], payload["category"], status,
                 json.dumps(payload["components"]), json.dumps(auto), now(), w["waba_id"] if w else None,
                 media_path, media_type, media_name))
    con.commit()
    con.close()
    flash(f"Template '{payload['name']}' sent to Meta for approval ({status})." if ok else
          f"Saved locally, but Meta rejected it: {res.get('error', {}).get('message', res)}")
    return redirect(url_for("templates_page"))


@app.post("/templates/sync")
def sync_templates():
    total, errors = 0, []
    for w in wabas():
        ok, res = graph("GET", f"{w['waba_id']}/message_templates", token=w["token"],
                        params={"fields": "name,language,category,status,components", "limit": 200})
        if not ok:
            errors.append(res.get("error", {}).get("message", str(res)))
            continue
        con = db()
        for t in res.get("data", []):
            old = con.execute("SELECT auto_replies FROM templates WHERE name=? AND lang=?",
                              (t["name"], t["language"])).fetchone()
            con.execute("""INSERT INTO templates(name,lang,category,status,components,auto_replies,updated,waba_id)
                           VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(name,lang) DO UPDATE SET category=excluded.category,
                           status=excluded.status, components=excluded.components, updated=excluded.updated,
                           waba_id=excluded.waba_id""",
                        (t["name"], t["language"], t.get("category", ""), t.get("status", ""),
                         json.dumps(t.get("components", [])), old["auto_replies"] if old else "{}", now(), w["waba_id"]))
            total += 1
        con.commit()
        con.close()
    flash(f"Synced {total} templates from Meta." + (f" Errors: {'; '.join(errors)}" if errors else ""))
    return redirect(url_for("templates_page"))


@app.post("/templates/<name>/<lang>/autoreply")
def save_autoreply(name, lang):
    autos = {k[6:]: v.strip() for k, v in request.form.items() if k.startswith("reply_") and v.strip()}
    con = db()
    con.execute("UPDATE templates SET auto_replies=? WHERE name=? AND lang=?", (json.dumps(autos), name, lang))
    con.commit()
    con.close()
    flash("Button auto-replies saved.")
    return redirect(url_for("templates_page"))


@app.post("/campaign/<int:cid>/<action>")
def campaign_action(cid, action):
    con = db()
    if action == "pause":
        con.execute("UPDATE campaigns SET status='paused' WHERE id=?", (cid,))
        con.commit()
    elif action == "resume":
        con.execute("UPDATE campaigns SET status='queued' WHERE id=?", (cid,))
        con.commit()
        spawn(run_campaign, cid)
    elif action == "sendnow":
        con.execute("UPDATE campaigns SET status='queued', scheduled_at=NULL WHERE id=? AND status='scheduled'", (cid,))
        con.commit()
        spawn(run_campaign, cid)
    elif action == "cancel":
        con.execute("UPDATE campaigns SET status='cancelled' WHERE id=? AND status IN ('scheduled','paused','queued','sending')", (cid,))
        con.commit()
    elif action == "reschedule":
        try:
            s = datetime.strptime(request.form.get("schedule_at", ""), "%Y-%m-%dT%H:%M").strftime("%Y-%m-%d %H:%M:00")
            if s > now():
                con.execute("UPDATE campaigns SET status='scheduled', scheduled_at=? WHERE id=? "
                            "AND status IN ('scheduled','cancelled','paused')", (s, cid))
                con.commit()
                flash(f"Rescheduled to {pretty_time(s)}.")
            else:
                flash("Choose a future time.")
        except ValueError:
            flash("Choose a valid date and time.")
    elif action == "retry":
        n = con.execute("UPDATE sends SET status='queued', error=NULL WHERE campaign_id=? AND status='failed'",
                        (cid,)).rowcount
        con.execute("UPDATE campaigns SET failed=MAX(failed-?,0), total=total WHERE id=?", (n, cid))
        con.commit()
        spawn(run_campaign, cid)
    con.close()
    return redirect(url_for("campaign", cid=cid))


@app.get("/api/campaign/<int:cid>")
def campaign_json(cid):
    con = db()
    c = dict(con.execute("SELECT * FROM campaigns WHERE id=?", (cid,)).fetchone())
    c["breakdown"] = {r[0]: r[1] for r in con.execute(
        "SELECT status, COUNT(*) FROM sends WHERE campaign_id=? GROUP BY status", (cid,))}
    con.close()
    return jsonify(c)


@app.get("/chats")
def chats():
    con = db()
    convs = con.execute("""SELECT m.phone, c.name, c.bot_paused, m.body last_body, m.ts
        FROM messages m LEFT JOIN contacts c ON c.phone=m.phone
        WHERE m.id IN (SELECT MAX(id) FROM messages WHERE phone!='TEST' GROUP BY phone)
        ORDER BY m.id DESC LIMIT 100""").fetchall()
    phone = request.args.get("phone")
    thread, contact = [], None
    if phone:
        thread = con.execute("SELECT * FROM messages WHERE phone=? ORDER BY id", (phone,)).fetchall()
        contact = con.execute("SELECT * FROM contacts WHERE phone=?", (phone,)).fetchone()
    con.close()
    return render_template("index.html", page="chats", convs=convs, thread=thread, phone=phone, contact=contact)


@app.post("/chats/<phone>/reply")
def manual_reply(phone):
    text = request.form.get("text", "").strip()
    if text:
        con = db()
        last = con.execute("SELECT via FROM messages WHERE phone=? AND via IS NOT NULL ORDER BY id DESC LIMIT 1",
                           (phone,)).fetchone()
        con.close()
        via = request.form.get("via") or (last["via"] if last else None)
        ok, res = send_text(phone, text, via)
        if ok:
            con = db()
            con.execute("INSERT INTO messages(phone,direction,body,ts,via) VALUES(?,?,?,?,?)",
                        (phone, "out", text, now(), via))
            con.commit()
            con.close()
        else:
            flash(f"Send failed: {res} (free text only works within 24h of the customer's last message)")
    return redirect(url_for("chats", phone=phone))


@app.post("/chats/<phone>/toggle-bot")
def toggle_bot(phone):
    con = db()
    con.execute("UPDATE contacts SET bot_paused=1-bot_paused WHERE phone=?", (phone,))
    con.commit()
    con.close()
    return redirect(url_for("chats", phone=phone))


@app.route("/bot", methods=["GET", "POST"])
def bot():
    con = db()
    if request.method == "POST":
        con.execute("UPDATE settings SET value=? WHERE key='bot_prompt'", (request.form.get("bot_prompt", ""),))
        con.execute("UPDATE settings SET value=? WHERE key='bot_enabled'",
                    ("1" if request.form.get("bot_enabled") else "0",))
        con.execute("INSERT OR REPLACE INTO settings VALUES('bot_saved','1')")
        con.commit()
        flash("Bot settings saved.")
    s = {r["key"]: r["value"] for r in con.execute("SELECT * FROM settings")}
    con.close()
    return render_template("index.html", page="bot", s=s, ai=AI_PROVIDER)


@app.post("/bot/test")
def bot_test():
    msg = request.form.get("msg", "")
    phone = "TEST"
    con = db()
    con.execute("DELETE FROM messages WHERE phone=?", (phone,))
    con.execute("INSERT INTO messages(phone,direction,body,ts) VALUES(?,?,?,?)", (phone, "in", msg, now()))
    con.commit()
    con.close()
    reply = ai_reply(phone) or "(No reply — check AI_PROVIDER and API key in .env)"
    con = db()
    con.execute("DELETE FROM messages WHERE phone=?", (phone,))
    con.commit()
    con.close()
    return jsonify({"reply": reply})


@app.get("/contacts")
def contacts():
    group = request.args.get("group", "")
    con = db()
    dnd_count = con.execute("SELECT COUNT(*) FROM contacts WHERE opted_out=1").fetchone()[0]
    if group == "__dnd__":
        rows = con.execute("SELECT * FROM contacts WHERE opted_out=1 ORDER BY dnd_at DESC LIMIT 2000").fetchall()
    elif group:
        rows = con.execute("SELECT * FROM contacts WHERE ','||tags||',' LIKE ? ORDER BY created DESC LIMIT 2000",
                           (f"%,{group},%",)).fetchall()
    else:
        rows = con.execute("SELECT * FROM contacts ORDER BY created DESC LIMIT 2000").fetchall()
    con.close()
    join_link = f"https://wa.me/{WA_DISPLAY_NUMBER}?text={JOIN_WORD.upper()}" if WA_DISPLAY_NUMBER else ""
    return render_template("index.html", page="contacts", rows=rows, groups=all_groups(), group=group, dnd_count=dnd_count,
                           codes=COUNTRY_CODES, default_cc=DEFAULT_COUNTRY_CODE,
                           join_link=join_link, join_word=JOIN_WORD.upper())


@app.post("/contacts/import")
def import_contacts():
    f = request.files.get("file")
    cc = re.sub(r"\D", "", request.form.get("cc", DEFAULT_COUNTRY_CODE)) or DEFAULT_COUNTRY_CODE
    add_cc = request.form.get("add_cc") == "1"
    tag = re.sub(r"[,]", " ", request.form.get("tag", "")).strip()
    if not f or not f.filename:
        flash("Choose a .vcf, Google Contacts .csv or Excel file.")
        return redirect(url_for("contacts"))
    fn = f.filename.lower()
    try:
        if fn.endswith(".vcf"):
            items = parse_vcf(f.read().decode("utf-8", errors="ignore"))
        elif fn.endswith(".csv"):
            text = f.read().decode("utf-8-sig", errors="ignore")
            if "Phone 1 - Value" in text.split("\n", 1)[0]:
                items = parse_google_csv(text)
            else:
                rows = list(csv.DictReader(io.StringIO(text)))
                items = sheet_items(rows)
        else:
            items = sheet_items(read_sheet(f))
    except Exception as e:
        flash(f"Could not read file: {e}")
        return redirect(url_for("contacts"))
    a, u, bad = save_contacts(items, cc, add_cc, tag)
    flash(f"Imported: {a} new, {u} already saved (updated), {bad} invalid numbers skipped.")
    return redirect(url_for("contacts", group=tag) if tag else url_for("contacts"))


def sheet_items(rows):
    if not rows:
        return []
    hs = list(rows[0].keys())
    pcol = find_col(hs, "phone", "mobile", "number", "whatsapp", "phone number", "mobile number")
    ncol = find_col(hs, "name", "customer", "customer name")
    gcol = find_col(hs, "group", "groups", "tag", "tags", "label")
    if not pcol:
        raise RuntimeError("No phone column found")
    return [(fmt_cell(r.get(ncol, "")) if ncol else "", fmt_cell(r.get(pcol, "")),
             [g.strip() for g in fmt_cell(r.get(gcol, "")).split(",") if g.strip()] if gcol else [])
            for r in rows]


@app.post("/contacts/import-json")
def import_contacts_json():
    """From the phone's contact picker (Android Chrome)."""
    data = request.get_json(silent=True) or {}
    items = []
    for c in data.get("contacts", [])[:5000]:
        name = (c.get("name") or [""])[0] if isinstance(c.get("name"), list) else (c.get("name") or "")
        for ph in c.get("tel") or []:
            items.append((name, ph, []))
    a, u, bad = save_contacts(items, data.get("cc", DEFAULT_COUNTRY_CODE), True, (data.get("tag") or "").strip())
    return jsonify({"added": a, "updated": u, "invalid": bad})


@app.post("/contacts/tag")
def tag_contacts():
    phones = request.form.getlist("phone")
    tag = re.sub(r"[,]", " ", request.form.get("tag", "")).strip()
    action = request.form.get("action", "add")
    con = db()
    for ph in phones:
        row = con.execute("SELECT tags FROM contacts WHERE phone=?", (ph,)).fetchone()
        if not row:
            continue
        tags = set(filter(None, (row["tags"] or "").split(",")))
        if action == "delete":
            con.execute("DELETE FROM contacts WHERE phone=?", (ph,))
            continue
        if action in ("dnd", "allow"):
            set_dnd(con, ph, action == "dnd")
            continue
        if tag:
            (tags.add if action == "add" else tags.discard)(tag)
        con.execute("UPDATE contacts SET tags=? WHERE phone=?", (",".join(sorted(tags)), ph))
    con.commit()
    con.close()
    flash(f"{len(phones)} contacts updated.")
    return redirect(url_for("contacts"))



# ---------------------------------------------------------------- chat attachments (photo, video, audio, document)
@app.post("/chats/<phone>/media")
def chat_media(phone):
    f = request.files.get("file")
    caption = request.form.get("caption", "").strip()[:1000]
    if not f or not f.filename:
        flash("Choose a file to send.")
        return redirect(url_for("chats", phone=phone))
    mime = (f.mimetype or "").split(";")[0].lower()
    name = f.filename.lower()
    kind = next((k for k, r in MEDIA_RULES.items()
                 if mime in r["mimes"] or any(name.endswith(e) for e in r["mimes"].values())), None)
    if not kind:
        flash("This file type can't be sent on WhatsApp.")
        return redirect(url_for("chats", phone=phone))
    data, mime, err = check_media(kind, f)
    if err:
        flash(err)
        return redirect(url_for("chats", phone=phone))
    path = save_media(data, mime, "chat")
    con = db()
    last = con.execute("SELECT via FROM messages WHERE phone=? AND via IS NOT NULL ORDER BY id DESC LIMIT 1", (phone,)).fetchone()
    con.close()
    via = last["via"] if last else None
    mid, err = upload_media_for_number(path, via)
    if not mid:
        flash(f"Upload failed: {err}")
        return redirect(url_for("chats", phone=phone))
    k = kind.lower()
    obj = {"id": mid}
    if caption and k in ("image", "video", "document"):
        obj["caption"] = caption
    if k == "document":
        obj["filename"] = os.path.basename(f.filename)[:120]
    ok, res = wa_post({"messaging_product": "whatsapp", "to": phone, "type": k, k: obj}, via)
    if ok:
        icon = {"image": "🖼️", "video": "🎬", "audio": "🎵", "document": "📄"}[k]
        con = db()
        con.execute("INSERT INTO messages(phone,direction,body,ts,via) VALUES(?,?,?,?,?)",
                    (phone, "out", f"{icon} {os.path.basename(f.filename)}" + (f" — {caption}" if caption else ""), now(), via))
        con.commit()
        con.close()
    else:
        flash(f"Send failed: {res} (photos / audio in chat work within 24h of the customer's last message)")
    return redirect(url_for("chats", phone=phone))


# ---------------------------------------------------------------- easy setup wizard
STARTERS = {
    "welcome": {"name": "welcome_offer", "category": "MARKETING", "lang": "ta",
                "body": "வணக்கம் {{1}}! 🙏 {{2}}-ல உங்களுக்காக ஒரு சிறப்பு சலுகை காத்திருக்கு. மேலும் விவரங்களுக்கு கீழே உள்ள button-ஐ அழுத்துங்க.",
                "examples": "Kumar, Sri Balaji Store"},
    "reminder": {"name": "appointment_reminder", "category": "UTILITY", "lang": "ta",
                 "body": "வணக்கம் {{1}}, உங்கள் appointment {{2}} அன்று உறுதி செய்யப்பட்டுள்ளது. மாற்றம் வேண்டுமெனில் reply பண்ணுங்க.",
                 "examples": "Kumar, 15 Dec 10:30 AM"},
    "festival": {"name": "festival_greetings", "category": "MARKETING", "lang": "ta",
                 "body": "{{1}}, உங்களுக்கும் உங்கள் குடும்பத்தினருக்கும் இனிய பண்டிகை வாழ்த்துகள்! 🎉 — {{2}}",
                 "examples": "Kumar, Sri Balaji Store"},
}


def submit_template(payload, auto, media=None):
    ws = wabas()
    w = ws[0] if ws else None
    ok, res = (graph("POST", f"{w['waba_id']}/message_templates", token=w["token"], json=payload) if w
               else (False, {"error": {"message": "No WhatsApp number connected yet"}}))
    status = res.get("status", "PENDING") if ok else "NOT SUBMITTED"
    con = db()
    con.execute("INSERT OR REPLACE INTO templates(name,lang,category,status,components,auto_replies,updated,waba_id) "
                "VALUES(?,?,?,?,?,?,?,?)", (payload["name"], payload["language"], payload["category"], status,
                                            json.dumps(payload["components"]), json.dumps(auto), now(),
                                            w["waba_id"] if w else None))
    con.commit()
    con.close()
    return ok, (status if ok else res.get("error", {}).get("message", "failed"))


def setup_state():
    con = db()
    st = {
        "number": bool(con.execute("SELECT 1 FROM numbers").fetchone()),
        "billing": setting("billing_done") == "1",
        "template": bool(con.execute("SELECT 1 FROM templates").fetchone()),
        "approved": bool(con.execute("SELECT 1 FROM templates WHERE status='APPROVED'").fetchone()),
        "contacts": con.execute("SELECT COUNT(*) FROM contacts").fetchone()[0],
        "test": setting("test_done") == "1",
        "sent": bool(con.execute("SELECT 1 FROM campaigns").fetchone()),
        "bot": setting("bot_saved") == "1",
        "chats": bool(con.execute("SELECT 1 FROM messages WHERE phone!='TEST'").fetchone()),
    }
    con.close()
    st["done"] = sum([st["number"], st["billing"], st["template"], st["contacts"] > 0, st["test"]])
    # the 6 steps in the order the customer goes through them: (key, url, label, done, needs step)
    steps = [("numbers", "/numbers", "Number connect", st["number"], 0),
             ("templates", "/templates", "Meta approval", st["approved"], 1),
             ("home", "/", "Bulk send", st["sent"], 2),
             ("bot", "/bot", "AI Bot", st["bot"], 1),
             ("contacts", "/contacts", "Contacts", st["contacts"] > 0, 1),
             ("chats", "/chats", "Chats", st["chats"], 1)]
    st["steps"] = []
    for i, (key, url, label, done, need) in enumerate(steps, 1):
        locked = bool(need) and not steps[need - 1][3]
        pending = key == "templates" and not done and st["template"]
        st["steps"].append({"no": i, "key": key, "url": url, "label": label, "done": bool(done),
                            "locked": locked, "pending": pending, "need": need,
                            "need_label": steps[need - 1][2] if need else "", "need_url": steps[need - 1][1] if need else ""})
    nxt = next((x for x in st["steps"] if not x["done"] and not x["locked"]), None)
    st["next"] = nxt
    return st


@app.get("/setup")
def setup():
    con = db()
    tpls = con.execute("SELECT name, lang, status FROM templates ORDER BY updated DESC").fetchall()
    con.close()
    return render_template("index.html", page="setup", tpls=tpls, numbers=all_numbers(),
                           meta={k: cfg(k) for k in META_KEYS}, graph_version=GRAPH_VERSION,
                           rates={"MARKETING": msetting("rate_marketing"), "UTILITY": msetting("rate_utility")})


@app.get("/go")
def go_next():
    """After login: open the first step that is not finished yet."""
    nxt = setup_state().get("next")
    return redirect(nxt["url"] if nxt else url_for("home"))


@app.post("/setup/<step>")
def setup_step(step):
    con = db()
    if step == "billing":
        con.execute("INSERT OR REPLACE INTO settings VALUES('billing_done','1')")
        con.commit()
        flash("Payment method marked as added. 👍")
    elif step == "starter":
        st = STARTERS.get(request.form.get("kind", ""))
        if st:
            from werkzeug.datastructures import MultiDict
            brand = setting("brand_name") or g.account["business"]
            form = MultiDict([("name", st["name"]), ("category", st["category"]), ("lang", st["lang"]),
                              ("body", st["body"]), ("body_examples", st["examples"].replace("Sri Balaji Store", brand)),
                              ("footer", "Reply STOP to unsubscribe"), ("header_type", "text"),
                              ("btn_type", "QUICK_REPLY"), ("btn_text", "Interested"), ("btn_value", ""), ("btn_reply", ""),
                              ("btn_type", "DND"), ("btn_text", "🚫 Don't disturb"), ("btn_value", ""), ("btn_reply", "")])
            payload, auto, err = build_template(form)
            ok, info = submit_template(payload, auto)
            flash(f"Template '{payload['name']}': {'sent to Meta (' + info + ')' if ok else info}")
    elif step == "test":
        phone = normalize_phone(request.form.get("phone", ""))
        tname, _, tlang = request.form.get("template", "").partition("|")
        if phone and tname:
            ok, res = send_template(phone, tname, tlang or "ta", {"body": ["Test", g.account["business"]]})
            if ok:
                con.execute("INSERT OR REPLACE INTO settings VALUES('test_done','1')")
                con.commit()
            flash("Test message sent — check that phone. ✅" if ok else f"Test failed: {res}")
        else:
            flash("Enter your phone number and choose a template.")
    con.close()
    return redirect(request.referrer or url_for("setup"))


# ---------------------------------------------------------------- numbers (many official numbers + QR / Coexistence)
@app.get("/numbers")
def numbers_page():
    con = db()
    usage = {r["number_id"]: r["n"] for r in con.execute(
        "SELECT number_id, COUNT(*) n FROM campaigns GROUP BY number_id")}
    con.close()
    meta = {k: cfg(k) for k in META_KEYS}
    return render_template("index.html", page="numbers", numbers=all_numbers(), usage=usage, meta=meta,
                           graph_version=GRAPH_VERSION, webhook_url=request.url_root.rstrip("/") + "/webhook",
                           verify_token=WA_VERIFY_TOKEN)


def save_number(pid, waba, token, label="", coex=0, pin=None):
    con = db()
    first = not con.execute("SELECT 1 FROM numbers").fetchone()
    con.execute("""INSERT INTO numbers(label,phone_number_id,waba_id,token,coex,is_default,pin,created)
                   VALUES(?,?,?,?,?,?,?,?)
                   ON CONFLICT(phone_number_id) DO UPDATE SET waba_id=excluded.waba_id,
                   token=excluded.token, coex=excluded.coex,
                   label=COALESCE(NULLIF(excluded.label,''), numbers.label)""",
                (label or "WhatsApp number", str(pid), str(waba or ""), token, coex, 1 if first else 0, pin, now()))
    con.commit()
    con.close()
    index_number(pid, TENANT.get())
    refresh_number(pid)


def refresh_number(pid):
    n = get_number(pid)
    if not n:
        return False, "not found"
    ok, res = graph("GET", str(pid), token=n["token"],
                    params={"fields": "display_phone_number,verified_name,quality_rating,is_on_biz_app,platform_type"})
    if ok:
        con = db()
        con.execute("""UPDATE numbers SET display_number=?, quality=?, coex=CASE WHEN ? THEN 1 ELSE coex END,
                       label=CASE WHEN label IN ('WhatsApp number','') THEN ? ELSE label END WHERE phone_number_id=?""",
                    (re.sub(r"\D", "", res.get("display_phone_number", "")), res.get("quality_rating", ""),
                     1 if res.get("is_on_biz_app") else 0, res.get("verified_name") or "WhatsApp number", str(pid)))
        con.commit()
        con.close()
        return True, res
    return False, res.get("error", {}).get("message", str(res))


@app.post("/numbers")
def add_number():
    pid = re.sub(r"\D", "", request.form.get("phone_number_id", ""))
    if not pid:
        flash("Phone number ID is required (WhatsApp Manager → API Setup).")
        return redirect(url_for("numbers_page"))
    save_number(pid, request.form.get("waba_id", "").strip(), request.form.get("token", "").strip(),
                request.form.get("label", "").strip())
    ok, info = refresh_number(pid)
    flash("Number added." + ("" if ok else f" (Could not verify with Meta yet: {info})"))
    return redirect(url_for("numbers_page"))


@app.post("/numbers/<pid>/<action>")
def number_action(pid, action):
    con = db()
    if action == "default":
        con.execute("UPDATE numbers SET is_default=CASE WHEN phone_number_id=? THEN 1 ELSE 0 END", (pid,))
    elif action == "delete":
        con.execute("DELETE FROM numbers WHERE phone_number_id=?", (pid,))
        index_number(pid, None)
    elif action == "rename":
        con.execute("UPDATE numbers SET label=? WHERE phone_number_id=?", (request.form.get("label", "")[:40], pid))
    con.commit()
    con.close()
    if action == "check":
        ok, info = refresh_number(pid)
        flash("Status updated from Meta." if ok else f"Check failed: {info}")
    elif action == "sync":
        n = get_number(pid)
        out = []
        for st in ("smb_app_state_sync", "history"):
            ok, res = graph("POST", f"{pid}/smb_app_data", token=n["token"],
                            json={"messaging_product": "whatsapp", "sync_type": st})
            out.append(f"{st}: {'started' if ok else res.get('error', {}).get('message', 'failed')}")
        flash(" · ".join(out))
    return redirect(url_for("numbers_page"))


@app.post("/numbers/embedded")
def embedded_signup():
    """Finish Meta Embedded Signup (normal or Coexistence QR) from the browser."""
    data = request.get_json(silent=True) or {}
    code, coex = data.get("code"), bool(data.get("coex"))
    sess = (data.get("session") or {}).get("data") or {}
    app_id, secret = cfg("meta_app_id"), cfg("meta_app_secret")
    if not (code and app_id and secret):
        return jsonify({"ok": False, "error": "Missing code or Meta App ID / Secret"}), 400
    try:
        r = requests.get(f"{GRAPH}/oauth/access_token", timeout=30,
                         params={"client_id": app_id, "client_secret": secret, "code": code})
        token = r.json().get("access_token")
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 502
    if not token:
        return jsonify({"ok": False, "error": f"Token exchange failed: {r.text[:200]}"}), 400

    waba = sess.get("waba_id")
    pids = [sess["phone_number_id"]] if sess.get("phone_number_id") else []
    if waba and not pids:
        ok, res = graph("GET", f"{waba}/phone_numbers", token=token, params={"fields": "id"})
        pids = [x["id"] for x in res.get("data", [])] if ok else []
    if not (waba and pids):
        return jsonify({"ok": False, "error": "Meta did not return the WhatsApp account / number. Try again."}), 400

    graph("POST", f"{waba}/subscribed_apps", token=token)          # send this account's webhooks to us
    notes = []
    for pid in pids:
        pin = None
        if not coex:                                               # Cloud-API-only numbers must be registered
            pin = f"{int.from_bytes(os.urandom(3), 'big') % 1000000:06d}"
            ok, res = graph("POST", f"{pid}/register", token=token,
                            json={"messaging_product": "whatsapp", "pin": pin})
            if not ok:
                notes.append(f"register: {res.get('error', {}).get('message', 'failed')}")
        save_number(pid, waba, token, coex=1 if coex else 0, pin=pin)
        if coex:                                                   # must start within 24 h of onboarding
            for st in ("smb_app_state_sync", "history"):
                ok, res = graph("POST", f"{pid}/smb_app_data", token=token,
                                json={"messaging_product": "whatsapp", "sync_type": st})
                notes.append(f"{st}: {'started' if ok else res.get('error', {}).get('message', 'failed')}")
    return jsonify({"ok": True, "numbers": pids, "notes": notes})


# =====================================================================================
#  SaaS: super admin panel, customer accounts, serial keys (monthly / yearly), login
# =====================================================================================
KEY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # no 0/O/1/I to avoid confusion
_ready_tenants = set()


def init_master():
    con = master()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS msettings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS accounts(
        id INTEGER PRIMARY KEY AUTOINCREMENT, business TEXT, contact_name TEXT, phone TEXT,
        username TEXT UNIQUE, password_hash TEXT, status TEXT DEFAULT 'active',
        expires_at TEXT, created TEXT, last_login TEXT, notes TEXT);
    CREATE TABLE IF NOT EXISTS serial_keys(
        id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, plan TEXT, months INTEGER,
        price REAL DEFAULT 0, status TEXT DEFAULT 'new', sold_to TEXT, sold_phone TEXT, sold_at TEXT,
        account_id INTEGER, activated_at TEXT, created TEXT, batch TEXT);
    CREATE TABLE IF NOT EXISTS renewals(
        id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER, key TEXT, months INTEGER,
        old_expiry TEXT, new_expiry TEXT, at TEXT, by TEXT);
    CREATE TABLE IF NOT EXISTS number_index(phone_number_id TEXT PRIMARY KEY, account_id INTEGER);
    """)
    for table, col, typ in [("serial_keys", "days", "INTEGER DEFAULT 0"), ("accounts", "trial_used", "INTEGER DEFAULT 0"),
                            ("accounts", "plan_type", "TEXT"), ("renewals", "days", "INTEGER DEFAULT 0")]:
        if col not in [r[1] for r in con.execute(f"PRAGMA table_info({table})")]:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    for k, v in {"price_month": "999", "price_year": "9999", "brand": "WhatsApp Bulk + AI"}.items():
        con.execute("INSERT OR IGNORE INTO msettings VALUES(?,?)", (k, v))
    con.commit()
    con.close()


def msetting(key, default=""):
    con = master()
    row = con.execute("SELECT value FROM msettings WHERE key=?", (key,)).fetchone()
    con.close()
    return row["value"] if row and row["value"] is not None else default


def set_msetting(key, value):
    con = master()
    con.execute("INSERT OR REPLACE INTO msettings VALUES(?,?)", (key, value))
    con.commit()
    con.close()


def account_for_number(pid):
    if not pid:
        return None
    con = master()
    row = con.execute("SELECT account_id FROM number_index WHERE phone_number_id=?", (str(pid),)).fetchone()
    con.close()
    return row["account_id"] if row else None


def index_number(pid, acc):
    con = master()
    if acc is None:
        con.execute("DELETE FROM number_index WHERE phone_number_id=?", (str(pid),))
    else:
        con.execute("INSERT OR REPLACE INTO number_index VALUES(?,?)", (str(pid), int(acc)))
    con.commit()
    con.close()


def get_account(acc):
    con = master()
    row = con.execute("SELECT * FROM accounts WHERE id=?", (acc,)).fetchone()
    con.close()
    return row


def account_active(acc):
    a = get_account(acc) if acc is not None else None
    return bool(a and a["status"] == "active" and (a["expires_at"] or "") > now())


def days_left(expires_at):
    try:
        exp = datetime.strptime(expires_at, "%Y-%m-%d %H:%M:%S")
        cur = datetime.strptime(now(), "%Y-%m-%d %H:%M:%S")
        return (exp - cur).days
    except (TypeError, ValueError):
        return -1


def add_months(ts, months):
    d = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    mdays = [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return d.replace(year=y, month=m, day=min(d.day, mdays[m - 1])).strftime("%Y-%m-%d %H:%M:%S")


def plan_label(plan, months, days=0):
    if plan == "trial":
        return f"Demo {days} Day" + ("s" if (days or 0) > 1 else "")
    return "1 Year" if plan == "year" else (f"{months} Month" + ("s" if months > 1 else ""))


def plan_from_form(form):
    """Read plan choice from a form: (plan, months, days, default_price)."""
    plan = form.get("plan", "month")
    if plan == "trial":
        days = max(1, min(int(form.get("days") or 7), 7))
        return "trial", 0, days, 0.0
    if plan == "year":
        return "year", 12, 0, float(msetting("price_year") or 0)
    months = max(1, min(int(form.get("months") or 1), 36))
    return "month", months, 0, float(msetting("price_month") or 0) * months


app.jinja_env.globals["plan_label"] = plan_label
app.jinja_env.globals["days_left"] = days_left


def make_key(plan, months, days=0):
    tag = f"D{days}" if plan == "trial" else ("Y1" if plan == "year" else f"M{months}")
    body = "-".join("".join(secrets.choice(KEY_ALPHABET) for _ in range(4)) for _ in range(3))
    return f"WBA-{tag}-{body}"


def generate_keys(plan, months, qty, price, days=0):
    if plan == "trial":
        months, days, price = 0, max(1, min(int(days or 7), 7)), 0
    else:
        months, days = (12 if plan == "year" else max(1, min(int(months or 1), 36))), 0
    batch = datetime.now(APP_TZ).strftime("B%Y%m%d-%H%M%S")
    con = master()
    keys = []
    while len(keys) < qty:
        k = make_key(plan, months, days)
        try:
            con.execute("INSERT INTO serial_keys(key,plan,months,days,price,status,created,batch) VALUES(?,?,?,?,?,?,?,?)",
                        (k, plan, months, days, price, "new", now(), batch))
            keys.append(k)
        except sqlite3.IntegrityError:
            continue
    con.commit()
    con.close()
    return keys


def normalize_key(k):
    return re.sub(r"[^A-Z0-9-]", "", (k or "").upper().replace(" ", ""))


def apply_key(acc, key, by="customer"):
    """Use a serial key on an account: extends validity. Returns (ok, message)."""
    key = normalize_key(key)
    con = master()
    row = con.execute("SELECT * FROM serial_keys WHERE key=?", (key,)).fetchone()
    if not row:
        con.close()
        return False, "Invalid serial key."
    if row["status"] == "used":
        con.close()
        return False, "This serial key has already been used."
    if row["status"] == "blocked":
        con.close()
        return False, "This serial key is blocked. Contact your seller."
    a = con.execute("SELECT * FROM accounts WHERE id=?", (acc,)).fetchone()
    trial = row["plan"] == "trial"
    if trial and a["trial_used"]:
        con.close()
        return False, "Demo key can be used only once per account. Please buy a full serial key."
    start = max(a["expires_at"] or now(), now())
    if trial:
        new_exp = (datetime.strptime(start, "%Y-%m-%d %H:%M:%S") + timedelta(days=row["days"])).strftime("%Y-%m-%d %H:%M:%S")
    else:
        new_exp = add_months(start, row["months"])
    still_paid = a["plan_type"] == "paid" and (a["expires_at"] or "") > now()
    ptype = "paid" if (not trial or still_paid) else "trial"   # demo days on top of a paid plan stay "paid"
    con.execute("UPDATE accounts SET expires_at=?, plan_type=?, trial_used=MAX(COALESCE(trial_used,0), ?) WHERE id=?",
                (new_exp, ptype, 1 if trial else 0, acc))
    con.execute("UPDATE serial_keys SET status='used', account_id=?, activated_at=?, "
                "sold_at=COALESCE(sold_at, ?), sold_to=COALESCE(sold_to, ?) WHERE id=?",
                (acc, now(), now(), a["business"], row["id"]))
    con.execute("INSERT INTO renewals(account_id,key,months,days,old_expiry,new_expiry,at,by) VALUES(?,?,?,?,?,?,?,?)",
                (acc, key, row["months"], row["days"] or 0, a["expires_at"], new_exp, now(), by))
    con.commit()
    con.close()
    return True, f"{plan_label(row['plan'], row['months'], row['days'])} added. Valid till {pretty_time(new_exp)}."


def random_password(n=10):
    return "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(n))


def ensure_tenant(acc):
    TENANT.set(acc)
    if acc not in _ready_tenants:
        init_db()
        _ready_tenants.add(acc)


# ---------------------------------------------------------------- login gate
PUBLIC = {"login", "logout", "verify", "webhook", "static", "sa_login", "sa_setup", "home_redirect",
          "pub_logo", "pub_icon", "pub_manifest", "seller_manifest", "sw", "branded_login"}


@app.before_request
def gate():
    ep = request.endpoint or ""
    if ep in PUBLIC:
        return None
    if ep.startswith("sa_"):
        if not session.get("sa"):
            return redirect(url_for("sa_login"))
        return None
    acc = session.get("acc")
    a = get_account(acc) if acc else None
    if not a:
        session.pop("acc", None)
        return redirect(url_for("login"))
    if a["status"] != "active":
        session.pop("acc", None)
        flash("Your account is suspended. Please contact your seller.")
        return redirect(url_for("login"))
    ensure_tenant(acc)
    g.account = a
    if (a["expires_at"] or "") <= now() and ep not in ("renew",):
        return redirect(url_for("renew"))
    return None


@app.context_processor
def _account_ctx():
    a = getattr(g, "account", None)
    seller_brand = msetting("brand", "WhatsApp Bulk + AI")
    ctx = {"account": a, "acc_days": days_left(a["expires_at"]) if a else None, "brand": seller_brand,
           "seller_brand": seller_brand, "support_as": session.get("support_as"),
           "powered_by": msetting("powered_by", "1") == "1", "logo_url": None, "brand_color": "#128C7E",
           "brand_color2": "#14a085", "outline": "", "outline_css": "transparent"}
    if a and TENANT.get() == a["id"]:
        try:
            ctx["brand"] = setting("brand_name") or a["business"] or seller_brand
            ctx["brand_color"] = setting("brand_color") or "#128C7E"
            ctx["brand_color2"] = setting("brand_color2") or ctx["brand_color"]
            ctx["outline"] = setting("brand_outline") or ""
            ctx["outline_css"] = OUTLINES.get(ctx["outline"], "transparent")
            if logo_path(a["id"]):
                ctx["logo_url"] = url_for("brand_logo", v=setting("logo_v") or "1")
            ctx["icon_v"] = setting("icon_v") or "0"
            ctx["st"] = setup_state()
        except Exception:
            pass
    return ctx


# ---------------------------------------------------------------- customer branding (logo + company name)
LOGO_DIR = os.path.join(DATA_DIR, "logos")
OUTLINES = {"gold": "linear-gradient(90deg,#b8860b,#f7e08a,#d4af37,#f7e08a,#b8860b)",
            "silver": "linear-gradient(90deg,#8e9aa8,#f1f5f9,#c0c8d2,#f1f5f9,#8e9aa8)",
            "rose": "linear-gradient(90deg,#b76e79,#f6d0c4,#e0a899,#f6d0c4,#b76e79)", "": "transparent", "none": "transparent"}
HEX = re.compile(r"#[0-9a-fA-F]{6}")
ICON_DIR = os.path.join(DATA_DIR, "icons")
ICON_SIZES = (32, 180, 192, 512)
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def icon_path(acc, size):
    pth = os.path.join(ICON_DIR, f"account_{int(acc)}-{int(size)}.png")
    return pth if os.path.exists(pth) else None


def save_icons(acc, form):
    """Icons arrive as PNG data URLs made in the browser (icon_maker.js)."""
    import base64
    mode = form.get("icon_mode", "keep")
    if mode == "keep":
        return None
    if mode == "default":
        for sz in ICON_SIZES:
            pth = icon_path(acc, sz)
            if pth:
                os.remove(pth)
        return "App icon reset to default."
    os.makedirs(ICON_DIR, exist_ok=True)
    saved = 0
    for sz in ICON_SIZES:
        raw = form.get(f"icon{sz}", "")
        if not raw.startswith("data:image/png;base64,"):
            continue
        try:
            data = base64.b64decode(raw.split(",", 1)[1], validate=True)
        except Exception:
            continue
        if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) > 900 * 1024:
            continue
        with open(os.path.join(ICON_DIR, f"account_{int(acc)}-{sz}.png"), "wb") as out:
            out.write(data)
        saved += 1
    return "App icon saved." if saved else "App icon not saved (invalid image)."
IMG_SIGS = [(b"\x89PNG\r\n\x1a\n", "png", "image/png"), (b"\xff\xd8\xff", "jpg", "image/jpeg"),
            (b"GIF87a", "gif", "image/gif"), (b"GIF89a", "gif", "image/gif")]


def logo_path(acc):
    for ext in ("png", "jpg", "gif", "webp"):
        pth = os.path.join(LOGO_DIR, f"account_{int(acc)}.{ext}")
        if os.path.exists(pth):
            return pth
    return None


def sniff_image(data):
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    for sig, ext, mime in IMG_SIGS:
        if data.startswith(sig):
            return ext, mime
    return None, None


def save_branding(acc, form, files):
    """Write an account's brand (name, two colours, outline, logo). Runs inside that account."""
    prev = TENANT.get()
    ensure_tenant(acc)
    try:
        con = db()
        name = form.get("brand_name", "").strip()[:60]
        color, color2 = form.get("brand_color", "").strip(), form.get("brand_color2", "").strip()
        outline = form.get("brand_outline", "gold")
        color = color if HEX.fullmatch(color or "") else "#128C7E"
        color2 = color2 if HEX.fullmatch(color2 or "") else color
        outline = outline if outline in ("gold", "silver", "rose", "none") else "gold"
        for k, v in (("brand_name", name), ("brand_color", color), ("brand_color2", color2), ("brand_outline", outline),
                     ("brand_theme", form.get("brand_theme", "")[:40])):
            con.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, v))
        f = files.get("logo")
        msg = "Branding saved."
        if form.get("remove_logo"):
            old = logo_path(acc)
            if old:
                os.remove(old)
            msg = "Logo removed."
        elif f and f.filename:
            data = f.read(2 * 1024 * 1024 + 1)
            ext, _ = sniff_image(data)
            if len(data) > 2 * 1024 * 1024:
                msg = "Logo must be under 2 MB."
            elif not ext:
                msg = "Logo must be a PNG, JPG, GIF or WEBP image."
            else:
                os.makedirs(LOGO_DIR, exist_ok=True)
                old = logo_path(acc)
                if old:
                    os.remove(old)
                with open(os.path.join(LOGO_DIR, f"account_{int(acc)}.{ext}"), "wb") as out:
                    out.write(data)
                con.execute("INSERT OR REPLACE INTO settings VALUES('logo_v',?)", (str(int(time.time())),))
        icon_msg = save_icons(acc, form)
        if icon_msg:
            con.execute("INSERT OR REPLACE INTO settings VALUES('icon_v',?)", (str(int(time.time())),))
            msg += " " + icon_msg
        con.commit()
        con.close()
        return msg
    finally:
        TENANT.set(prev)


def branding_values(acc):
    prev = TENANT.get()
    ensure_tenant(acc)
    try:
        return {"brand_name": setting("brand_name"), "brand_color": setting("brand_color") or "#128C7E",
                "brand_color2": setting("brand_color2") or setting("brand_color") or "#14a085",
                "brand_outline": setting("brand_outline") or "gold", "brand_theme": setting("brand_theme"),
                "logo_v": setting("logo_v") or "1", "icon_v": setting("icon_v") or "0"}
    finally:
        TENANT.set(prev)


@app.route("/superadmin/accounts/<int:acc>/branding", methods=["GET", "POST"])
def sa_branding(acc):
    a = get_account(acc)
    if not a:
        return redirect(url_for("sa_accounts"))
    if request.method == "POST":
        flash(f"{a['business']}: " + save_branding(acc, request.form, request.files))
        return redirect(url_for("sa_branding", acc=acc))
    s = branding_values(acc)
    return _sa_render("branding", a=a, s=s, has_logo=bool(logo_path(acc)), has_icon=bool(icon_path(acc, 512)),
                      logo_src=url_for("sa_logo", acc=acc, v=s["logo_v"]) if logo_path(acc) else None)


@app.get("/brand/logo")
def brand_logo():
    pth = logo_path(g.account["id"])
    if not pth:
        abort(404)
    with open(pth, "rb") as fh:
        _, mime = sniff_image(fh.read(16))
    resp = send_file(pth, mimetype=mime or "application/octet-stream", max_age=86400)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


# ---------------------------------------------------------------- app icons, install-as-app (PWA), branded login
def public_brand(acc):
    """Brand values that may be shown before login (login page, app icon, manifest)."""
    a = get_account(acc)
    if not a:
        return None
    b = branding_values(acc)
    return {"id": acc, "username": a["username"], "name": b["brand_name"] or a["business"],
            "c1": b["brand_color"], "c2": b["brand_color2"], "ol": b["brand_outline"],
            "logo": url_for("pub_logo", acc=acc, v=b["logo_v"]) if logo_path(acc) else None, "iv": b["icon_v"]}


@app.get("/pub/logo/<int:acc>")
def pub_logo(acc):
    pth = logo_path(acc)
    if not pth:
        abort(404)
    with open(pth, "rb") as fh:
        _, mime = sniff_image(fh.read(16))
    return send_file(pth, mimetype=mime or "application/octet-stream", max_age=86400)


@app.get("/icon/<int:acc>/<int:size>.png")
def pub_icon(acc, size):
    if size not in ICON_SIZES:
        abort(404)
    pth = icon_path(acc, size) or os.path.join(STATIC_DIR, "icons", f"default-{size}.png")
    return send_file(pth, mimetype="image/png", max_age=86400)


def _manifest(name, short, theme, start, icon_base, version, flat=False):
    sep = "-" if flat else "/"
    icons = [{"src": f"{icon_base}{sep}{sz}.png?v={version}", "sizes": f"{sz}x{sz}", "type": "image/png",
              "purpose": "any"} for sz in (192, 512)]
    icons += [{"src": f"{icon_base}{sep}{sz}.png?v={version}", "sizes": f"{sz}x{sz}", "type": "image/png",
               "purpose": "maskable"} for sz in (192, 512)]
    return app.response_class(json.dumps({
        "name": name, "short_name": short[:12], "start_url": start, "scope": "/", "display": "standalone",
        "background_color": "#ffffff", "theme_color": theme, "icons": icons}, ensure_ascii=False),
        mimetype="application/manifest+json")


@app.get("/manifest/<int:acc>.webmanifest")
def pub_manifest(acc):
    b = public_brand(acc)
    if not b:
        abort(404)
    return _manifest(b["name"], b["name"], b["c1"], f"/a/{b['username']}", f"/icon/{acc}", b["iv"])


@app.get("/manifest.webmanifest")
def seller_manifest():
    """Install-as-app for the generic login page, or (?sa=1) for the super admin panel."""
    brand = msetting("brand", "WhatsApp Bulk + AI")
    sa = request.args.get("sa") == "1"
    return _manifest(brand + (" — Super Admin" if sa else ""), brand, "#1f2a44" if sa else "#0b6b5e",
                     "/superadmin" if sa else "/login", "/static/icons/" + ("seller" if sa else "default"), "1",
                     flat=True)


SW_JS = """// Keeps the app installable and gives a friendly page when the internet is off.
const C='wba-v1', OFFLINE='<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'+
 '<body style="font-family:sans-serif;display:grid;place-items:center;min-height:90vh;text-align:center;color:#14211e">'+
 '<div><h2>Internet இல்லை</h2><p>Connection வந்ததும் தானா திறக்கும்.</p><button onclick="location.reload()" '+
 'style="padding:12px 20px;border:0;border-radius:8px;background:#128C7E;color:#fff;font-size:16px">மறுபடி முயற்சி</button></div>';
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(['/static/logo_editor.js','/static/icon_maker.js','/static/themes.json'])))});
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);
 if(u.origin!==location.origin)return;
 if(u.pathname.startsWith('/static/')||u.pathname.startsWith('/icon/')){e.respondWith(caches.match(r).then(m=>m||fetch(r).then(res=>{const cp=res.clone();caches.open(C).then(c=>c.put(r,cp));return res})));return}
 if(r.mode==='navigate'){e.respondWith(fetch(r).catch(()=>new Response(OFFLINE,{headers:{'Content-Type':'text/html; charset=utf-8'}})))}});
"""


@app.get("/sw.js")
def sw():
    resp = app.response_class(SW_JS, mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.get("/a/<username>")
def branded_login(username):
    """Each customer's own login link: their name, colours, logo and app icon."""
    con = master()
    a = con.execute("SELECT id FROM accounts WHERE lower(username)=?", (username.strip().lower(),)).fetchone()
    con.close()
    if not a:
        return redirect(url_for("login"))
    if session.get("acc") == a["id"]:
        return redirect(url_for("home"))
    return render_template("auth.html", page="login", brand=msetting("brand", "WhatsApp Bulk + AI"),
                           pb=public_brand(a["id"]), prefill=username)


@app.get("/superadmin/logo/<int:acc>")
def sa_logo(acc):
    pth = logo_path(acc)
    if not pth:
        abort(404)
    with open(pth, "rb") as fh:
        _, mime = sniff_image(fh.read(16))
    return send_file(pth, mimetype=mime or "application/octet-stream", max_age=3600)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username", "").strip().lower()
        con = master()
        a = con.execute("SELECT * FROM accounts WHERE lower(username)=?", (u,)).fetchone()
        if a and check_password_hash(a["password_hash"], request.form.get("password", "")):
            if a["status"] != "active":
                con.close()
                flash("Your account is suspended. Please contact your seller.")
                return redirect(url_for("login"))
            con.execute("UPDATE accounts SET last_login=? WHERE id=?", (now(), a["id"]))
            con.commit()
            con.close()
            session.clear()
            session["acc"] = a["id"]
            session.permanent = True
            return redirect(url_for("go_next"))
        con.close()
        flash("Wrong username or password.")
        if request.form.get("from_a"):
            return redirect(url_for("branded_login", username=request.form["from_a"]))
    return render_template("auth.html", page="login", brand=msetting("brand", "WhatsApp Bulk + AI"))


@app.get("/logout")
def logout():
    session.pop("acc", None)
    session.pop("support_as", None)
    return redirect(url_for("login"))


@app.route("/renew", methods=["GET", "POST"])
def renew():
    a = g.account
    if request.method == "POST":
        ok, msg = apply_key(a["id"], request.form.get("key", ""))
        flash(msg)
        if ok:
            return redirect(url_for("home"))
    con = master()
    hist = con.execute("SELECT * FROM renewals WHERE account_id=? ORDER BY id DESC LIMIT 10", (a["id"],)).fetchall()
    con.close()
    return render_template("auth.html", page="renew", a=get_account(a["id"]), hist=hist,
                           expired=(a["expires_at"] or "") <= now(), brand=msetting("brand"),
                           seller=msetting("seller_contact"))


@app.post("/account/password")
def change_password():
    a = g.account
    if not check_password_hash(a["password_hash"], request.form.get("old", "")):
        flash("Current password is wrong.")
    elif len(request.form.get("new", "")) < 6:
        flash("New password must be at least 6 characters.")
    else:
        con = master()
        con.execute("UPDATE accounts SET password_hash=? WHERE id=?",
                    (generate_password_hash(request.form["new"]), a["id"]))
        con.commit()
        con.close()
        flash("Password changed.")
    return redirect(url_for("renew"))


# ---------------------------------------------------------------- super admin
def sa_credentials():
    return (os.getenv("SUPERADMIN_USER") or msetting("sa_user"),
            os.getenv("SUPERADMIN_PASSWORD"), msetting("sa_hash"))


@app.route("/superadmin/setup", methods=["GET", "POST"])
def sa_setup():
    user, env_pw, h = sa_credentials()
    if env_pw or h:
        return redirect(url_for("sa_login"))
    if request.method == "POST":
        u, pw = request.form.get("username", "").strip(), request.form.get("password", "")
        if len(u) < 3 or len(pw) < 8:
            flash("Username 3+ characters, password 8+ characters.")
        else:
            set_msetting("sa_user", u)
            set_msetting("sa_hash", generate_password_hash(pw))
            session.clear()
            session["sa"] = True
            return redirect(url_for("sa_dashboard"))
    return render_template("auth.html", page="sa_setup", brand=msetting("brand"))


@app.route("/superadmin/login", methods=["GET", "POST"])
def sa_login():
    user, env_pw, h = sa_credentials()
    if not env_pw and not h:
        return redirect(url_for("sa_setup"))
    if request.method == "POST":
        u, pw = request.form.get("username", "").strip(), request.form.get("password", "")
        if u == user and ((env_pw and secrets.compare_digest(pw, env_pw)) or (h and check_password_hash(h, pw))):
            session.clear()
            session["sa"] = True
            return redirect(url_for("sa_dashboard"))
        flash("Wrong super admin login.")
    return render_template("auth.html", page="sa_login", brand=msetting("brand"))


@app.get("/superadmin/logout")
def sa_logout():
    session.clear()
    return redirect(url_for("sa_login"))


def _sa_render(page, **kw):
    return render_template("superadmin.html", page=page, brand=msetting("brand"),
                           price_month=msetting("price_month"), price_year=msetting("price_year"), **kw)


@app.get("/superadmin")
def sa_dashboard():
    con = master()
    q = lambda sql, *a: con.execute(sql, a).fetchone()[0]
    month_start = now()[:8] + "01 00:00:00"
    week = (datetime.strptime(now(), "%Y-%m-%d %H:%M:%S") + timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    stats = {
        "accounts": q("SELECT COUNT(*) FROM accounts"),
        "active": q("SELECT COUNT(*) FROM accounts WHERE status='active' AND expires_at>?", now()),
        "expired": q("SELECT COUNT(*) FROM accounts WHERE expires_at<=?", now()),
        "expiring": q("SELECT COUNT(*) FROM accounts WHERE status='active' AND expires_at>? AND expires_at<=?",
                      now(), week),
        "keys_new": q("SELECT COUNT(*) FROM serial_keys WHERE status='new' AND plan!='trial'"),
        "on_demo": q("SELECT COUNT(*) FROM accounts WHERE plan_type='trial' AND expires_at>?", now()),
        "demo_total": q("SELECT COUNT(*) FROM accounts WHERE trial_used=1"),
        "demo_paid": q("SELECT COUNT(*) FROM accounts WHERE trial_used=1 AND plan_type='paid'"),
        "keys_sold": q("SELECT COUNT(*) FROM serial_keys WHERE status IN ('sold','used') AND plan!='trial'"),
        "rev_month": q("SELECT COALESCE(SUM(price),0) FROM serial_keys WHERE status IN ('sold','used') AND sold_at>=?",
                       month_start),
        "rev_total": q("SELECT COALESCE(SUM(price),0) FROM serial_keys WHERE status IN ('sold','used')"),
    }
    soon = con.execute("SELECT * FROM accounts WHERE expires_at<=? ORDER BY expires_at LIMIT 10", (week,)).fetchall()
    sales = con.execute("""SELECT k.*, a.business FROM serial_keys k LEFT JOIN accounts a ON a.id=k.account_id
                           WHERE k.status IN ('sold','used') AND k.plan!='trial' ORDER BY COALESCE(k.sold_at,k.activated_at) DESC LIMIT 10""").fetchall()
    monthly = con.execute("""SELECT substr(sold_at,1,7) m, COUNT(*) n, COALESCE(SUM(price),0) amt FROM serial_keys
                             WHERE status IN ('sold','used') AND sold_at IS NOT NULL AND plan!='trial' GROUP BY m ORDER BY m DESC LIMIT 6""").fetchall()
    con.close()
    return _sa_render("dashboard", stats=stats, soon=soon, sales=sales, monthly=list(reversed(monthly)))


@app.route("/superadmin/keys", methods=["GET", "POST"])
def sa_keys():
    new_keys = []
    if request.method == "POST":
        plan, months, days, default_price = plan_from_form(request.form)
        qty = max(1, min(int(request.form.get("qty") or 1), 500))
        price = 0.0 if plan == "trial" else float(request.form.get("price") or default_price)
        new_keys = generate_keys(plan, months, qty, price, days)
        flash(f"{len(new_keys)} serial key(s) generated — {plan_label(plan, months, days)}"
              + (" (free demo)." if plan == "trial" else f", ₹{price:g} each."))
    status, plan_f, qtxt = request.args.get("status", ""), request.args.get("plan", ""), request.args.get("q", "").strip()
    sql, args = "SELECT k.*, a.business, a.username FROM serial_keys k LEFT JOIN accounts a ON a.id=k.account_id WHERE 1=1", []
    if status:
        sql += " AND k.status=?"; args.append(status)
    if plan_f:
        sql += " AND k.plan=?"; args.append(plan_f)
    if qtxt:
        sql += " AND (k.key LIKE ? OR k.sold_to LIKE ? OR k.sold_phone LIKE ?)"; args += [f"%{qtxt}%"] * 3
    con = master()
    keys = con.execute(sql + " ORDER BY k.id DESC LIMIT 500", args).fetchall()
    con.close()
    return _sa_render("keys", keys=keys, new_keys=new_keys, f_status=status, f_plan=plan_f, q=qtxt)


@app.get("/superadmin/keys.csv")
def sa_keys_csv():
    con = master()
    rows = con.execute("SELECT key,plan,months,days,price,status,sold_to,sold_phone,sold_at,activated_at,created FROM serial_keys ORDER BY id DESC").fetchall()
    con.close()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["key", "plan", "months", "days", "price", "status", "sold_to", "sold_phone", "sold_at", "activated_at", "created"])
    w.writerows([list(r) for r in rows])
    return app.response_class(out.getvalue(), mimetype="text/csv",
                              headers={"Content-Disposition": "attachment; filename=serial_keys.csv"})


@app.post("/superadmin/keys/<int:kid>/<action>")
def sa_key_action(kid, action):
    con = master()
    if action == "sell":
        con.execute("UPDATE serial_keys SET status='sold', sold_to=?, sold_phone=?, sold_at=?, price=COALESCE(?, price) "
                    "WHERE id=? AND status='new'",
                    (request.form.get("sold_to", "").strip(), request.form.get("sold_phone", "").strip(), now(),
                     float(request.form["price"]) if request.form.get("price") else None, kid))
        flash("Marked as sold.")
    elif action == "unsell":
        con.execute("UPDATE serial_keys SET status='new', sold_to=NULL, sold_phone=NULL, sold_at=NULL WHERE id=? AND status='sold'", (kid,))
    elif action == "block":
        con.execute("UPDATE serial_keys SET status='blocked' WHERE id=? AND status IN ('new','sold')", (kid,))
    elif action == "unblock":
        con.execute("UPDATE serial_keys SET status=CASE WHEN sold_at IS NULL THEN 'new' ELSE 'sold' END WHERE id=? AND status='blocked'", (kid,))
    elif action == "delete":
        con.execute("DELETE FROM serial_keys WHERE id=? AND status IN ('new','blocked')", (kid,))
    con.commit()
    con.close()
    return redirect(request.referrer or url_for("sa_keys"))


@app.route("/superadmin/accounts", methods=["GET", "POST"])
def sa_accounts():
    created = None
    if request.method == "POST":
        business = request.form.get("business", "").strip()
        username = re.sub(r"[^a-z0-9_.]", "", request.form.get("username", "").strip().lower())
        password = request.form.get("password", "").strip() or random_password()
        if not business or len(username) < 3:
            flash("Business name and a username (3+ letters) are required.")
            return redirect(url_for("sa_accounts"))
        con = master()
        if con.execute("SELECT 1 FROM accounts WHERE lower(username)=?", (username,)).fetchone():
            con.close()
            flash("That username is already taken.")
            return redirect(url_for("sa_accounts"))
        cur = con.execute("INSERT INTO accounts(business,contact_name,phone,username,password_hash,status,expires_at,created,notes) "
                          "VALUES(?,?,?,?,?,'active',?,?,?)",
                          (business, request.form.get("contact_name", "").strip(), request.form.get("phone", "").strip(),
                           username, generate_password_hash(password), now(), now(), request.form.get("notes", "").strip()))
        acc = cur.lastrowid
        con.commit()
        con.close()
        key = request.form.get("key", "").strip()
        if request.form.get("key_mode") == "new":
            plan, months, days, dp = plan_from_form(request.form)
            price = 0.0 if plan == "trial" else float(request.form.get("price") or dp)
            key = generate_keys(plan, months, 1, price, days)[0]
        ok, msg = apply_key(acc, key, by="super admin") if key else (False, "No serial key — account starts expired.")
        cur_tenant = TENANT.get()
        ensure_tenant(acc)
        tc = db()
        tc.execute("INSERT OR REPLACE INTO settings VALUES('brand_name',?)", (business,))
        tc.commit()
        tc.close()
        TENANT.set(cur_tenant)
        a = get_account(acc)
        created = {"id": acc, "business": business, "username": username, "password": password, "key": normalize_key(key),
                   "expires": pretty_time(a["expires_at"]), "ok": ok, "msg": msg,
                   "url": request.url_root.rstrip("/") + "/login"}
    con = master()
    accs = con.execute("""SELECT a.*, (SELECT COUNT(*) FROM number_index n WHERE n.account_id=a.id) nums
                          FROM accounts a ORDER BY a.id DESC""").fetchall()
    free_keys = con.execute("SELECT * FROM serial_keys WHERE status IN ('new','sold') ORDER BY id DESC LIMIT 200").fetchall()
    con.close()
    return _sa_render("accounts", accs=accs, free_keys=free_keys, created=created, now=now())


@app.post("/superadmin/accounts/<int:acc>/<action>")
def sa_account_action(acc, action):
    con = master()
    a = con.execute("SELECT * FROM accounts WHERE id=?", (acc,)).fetchone()
    con.close()
    if not a:
        return redirect(url_for("sa_accounts"))
    if action in ("suspend", "activate"):
        con = master()
        con.execute("UPDATE accounts SET status=? WHERE id=?", ("suspended" if action == "suspend" else "active", acc))
        con.commit()
        con.close()
        flash(f"{a['business']}: {'suspended' if action == 'suspend' else 'activated'}.")
    elif action == "renew":
        key = request.form.get("key", "").strip()
        if request.form.get("key_mode") == "new" or not key:
            plan, months, days, dp = plan_from_form(request.form)
            price = 0.0 if plan == "trial" else float(request.form.get("price") or dp)
            key = generate_keys(plan, months, 1, price, days)[0]
        ok, msg = apply_key(acc, key, by="super admin")
        flash(f"{a['business']}: {msg}" + (f" Key: {normalize_key(key)}" if ok else ""))
    elif action == "password":
        pw = request.form.get("password", "").strip() or random_password()
        con = master()
        con.execute("UPDATE accounts SET password_hash=? WHERE id=?", (generate_password_hash(pw), acc))
        con.commit()
        con.close()
        flash(f"{a['business']} — new password for '{a['username']}': {pw}")
    elif action == "support":
        session["acc"] = acc
        session["support_as"] = a["business"]
        return redirect(url_for("home"))
    elif action == "delete":
        con = master()
        con.execute("DELETE FROM accounts WHERE id=?", (acc,))
        con.execute("DELETE FROM number_index WHERE account_id=?", (acc,))
        con.commit()
        con.close()
        try:
            os.rename(tenant_db_path(acc), tenant_db_path(acc) + f".deleted-{int(time.time())}")
        except OSError:
            pass
        flash(f"{a['business']} deleted (data file kept as backup).")
    return redirect(request.referrer or url_for("sa_accounts"))


@app.route("/superadmin/settings", methods=["GET", "POST"])
def sa_settings():
    if request.method == "POST":
        for k in ("brand", "price_month", "price_year", "seller_contact", "meta_app_id", "meta_config_id",
                  "rate_marketing", "rate_utility"):
            if k in request.form:
                set_msetting(k, request.form.get(k, "").strip())
        if "brand" in request.form:
            set_msetting("powered_by", "1" if request.form.get("powered_by") else "0")
        if request.form.get("meta_app_secret", "").strip():
            set_msetting("meta_app_secret", request.form["meta_app_secret"].strip())
        if request.form.get("new_password"):
            if len(request.form["new_password"]) < 8:
                flash("Super admin password must be 8+ characters.")
                return redirect(url_for("sa_settings"))
            set_msetting("sa_hash", generate_password_hash(request.form["new_password"]))
            if request.form.get("sa_user", "").strip():
                set_msetting("sa_user", request.form["sa_user"].strip())
        flash("Settings saved.")
        return redirect(url_for("sa_settings"))
    return _sa_render("settings", s={k: msetting(k) for k in ("brand", "price_month", "price_year", "seller_contact",
                                                             "meta_app_id", "meta_config_id", "sa_user",
                                                             "rate_marketing", "rate_utility")},
                      powered_by=msetting("powered_by", "1") == "1",
                      has_secret=bool(msetting("meta_app_secret")), env_sa=bool(os.getenv("SUPERADMIN_PASSWORD")),
                      webhook_url=request.url_root.rstrip("/") + "/webhook", verify_token=WA_VERIFY_TOKEN)


@app.get("/superadmin/back")
def sa_back():
    session.pop("acc", None)
    session.pop("support_as", None)
    return redirect(url_for("sa_accounts"))

init_master()
if not os.getenv("NO_SCHEDULER"):
    resume_interrupted()
    threading.Thread(target=scheduler_loop, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)

"""Dashboard TNA Sekretariat BPSDMP - server-side role-based access.

Run in production behind HTTPS reverse proxy; do not host this as a public static site.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get('TNA_DB_PATH', ROOT / 'private' / 'auth.sqlite3')).resolve()
COOKIE_SECURE = os.environ.get('TNA_COOKIE_SECURE', '1') != '0'
SESSION_AGE = 8 * 60 * 60
INVITE_AGE = 24 * 60 * 60
PW = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
SOURCE = json.loads((ROOT / 'private' / 'people.json').read_text('utf-8'))
PEOPLE = SOURCE['people']
BY_ID = {str(p['employee_id']): p for p in PEOPLE}
JINJA = Environment(loader=FileSystemLoader(ROOT / 'templates'), autoescape=select_autoescape(['html']))

app = FastAPI(title='Dashboard TNA BPSDMP', docs_url=None, redoc_url=None, openapi_url=None)
app.mount('/assets', StaticFiles(directory=str(ROOT / 'assets')), name='assets')


def digest(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def slug(text: str) -> str:
    text = unicodedata.normalize('NFKD', str(text).lower())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    text = re.sub('[^a-z0-9]+', '.', text).strip('.')
    return text[:55]


@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA busy_timeout = 15000')
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT UNIQUE NOT NULL COLLATE NOCASE,
          display_name TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('admin','employee')),
          employee_id TEXT UNIQUE,
          password_hash TEXT,
          must_change_password INTEGER NOT NULL DEFAULT 0,
          active INTEGER NOT NULL DEFAULT 1,
          created_at INTEGER NOT NULL,
          last_login INTEGER
        );
        CREATE TABLE IF NOT EXISTS sessions (
          token_hash TEXT PRIMARY KEY,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          csrf TEXT NOT NULL,
          created_at INTEGER NOT NULL,
          expires_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS invites (
          token_hash TEXT PRIMARY KEY,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          created_at INTEGER NOT NULL,
          expires_at INTEGER NOT NULL,
          used_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS attempts (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          ip TEXT NOT NULL,
          username TEXT NOT NULL,
          created_at INTEGER NOT NULL
        );
        ''')
        # Upgrade database created by older releases without discarding accounts.
        cols = {r['name'] for r in c.execute('PRAGMA table_info(users)').fetchall()}
        if 'must_change_password' not in cols:
            c.execute('ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0')
        usernames = set()
        for p in PEOPLE:
            username = slug(p.get('shortname') or p['name_caps'])
            if username in usernames:
                username += '.' + str(p['employee_id'])
            usernames.add(username)
            c.execute('''INSERT OR IGNORE INTO users
                (username,display_name,role,employee_id,created_at)
                VALUES (?,?,?,?,?)''',
                (username, p['name_caps'], 'employee', str(p['employee_id']), int(time.time())))
        c.execute('DELETE FROM sessions WHERE expires_at < ?', (int(time.time()),))
        c.execute('DELETE FROM invites WHERE expires_at < ?', (int(time.time()),))

init_db()


def render(name, **context):
    return HTMLResponse(JINJA.get_template(name).render(**context))


def attach_headers(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
    response.headers['Pragma'] = 'no-cache'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Content-Security-Policy'] = "default-src 'self' data:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; form-action 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'"
    return response


@app.middleware('http')
async def security_headers(request: Request, call_next):
    return attach_headers(await call_next(request))


def get_user(request: Request):
    token = request.cookies.get('tna_session', '')
    if len(token) < 40:
        return None
    now = int(time.time())
    with db() as c:
        row = c.execute('''SELECT u.*,s.csrf,s.expires_at,s.token_hash AS session_hash
            FROM sessions s JOIN users u ON u.id=s.user_id
            WHERE s.token_hash=? AND s.expires_at>? AND u.active=1''', (digest(token), now)).fetchone()
    return dict(row) if row else None


def current_user(request, role: Optional[str] = None):
    user = get_user(request)
    if not user:
        raise HTTPException(status_code=401, detail='Silakan masuk untuk melanjutkan.')
    if role and user['role'] != role:
        raise HTTPException(status_code=403, detail='Anda tidak memiliki akses ke halaman ini.')
    return user


def check_csrf(request: Request, user: dict):
    actual = request.headers.get('X-CSRF-Token', '')
    if not hmac.compare_digest(actual, user['csrf']):
        raise HTTPException(status_code=403, detail='Validasi keamanan gagal. Muat ulang halaman.')


def check_pre_csrf(request: Request, form: dict):
    a = str(form.get('csrf') or '')
    b = request.cookies.get('tna_pre_csrf', '')
    if not a or not b or not hmac.compare_digest(a, b):
        raise HTTPException(status_code=403, detail='Token formulir tidak sah. Muat ulang halaman.')


def csrf_for_anon(request: Request, resp):
    csrf = request.cookies.get('tna_pre_csrf')
    if not csrf or len(csrf) < 32:
        csrf = secrets.token_urlsafe(32)
        resp.set_cookie('tna_pre_csrf', csrf, max_age=3600, secure=COOKIE_SECURE,
                        httponly=True, samesite='lax', path='/')
    return csrf


def bounce(url: str):
    return RedirectResponse(url, status_code=303)


@app.get('/healthz')
async def health():
    return {'ok': True}


@app.get('/')
async def index(request: Request):
    user = get_user(request)
    if not user:
        return bounce('/login')
    return bounce('/admin/dashboard' if user['role'] == 'admin' else '/set-password' if user['must_change_password'] else '/me')


@app.get('/login', response_class=HTMLResponse)
async def login_get(request: Request):
    if get_user(request):
        return bounce('/')
    csrf = request.cookies.get('tna_pre_csrf') or secrets.token_urlsafe(32)
    resp = render('login.html', csrf=csrf, error=None)
    resp.set_cookie('tna_pre_csrf', csrf, max_age=3600, secure=COOKIE_SECURE,
                    httponly=True, samesite='lax', path='/')
    return resp


@app.post('/login')
async def login_post(request: Request):
    form = await request.form()
    check_pre_csrf(request, form)
    username = str(form.get('username','')).strip().lower()[:128]
    password = str(form.get('password',''))[:500]
    ip = request.client.host if request.client else 'unknown'
    now = int(time.time())
    with db() as c:
        c.execute('DELETE FROM attempts WHERE created_at<?', (now-15*60,))
        total = c.execute('SELECT count(*) FROM attempts WHERE ip=?', (ip,)).fetchone()[0]
        pair = c.execute('SELECT count(*) FROM attempts WHERE ip=? AND username=?', (ip, username)).fetchone()[0]
        if total >= 30 or pair >= 8:
            raise HTTPException(status_code=429, detail='Terlalu banyak percobaan masuk. Coba lagi nanti.')
        user = c.execute('SELECT * FROM users WHERE username=? AND active=1 AND password_hash IS NOT NULL',(username,)).fetchone()
        ok = False
        if user and password:
            try:
                ok = PW.verify(user['password_hash'], password)
            except (VerifyMismatchError, InvalidHashError):
                pass
        if not ok:
            c.execute('INSERT INTO attempts(ip,username,created_at) VALUES(?,?,?)',(ip,username,now))
            resp=render('login.html', csrf=request.cookies.get('tna_pre_csrf'), error='Nama pengguna atau kata sandi tidak sesuai.')
            resp.status_code=401
            return resp
        token = secrets.token_urlsafe(48)
        csrf = secrets.token_urlsafe(32)
        c.execute('INSERT INTO sessions(token_hash,user_id,csrf,created_at,expires_at) VALUES(?,?,?,?,?)',
                  (digest(token),user['id'],csrf,now,now+SESSION_AGE))
        c.execute('UPDATE users SET last_login=? WHERE id=?',(now,user['id']))
        c.execute('DELETE FROM attempts WHERE ip=? AND username=?',(ip,username))
    resp = bounce('/admin/dashboard' if user['role']=='admin' else '/set-password' if user['must_change_password'] else '/me')
    resp.set_cookie('tna_session',token,max_age=SESSION_AGE,httponly=True,secure=COOKIE_SECURE,samesite='lax',path='/')
    resp.delete_cookie('tna_pre_csrf',path='/')
    return resp


@app.post('/logout')
async def logout(request: Request):
    user = current_user(request)
    form = await request.form()
    if not hmac.compare_digest(str(form.get('csrf','')),user['csrf']):
        raise HTTPException(status_code=403, detail='Token keamanan tidak sesuai.')
    with db() as c:
        c.execute('DELETE FROM sessions WHERE token_hash=?',(user['session_hash'],))
    resp=bounce('/login')
    resp.delete_cookie('tna_session',path='/')
    return resp


@app.get('/admin/dashboard')
async def admin_dashboard(request: Request):
    user = current_user(request, 'admin')
    return render('admin.html', source=SOURCE, csrf=user['csrf'])


@app.get('/admin/users')
async def admin_users(request: Request):
    user = current_user(request, 'admin')
    with db() as c:
        rows = c.execute('''SELECT id,username,display_name,active,last_login,
            CASE WHEN password_hash IS NOT NULL THEN 1 ELSE 0 END AS has_password,
            must_change_password
            FROM users WHERE role='employee' ORDER BY display_name''').fetchall()
    return render('users.html', users=[dict(r) for r in rows], csrf=user['csrf'])


@app.post('/admin/invite/{user_id}')
async def admin_invite(user_id: int, request: Request):
    admin = current_user(request, 'admin')
    check_csrf(request, admin)
    now=int(time.time())
    with db() as c:
        user=c.execute("SELECT id,username,active FROM users WHERE id=? AND role='employee'",(user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail='Pegawai tidak ditemukan.')
        if not user['active']:
            raise HTTPException(status_code=400, detail='Aktifkan akun pegawai terlebih dahulu.')
        token=secrets.token_urlsafe(40)
        c.execute('DELETE FROM invites WHERE user_id=?',(user_id,))
        c.execute('INSERT INTO invites(token_hash,user_id,created_at,expires_at) VALUES(?,?,?,?)',
                  (digest(token),user_id,now,now+INVITE_AGE))
    # canonical host must be configured behind HTTPS proxy, not trust arbitrary Host header
    public_url=os.environ.get('TNA_PUBLIC_BASE_URL', 'http://localhost:8000').rstrip('/')
    return {'username': user['username'], 'url':public_url+'/activate?token='+quote(token), 'expires_in_hours':24}


@app.post('/admin/initial-password/{user_id}')
async def admin_initial_password(user_id: int, request: Request):
    """Issue a distinct, cryptographically random one-time password.

    The credential is shown once to the authenticated admin, never exported in bulk.
    First sign-in forces a password change before any personal TNA data is served.
    """
    admin = current_user(request, 'admin')
    check_csrf(request, admin)
    initial = secrets.token_urlsafe(24)
    with db() as c:
        employee = c.execute("SELECT id,username,active FROM users WHERE id=? AND role='employee'", (user_id,)).fetchone()
        if not employee:
            raise HTTPException(status_code=404, detail='Pegawai tidak ditemukan.')
        if not employee['active']:
            raise HTTPException(status_code=400, detail='Akun pegawai sedang nonaktif.')
        c.execute('UPDATE users SET password_hash=?, must_change_password=1 WHERE id=?', (PW.hash(initial), user_id))
        c.execute('DELETE FROM sessions WHERE user_id=?', (user_id,))
        c.execute('DELETE FROM invites WHERE user_id=?', (user_id,))
    return {'username': employee['username'], 'temporary_password': initial,
            'message': 'Password awal hanya ditampilkan kali ini. Sampaikan secara pribadi. Pegawai wajib menggantinya saat masuk pertama.'}


@app.get('/set-password', response_class=HTMLResponse)
async def set_password_get(request: Request):
    user = current_user(request, 'employee')
    if not user['must_change_password']:
        return bounce('/me')
    return render('set_password.html', username=user['username'], csrf=user['csrf'], error=None)


@app.post('/set-password')
async def set_password_post(request: Request):
    user = current_user(request, 'employee')
    if not user['must_change_password']:
        return bounce('/me')
    form = await request.form()
    if not hmac.compare_digest(str(form.get('csrf','')), user['csrf']):
        raise HTTPException(status_code=403, detail='Validasi keamanan gagal.')
    pw = str(form.get('password', ''))
    pw2 = str(form.get('password_confirm', ''))
    err = None
    if len(pw) < 12 or len(pw) > 256:
        err = 'Password pribadi harus terdiri dari 12 sampai 256 karakter.'
    elif not hmac.compare_digest(pw, pw2):
        err = 'Konfirmasi password tidak sesuai.'
    else:
        with db() as c:
            previous = c.execute('SELECT password_hash FROM users WHERE id=?', (user['id'],)).fetchone()
            try:
                if previous and PW.verify(previous['password_hash'], pw):
                    err = 'Password baru harus berbeda dari password awal.'
            except (VerifyMismatchError, InvalidHashError):
                pass
    if err:
        r = render('set_password.html', username=user['username'], csrf=user['csrf'], error=err)
        r.status_code = 400
        return r
    with db() as c:
        c.execute('UPDATE users SET password_hash=?, must_change_password=0 WHERE id=?', (PW.hash(pw), user['id']))
    return bounce('/me')


@app.post('/admin/active/{user_id}')
async def admin_active(user_id:int, request:Request):
    admin=current_user(request,'admin')
    check_csrf(request,admin)
    payload=await request.json()
    if type(payload.get('active')) is not bool:
        raise HTTPException(status_code=400, detail='Status akun tidak sah.')
    with db() as c:
        user=c.execute("SELECT id FROM users WHERE id=? AND role='employee'",(user_id,)).fetchone()
        if not user:raise HTTPException(status_code=404,detail='Pegawai tidak ditemukan.')
        c.execute('UPDATE users SET active=? WHERE id=?',(int(payload['active']),user_id))
        if not payload['active']:
            c.execute('DELETE FROM sessions WHERE user_id=?',(user_id,))
            c.execute('DELETE FROM invites WHERE user_id=?',(user_id,))
    return {'ok': True}


@app.get('/activate')
async def activate_get(request: Request, token: str = ''):
    if not token or len(token)<40:
        return render('activate.html', error='Tautan aktivasi tidak valid.', username=None, token='', csrf='')
    with db() as c:
        u=c.execute('''SELECT u.username FROM invites i JOIN users u ON u.id=i.user_id
                        WHERE i.token_hash=? AND i.used_at IS NULL AND i.expires_at>? AND u.active=1''',
                    (digest(token),int(time.time()))).fetchone()
    if not u:
        return render('activate.html', error='Tautan aktivasi kedaluwarsa atau sudah digunakan.', username=None, token='', csrf='')
    csrf=request.cookies.get('tna_pre_csrf') or secrets.token_urlsafe(32)
    resp=render('activate.html', error=None, username=u['username'], token=token, csrf=csrf)
    resp.set_cookie('tna_pre_csrf',csrf,max_age=3600,secure=COOKIE_SECURE,httponly=True,samesite='lax',path='/')
    return resp


@app.post('/activate')
async def activate_post(request: Request):
    form=await request.form()
    check_pre_csrf(request,form)
    token=str(form.get('token',''))
    pw=str(form.get('password',''))
    if len(pw)<12 or len(pw)>256 or not hmac.compare_digest(pw,str(form.get('password_confirm',''))):
        return render('activate.html',error='Kata sandi minimal 12 karakter dan harus sama pada kedua isian.',username=None,token='',csrf='')
    now=int(time.time())
    with db() as c:
        invite=c.execute('''SELECT i.user_id FROM invites i JOIN users u ON u.id=i.user_id
            WHERE i.token_hash=? AND i.used_at IS NULL AND i.expires_at>? AND u.active=1''',
            (digest(token),now)).fetchone()
        if not invite:
            return render('activate.html',error='Tautan aktivasi tidak berlaku.',username=None,token='',csrf='')
        c.execute('UPDATE users SET password_hash=?, must_change_password=0 WHERE id=?',(PW.hash(pw),invite['user_id']))
        c.execute('UPDATE invites SET used_at=? WHERE token_hash=?',(now,digest(token)))
        c.execute('DELETE FROM sessions WHERE user_id=?',(invite['user_id'],))
    resp=bounce('/login')
    resp.delete_cookie('tna_pre_csrf',path='/')
    return resp


@app.get('/me')
async def employee_dashboard(request: Request):
    user=current_user(request, 'employee')
    if user['must_change_password']:
        return bounce('/set-password')
    return render('employee.html', username=user['username'], csrf=user['csrf'])


@app.get('/api/me')
async def api_me(request: Request):
    user=current_user(request, 'employee')
    if user['must_change_password']:
        raise HTTPException(status_code=403, detail='Ganti password awal sebelum mengakses data TNA.')
    # The employee ID comes solely from authenticated server-side session.
    # Request parameters, URL names and user-supplied IDs are ignored.
    person=BY_ID.get(str(user['employee_id']))
    if person is None:
        raise HTTPException(status_code=404,detail='Data pegawai tidak tersedia.')
    return JSONResponse(person)


@app.get('/api/admin/data')
async def api_admin_data(request: Request):
    current_user(request, 'admin')
    return JSONResponse(SOURCE)


@app.get('/robots.txt')
async def robots():
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse('User-agent: *\nDisallow: /\n')

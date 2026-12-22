\
"""Local administrative utility — create separate Pimpinan/Kepegawaian admin accounts."""
import getpass
import sys
import time
from app import db, init_db, PW


def create_admin(default_username=None, display_name=None):
    default_username = default_username or 'admin.pimpinan'
    username = input(f'Username [{default_username}]: ').strip().lower() or default_username
    if not (3 <= len(username) <= 64) or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789._-' for c in username):
        raise SystemExit('Username harus 3–64 karakter, hanya huruf, angka, titik, garis bawah/tanda hubung.')
    display_name = display_name or input('Nama atau unit Administrator: ').strip() or 'Administrator TNA'
    with db() as c:
        existing = c.execute('SELECT role FROM users WHERE username=?',(username,)).fetchone()
        if existing and existing['role'] != 'admin':
            raise SystemExit('Username tersebut telah digunakan oleh akun pegawai. Pilih username lain.')
    password = getpass.getpass('Password Administrator (minimal 12 karakter): ')
    confirm = getpass.getpass('Ulangi password: ')
    if not (12 <= len(password) <= 256) or password != confirm:
        raise SystemExit('Password harus 12–256 karakter dan cocok dengan konfirmasinya.')
    with db() as c:
        c.execute("""INSERT INTO users(username,display_name,role,employee_id,password_hash,active,created_at)
            VALUES(?,?,'admin',NULL,?,1,?)
            ON CONFLICT(username) DO UPDATE SET display_name=excluded.display_name,
            password_hash=excluded.password_hash,active=1 WHERE users.role='admin' """,
            (username, display_name, PW.hash(password), int(time.time())))
        admin = c.execute('SELECT id FROM users WHERE username=? AND role=\'admin\'', (username,)).fetchone()
        c.execute('DELETE FROM sessions WHERE user_id=?', (admin['id'],))
    print(f'Akun {display_name} berhasil dibuat: {username} (password tidak ditampilkan).')


def setup_admins():
    print('=== Buat akun akses Pimpinan ===')
    create_admin('admin.pimpinan', 'Pimpinan Sekretariat BPSDMP')
    print('\n=== Buat akun akses Kepegawaian ===')
    create_admin('admin.kepegawaian', 'Pengelola Kepegawaian Sekretariat BPSDMP')
    print('\nAkun Pimpinan dan Kepegawaian memiliki peran Administrator, dengan password masing-masing.')


def list_users():
    with db() as c:
        for r in c.execute('SELECT username,display_name,role,active,(password_hash IS NOT NULL) AS ready FROM users ORDER BY role,display_name'):
            state = 'aktif' if r['ready'] and r['active'] else 'belum aktivasi' if r['active'] else 'nonaktif'
            print(f"{r['username']:<38} | {r['display_name'][:35]:<35} | {r['role']:<8} | {state}")


if __name__ == '__main__':
    init_db()
    if len(sys.argv)<2:
        print('Perintah: python manage.py setup-admins | add-admin | init-admin | list-users')
    elif sys.argv[1] == 'setup-admins':
        setup_admins()
    elif sys.argv[1] == 'add-admin':
        create_admin()
    elif sys.argv[1] == 'init-admin':
        create_admin('admin.pimpinan','Pimpinan Sekretariat BPSDMP')
    elif sys.argv[1] == 'list-users':
        list_users()
    else:
        raise SystemExit('Perintah tidak dikenal.')

"""Administrator-only local bootstrap tool. Never commit generated DB or passwords."""
import getpass
import sys
import time
from app import db, init_db, PW


def create_admin():
    username=input('Username Administrator [admin.tna]: ').strip().lower() or 'admin.tna'
    if len(username)<3 or len(username)>64:raise SystemExit('Username minimal 3 maksimal 64 karakter.')
    pw=getpass.getpass('Password Administrator (minimal 12 karakter): ')
    pw2=getpass.getpass('Ulangi password: ')
    if pw!=pw2 or len(pw)<12:raise SystemExit('Password tidak sesuai atau kurang dari 12 karakter.')
    with db() as c:
        c.execute('''INSERT INTO users(username,display_name,role,employee_id,password_hash,active,created_at)
            VALUES(?,?,'admin',NULL,?,1,?)
            ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash,active=1''',
            (username,'Administrator TNA',PW.hash(pw),int(time.time())))
        user=c.execute('SELECT id FROM users WHERE username=?',(username,)).fetchone()
        c.execute('DELETE FROM sessions WHERE user_id=?',(user['id'],))
    print('Akun administrator aktif. Password tidak dicetak dan tidak disimpan di kode.')


def list_users():
    with db() as c:
        for r in c.execute('SELECT username,display_name,role,active,(password_hash IS NOT NULL) AS ready FROM users ORDER BY role,display_name'):
            print(f"{r['username']:<38} | {r['display_name'][:33]:<33} | {r['role']:<8} | {'aktif' if r['ready'] and r['active'] else 'belum aktivasi' if r['active'] else 'nonaktif'}")

if __name__=='__main__':
    if len(sys.argv)<2:
        print('Pemakaian: python manage.py init-admin | list-users')
    elif sys.argv[1]=='init-admin':create_admin()
    elif sys.argv[1]=='list-users':list_users()
    else: raise SystemExit('Perintah tidak dikenal.')

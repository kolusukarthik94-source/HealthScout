"""Transactional, private in-app notifications. No external delivery is attempted."""
import time


def notify_booking(conn, appointment_id, event):
    row=conn.execute('SELECT user_id,hospital_id FROM appointments WHERE id=?',(appointment_id,)).fetchone()
    if not row:
        return
    recipients={r[0] for r in conn.execute("SELECT id FROM users WHERE is_active=1 AND hospital_id=? AND role IN ('hospital_admin','receptionist')",(row['hospital_id'],))}
    if row['user_id']:
        recipients.add(row['user_id'])
    conn.executemany('INSERT OR IGNORE INTO notifications(user_id,appointment_id,event) VALUES (?,?,?)',
                     [(user_id,appointment_id,event) for user_id in recipients])


def expire_pending(conn):
    ids=[row[0] for row in conn.execute("SELECT id FROM appointments WHERE status='pending' AND expires_at IS NOT NULL AND expires_at<=?",(int(time.time()),))]
    for identifier in ids:
        conn.execute("UPDATE appointments SET status='expired' WHERE id=?",(identifier,))
        notify_booking(conn,identifier,'expired')
    return len(ids)


def messages(user):
    from backend.app.models.database import db
    db.expire_pending_appointments()
    # Recheck present-day scope: demoted staff cannot read old hospital messages.
    with db.get_connection() as conn:
        rows=conn.execute('''SELECT n.*,a.user_id AS owner_id,a.hospital_id FROM notifications n
            JOIN appointments a ON a.id=n.appointment_id WHERE n.user_id=? ORDER BY n.id DESC LIMIT 200''',(user['user_id'],)).fetchall()
    return [dict(r) for r in rows if r['owner_id']==user['user_id'] or user['role']=='superadmin' or
            (user['role'] in ('hospital_admin','receptionist') and user['hospital_id']==r['hospital_id'])]

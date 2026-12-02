"""Create a staff account locally; credentials are never accepted as CLI arguments."""
import argparse
import getpass
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.models.database import db
from backend.app.models.entities import UserRole


def main():
    parser=argparse.ArgumentParser(description='Create a HealthScout staff account.')
    parser.add_argument('--username',required=True)
    parser.add_argument('--email',required=True)
    parser.add_argument('--full-name',required=True)
    parser.add_argument('--role',choices=['superadmin','hospital_admin','bed_operator','receptionist'],default='superadmin')
    parser.add_argument('--hospital-id',type=int)
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]{3,64}',args.username):
        parser.error('Username must be 3–64 letters, numbers, periods, hyphens or underscores.')
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',args.email) or len(args.email)>254:
        parser.error('A valid email is required.')
    if not 2<=len(args.full_name.strip())<=120:
        parser.error('Full name must be 2–120 characters.')
    if args.role!='superadmin' and (not args.hospital_id or not db.get_hospital_by_id(args.hospital_id)):
        parser.error('Hospital staff need an existing --hospital-id.')
    if args.role=='superadmin' and args.hospital_id:
        parser.error('--hospital-id is only for hospital staff.')
    password=getpass.getpass('New password (12–128 characters): ')
    if not 12<=len(password)<=128:
        parser.error('Password must be 12–128 characters.')
    if password!=getpass.getpass('Repeat password: '):
        parser.error('Passwords do not match.')
    try:
        db.create_user(args.username,args.email.strip().lower(),password,args.full_name.strip(),
                       UserRole(args.role),args.hospital_id)
    except ValueError as exc:
        parser.error(str(exc))
    print('Staff account created. Sign in through the application.')

if __name__=='__main__':
    main()

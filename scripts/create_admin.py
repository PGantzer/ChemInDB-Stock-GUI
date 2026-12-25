"""Create an administrator of the GUI, asking for the name and the barcode.

With Docker, from the folder of compose.yaml:  docker compose run --rm gui python scripts/create_admin.py
Without Docker, from the GUI folder:           poetry run python scripts/create_admin.py
"""
import sys
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.orm import Session

from chemindb_stock import User, make_engine, run_alembic_upgrade


def main():
    run_alembic_upgrade()   # creates the tables if the GUI was never started
    with Session(make_engine()) as session:
        admins = session.scalars(select(User.name).where(User.type == 'admin')).all()
        print('Existing administrators:', ', '.join(admins) if admins else 'none')

        name = input('Name of the new administrator: ').strip()
        if not name:
            sys.exit('No name given: nothing created.')
        if session.scalar(select(User).where(User.name == name)):
            sys.exit(f'A user named {name!r} already exists: nothing created.')

        # the barcode works as a password: not shown, asked twice
        barcode = getpass('Barcode (typed or scanned, not shown): ').strip()
        if not barcode or barcode != getpass('Same barcode again: ').strip():
            sys.exit('Empty or different barcodes: nothing created.')
        if User.get(barcode, session):
            sys.exit('This barcode already belongs to a user: nothing created.')

        session.add(User(name=name, barcode=barcode, type='admin'))
        session.commit()
    print(f'Administrator {name!r} created. Other users are added on the Users page (/users).')


if __name__ == '__main__':
    main()
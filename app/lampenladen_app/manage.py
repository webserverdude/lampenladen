"""Maintenance commands: python -m lampenladen_app.manage init|reset|outbox"""

import sys

from .database import connect, rebuild


def main(command):
    db = connect()
    if command == "init":
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'users'").fetchone():
            rebuild(db)
    elif command == "reset":
        rebuild(db)
        print("Database reset to the seed data. All sessions are logged out.")
    elif command == "outbox":
        rows = db.execute("SELECT * FROM outbox ORDER BY id").fetchall()
        for row in rows:
            print(f"--- {row['created_at']}  To: {row['recipient']}\nSubject: {row['subject']}\n\n{row['body']}\n")
        if not rows:
            print("The outbox is empty.")
    else:
        sys.exit("usage: python -m lampenladen_app.manage init|reset|outbox")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else "")

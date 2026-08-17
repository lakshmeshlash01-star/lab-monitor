"""
Helper script to create or update admin credentials.
Usage (interactive): python create_admin.py
Usage (command-line): python create_admin.py --email admin@lab.com --password newpassword123 --name "Admin Name"
"""
import argparse
import getpass
import sys
import bcrypt
from db import get_connection, get_dict_cursor


def update_or_create_admin(email, password, full_name=None, old_email=None):
    email = email.strip().lower()
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        
        # Check if updating an existing email to a new email
        target_email = (old_email or email).strip().lower()
        cur.execute("SELECT id, email FROM admins WHERE email = %s", (target_email,))
        existing = cur.fetchone()

        if existing:
            if full_name:
                cur.execute(
                    "UPDATE admins SET email = %s, password_hash = %s, full_name = %s WHERE id = %s",
                    (email, password_hash, full_name, existing["id"])
                )
            else:
                cur.execute(
                    "UPDATE admins SET email = %s, password_hash = %s WHERE id = %s",
                    (email, password_hash, existing["id"])
                )
            conn.commit()
            print(f"[SUCCESS] Updated credentials for admin '{email}'.")
        else:
            cur.execute(
                "INSERT INTO admins (email, password_hash, full_name) VALUES (%s, %s, %s)",
                (email, password_hash, full_name or "Lab Administrator")
            )
            conn.commit()
            print(f"[SUCCESS] Created new admin '{email}'.")
        cur.close()
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Create or update lab monitor admin account.")
    parser.add_argument("--email", help="Admin email address")
    parser.add_argument("--password", help="Admin password")
    parser.add_argument("--name", help="Admin full name")
    parser.add_argument("--old-email", help="Original email if changing email address")

    args = parser.parse_args()

    if args.email and args.password:
        update_or_create_admin(args.email, args.password, args.name, args.old_email)
        return

    print("=== Admin Credential Manager ===")
    email = input("Admin email: ").strip().lower()
    full_name = input("Full name (press Enter to keep current/default): ").strip() or None
    password = getpass.getpass("New Password: ")
    confirm = getpass.getpass("Confirm New Password: ")

    if password != confirm:
        print("[ERROR] Passwords do not match.")
        sys.exit(1)

    update_or_create_admin(email, password, full_name)


if __name__ == "__main__":
    main()


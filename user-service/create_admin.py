import sys, getpass
from app import create_user
login = sys.argv[1] if len(sys.argv) > 1 else input("admin login: ")
pw = getpass.getpass("password (min 8): ")
create_user(login, pw, "admin")
print("admin created:", login)

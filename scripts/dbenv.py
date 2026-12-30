"""Turns DATABASE_URL into client environment variables, keeping the password off the command line."""
import os
import shlex
from urllib.parse import unquote, urlsplit

u = urlsplit(os.environ["DATABASE_URL"])
q, user, password, db = shlex.quote, unquote(u.username or ""), unquote(u.password or ""), u.path[1:]
if u.scheme.startswith("postgresql"):
    for name, value in {"HOST": u.hostname, "PORT": str(u.port or 5432), "USER": user,
                        "PASSWORD": password, "DATABASE": db}.items():
        print(f"export PG{name}={q(value)}")
else:
    print(f"export MYSQL_PWD={q(password)}")
    print(f"set -- -h {q(u.hostname)} -P {u.port or 3306} -u {q(user)} {q(db)}")

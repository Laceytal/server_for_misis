import os, sqlite3, hashlib, secrets, time, re
from fastapi import FastAPI, HTTPException, Header, Depends
from pydantic import BaseModel

DB = os.getenv("DB_PATH", "/data/users.db")
ITER = 600_000
TTL = 3600
app = FastAPI(title="User Service")

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    return c

def init():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, login TEXT UNIQUE, salt BLOB, hash BLOB, role TEXT DEFAULT 'user');
        CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER, expires REAL);
        CREATE TABLE IF NOT EXISTS favorites(user_id INTEGER, product_id INTEGER, PRIMARY KEY(user_id, product_id));
        """)
init()

def hash_pw(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITER)
def th(t): return hashlib.sha256(t.encode()).hexdigest()

class Cred(BaseModel):
    login: str
    password: str

def create_user(login, pw, role="user"):
    salt = secrets.token_bytes(16)
    with db() as c:
        c.execute("INSERT INTO users(login,salt,hash,role) VALUES(?,?,?,?)", (login, salt, hash_pw(pw, salt), role))

def current_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Not authenticated")
    t = th(authorization[7:])
    with db() as c:
        r = c.execute("SELECT u.id,u.login,u.role,s.expires FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?", (t,)).fetchone()
    if not r or r["expires"] < time.time():
        raise HTTPException(401, "Invalid or expired token")
    return dict(id=r["id"], login=r["login"], role=r["role"])

@app.get("/health")
def health(): return {"status": "ok"}

@app.post("/api/auth/register", status_code=201)
def register(c: Cred):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,32}", c.login): raise HTTPException(422, "Login: 3-32 chars, a-z 0-9 _")
    if not 8 <= len(c.password) <= 128: raise HTTPException(422, "Password: 8-128 chars")
    try: create_user(c.login, c.password)
    except sqlite3.IntegrityError: raise HTTPException(409, "Login already taken")
    return {"login": c.login}

@app.post("/api/auth/login")
def login(c: Cred):
    with db() as d:
        u = d.execute("SELECT * FROM users WHERE login=?", (c.login,)).fetchone()
        if not u or not secrets.compare_digest(u["hash"], hash_pw(c.password, u["salt"])):
            raise HTTPException(401, "Wrong login or password")
        tok = secrets.token_urlsafe(32)
        d.execute("INSERT INTO sessions VALUES(?,?,?)", (th(tok), u["id"], time.time() + TTL))
    return {"token": tok, "role": u["role"], "expires_in": TTL}

@app.post("/api/auth/logout")
def logout(authorization: str = Header(default=""), user=Depends(current_user)):
    with db() as c: c.execute("DELETE FROM sessions WHERE token_hash=?", (th(authorization[7:]),))
    return {"ok": True}

@app.get("/api/auth/verify")
def verify(user=Depends(current_user)): return user

@app.get("/api/favorites")
def fav_list(user=Depends(current_user)):
    with db() as c:
        return [r["product_id"] for r in c.execute("SELECT product_id FROM favorites WHERE user_id=?", (user["id"],))]

@app.put("/api/favorites/{pid}")
def fav_add(pid: int, user=Depends(current_user)):
    with db() as c: c.execute("INSERT OR IGNORE INTO favorites VALUES(?,?)", (user["id"], pid))
    return {"ok": True}

@app.delete("/api/favorites/{pid}")
def fav_del(pid: int, user=Depends(current_user)):
    with db() as c: c.execute("DELETE FROM favorites WHERE user_id=? AND product_id=?", (user["id"], pid))
    return {"ok": True}

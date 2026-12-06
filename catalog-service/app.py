import os, sqlite3, json, urllib.request, urllib.error
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Depends, Query
from pydantic import BaseModel, Field

DB = os.getenv("DB_PATH", "/data/catalog.db")
USER_URL = os.getenv("USER_SERVICE_URL", "http://user-service:8001")
app = FastAPI(title="Catalog Service")

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    return c

SEED = [
 ("Catan","strategy",3,4,60,3500,"Classic trading and building game."),
 ("Carcassonne","strategy",2,5,45,2200,"Tile-laying game in medieval France."),
 ("Dixit","party",3,8,30,2800,"Storytelling with beautiful cards."),
 ("Codenames","party",4,8,15,1800,"Two teams of spies, one-word clues."),
 ("Pandemic","coop",2,4,45,3900,"Cooperative fight against global diseases."),
 ("Ticket to Ride","family",2,5,60,3700,"Build train routes across the map."),
 ("Mafia","party",6,15,40,900,"Classic social deduction game."),
 ("Gloomhaven","coop",1,4,120,12000,"Campaign dungeon crawler."),
]

def init():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, category TEXT,
          min_players INT, max_players INT, minutes INT, price INT, description TEXT)""")
        if c.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            c.executemany("INSERT INTO products(name,category,min_players,max_players,minutes,price,description) VALUES(?,?,?,?,?,?,?)", SEED)
init()

class Product(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(pattern="^(strategy|party|coop|family)$")
    min_players: int = Field(ge=1, le=20)
    max_players: int = Field(ge=1, le=20)
    minutes: int = Field(ge=1, le=600)
    price: int = Field(ge=0, le=1_000_000)
    description: str = Field(default="", max_length=1000)

def admin(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "): raise HTTPException(401, "Not authenticated")
    req = urllib.request.Request(USER_URL + "/api/auth/verify", headers={"Authorization": authorization})
    try:
        with urllib.request.urlopen(req, timeout=3) as r: u = json.load(r)
    except urllib.error.HTTPError: raise HTTPException(401, "Invalid token")
    except Exception: raise HTTPException(503, "User service unavailable")
    if u["role"] != "admin": raise HTTPException(403, "Admin only")
    return u

@app.get("/health")
def health(): return {"status": "ok"}

@app.get("/api/products")
def list_products(q: Optional[str] = Query(None, max_length=50), category: Optional[str] = Query(None, max_length=20)):
    sql, p = "SELECT * FROM products WHERE 1=1", []
    if q: sql += " AND name LIKE ?"; p.append(f"%{q}%")
    if category: sql += " AND category=?"; p.append(category)
    with db() as c: return [dict(r) for r in c.execute(sql + " ORDER BY id", p)]

@app.get("/api/products/{pid}")
def get_product(pid: int):
    with db() as c: r = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not r: raise HTTPException(404, "Not found")
    return dict(r)

@app.post("/api/products", status_code=201)
def create(p: Product, _=Depends(admin)):
    with db() as c:
        cur = c.execute("INSERT INTO products(name,category,min_players,max_players,minutes,price,description) VALUES(?,?,?,?,?,?,?)",
                        (p.name, p.category, p.min_players, p.max_players, p.minutes, p.price, p.description))
    return {"id": cur.lastrowid}

@app.put("/api/products/{pid}")
def update(pid: int, p: Product, _=Depends(admin)):
    with db() as c:
        cur = c.execute("UPDATE products SET name=?,category=?,min_players=?,max_players=?,minutes=?,price=?,description=? WHERE id=?",
                        (p.name, p.category, p.min_players, p.max_players, p.minutes, p.price, p.description, pid))
    if not cur.rowcount: raise HTTPException(404, "Not found")
    return {"ok": True}

@app.delete("/api/products/{pid}")
def delete(pid: int, _=Depends(admin)):
    with db() as c: cur = c.execute("DELETE FROM products WHERE id=?", (pid,))
    if not cur.rowcount: raise HTTPException(404, "Not found")
    return {"ok": True}

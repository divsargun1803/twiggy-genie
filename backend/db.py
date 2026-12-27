import os, sqlite3, hashlib
from dotenv import load_dotenv
from pathlib import Path
from contextlib import contextmanager

def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()

load_dotenv(Path(__file__).resolve().parent.parent / '.env')
DB_PATH = os.getenv("DATABASE_PATH", str(Path(__file__).resolve().parent / "twiggy.db"))

@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
          id TEXT PRIMARY KEY, email TEXT UNIQUE, password_hash TEXT, name TEXT,
          city TEXT NOT NULL, diet TEXT NOT NULL, allergens TEXT NOT NULL DEFAULT '[]',
          budget INTEGER NOT NULL DEFAULT 500, address TEXT DEFAULT '', lat REAL, lng REAL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS api_tokens (
          token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS carts (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS cart_items (
          id INTEGER PRIMARY KEY AUTOINCREMENT, cart_id TEXT NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
          dish_id TEXT NOT NULL, restaurant_id TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity > 0),
          UNIQUE(cart_id, dish_id)
        );
        CREATE TABLE IF NOT EXISTS confirmations (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), cart_hash TEXT NOT NULL,
          total INTEGER NOT NULL, expires_at REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0, high_value_approved INTEGER NOT NULL DEFAULT 0,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS orders (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), status TEXT NOT NULL,
          total INTEGER NOT NULL, address TEXT NOT NULL, items_json TEXT NOT NULL,
          eta_minutes INTEGER NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL
        );
        ''')
        cols=[r['name'] for r in c.execute('PRAGMA table_info(confirmations)').fetchall()]
        if 'high_value_approved' not in cols:
            c.execute('ALTER TABLE confirmations ADD COLUMN high_value_approved INTEGER NOT NULL DEFAULT 0')
        c.executescript('''
        CREATE TABLE IF NOT EXISTS restaurants (
          id TEXT PRIMARY KEY, name TEXT, city TEXT, cuisine TEXT, description TEXT,
          lat REAL, lng REAL, rating REAL, open_hours TEXT, is_open INTEGER, price_band INTEGER
        );
        CREATE TABLE IF NOT EXISTS dishes (
          id TEXT PRIMARY KEY, restaurant_id TEXT, name TEXT, veg_type TEXT,
          jain_friendly INTEGER, spice_level INTEGER, allergens TEXT, price INTEGER,
          prep_minutes INTEGER, rating REAL
        );
        CREATE INDEX IF NOT EXISTS idx_restaurants_city ON restaurants(city);
        CREATE INDEX IF NOT EXISTS idx_dishes_restaurant ON dishes(restaurant_id);
        ''')

CREATE TABLE teams (id INTEGER PRIMARY KEY, name TEXT NOT NULL, credit_cents INTEGER NOT NULL DEFAULT 0);
CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT, password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'member', team_id INTEGER NOT NULL REFERENCES teams(id), created_at INTEGER);
CREATE TABLE resets (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires_at INTEGER NOT NULL);
CREATE TABLE invoices (id INTEGER PRIMARY KEY, team_id INTEGER NOT NULL REFERENCES teams(id), number TEXT, customer TEXT, note TEXT,
                       total_cents INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'open', issued_at INTEGER);
CREATE TABLE coupons (id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, value_cents INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE coupon_uses (id INTEGER PRIMARY KEY, coupon_id INTEGER NOT NULL, team_id INTEGER NOT NULL);

import sqlite3
import os
import json
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "trades.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            side TEXT NOT NULL,
            price REAL NOT NULL,
            quantity REAL NOT NULL,
            value REAL NOT NULL,
            strategy TEXT NOT NULL,
            reason TEXT,
            timestamp TEXT NOT NULL,
            pnl REAL DEFAULT 0,
            is_paper INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS portfolio (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            quantity REAL NOT NULL DEFAULT 0,
            avg_entry_price REAL NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS optimization_cache (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol      TEXT NOT NULL,
            timeframe   TEXT NOT NULL DEFAULT '1d',
            mode        TEXT NOT NULL DEFAULT 'fast',
            results_json TEXT NOT NULL,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(symbol, timeframe, mode)
        );

        CREATE TABLE IF NOT EXISTS paper_sessions (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT NOT NULL DEFAULT 'Session',
            symbol          TEXT NOT NULL,
            timeframe       TEXT NOT NULL DEFAULT '4h',
            strategy_name   TEXT NOT NULL,
            strategy_params TEXT NOT NULL DEFAULT '{}',
            initial_capital REAL NOT NULL DEFAULT 1000.0,
            stop_loss_pct   REAL NOT NULL DEFAULT 0.03,
            take_profit_pct REAL NOT NULL DEFAULT 0.06,
            status          TEXT NOT NULL DEFAULT 'active',
            last_candle_ts  INTEGER DEFAULT 0,
            last_signal     TEXT DEFAULT 'hold',
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS paper_signals (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id  INTEGER NOT NULL,
            candle_ts   INTEGER NOT NULL,
            action      TEXT NOT NULL,
            price       REAL NOT NULL,
            reason      TEXT DEFAULT '',
            recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES paper_sessions(id)
        );

        CREATE TABLE IF NOT EXISTS paper_positions (
            session_id   INTEGER NOT NULL UNIQUE,
            entry_price  REAL NOT NULL,
            entry_time   INTEGER NOT NULL,
            quantity     REAL NOT NULL DEFAULT 0,
            entry_reason TEXT DEFAULT '',
            FOREIGN KEY (session_id) REFERENCES paper_sessions(id)
        );

        CREATE TABLE IF NOT EXISTS paper_trades (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id  INTEGER NOT NULL,
            entry_price REAL NOT NULL,
            entry_time  INTEGER NOT NULL,
            exit_price  REAL NOT NULL,
            exit_time   INTEGER NOT NULL,
            pnl         REAL NOT NULL,
            pnl_pct     REAL NOT NULL,
            exit_reason TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES paper_sessions(id)
        );

        CREATE TABLE IF NOT EXISTS watchlist (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol    TEXT NOT NULL UNIQUE,
            timeframe TEXT NOT NULL DEFAULT '1d',
            added_at  TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS user_strategy_config (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol        TEXT NOT NULL,
            strategy_name TEXT NOT NULL,
            params        TEXT NOT NULL DEFAULT '{}',
            sl_pct        REAL NOT NULL DEFAULT 3.0,
            tp_pct        REAL NOT NULL DEFAULT 6.0,
            updated_at    TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(symbol, strategy_name)
        );
    """)
    conn.commit()
    conn.close()


def save_trade(symbol, side, price, quantity, strategy, reason="", is_paper=True):
    conn = get_connection()
    value = price * quantity
    conn.execute("""
        INSERT INTO trades (symbol, side, price, quantity, value, strategy, reason, timestamp, is_paper)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (symbol, side, price, quantity, value, strategy, reason,
          datetime.utcnow().isoformat(), 1 if is_paper else 0))
    conn.commit()
    conn.close()


def get_trades(limit=50):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM trades ORDER BY timestamp DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_portfolio():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM portfolio").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Optimization cache
# ---------------------------------------------------------------------------

def save_optimization_cache(symbol: str, timeframe: str, mode: str, results: dict):
    conn = get_connection()
    conn.execute("""
        INSERT INTO optimization_cache (symbol, timeframe, mode, results_json, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(symbol, timeframe, mode) DO UPDATE SET
            results_json = excluded.results_json,
            created_at   = excluded.created_at
    """, (symbol, timeframe, mode, json.dumps(results, ensure_ascii=False),
          datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()


def load_optimization_cache(symbol: str, timeframe: str, mode: str) -> dict | None:
    conn = get_connection()
    row = conn.execute("""
        SELECT results_json, created_at FROM optimization_cache
        WHERE symbol=? AND timeframe=? AND mode=?
    """, (symbol, timeframe, mode)).fetchone()
    conn.close()
    if row is None:
        return None
    # Expire after 30 days
    created = datetime.fromisoformat(row["created_at"])
    if datetime.utcnow() - created > timedelta(days=30):
        return None
    return json.loads(row["results_json"])


# ---------------------------------------------------------------------------
# Paper trading — sessions
# ---------------------------------------------------------------------------

def create_paper_session(name: str, symbol: str, timeframe: str,
                          strategy_name: str, params: dict,
                          capital: float, sl: float, tp: float) -> int:
    conn = get_connection()
    cur = conn.execute("""
        INSERT INTO paper_sessions
            (name, symbol, timeframe, strategy_name, strategy_params,
             initial_capital, stop_loss_pct, take_profit_pct)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (name, symbol, timeframe, strategy_name, json.dumps(params),
          capital, sl, tp))
    conn.commit()
    session_id = cur.lastrowid
    conn.close()
    return session_id


def get_active_paper_sessions() -> list:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM paper_sessions WHERE status='active'"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_paper_sessions() -> list:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM paper_sessions ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_paper_session(session_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM paper_sessions WHERE id=?", (session_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def stop_paper_session(session_id: int):
    conn = get_connection()
    conn.execute(
        "UPDATE paper_sessions SET status='stopped' WHERE id=?", (session_id,)
    )
    conn.commit()
    conn.close()


def delete_paper_session(session_id: int):
    """Supprime définitivement une session et tous ses enregistrements associés."""
    conn = get_connection()
    conn.executescript(f"""
        DELETE FROM paper_signals   WHERE session_id = {session_id};
        DELETE FROM paper_positions WHERE session_id = {session_id};
        DELETE FROM paper_trades    WHERE session_id = {session_id};
        DELETE FROM paper_sessions  WHERE id         = {session_id};
    """)
    conn.commit()
    conn.close()


def update_paper_session_state(session_id: int, last_candle_ts: int, last_signal: str):
    conn = get_connection()
    conn.execute("""
        UPDATE paper_sessions SET last_candle_ts=?, last_signal=? WHERE id=?
    """, (last_candle_ts, last_signal, session_id))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Paper trading — signals
# ---------------------------------------------------------------------------

def log_paper_signal(session_id: int, candle_ts: int, action: str,
                     price: float, reason: str):
    conn = get_connection()
    conn.execute("""
        INSERT INTO paper_signals (session_id, candle_ts, action, price, reason)
        VALUES (?, ?, ?, ?, ?)
    """, (session_id, candle_ts, action, price, reason))
    conn.commit()
    conn.close()


def get_paper_signals(session_id: int, limit: int = 50) -> list:
    conn = get_connection()
    rows = conn.execute("""
        SELECT * FROM paper_signals WHERE session_id=?
        ORDER BY candle_ts DESC LIMIT ?
    """, (session_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Paper trading — positions
# ---------------------------------------------------------------------------

def get_paper_position(session_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM paper_positions WHERE session_id=?", (session_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def open_paper_position(session_id: int, entry_price: float, entry_time: int,
                        quantity: float, reason: str):
    conn = get_connection()
    conn.execute("""
        INSERT OR REPLACE INTO paper_positions
            (session_id, entry_price, entry_time, quantity, entry_reason)
        VALUES (?, ?, ?, ?, ?)
    """, (session_id, entry_price, entry_time, quantity, reason))
    conn.commit()
    conn.close()


def close_paper_position(session_id: int, exit_price: float,
                         exit_time: int, exit_reason: str) -> dict:
    conn = get_connection()
    pos = conn.execute(
        "SELECT * FROM paper_positions WHERE session_id=?", (session_id,)
    ).fetchone()
    if pos is None:
        conn.close()
        return {}
    pos = dict(pos)
    pnl_pct = (exit_price - pos["entry_price"]) / pos["entry_price"] * 100
    pnl = pnl_pct / 100 * pos["entry_price"] * pos["quantity"]
    conn.execute("""
        INSERT INTO paper_trades
            (session_id, entry_price, entry_time, exit_price, exit_time,
             pnl, pnl_pct, exit_reason)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (session_id, pos["entry_price"], pos["entry_time"],
          exit_price, exit_time, pnl, pnl_pct, exit_reason))
    conn.execute("DELETE FROM paper_positions WHERE session_id=?", (session_id,))
    conn.commit()
    conn.close()
    return {"pnl": pnl, "pnl_pct": pnl_pct, "exit_reason": exit_reason}


# ---------------------------------------------------------------------------
# Paper trading — trades
# ---------------------------------------------------------------------------

def get_paper_trades(session_id: int) -> list:
    conn = get_connection()
    rows = conn.execute("""
        SELECT * FROM paper_trades WHERE session_id=?
        ORDER BY exit_time DESC
    """, (session_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Watchlist
# ---------------------------------------------------------------------------

def get_watchlist() -> list:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM watchlist ORDER BY added_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_to_watchlist(symbol: str, timeframe: str = "1d") -> int:
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO watchlist (symbol, timeframe) VALUES (?, ?)",
            (symbol, timeframe)
        )
        conn.commit()
        wid = cur.lastrowid
    except Exception:
        # UNIQUE constraint — already exists, just return existing id
        row = conn.execute(
            "SELECT id FROM watchlist WHERE symbol=?", (symbol,)
        ).fetchone()
        wid = row["id"] if row else -1
    conn.close()
    return wid


def remove_from_watchlist(symbol: str):
    conn = get_connection()
    conn.execute("DELETE FROM watchlist WHERE symbol=?", (symbol,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# User strategy configs (paramètres personnalisés par crypto)
# ---------------------------------------------------------------------------

def save_user_strategy_config(symbol: str, strategy_name: str, params: dict,
                               sl_pct: float = 3.0, tp_pct: float = 6.0):
    conn = get_connection()
    conn.execute("""
        INSERT INTO user_strategy_config (symbol, strategy_name, params, sl_pct, tp_pct, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(symbol, strategy_name) DO UPDATE SET
            params     = excluded.params,
            sl_pct     = excluded.sl_pct,
            tp_pct     = excluded.tp_pct,
            updated_at = excluded.updated_at
    """, (symbol, strategy_name, json.dumps(params), sl_pct, tp_pct,
          datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()


def get_user_strategy_config(symbol: str, strategy_name: str) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM user_strategy_config WHERE symbol=? AND strategy_name=?",
        (symbol, strategy_name)
    ).fetchone()
    conn.close()
    if not row:
        return None
    r = dict(row)
    r["params"] = json.loads(r["params"])
    return r


def get_all_user_strategy_configs(symbol: str) -> list:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM user_strategy_config WHERE symbol=? ORDER BY updated_at DESC",
        (symbol,)
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["params"] = json.loads(d["params"])
        result.append(d)
    return result


def delete_user_strategy_config(symbol: str, strategy_name: str):
    conn = get_connection()
    conn.execute(
        "DELETE FROM user_strategy_config WHERE symbol=? AND strategy_name=?",
        (symbol, strategy_name)
    )
    conn.commit()
    conn.close()

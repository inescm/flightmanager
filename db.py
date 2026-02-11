import sqlite3


# Keep one connection that is shared across the entire app
_CONN = sqlite3.connect("uobairlines.db")
_CONN.execute("PRAGMA foreign_keys = ON;")

def get_connection():
    return _CONN

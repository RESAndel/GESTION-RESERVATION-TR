from __future__ import annotations

import hashlib
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, date, time, timedelta
from pathlib import Path
from typing import Optional

from werkzeug.security import check_password_hash

from logger import logger

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "reservations.db"
LEGACY_DB_PATH = BASE_DIR.parent / "instance" / "database.db"


@dataclass(slots=True)
class UserRecord:
    id: int
    username: str
    role: str


@dataclass(slots=True)
class TerrainRecord:
    id: int
    name: str
    price_per_hour: float


@dataclass(slots=True)
class ReservationRecord:
    id: int
    user_id: int
    terrain_id: int
    date: str
    start_time: str
    duration: int
    total_price: float
    payment_status: str
    created_at: str
    username: str = ""
    terrain_name: str = ""


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database() -> None:
    logger.info("Initialisation de la base de données...")
    with connect() as conn:
        conn.executescript(
            """
            PRAGMA foreign_keys = ON;

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('player', 'admin'))
            );

            CREATE TABLE IF NOT EXISTS terrains (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                price_per_hour REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reservations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                terrain_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                duration INTEGER NOT NULL,
                total_price REAL NOT NULL,
                payment_status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY(terrain_id) REFERENCES terrains(id) ON DELETE CASCADE
            );
            """
        )

        if _database_is_empty(conn):
            if LEGACY_DB_PATH.exists() and _import_legacy_database(conn):
                return
            _seed_demo_data(conn)


def _database_is_empty(conn: sqlite3.Connection) -> bool:
    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    terrain_count = conn.execute("SELECT COUNT(*) FROM terrains").fetchone()[0]
    reservation_count = conn.execute("SELECT COUNT(*) FROM reservations").fetchone()[0]
    return user_count == 0 and terrain_count == 0 and reservation_count == 0


def _seed_demo_data(conn: sqlite3.Connection) -> None:
    admin_id = _insert_user(conn, "admin", "admin123", "admin")
    player_id = _insert_user(conn, "player", "player123", "player")

    terrains = [
        ("Terrain A", 200.0),
        ("Terrain B", 250.0),
        ("Terrain C", 300.0),
    ]
    terrain_ids = []
    for name, price in terrains:
        terrain_ids.append(_insert_terrain(conn, name, price))

    today = date.today()
    _insert_reservation(
        conn,
        user_id=player_id,
        terrain_id=terrain_ids[0],
        res_date=today.isoformat(),
        start_time="18:00",
        duration=2,
        total_price=400.0,
        payment_status="Pending",
    )
    _insert_reservation(
        conn,
        user_id=player_id,
        terrain_id=terrain_ids[1],
        res_date=(today - timedelta(days=8)).isoformat(),
        start_time="19:00",
        duration=1,
        total_price=250.0,
        payment_status="Paid",
    )


def _import_legacy_database(conn: sqlite3.Connection) -> bool:
    try:
        legacy = sqlite3.connect(LEGACY_DB_PATH)
        legacy.row_factory = sqlite3.Row
        legacy_tables = {
            row["name"]
            for row in legacy.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        required = {"user", "terrain", "reservation"}
        if not required.issubset(legacy_tables):
            legacy.close()
            return False

        user_map: dict[int, int] = {}
        terrain_map: dict[int, int] = {}

        for row in legacy.execute("SELECT id, username, password, role FROM user").fetchall():
            new_id = _insert_user(
                conn,
                row["username"],
                row["password"],
                row["role"],
                password_is_hash=True,
            )
            user_map[row["id"]] = new_id

        for row in legacy.execute(
            "SELECT id, name, price_per_hour FROM terrain"
        ).fetchall():
            new_id = _insert_terrain(conn, row["name"], float(row["price_per_hour"]))
            terrain_map[row["id"]] = new_id

        for row in legacy.execute(
            """
            SELECT id, user_id, terrain_id, date, start_time, duration,
                   total_price, payment_status, created_at
            FROM reservation
            """
        ).fetchall():
            _insert_reservation(
                conn,
                user_id=user_map.get(row["user_id"]),
                terrain_id=terrain_map.get(row["terrain_id"]),
                res_date=row["date"],
                start_time=_normalize_time(row["start_time"]),
                duration=int(row["duration"]),
                total_price=float(row["total_price"]),
                payment_status=row["payment_status"] or "Pending",
                created_at=row["created_at"],
            )
        legacy.close()
        return True
    except Exception:
        return False


def _normalize_time(value: object) -> str:
    if isinstance(value, str):
        if len(value) >= 5:
            return value[:5]
        return value
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return "00:00"


def _insert_user(
    conn: sqlite3.Connection,
    username: str,
    password: str,
    role: str,
    password_is_hash: bool = False,
) -> int:
    hashed = password if password_is_hash else hash_password(password)
    cur = conn.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        (username.strip(), hashed, role),
    )
    conn.commit()
    return int(cur.lastrowid)


def _insert_terrain(conn: sqlite3.Connection, name: str, price_per_hour: float) -> int:
    cur = conn.execute(
        "INSERT INTO terrains (name, price_per_hour) VALUES (?, ?)",
        (name.strip(), float(price_per_hour)),
    )
    conn.commit()
    return int(cur.lastrowid)


def _insert_reservation(
    conn: sqlite3.Connection,
    user_id: int,
    terrain_id: int,
    res_date: str,
    start_time: str,
    duration: int,
    total_price: float,
    payment_status: str = "Pending",
    created_at: Optional[str] = None,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO reservations
        (user_id, terrain_id, date, start_time, duration, total_price, payment_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            terrain_id,
            res_date,
            start_time,
            duration,
            total_price,
            payment_status,
            created_at or datetime.utcnow().isoformat(timespec="seconds"),
        ),
    )
    conn.commit()
    return int(cur.lastrowid)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200_000,
    ).hex()
    return f"pbkdf2_sha256$200000${salt}${digest}"


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        if stored_hash.startswith("pbkdf2_sha256$"):
            algorithm, iterations, salt, digest = stored_hash.split("$", 3)
            if algorithm != "pbkdf2_sha256":
                return False
            expected = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt.encode("utf-8"),
                int(iterations),
            ).hex()
            return secrets.compare_digest(expected, digest)
        return check_password_hash(stored_hash, password)
    except Exception:
        return False


def create_user(username: str, password: str, role: str = "player") -> UserRecord:
    username = username.strip()
    logger.info(f"Tentative de création de l'utilisateur : {username} avec le rôle : {role}")
    if not username:
        raise ValueError("Le nom d'utilisateur est requis.")
    if role not in {"player", "admin"}:
        raise ValueError("Rôle invalide.")
    with connect() as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if existing:
            logger.warning(f"Échec de la création de l'utilisateur : {username} (existe déjà)")
            raise ValueError("Ce nom d'utilisateur existe déjà.")
        user_id = _insert_user(conn, username, password, role)
        logger.info(f"Utilisateur créé avec succès : {username} (ID: {user_id})")
        return UserRecord(id=user_id, username=username, role=role)


def authenticate_user(username: str, password: str) -> Optional[UserRecord]:
    logger.info(f"Tentative d'authentification pour l'utilisateur : {username}")
    with connect() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role FROM users WHERE username = ?",
            (username.strip(),),
        ).fetchone()
        if not row:
            logger.warning(f"Authentification échouée : Utilisateur {username} non trouvé")
            return None
        if not verify_password(row["password_hash"], password):
            logger.warning(f"Authentification échouée : Mot de passe invalide pour l'utilisateur {username}")
            return None
        logger.info(f"Utilisateur {username} authentifié avec succès")
        return UserRecord(id=row["id"], username=row["username"], role=row["role"])


def list_terrains() -> list[TerrainRecord]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, name, price_per_hour FROM terrains ORDER BY name COLLATE NOCASE"
        ).fetchall()
        return [
            TerrainRecord(id=row["id"], name=row["name"], price_per_hour=float(row["price_per_hour"]))
            for row in rows
        ]


def add_terrain(name: str, price_per_hour: float) -> TerrainRecord:
    if not name.strip():
        raise ValueError("Le nom du terrain est requis.")
    if price_per_hour <= 0:
        raise ValueError("Le prix du terrain doit être positif.")
    with connect() as conn:
        existing = conn.execute(
            "SELECT id FROM terrains WHERE LOWER(name) = LOWER(?)",
            (name.strip(),),
        ).fetchone()
        if existing:
            raise ValueError("Ce terrain existe déjà.")
        terrain_id = _insert_terrain(conn, name, price_per_hour)
        return TerrainRecord(id=terrain_id, name=name.strip(), price_per_hour=float(price_per_hour))


def get_terrain(terrain_id: int) -> TerrainRecord:
    with connect() as conn:
        row = conn.execute(
            "SELECT id, name, price_per_hour FROM terrains WHERE id = ?",
            (terrain_id,),
        ).fetchone()
        if not row:
            raise ValueError("Terrain introuvable.")
        return TerrainRecord(id=row["id"], name=row["name"], price_per_hour=float(row["price_per_hour"]))


def _parse_date_time(res_date: str, start_time: str) -> tuple[date, time, datetime]:
    parsed_date = datetime.strptime(res_date, "%Y-%m-%d").date()
    parsed_time = datetime.strptime(start_time, "%H:%M").time()
    start_dt = datetime.combine(parsed_date, parsed_time)
    return parsed_date, parsed_time, start_dt


def create_reservation(
    user_id: int,
    terrain_id: int,
    res_date: str,
    start_time: str,
    duration: int,
) -> ReservationRecord:
    logger.info(f"L'utilisateur {user_id} tente de réserver le terrain {terrain_id} le {res_date} à {start_time} pour {duration}h")
    if terrain_id is None:
        raise ValueError("La sélection du terrain est requise.")
    if duration < 1 or duration > 5:
        raise ValueError("La durée doit être comprise entre 1 et 5 heures.")

    terrain = get_terrain(terrain_id)
    parsed_date, parsed_time, new_start_dt = _parse_date_time(res_date, start_time)
    new_end_dt = new_start_dt + timedelta(hours=duration)

    with connect() as conn:
        overlapping = conn.execute(
            """
            SELECT id, start_time, duration
            FROM reservations
            WHERE terrain_id = ? AND date = ?
            """,
            (terrain_id, parsed_date.isoformat()),
        ).fetchall()
        for row in overlapping:
            existing_start = datetime.combine(
                parsed_date,
                datetime.strptime(row["start_time"], "%H:%M").time(),
            )
            existing_end = existing_start + timedelta(hours=int(row["duration"]))
            if existing_start < new_end_dt and new_start_dt < existing_end:
                logger.warning(f"Échec de la réservation pour l'utilisateur {user_id} : Chevauchement de créneau horaire le {res_date}")
                raise ValueError("Ce créneau horaire est déjà réservé.")

        total_price = float(terrain.price_per_hour) * duration
        reservation_id = _insert_reservation(
            conn,
            user_id=user_id,
            terrain_id=terrain_id,
            res_date=parsed_date.isoformat(),
            start_time=parsed_time.strftime("%H:%M"),
            duration=duration,
            total_price=total_price,
        )
        logger.info(f"Réservation #{reservation_id} créée avec succès pour l'utilisateur {user_id}")
        return get_reservation(reservation_id)


def search_reservations(
    user_id: Optional[int] = None,
    query: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> list[ReservationRecord]:
    """Search reservations with multiple filters."""
    sql = """
        SELECT r.*, u.username, t.name AS terrain_name
        FROM reservations r
        JOIN users u ON u.id = r.user_id
        JOIN terrains t ON t.id = r.terrain_id
        WHERE 1=1
    """
    params = []

    if user_id is not None:
        sql += " AND r.user_id = ?"
        params.append(user_id)
    
    if query:
        sql += " AND (t.name LIKE ? OR u.username LIKE ? OR r.id LIKE ?)"
        q = f"%{query}%"
        params.extend([q, q, q])
        
    if status and status != "All":
        sql += " AND r.payment_status = ?"
        params.append(status)
        
    if date_from:
        sql += " AND r.date >= ?"
        params.append(date_from)
        
    if date_to:
        sql += " AND r.date <= ?"
        params.append(date_to)

    sql += " ORDER BY r.date DESC, r.start_time DESC"

    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [_row_to_reservation(row) for row in rows]


def search_terrains(query: str) -> list[TerrainRecord]:
    """Search terrains by name."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, name, price_per_hour FROM terrains WHERE name LIKE ? ORDER BY name COLLATE NOCASE",
            (f"%{query}%",)
        ).fetchall()
        return [
            TerrainRecord(id=row["id"], name=row["name"], price_per_hour=float(row["price_per_hour"]))
            for row in rows
        ]


def list_reservations_for_user(user_id: int) -> list[ReservationRecord]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT r.*, u.username, t.name AS terrain_name
            FROM reservations r
            JOIN users u ON u.id = r.user_id
            JOIN terrains t ON t.id = r.terrain_id
            WHERE r.user_id = ?
            ORDER BY r.date DESC, r.start_time DESC, r.id DESC
            """,
            (user_id,),
        ).fetchall()
        return [_row_to_reservation(row) for row in rows]


def list_all_reservations() -> list[ReservationRecord]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT r.*, u.username, t.name AS terrain_name
            FROM reservations r
            JOIN users u ON u.id = r.user_id
            JOIN terrains t ON t.id = r.terrain_id
            ORDER BY r.date DESC, r.start_time DESC, r.id DESC
            """
        ).fetchall()
        return [_row_to_reservation(row) for row in rows]


def get_reservation(reservation_id: int) -> ReservationRecord:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT r.*, u.username, t.name AS terrain_name
            FROM reservations r
            JOIN users u ON u.id = r.user_id
            JOIN terrains t ON t.id = r.terrain_id
            WHERE r.id = ?
            """,
            (reservation_id,),
        ).fetchone()
        if not row:
            raise ValueError("Réservation introuvable.")
        return _row_to_reservation(row)


def mark_reservation_paid(reservation_id: int) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE reservations SET payment_status = 'Paid' WHERE id = ?",
            (reservation_id,),
        )
        conn.commit()


def mark_reservation_rejected(reservation_id: int) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE reservations SET payment_status = 'Rejected' WHERE id = ?",
            (reservation_id,),
        )
        conn.commit()


def delete_player(user_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM users WHERE id = ? AND role = 'player'", (user_id,))
        conn.commit()


def list_players_with_stats() -> list[dict]:
    with connect() as conn:
        players = conn.execute(
            "SELECT id, username, role FROM users WHERE role = 'player' ORDER BY username COLLATE NOCASE"
        ).fetchall()
        result: list[dict] = []
        for row in players:
            res_count = conn.execute(
                "SELECT COUNT(*) FROM reservations WHERE user_id = ?",
                (row["id"],),
            ).fetchone()[0]
            total_spent = conn.execute(
                "SELECT COALESCE(SUM(total_price), 0) FROM reservations WHERE user_id = ?",
                (row["id"],),
            ).fetchone()[0]
            result.append(
                {
                    "user": UserRecord(id=row["id"], username=row["username"], role=row["role"]),
                    "res_count": int(res_count),
                    "total_spent": float(total_spent),
                }
            )
        return result


def list_admins() -> list[UserRecord]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, username, role FROM users WHERE role = 'admin' ORDER BY username COLLATE NOCASE"
        ).fetchall()
        return [UserRecord(id=row["id"], username=row["username"], role=row["role"]) for row in rows]


def get_player_stats(user_id: int) -> dict:
    with connect() as conn:
        terrain_rows = conn.execute(
            """
            SELECT t.name, COUNT(r.id) AS count
            FROM terrains t
            LEFT JOIN reservations r
              ON r.terrain_id = t.id AND r.user_id = ?
            GROUP BY t.id
            ORDER BY t.name COLLATE NOCASE
            """,
            (user_id,),
        ).fetchall()
        spending_rows = conn.execute(
            """
            SELECT strftime('%Y-%m', date) AS month, COALESCE(SUM(total_price), 0) AS spending
            FROM reservations
            WHERE user_id = ?
            GROUP BY strftime('%Y-%m', date)
            ORDER BY month DESC
            LIMIT 6
            """,
            (user_id,),
        ).fetchall()
        spending_rows = list(reversed(spending_rows))
        return {
            "terrain_names": [row["name"] for row in terrain_rows],
            "terrain_counts": [int(row["count"]) for row in terrain_rows],
            "months": [row["month"] for row in spending_rows],
            "spending": [float(row["spending"]) for row in spending_rows],
        }


def get_admin_stats() -> dict:
    with connect() as conn:
        terrain_rows = conn.execute(
            """
            SELECT t.name,
                   COUNT(r.id) AS count,
                   COALESCE(SUM(r.total_price), 0) AS revenue
            FROM terrains t
            LEFT JOIN reservations r ON r.terrain_id = t.id
            GROUP BY t.id
            ORDER BY t.name COLLATE NOCASE
            """
        ).fetchall()
        player_rows = conn.execute(
            """
            SELECT u.username, COUNT(r.id) AS count
            FROM users u
            JOIN reservations r ON r.user_id = u.id
            GROUP BY u.id
            ORDER BY count DESC, u.username COLLATE NOCASE
            LIMIT 5
            """
        ).fetchall()
        return {
            "terrain_names": [row["name"] for row in terrain_rows],
            "terrain_counts": [int(row["count"]) for row in terrain_rows],
            "terrain_revenues": [float(row["revenue"]) for row in terrain_rows],
            "player_names": [row["username"] for row in player_rows],
            "player_counts": [int(row["count"]) for row in player_rows],
        }


def _row_to_reservation(row: sqlite3.Row) -> ReservationRecord:
    return ReservationRecord(
        id=row["id"],
        user_id=row["user_id"],
        terrain_id=row["terrain_id"],
        date=row["date"],
        start_time=row["start_time"],
        duration=row["duration"],
        total_price=float(row["total_price"]),
        payment_status=row["payment_status"],
        created_at=row["created_at"],
        username=row["username"],
        terrain_name=row["terrain_name"],
    )

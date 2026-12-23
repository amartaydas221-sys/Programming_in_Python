import json
import os
import sqlite3
from datetime import date
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
DB_PATH = Path(
    os.environ.get("FLOOD_DB_PATH", str(DATA_DIR / "flood_management.sqlite3"))
).expanduser()
TABLES = {
    "families": "families",
    "inventory": "inventory",
    "shelters": "shelters",
    "distribution": "distributions",
}
JSON_FILES = {
    "families": DATA_DIR / "families.json",
    "inventory": DATA_DIR / "inventory.json",
    "shelters": DATA_DIR / "shelters.json",
    "distribution": DATA_DIR / "distribution.json",
}
_initialized = False

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS migration_state (
        name TEXT PRIMARY KEY
    )""",
    """CREATE TABLE IF NOT EXISTS families (
        familyId TEXT PRIMARY KEY,
        headName TEXT NOT NULL,
        phone TEXT NOT NULL,
        district TEXT NOT NULL,
        upazila TEXT NOT NULL,
        village TEXT NOT NULL,
        members INTEGER NOT NULL,
        children INTEGER NOT NULL DEFAULT 0,
        elderly INTEGER NOT NULL DEFAULT 0,
        disabledMembers INTEGER NOT NULL DEFAULT 0,
        damageLevel TEXT NOT NULL,
        shelterNeeded INTEGER NOT NULL DEFAULT 0,
        receivedRelief INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS inventory (
        itemId TEXT PRIMARY KEY,
        itemName TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit TEXT NOT NULL,
        minimumStock INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS shelters (
        shelterId INTEGER PRIMARY KEY,
        shelterName TEXT NOT NULL,
        district TEXT NOT NULL,
        capacity INTEGER NOT NULL,
        currentOccupancy INTEGER NOT NULL DEFAULT 0,
        families TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS distributions (
        distributionId TEXT PRIMARY KEY,
        date TEXT NOT NULL,
        familyId TEXT NOT NULL,
        headName TEXT NOT NULL,
        package TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS distribution_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        distributionId TEXT NOT NULL,
        itemName TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit TEXT NOT NULL,
        FOREIGN KEY (distributionId) REFERENCES distributions(distributionId)
            ON DELETE CASCADE
    )""",
)


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _rows(cursor):
    return [dict(row) for row in cursor.fetchall()]


def initialize_database():
    global _initialized
    connection = _connect()
    try:
        for statement in SCHEMA:
            connection.execute(statement)
        connection.commit()
    finally:
        connection.close()

    _migrate_json()
    _initialized = True


def _ensure_initialized():
    if not _initialized:
        initialize_database()


def _migrate_json():
    connection = _connect()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT 1 FROM migration_state WHERE name = ?",
            ("json_import_v1",),
        )
        if cursor.fetchone():
            return

        imported = {}
        for collection, path in JSON_FILES.items():
            if not path.exists():
                imported[collection] = []
                continue
            try:
                with path.open(encoding="utf-8") as file:
                    records = json.load(file)
            except (OSError, json.JSONDecodeError) as error:
                raise RuntimeError(
                    f"Could not import legacy data from {path}"
                ) from error
            if not isinstance(records, list):
                raise ValueError(f"Expected a list of records in {path}")
            imported[collection] = records

        for collection, records in imported.items():
            table = TABLES[collection]
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            if records and cursor.fetchone()[0] == 0:
                _replace_records(cursor, collection, records)

        cursor.execute(
            "INSERT INTO migration_state (name) VALUES (?)",
            ("json_import_v1",),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _replace_records(cursor, collection, records):
    if collection == "families":
        cursor.execute("DELETE FROM families")
        cursor.executemany(
            """INSERT INTO families (
                familyId, headName, phone, district, upazila, village,
                members, children, elderly, disabledMembers, damageLevel,
                shelterNeeded, receivedRelief
            ) VALUES (
                :familyId, :headName, :phone, :district, :upazila, :village,
                :members, :children, :elderly, :disabledMembers, :damageLevel,
                :shelterNeeded, :receivedRelief
            )""",
            [
                {
                    **record,
                    "shelterNeeded": bool(record.get("shelterNeeded", False)),
                    "receivedRelief": bool(record.get("receivedRelief", False)),
                }
                for record in records
            ],
        )
    elif collection == "inventory":
        cursor.execute("DELETE FROM inventory")
        cursor.executemany(
            """INSERT INTO inventory (itemId, itemName, quantity, unit, minimumStock)
               VALUES (:itemId, :itemName, :quantity, :unit, :minimumStock)""",
            records,
        )
    elif collection == "shelters":
        cursor.execute("DELETE FROM shelters")
        cursor.executemany(
            """INSERT INTO shelters (
                shelterId, shelterName, district, capacity, currentOccupancy, families
            ) VALUES (
                :shelterId, :shelterName, :district, :capacity,
                :currentOccupancy, :families
            )""",
            [
                {
                    **record,
                    "currentOccupancy": record.get("currentOccupancy", 0),
                    "families": json.dumps(record.get("families", [])),
                }
                for record in records
            ],
        )
    elif collection == "distribution":
        cursor.execute("DELETE FROM distribution_items")
        cursor.execute("DELETE FROM distributions")
        for record in records:
            cursor.execute(
                """INSERT INTO distributions (
                    distributionId, date, familyId, headName, package
                ) VALUES (?, ?, ?, ?, ?)""",
                (
                    record["distributionId"],
                    record["date"],
                    record["familyId"],
                    record["headName"],
                    record["package"],
                ),
            )
            cursor.executemany(
                """INSERT INTO distribution_items (
                    distributionId, itemName, quantity, unit
                ) VALUES (?, ?, ?, ?)""",
                [
                    (
                        record["distributionId"],
                        item["itemName"],
                        item["quantity"],
                        item["unit"],
                    )
                    for item in record.get("items", [])
                ],
            )


def load_records(collection):
    if collection not in TABLES:
        raise ValueError(f"Unknown data collection: {collection}")
    _ensure_initialized()
    connection = _connect()
    try:
        cursor = connection.cursor()
        if collection == "distribution":
            cursor.execute(
                "SELECT * FROM distributions ORDER BY date, distributionId"
            )
            records = _rows(cursor)
            for record in records:
                cursor.execute(
                    """SELECT itemName, quantity, unit FROM distribution_items
                       WHERE distributionId = ? ORDER BY id""",
                    (record["distributionId"],),
                )
                record["items"] = _rows(cursor)
            return records
        cursor.execute(f"SELECT * FROM {TABLES[collection]}")
        records = _rows(cursor)
        if collection == "families":
            for record in records:
                record["shelterNeeded"] = bool(record["shelterNeeded"])
                record["receivedRelief"] = bool(record["receivedRelief"])
        elif collection == "shelters":
            for record in records:
                record["families"] = json.loads(record["families"])
        return records
    finally:
        connection.close()


def replace_records(collection, records):
    if collection not in TABLES:
        raise ValueError(f"Unknown data collection: {collection}")
    _ensure_initialized()
    connection = _connect()
    try:
        _replace_records(connection.cursor(), collection, records)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_families(search=""):
    connection = _connect()
    try:
        cursor = connection.cursor()
        if search:
            term = f"%{search}%"
            cursor.execute(
                """SELECT * FROM families
                   WHERE familyId LIKE ? OR headName LIKE ?
                      OR phone LIKE ? OR district LIKE ?
                   ORDER BY familyId""",
                (term, term, term, term),
            )
        else:
            cursor.execute("SELECT * FROM families ORDER BY familyId")
        return _rows(cursor)
    finally:
        connection.close()


def create_family(record):
    connection = _connect()
    try:
        connection.execute(
            """INSERT INTO families (
                familyId, headName, phone, district, upazila, village,
                members, children, elderly, disabledMembers, damageLevel,
                shelterNeeded, receivedRelief
            ) VALUES (
                :familyId, :headName, :phone, :district, :upazila, :village,
                :members, :children, :elderly, :disabledMembers, :damageLevel,
                :shelterNeeded, 0
            )""",
            {**record, "shelterNeeded": record["shelterNeeded"] in (True, "yes")},
        )
        connection.commit()
    finally:
        connection.close()


def delete_family(family_id):
    connection = _connect()
    try:
        cursor = connection.execute(
            "DELETE FROM families WHERE familyId = ?",
            (family_id,),
        )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def get_inventory():
    connection = _connect()
    try:
        return _rows(
            connection.execute("SELECT * FROM inventory ORDER BY itemName")
        )
    finally:
        connection.close()


def create_inventory(record):
    connection = _connect()
    try:
        connection.execute(
            """INSERT INTO inventory (itemId, itemName, quantity, unit, minimumStock)
               VALUES (:itemId, :itemName, :quantity, :unit, :minimumStock)""",
            record,
        )
        connection.commit()
    finally:
        connection.close()


def update_inventory(item_id, record):
    connection = _connect()
    try:
        cursor = connection.execute(
            """UPDATE inventory SET quantity = ?, minimumStock = ?
               WHERE itemId = ?""",
            (record["quantity"], record["minimumStock"], item_id),
        )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def delete_inventory(item_id):
    connection = _connect()
    try:
        cursor = connection.execute(
            "DELETE FROM inventory WHERE itemId = ?",
            (item_id,),
        )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def get_shelters():
    connection = _connect()
    try:
        shelters = _rows(
            connection.execute("SELECT * FROM shelters ORDER BY shelterId")
        )
        for shelter in shelters:
            shelter["families"] = json.loads(shelter["families"])
        return shelters
    finally:
        connection.close()


def create_shelter(record):
    connection = _connect()
    try:
        connection.execute(
            """INSERT INTO shelters (
                shelterId, shelterName, district, capacity, currentOccupancy, families
            ) VALUES (?, ?, ?, ?, 0, '[]')""",
            (
                record["shelterId"],
                record["shelterName"],
                record["district"],
                record["capacity"],
            ),
        )
        connection.commit()
    finally:
        connection.close()


def update_shelter(shelter_id, record):
    connection = _connect()
    try:
        shelter = connection.execute(
            "SELECT currentOccupancy FROM shelters WHERE shelterId = ?",
            (shelter_id,),
        ).fetchone()
        if shelter is None or int(record["capacity"]) < shelter["currentOccupancy"]:
            return False
        cursor = connection.execute(
            """UPDATE shelters SET shelterName = ?, district = ?, capacity = ?
               WHERE shelterId = ?""",
            (
                record["shelterName"],
                record["district"],
                record["capacity"],
                shelter_id,
            ),
        )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def delete_shelter(shelter_id):
    connection = _connect()
    try:
        cursor = connection.execute(
            """DELETE FROM shelters
               WHERE shelterId = ? AND currentOccupancy = 0""",
            (shelter_id,),
        )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def get_distributions():
    connection = _connect()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM distributions ORDER BY date DESC, distributionId")
        records = _rows(cursor)
        for record in records:
            cursor.execute(
                """SELECT itemName, quantity, unit FROM distribution_items
                   WHERE distributionId = ? ORDER BY id""",
                (record["distributionId"],),
            )
            record["items"] = _rows(cursor)
        return records
    finally:
        connection.close()


def distribute_relief(family_id, packages):
    _ensure_initialized()
    connection = _connect()
    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.cursor()
        family = cursor.execute(
            "SELECT * FROM families WHERE familyId = ?",
            (family_id,),
        ).fetchone()
        if family is None:
            raise ValueError("Family not found.")
        if family["receivedRelief"]:
            raise ValueError("This family has already received relief.")

        package_name = {
            "Low": "Small",
            "Medium": "Medium",
            "High": "Large",
            "Extreme": "Extreme",
        }.get(family["damageLevel"])
        if package_name is None:
            raise ValueError("The family's damage level is invalid.")

        package = packages[package_name]
        items = []
        for item_name, quantity in package.items():
            item = cursor.execute(
                """SELECT itemName, quantity, unit FROM inventory
                   WHERE itemName = ? COLLATE NOCASE""",
                (item_name,),
            ).fetchone()
            if item is None:
                raise ValueError(f"{item_name} is not available in inventory.")
            if item["quantity"] < quantity:
                raise ValueError(f"There is not enough {item_name} in inventory.")
            items.append((item["itemName"], quantity, item["unit"]))

        for item_name, quantity, _ in items:
            cursor.execute(
                "UPDATE inventory SET quantity = quantity - ? WHERE itemName = ? COLLATE NOCASE",
                (quantity, item_name),
            )

        cursor.execute(
            """SELECT COALESCE(MAX(CAST(SUBSTR(distributionId, 2) AS INTEGER)), 0) + 1
               AS next_id FROM distributions"""
        )
        distribution_id = f"D{cursor.fetchone()['next_id']:03}"
        cursor.execute(
            "UPDATE families SET receivedRelief = 1 WHERE familyId = ?",
            (family_id,),
        )
        cursor.execute(
            """INSERT INTO distributions (
                distributionId, date, familyId, headName, package
            ) VALUES (?, ?, ?, ?, ?)""",
            (
                distribution_id,
                date.today().isoformat(),
                family_id,
                family["headName"],
                package_name,
            ),
        )
        cursor.executemany(
            """INSERT INTO distribution_items (
                distributionId, itemName, quantity, unit
            ) VALUES (?, ?, ?, ?)""",
            [
                (distribution_id, item_name, quantity, unit)
                for item_name, quantity, unit in items
            ],
        )
        connection.commit()
        return distribution_id, package_name
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_dashboard():
    connection = _connect()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """SELECT COUNT(*) AS family_count,
                      COALESCE(SUM(members), 0) AS people_count,
                      COALESCE(SUM(receivedRelief), 0) AS served_count
               FROM families"""
        )
        summary = _rows(cursor)[0]
        for key, query in (
            ("shelter_count", "SELECT COUNT(*) AS count FROM shelters"),
            ("inventory_count", "SELECT COUNT(*) AS count FROM inventory"),
            ("distribution_count", "SELECT COUNT(*) AS count FROM distributions"),
        ):
            cursor.execute(query)
            summary[key] = cursor.fetchone()[0]
        return summary
    finally:
        connection.close()


def get_reports():
    connection = _connect()
    try:
        cursor = connection.cursor()
        result = {}
        cursor.execute(
            """SELECT district, COUNT(*) AS count FROM families
               GROUP BY district ORDER BY district"""
        )
        result["by_district"] = _rows(cursor)
        cursor.execute(
            """SELECT damageLevel AS damage, COUNT(*) AS count FROM families
               GROUP BY damageLevel ORDER BY damageLevel"""
        )
        result["by_damage"] = _rows(cursor)
        return result
    finally:
        connection.close()

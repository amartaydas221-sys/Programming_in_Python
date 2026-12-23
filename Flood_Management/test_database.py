import tempfile
import unittest
from pathlib import Path

import mysql_database as database


class SQLiteDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        self.original_initialized = database._initialized
        database.DB_PATH = Path(self.temp_dir.name) / "flood_management.sqlite3"
        database._initialized = False
        database.initialize_database()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        database._initialized = self.original_initialized
        self.temp_dir.cleanup()

    def test_initialization_imports_seed_data_and_defaults_missing_occupancy(self):
        self.assertEqual(len(database.get_families()), 16)
        self.assertEqual(len(database.get_inventory()), 13)
        shelters = database.get_shelters()
        self.assertEqual(len(shelters), 4)
        self.assertEqual(
            next(shelter for shelter in shelters if shelter["shelterId"] == 3)[
                "currentOccupancy"
            ],
            0,
        )

    def test_relief_distribution_rolls_back_on_missing_inventory(self):
        rice_before = next(
            item["quantity"]
            for item in database.get_inventory()
            if item["itemName"] == "Rice"
        )

        with self.assertRaisesRegex(ValueError, "Not available is not available"):
            database.distribute_relief(
                "F005",
                {"Large": {"Rice": 1, "Not available": 1}},
            )

        rice_after = next(
            item["quantity"]
            for item in database.get_inventory()
            if item["itemName"] == "Rice"
        )
        family = next(
            family for family in database.get_families() if family["familyId"] == "F005"
        )
        self.assertEqual(rice_after, rice_before)
        self.assertFalse(family["receivedRelief"])


if __name__ == "__main__":
    unittest.main()

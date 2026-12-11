"""Unit, boundary-value, and basis-path tests for Release 2."""

import os
import tempfile
import unittest
from models import (
    AuthenticationError,
    AuthorizationError,
    DuplicateClaimError,
)
from storage import DatabaseStorage
from system import LostAndFoundSystem


class TestLostAndFoundRelease2(unittest.TestCase):
    """Comprehensive unit tests covering Req1-Req14 and Release 2 features."""

    def setUp(self) -> None:
        """Create an isolated in-memory system before each test."""
        self.storage = DatabaseStorage(":memory:")
        self.system = LostAndFoundSystem(storage=self.storage)

    def tearDown(self) -> None:
        """Close database connection after each test."""
        self.storage.close()

    def test_ut01_login_valid_invalid_and_roles(self) -> None:
        """UT-01 (Req3, Req4): Verify valid, invalid, and role-based login."""
        self.assertFalse(self.system.log_in("", ""))
        self.assertFalse(self.system.log_in("neemem", "wrong"))
        self.assertIsNone(self.system.current_user)

        self.assertTrue(self.system.log_in("faculty1", "anchorup"))
        self.assertIsNotNone(self.system.current_user)
        self.assertEqual(self.system.current_user.role, "ADMIN")
        self.system.log_out()
        self.assertIsNone(self.system.current_user)

    def test_ut02_login_precondition_enforced(self) -> None:
        """UT-02 (Preconditions): Unauthenticated protected calls fail."""
        with self.assertRaises(AuthenticationError):
            self.system.report_lost_item("Wallet", "2026-12-01", "Kirkhof")
        with self.assertRaises(AuthenticationError):
            self.system.report_found_item("Keys", "2026-12-01", "Kirkhof")
        with self.assertRaises(AuthenticationError):
            self.system.claim_item(1, "Proof")
        with self.assertRaises(AuthenticationError):
            self.system.update_report_status(1, "RESOLVED")
        with self.assertRaises(AuthenticationError):
            self.system.get_my_notifications()

    def test_ut03_report_lost_and_found_with_map_and_db(self) -> None:
        """UT-03 (Req5, Req6, Req7, Req8): Persistence and Map coordinates."""
        tmp = tempfile.NamedTemporaryFile(delete=False)
        tmp.close()
        try:
            db1 = DatabaseStorage(tmp.name)
            sys1 = LostAndFoundSystem(storage=db1)
            sys1.log_in("neemem", "gvsu2026")
            lost = sys1.report_lost_item(
                "Black Umbrella",
                "2026-12-01 09:00",
                "Mackinac Hall",
            )
            found = sys1.report_found_item(
                "Silver Watch",
                "2026-12-01 10:00",
                "Kirkhof Center",
            )
            self.assertEqual(lost.coordinates, "42.9665 N, 85.8869 W")
            self.assertEqual(found.report_id, 2)
            self.assertIn(1, sys1.map_service.active_markers)
            db1.close()

            db2 = DatabaseStorage(tmp.name)
            sys2 = LostAndFoundSystem(storage=db2)
            self.assertEqual(len(sys2.reports), 2)
            self.assertIn(2, sys2.map_service.active_markers)
            db2.close()
        finally:
            os.remove(tmp.name)

    def test_ut04_search_spatial_and_basis_paths(self) -> None:
        """UT-04 (Req1, Req2 + Basis Path): Exercise all matches_query paths."""
        self.system.log_in("neemem", "gvsu2026")
        rep = self.system.report_found_item(
            "Blue Hydro Flask",
            "2026-12-01 12:00",
            "Kirkhof Center",
        )
        self.system.log_out()

        # Path 1: Keyword + location + date all match
        res = self.system.search_for_item(
            keyword="Hydro",
            location="Kirkhof Center",
            date="2026-12-01",
        )
        self.assertEqual(len(res), 1)
        # Path 2: Keyword mismatch
        self.assertEqual(len(self.system.search_for_item(keyword="Laptop")), 0)
        # Path 3: Location mismatch
        self.assertEqual(
            len(self.system.search_for_item(location="Fieldhouse")),
            0,
        )
        # Path 4: Date mismatch
        self.assertEqual(len(self.system.search_for_item(date="2025-01-01")), 0)
        # Path 5: Resolved report excluded
        self.system.log_in("neemem", "gvsu2026")
        self.system.update_report_status(rep.report_id, "RESOLVED")
        self.assertEqual(len(self.system.search_for_item(keyword="Hydro")), 0)

    def test_ut05_claim_pending_status_and_duplicate_block(self) -> None:
        """UT-05 (Req9, Req10, Req13, Req14): Claiming and duplicate block."""
        self.system.log_in("neemem", "gvsu2026")
        lost = self.system.report_lost_item(
            "Lost Backpack",
            "2026-12-01",
            "Padnos Hall",
        )
        found = self.system.report_found_item(
            "Blue Water Bottle",
            "2026-12-01",
            "Kirkhof Center",
        )
        self.system.log_in("student1", "lakers123")

        with self.assertRaises(ValueError):
            self.system.claim_item(lost.report_id, "Invalid target")

        clm = self.system.claim_item(
            found.report_id,
            "Sticker on bottom",
            "receipt.jpg",
        )
        self.assertEqual(clm.proof_file, "receipt.jpg")
        self.assertEqual(found.status, "PENDING CLAIM")

        with self.assertRaises(DuplicateClaimError):
            self.system.claim_item(found.report_id, "Second attempt")

    def test_ut06_update_status_permissions_and_map_removal(self) -> None:
        """UT-06 (Req11, Req12 + Permissions): Role check and map removal."""
        self.system.log_in("neemem", "gvsu2026")
        found = self.system.report_found_item(
            "Graphing Calculator",
            "2026-12-02",
            "Mackinac Hall",
        )
        self.assertIn(found.report_id, self.system.map_service.active_markers)

        self.system.log_in("student1", "lakers123")
        with self.assertRaises(AuthorizationError):
            self.system.update_report_status(found.report_id, "RESOLVED")

        self.system.log_in("faculty1", "anchorup")
        updated = self.system.update_report_status(found.report_id, "RESOLVED")
        self.assertEqual(updated.status, "RESOLVED")
        self.assertNotIn(
            found.report_id,
            self.system.map_service.active_markers,
        )

    def test_ut07_automatic_matching_and_notifications(self) -> None:
        """UT-07 (Release 2 Matching): Auto-match generates notifications."""
        self.system.log_in("neemem", "gvsu2026")
        self.system.report_lost_item(
            "Black Calculator",
            "2026-12-02",
            "Mackinac Hall",
        )
        self.system.log_in("student1", "lakers123")
        self.system.report_found_item(
            "Found Black Calculator",
            "2026-12-02",
            "Mackinac Hall",
        )
        self.system.log_in("neemem", "gvsu2026")
        notes = self.system.get_my_notifications()
        self.assertEqual(len(notes), 1)
        self.assertIn("Potential match", notes[0].message)

    def test_ut08_boundary_values_and_error_handling(self) -> None:
        """UT-08 (Boundary Value Testing): Empty/invalid IDs and inputs."""
        self.system.log_in("neemem", "gvsu2026")
        self.assertIn("Mackinac Hall", self.system.map_service.list_locations())
        self.assertIsNone(self.system.map_service.spatial_search("   "))
        self.assertEqual(self.system.auth_service.get_user_role("nobody"), "USER")

        with self.assertRaises(ValueError):
            self.system.report_lost_item("   ", "2026-12-02", "Kirkhof")
        with self.assertRaises(KeyError):
            self.system.get_report_details(0)
        with self.assertRaises(KeyError):
            self.system.get_report_details(-1)
        with self.assertRaises(KeyError):
            self.system.get_report_details(9999)

        found = self.system.report_found_item(
            "AirPods",
            "2026-12-02",
            "Fieldhouse",
        )
        with self.assertRaises(ValueError):
            self.system.claim_item(found.report_id, "   ")
        with self.assertRaises(ValueError):
            self.system.update_report_status(found.report_id, "CLOSED_BAD")


if __name__ == "__main__":
    unittest.main()

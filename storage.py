"""SQLite persistent database storage for the GVSU Lost and Found System."""

import sqlite3
from typing import Dict, List
from models import Claim, ItemReport, Notification


class DatabaseStorage:
    """Handles persistent storage of reports, claims, and notifications."""

    def __init__(self, db_path: str = "lost_and_found.db") -> None:
        """Initialize the SQLite connection and create tables if needed."""
        self.db_path = db_path
        self._conn = sqlite3.connect(self.db_path)
        self._create_tables()

    def _create_tables(self) -> None:
        """Create database tables for reports, claims, and notifications."""
        cur = self._conn.cursor()
        cur.execute(
            "CREATE TABLE IF NOT EXISTS reports ("
            "report_id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "report_type TEXT NOT NULL, "
            "description TEXT NOT NULL, "
            "timestamp TEXT NOT NULL, "
            "location TEXT NOT NULL, "
            "reporter_username TEXT NOT NULL, "
            "status TEXT NOT NULL, "
            "coordinates TEXT NOT NULL)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS claims ("
            "claim_id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "report_id INTEGER NOT NULL, "
            "claimant_username TEXT NOT NULL, "
            "ownership_details TEXT NOT NULL, "
            "proof_file TEXT NOT NULL)"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS notifications ("
            "notification_id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "recipient_username TEXT NOT NULL, "
            "message TEXT NOT NULL)"
        )
        self._conn.commit()

    def insert_report(self, report: ItemReport) -> int:
        """Insert a new ItemReport into SQLite and return its tracking ID."""
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO reports (report_type, description, timestamp, "
            "location, reporter_username, status, coordinates) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                report.report_type,
                report.description,
                report.timestamp,
                report.location,
                report.reporter_username,
                report.status,
                report.coordinates,
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def update_report_status(self, report_id: int, status: str) -> None:
        """Persist an updated report status to SQLite."""
        cur = self._conn.cursor()
        cur.execute(
            "UPDATE reports SET status = ? WHERE report_id = ?",
            (status, report_id),
        )
        self._conn.commit()

    def insert_claim(self, claim: Claim) -> int:
        """Insert a new Claim record into SQLite and return its claim ID."""
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO claims (report_id, claimant_username, "
            "ownership_details, proof_file) VALUES (?, ?, ?, ?)",
            (
                claim.report_id,
                claim.claimant_username,
                claim.ownership_details,
                claim.proof_file,
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def insert_notification(self, username: str, message: str) -> Notification:
        """Save a new user notification to SQLite."""
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO notifications (recipient_username, message) "
            "VALUES (?, ?)",
            (username, message),
        )
        self._conn.commit()
        return Notification(
            notification_id=int(cur.lastrowid),
            recipient_username=username,
            message=message,
        )

    def load_reports(self) -> Dict[int, ItemReport]:
        """Load all reports and their associated claims from SQLite."""
        cur = self._conn.cursor()
        cur.execute(
            "SELECT report_id, report_type, description, timestamp, "
            "location, reporter_username, status, coordinates FROM reports"
        )
        reports: Dict[int, ItemReport] = {}
        for row in cur.fetchall():
            rep = ItemReport(
                report_id=row[0],
                report_type=row[1],
                description=row[2],
                timestamp=row[3],
                location=row[4],
                reporter_username=row[5],
                status=row[6],
                coordinates=row[7],
            )
            reports[rep.report_id] = rep

        cur.execute(
            "SELECT claim_id, report_id, claimant_username, "
            "ownership_details, proof_file FROM claims"
        )
        for row in cur.fetchall():
            clm = Claim(
                claim_id=row[0],
                report_id=row[1],
                claimant_username=row[2],
                ownership_details=row[3],
                proof_file=row[4],
            )
            if clm.report_id in reports:
                reports[clm.report_id].claims.append(clm)
        return reports

    def load_notifications(self, username: str) -> List[Notification]:
        """Return all persisted notifications for a given username."""
        cur = self._conn.cursor()
        cur.execute(
            "SELECT notification_id, recipient_username, message "
            "FROM notifications WHERE recipient_username = ?",
            (username,),
        )
        return [
            Notification(
                notification_id=row[0],
                recipient_username=row[1],
                message=row[2],
            )
            for row in cur.fetchall()
        ]

    def close(self) -> None:
        """Close the underlying SQLite database connection."""
        self._conn.close()

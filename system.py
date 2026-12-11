"""Core controller for the GVSU Lost and Found System (Release 2)."""

from typing import Dict, List, Optional
from models import (
    AuthenticationError,
    AuthorizationError,
    Claim,
    DuplicateClaimError,
    ItemReport,
    Notification,
    User,
)
from services import GVSUAuthService, MapAPIService, MatchingService
from storage import DatabaseStorage


class LostAndFoundSystem:
    """Controller implementing UC1-UC7 with persistence and matching."""

    def __init__(
        self,
        auth_service: Optional[GVSUAuthService] = None,
        map_service: Optional[MapAPIService] = None,
        storage: Optional[DatabaseStorage] = None,
    ) -> None:
        """Initialize services, load persisted reports, and sync map pins."""
        self.auth_service = auth_service or GVSUAuthService()
        self.map_service = map_service or MapAPIService()
        self.storage = storage or DatabaseStorage(":memory:")
        self.reports: Dict[int, ItemReport] = self.storage.load_reports()
        self.current_user: Optional[User] = None
        for rep in self.reports.values():
            if rep.status != "RESOLVED":
                self.map_service.add_marker(rep.report_id, rep.location)

    def log_in(self, username: str, password: str) -> bool:
        """UC2: Log In via the GVSU Authentication System."""
        if self.auth_service.verify_credentials(username, password):
            clean_user = username.strip().lower()
            role = self.auth_service.get_user_role(clean_user)
            self.current_user = User(
                username=clean_user,
                role=role,
                is_authenticated=True,
            )
            return True
        self.current_user = None
        return False

    def log_out(self) -> None:
        """Log out the currently authenticated user."""
        self.current_user = None

    def _require_login(self) -> User:
        """Verify precondition that the user is logged in."""
        if self.current_user is None or not self.current_user.is_authenticated:
            raise AuthenticationError(
                "User must be logged in before performing this action."
            )
        return self.current_user

    def _create_report(
        self,
        report_type: str,
        description: str,
        timestamp: str,
        location: str,
    ) -> ItemReport:
        """Validate inputs, persist a report, pin map, and run matching."""
        user = self._require_login()
        if not description.strip():
            raise ValueError("Item description cannot be empty.")
        clean_loc = location.strip()
        coords = self.map_service.get_coordinates(clean_loc)
        report = ItemReport(
            report_id=0,
            report_type=report_type,
            description=description.strip(),
            timestamp=timestamp.strip(),
            location=clean_loc,
            reporter_username=user.username,
            status="OPEN",
            coordinates=coords,
        )
        report.report_id = self.storage.insert_report(report)
        self.reports[report.report_id] = report
        self.map_service.add_marker(report.report_id, report.location)
        self._notify_matches(report)
        return report

    def _notify_matches(self, new_report: ItemReport) -> None:
        """Create notifications when automatic matching finds candidates."""
        matches = MatchingService.find_potential_matches(
            new_report,
            list(self.reports.values()),
        )
        for match in matches:
            msg = (
                f"Potential match for Report #{match.report_id}: "
                f"Report #{new_report.report_id} ({new_report.description}) "
                f"at {new_report.location}."
            )
            self.storage.insert_notification(match.reporter_username, msg)

    def report_lost_item(
        self,
        description: str,
        time_lost: str,
        location: str,
    ) -> ItemReport:
        """UC3: Report Lost Item (Req5, Req6)."""
        return self._create_report("LOST", description, time_lost, location)

    def report_found_item(
        self,
        description: str,
        time_found: str,
        location: str,
    ) -> ItemReport:
        """UC4: Report Found Item (Req7, Req8)."""
        return self._create_report("FOUND", description, time_found, location)

    def search_for_item(
        self,
        keyword: str = "",
        location: str = "",
        date: str = "",
    ) -> List[ItemReport]:
        """UC1: Search for Item with spatial Map API lookup (Req1, Req2)."""
        if location.strip():
            self.map_service.spatial_search(location)
        return [
            report
            for report in self.reports.values()
            if report.matches_query(
                keyword=keyword,
                location=location,
                date=date,
            )
        ]

    def get_report_details(self, report_id: int) -> ItemReport:
        """Retrieve a specific report by its unique tracking ID."""
        if report_id not in self.reports:
            raise KeyError(f"Report #{report_id} does not exist.")
        return self.reports[report_id]

    def reject_duplicate_claim(
        self,
        report: ItemReport,
        claimant_username: str,
    ) -> None:
        """UC7: Evaluate claim history and block duplicate claims."""
        for existing in report.claims:
            if existing.claimant_username == claimant_username:
                raise DuplicateClaimError(
                    f"Duplicate pending claim blocked for "
                    f"Report #{report.report_id}."
                )

    def claim_item(
        self,
        report_id: int,
        ownership_details: str,
        proof_file: str = "",
    ) -> Claim:
        """UC5: Claim Item, flag Pending Claim, and notify finder."""
        user = self._require_login()
        report = self.get_report_details(report_id)
        if report.report_type != "FOUND":
            raise ValueError("Claims can only be filed for FOUND reports.")
        if not ownership_details.strip():
            raise ValueError("Proof of ownership details are required.")
        self.reject_duplicate_claim(report, user.username)
        claim = Claim(
            claim_id=0,
            report_id=report.report_id,
            claimant_username=user.username,
            ownership_details=ownership_details.strip(),
            proof_file=proof_file.strip(),
        )
        claim.claim_id = self.storage.insert_claim(claim)
        report.claims.append(claim)
        report.update_status("PENDING CLAIM")
        self.storage.update_report_status(report.report_id, report.status)
        self.storage.insert_notification(
            report.reporter_username,
            f"User '{user.username}' submitted Claim #{claim.claim_id} "
            f"for Report #{report.report_id}.",
        )
        return claim

    def update_report_status(
        self,
        report_id: int,
        new_status: str,
    ) -> ItemReport:
        """UC6: Update status with role check and remove closed map marker."""
        user = self._require_login()
        report = self.get_report_details(report_id)
        if (
            user.role != "ADMIN"
            and report.reporter_username != user.username
        ):
            raise AuthorizationError(
                "Only the report creator or an ADMIN can update status."
            )
        report.update_status(new_status)
        self.storage.update_report_status(report.report_id, report.status)
        if report.status == "RESOLVED":
            self.map_service.remove_marker(report.report_id)
        return report

    def get_my_notifications(self) -> List[Notification]:
        """Return all notifications for the currently logged-in user."""
        user = self._require_login()
        return self.storage.load_notifications(user.username)

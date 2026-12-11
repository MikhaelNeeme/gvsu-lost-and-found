"""Domain models for the GVSU Lost and Found System (Release 2)."""

from dataclasses import dataclass, field
from typing import List

VALID_STATUSES = ("OPEN", "PENDING CLAIM", "RESOLVED")


class DuplicateClaimError(Exception):
    """Exception raised when a duplicate claim is submitted for an item."""


class AuthenticationError(Exception):
    """Exception raised when a user is not logged in for a protected task."""


class AuthorizationError(Exception):
    """Exception raised when a user lacks permission for an action."""


@dataclass
class User:
    """Represents a GVSU User interacting with the Lost and Found System."""

    username: str
    role: str = "USER"
    is_authenticated: bool = False


@dataclass
class Claim:
    """Represents an ownership claim submitted for a found item report."""

    claim_id: int
    report_id: int
    claimant_username: str
    ownership_details: str
    proof_file: str = ""


@dataclass
class Notification:
    """Represents an automated system notification sent to a GVSU User."""

    notification_id: int
    recipient_username: str
    message: str


@dataclass
class ItemReport:
    """Represents a lost or found item report stored in the system."""

    report_id: int
    report_type: str
    description: str
    timestamp: str
    location: str
    reporter_username: str
    status: str = "OPEN"
    coordinates: str = ""
    claims: List[Claim] = field(default_factory=list)

    def update_status(self, new_status: str) -> None:
        """Update status to OPEN, PENDING CLAIM, or RESOLVED."""
        normalized = new_status.strip().upper()
        if normalized not in VALID_STATUSES:
            raise ValueError(
                "Status must be 'OPEN', 'PENDING CLAIM', or 'RESOLVED'."
            )
        self.status = normalized

    def matches_query(
        self,
        keyword: str = "",
        location: str = "",
        date: str = "",
    ) -> bool:
        """Return True if this report is active and matches filters."""
        if self.status == "RESOLVED":
            return False
        kw_match = (
            not keyword
            or keyword.lower() in self.description.lower()
        )
        loc_match = (
            not location
            or location.lower() in self.location.lower()
        )
        date_match = (
            not date
            or date.lower() in self.timestamp.lower()
        )
        return kw_match and loc_match and date_match

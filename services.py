"""External service adapters and automatic matching for Release 2."""

from typing import Dict, List, Optional, Tuple
from models import ItemReport


class GVSUAuthService:
    """Adapter for the external GVSU Authentication System actor."""

    def __init__(self) -> None:
        """Initialize valid GVSU accounts with role assignments."""
        self._valid_accounts: Dict[str, Tuple[str, str]] = {
            "neemem": ("gvsu2026", "USER"),
            "student1": ("lakers123", "USER"),
            "faculty1": ("anchorup", "ADMIN"),
        }

    def verify_credentials(self, username: str, password: str) -> bool:
        """Return True if the username and password are valid GVSU logins."""
        if not username or not password:
            return False
        record = self._valid_accounts.get(username.strip().lower())
        return record is not None and record[0] == password

    def get_user_role(self, username: str) -> str:
        """Return the role ('USER' or 'ADMIN') for a valid GVSU account."""
        record = self._valid_accounts.get(username.strip().lower())
        return record[1] if record is not None else "USER"


class MapAPIService:
    """Adapter for the external Map API actor with spatial markers."""

    def __init__(self) -> None:
        """Initialize GVSU campus coordinates and active marker tracking."""
        self._campus_locations: Dict[str, str] = {
            "Mackinac Hall": "42.9665 N, 85.8869 W",
            "Kirkhof Center": "42.9629 N, 85.8887 W",
            "Mary Idema Pew Library": "42.9628 N, 85.8913 W",
            "Fieldhouse": "42.9680 N, 85.8895 W",
            "Padnos Hall": "42.9658 N, 85.8878 W",
        }
        self.active_markers: Dict[int, str] = {}

    def list_locations(self) -> List[str]:
        """Return a list of supported GVSU campus locations."""
        return list(self._campus_locations.keys())

    def get_coordinates(self, location: str) -> str:
        """Retrieve geographic coordinates for a campus location."""
        return self._campus_locations.get(
            location,
            "42.9634 N, 85.8885 W (GVSU Allendale Campus)",
        )

    def spatial_search(self, location: str) -> Optional[str]:
        """Send a spatial data request for a location-based search."""
        if not location.strip():
            return None
        return self.get_coordinates(location.strip())

    def add_marker(self, report_id: int, location: str) -> str:
        """Pin an active report marker on the campus map."""
        coords = self.get_coordinates(location)
        marker = f"[Map Pin #{report_id}: {location} @ {coords}]"
        self.active_markers[report_id] = marker
        return marker

    def remove_marker(self, report_id: int) -> bool:
        """Remove a report marker from the active map view when closed."""
        return self.active_markers.pop(report_id, None) is not None


class MatchingService:
    """Automatically identifies potential matches between lost/found items."""

    @staticmethod
    def find_potential_matches(
        new_report: ItemReport,
        existing_reports: List[ItemReport],
    ) -> List[ItemReport]:
        """Return active opposite-type reports sharing keywords or location."""
        matches: List[ItemReport] = []
        new_words = {
            w.lower()
            for w in new_report.description.split()
            if len(w) > 3
        }
        for candidate in existing_reports:
            if candidate.report_id == new_report.report_id:
                continue
            if candidate.status == "RESOLVED":
                continue
            if candidate.report_type == new_report.report_type:
                continue
            cand_words = {
                w.lower()
                for w in candidate.description.split()
                if len(w) > 3
            }
            same_loc = (
                candidate.location.lower() == new_report.location.lower()
            )
            if new_words.intersection(cand_words) or same_loc:
                matches.append(candidate)
        return matches

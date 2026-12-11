"""Interactive CLI and automated demo for GVSU Lost and Found (Release 2)."""

import sys
from typing import Callable, List
from models import (
    AuthenticationError,
    AuthorizationError,
    DuplicateClaimError,
)
from storage import DatabaseStorage
from system import LostAndFoundSystem


def seed_sample_data(system: LostAndFoundSystem) -> None:
    """Populate initial reports if the database is empty."""
    if system.reports:
        return
    system.log_in("neemem", "gvsu2026")
    system.report_lost_item(
        description="TI-84 Plus Calculator in black case",
        time_lost="2026-11-02 09:30",
        location="Mackinac Hall",
    )
    system.report_found_item(
        description="Blue Hydro Flask water bottle",
        time_found="2026-11-03 14:15",
        location="Kirkhof Center",
    )
    system.log_out()


def run_interactive_cli(
    input_fn: Callable[[str], str] = input,
    db_path: str = ":memory:",
) -> None:
    """Run the Release 2 interactive text menu for manual testing and demo."""
    storage = DatabaseStorage(db_path)
    system = LostAndFoundSystem(storage=storage)
    seed_sample_data(system)

    menu_lines: List[str] = [
        "\n--- GVSU Lost and Found System (Release 2) ---",
        "1. Search for Item (UC1)",
        "2. Log In (UC2)",
        "3. Report Lost Item (UC3)",
        "4. Report Found Item (UC4)",
        "5. Claim Item (UC5 / UC7)",
        "6. Update Report Status (UC6)",
        "7. View Active Map Markers",
        "8. View My Notifications",
        "9. Exit",
    ]

    try:
        while True:
            for line in menu_lines:
                print(line)
            choice = input_fn("Select an option (1-9): ").strip()

            if choice == "1":
                kw = input_fn("Enter search keyword (or blank): ").strip()
                loc = input_fn("Enter location filter (or blank): ").strip()
                matches = system.search_for_item(keyword=kw, location=loc)
                print(f"Found {len(matches)} matching active report(s):")
                for rep in matches:
                    print(
                        f"  [#{rep.report_id}] ({rep.report_type} | "
                        f"{rep.status}) {rep.description} - "
                        f"{rep.location} ({rep.coordinates})"
                    )
            elif choice == "2":
                user = input_fn("GVSU Username: ").strip()
                pw = input_fn("Password: ").strip()
                if system.log_in(user, pw):
                    role = (
                        system.current_user.role
                        if system.current_user
                        else "USER"
                    )
                    print(f"Logged in as '{user}' (Role: {role}).")
                else:
                    print("Error: Invalid GVSU credentials.")
            elif choice in ("3", "4"):
                desc = input_fn("Item description: ").strip()
                when = input_fn("Date/Time (YYYY-MM-DD HH:MM): ").strip()
                print(
                    "Campus Locations: "
                    + ", ".join(system.map_service.list_locations())
                )
                loc = input_fn("Select location: ").strip()
                try:
                    if choice == "3":
                        rep = system.report_lost_item(desc, when, loc)
                    else:
                        rep = system.report_found_item(desc, when, loc)
                    print(
                        f"Report #{rep.report_id} saved as {rep.status} "
                        f"@ {rep.coordinates}."
                    )
                except (AuthenticationError, ValueError) as exc:
                    print(f"Report Error: {exc}")
            elif choice == "5":
                rep_id = int(input_fn("Enter Found Report ID: ").strip())
                proof = input_fn("Proof of ownership details: ").strip()
                attachment = input_fn("Proof file path (optional): ").strip()
                try:
                    clm = system.claim_item(rep_id, proof, attachment)
                    print(
                        f"Claim #{clm.claim_id} submitted. "
                        f"Report #{rep_id} is now PENDING CLAIM."
                    )
                except (
                    AuthenticationError,
                    DuplicateClaimError,
                    KeyError,
                    ValueError,
                ) as exc:
                    print(f"Claim Error: {exc}")
            elif choice == "6":
                rep_id = int(input_fn("Enter Report ID to update: ").strip())
                status = input_fn(
                    "New status (OPEN / PENDING CLAIM / RESOLVED): "
                ).strip()
                try:
                    rep = system.update_report_status(rep_id, status)
                    print(f"Report #{rep.report_id} updated to {rep.status}.")
                except (
                    AuthenticationError,
                    AuthorizationError,
                    KeyError,
                    ValueError,
                ) as exc:
                    print(f"Update Error: {exc}")
            elif choice == "7":
                markers = system.map_service.active_markers
                print(f"Active Map Markers ({len(markers)}):")
                for pin in markers.values():
                    print(f"  {pin}")
            elif choice == "8":
                try:
                    notes = system.get_my_notifications()
                    print(f"Notifications ({len(notes)}):")
                    for note in notes:
                        print(f"  - {note.message}")
                except AuthenticationError as exc:
                    print(f"Notification Error: {exc}")
            elif choice == "9":
                print("Exiting GVSU Lost and Found System.")
                break
            else:
                print("Invalid option. Please choose 1-9.")
    finally:
        storage.close()


if __name__ == "__main__":
    db_arg = "lost_and_found.db" if "--persist" in sys.argv else ":memory:"
    run_interactive_cli(db_path=db_arg)

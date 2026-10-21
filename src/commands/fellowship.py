import csv
from datetime import UTC, datetime
from pathlib import Path

import typer
from requests import Response, Session
from requests.exceptions import HTTPError

from src.commands.user import User
from src.decorators import api_caller
from src.gui.print import print_error_panel, print_success_panel
from src.utils import get_headers

app = typer.Typer(name="fellowship")


def api_error_message(response: Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text.strip() or f"HTTP {response.status_code}"

    if isinstance(body, dict):
        message = str(body.get("message") or body.get("error") or "").strip()
        code = str(body.get("code") or "").strip()
        if message:
            return f"{code} ({response.status_code}): {message}" if code else message

    return f"HTTP {response.status_code}"


class Fellowship:
    @staticmethod
    def save_failed_upgrade(kind: str, identifier: int, error: str, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        exists = path.exists()
        with path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file, fieldnames=["kind", "identifier", "error", "timestamp"]
            )
            if not exists:
                writer.writeheader()
            writer.writerow(
                {
                    "kind": kind,
                    "identifier": identifier,
                    "error": error,
                    "timestamp": datetime.now(UTC).isoformat(),
                }
            )

    @staticmethod
    def resolve_member_id(member_id: int) -> int | None:
        try:
            user_id = User.get_user_id_from_member_id(member_id)
        except Exception as error:
            print_error_panel(
                f"Failed to resolve member ID {member_id}: {error.__class__.__name__}: {error}"
            )
            return None

        if user_id is None:
            return None

        try:
            return int(user_id)
        except TypeError, ValueError:
            print_error_panel(
                f"Invalid user ID returned for member ID {member_id}: {user_id}"
            )
            return None

    @api_caller
    @staticmethod
    def upgrade_fellow(
        user_id: int | None = None, member_id: int | None = None, **kwargs
    ) -> tuple[dict | None, str | None]:
        session: Session = kwargs["session"]
        token: str = kwargs["token"]
        root_url: str = kwargs["root_url"]

        if member_id is not None:
            user_id = Fellowship.resolve_member_id(member_id)
            if user_id is None:
                message = f"Could not resolve member ID {member_id}"
                return None, message

        if user_id is None:
            message = "Provide a user ID or a member ID."
            print_error_panel(message)
            return None, message

        try:
            response = session.post(
                f"{root_url.rstrip('/')}/upgrade-fellow",
                headers=get_headers(token),
                json={"user_id": user_id},
            )
            response.raise_for_status()
        except HTTPError as error:
            failed_response = error.response
            detail = (
                api_error_message(failed_response)
                if failed_response is not None
                else str(error)
            )
            message = f"Failed to upgrade user {user_id}: {detail}"
            print_error_panel(message)
            return None, message
        except Exception as error:
            message = (
                f"Failed to upgrade user {user_id}: {error.__class__.__name__}: {error}"
            )
            print_error_panel(message)
            return None, message

        try:
            return response.json(), None
        except ValueError:
            return {}, None


@app.command("upgrade", help="Convert members into fellows.")
def upgrade_fellow(
    member_ids: list[int] | None = typer.Argument(
        None, help="Member ID(s) to upgrade."
    ),
    user_ids: list[int] | None = typer.Option(
        None,
        "--user-id",
        "-u",
        help="User ID(s) to upgrade when member ID is unavailable.",
    ),
    failed_file: Path = typer.Option(
        Path("failed-fellow-upgrades.csv"),
        "--failed-file",
        help="CSV file where failed upgrades are recorded for retry.",
    ),
):
    targets: list[tuple[str, int]] = []
    if member_ids:
        targets.extend(("member", member_id) for member_id in member_ids)
    if user_ids:
        targets.extend(("user", user_id) for user_id in user_ids)

    if not targets:
        print_error_panel("Provide at least one member ID or --user-id.")
        raise typer.Exit(code=1)

    failed: list[str] = []

    for kind, identifier in targets:
        label = f"{kind.capitalize()} {identifier}"
        try:
            result, error = Fellowship.upgrade_fellow(
                user_id=identifier if kind == "user" else None,
                member_id=identifier if kind == "member" else None,
            )
        except Exception as error:
            message = f"{error.__class__.__name__}: {error}"
            print_error_panel(f"Failed to upgrade {label}: {message}")
            Fellowship.save_failed_upgrade(kind, identifier, message, failed_file)
            failed.append(label)
            continue

        if result is None:
            Fellowship.save_failed_upgrade(
                kind, identifier, error or "Upgrade request failed", failed_file
            )
            failed.append(label)
            continue

        print_success_panel(f"{label} is now a fellow.", title="Fellowship")

    if failed:
        print_error_panel(
            f"{len(failed)} upgrade(s) failed. Saved to {failed_file.resolve()}",
            title="Failed Upgrades",
        )
        raise typer.Exit(code=1)

import csv
from datetime import UTC, datetime
from pathlib import Path

import typer
from requests import Response, Session
from requests.exceptions import HTTPError
from rich import print

from src.decorators import api_caller
from src.gui.print import print_error_panel
from src.types import OutputFormat
from src.utils import get_headers, save_dataframe

app = typer.Typer(name="complete", no_args_is_help=True)


BP_TYPES = (
    "registered-statistician",
    "fellows",
    "student-member",
)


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


class Complete:
    @api_caller
    @staticmethod
    def get_users_by_type(user_type: str, **kwargs) -> list[int] | None:
        session: Session = kwargs["session"]
        token: str = kwargs["token"]
        root_url: str = kwargs["root_url"]

        try:
            response = session.get(
                f"{root_url.rstrip('/')}/user/by-type",
                headers=get_headers(token),
                params={"bp_type": user_type},
            )
            response.raise_for_status()
            body = response.json()
            data = body.get("data", body) if isinstance(body, dict) else body
            if not isinstance(data, list):
                print_error_panel(f"Unexpected by-type response for {user_type}")
                return None
            return [int(user_id) for user_id in data]
        except HTTPError as e:
            print_error_panel(api_error_message(e.response) if e.response else str(e))
            return None
        except Exception as e:
            print_error_panel(str(e))
            return None

    @staticmethod
    def save_failed_profiles(failed: list[int], user_type: str, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        exists = path.exists()
        with path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file, fieldnames=["bp_type", "user_id", "timestamp"]
            )
            if not exists:
                writer.writeheader()
            timestamp = datetime.now(UTC).isoformat()
            for user_id in failed:
                writer.writerow(
                    {"bp_type": user_type, "user_id": user_id, "timestamp": timestamp}
                )

    @api_caller
    @staticmethod
    def get_user_profile(user_id: int, **kwargs) -> dict | None:
        session: Session = kwargs["session"]
        token: str = kwargs["token"]
        root_url: str = kwargs["root_url"]

        try:
            response = session.get(
                f"{root_url.rstrip('/')}/user/profile",
                headers=get_headers(token),
                params={"user_id": user_id},
            )
            response.raise_for_status()
            body = response.json()
            if isinstance(body, dict) and "data" in body:
                data = body["data"]
                return data if isinstance(data, dict) else {"data": data}
            return body if isinstance(body, dict) else {"data": body}
        except HTTPError as e:
            print_error_panel(api_error_message(e.response) if e.response else str(e))
            return None
        except Exception as e:
            print_error_panel(str(e))
            return None


@app.command(
    "by-type",
    help="Get full profiles for all users of a bp_type.",
    no_args_is_help=True,
)
def get_users_by_type(
    user_type: str = typer.Argument(
        ...,
        help=f"bp_type to filter by. Known: {', '.join(BP_TYPES)} (others may exist).",
    ),
    filename: str | None = typer.Option(
        None,
        "--filename",
        "-f",
        help="Output filename (defaults to complete-by-type-<type>).",
    ),
    fmt: OutputFormat = typer.Option(
        OutputFormat.csv,
        "--format",
        "-fmt",
        help="Format to save output to",
    ),
    retries: int = typer.Option(
        3, "--retries", "-r", help="Number of passes over failed user IDs."
    ),
    failed_file: Path = typer.Option(
        Path("failed-complete-profiles.csv"),
        "--failed-file",
        help="CSV file where user IDs that failed all retries are recorded.",
    ),
):
    user_ids = Complete.get_users_by_type(user_type=user_type)
    if user_ids is None:
        raise typer.Exit(code=1)

    profiles: list[dict] = []
    pending = list(user_ids)

    for attempt in range(1, max(retries, 1) + 1):
        if not pending:
            break

        print(
            f"[cyan]Profile pass {attempt}/{max(retries, 1)}: {len(pending)} user(s)[/cyan]"
        )
        next_pending: list[int] = []

        for user_id in pending:
            try:
                profile = Complete.get_user_profile(user_id=user_id)
            except Exception:
                profile = None

            if profile is None:
                next_pending.append(user_id)
                continue
            if "user_id" not in profile:
                profile["user_id"] = user_id
            profiles.append(profile)

        pending = next_pending

    if profiles:
        save_dataframe(
            data=profiles,
            filename=filename,
            default_name=f"complete-by-type-{user_type}",
            output_format=fmt,
        )

    print(f"[green]{len(profiles)} profile(s) retrieved[/green]")
    if pending:
        Complete.save_failed_profiles(pending, user_type, failed_file)
        print_error_panel(
            f"{len(pending)} profile(s) failed after {max(retries, 1)} pass(es). "
            f"Saved to {failed_file.resolve()}",
            title="Failed Profiles",
        )
        raise typer.Exit(code=1)

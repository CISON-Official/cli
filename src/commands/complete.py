import typer
from requests import Response, Session
from requests.exceptions import HTTPError
from rich import print

from src.decorators import api_caller
from src.gui.print import print_error_panel
from src.types import OutputFormat
from src.utils import get_headers, save_dataframe

app = typer.Typer(name="complete")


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


@app.command("by-type", help="Get full profiles for all users of a bp_type.")
def get_users_by_type(
    user_type: str = typer.Argument(..., help="bp_type to filter by."),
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
):
    user_ids = Complete.get_users_by_type(user_type=user_type)
    if user_ids is None:
        raise typer.Exit(code=1)

    profiles: list[dict] = []
    failed: list[int] = []

    for user_id in user_ids:
        profile = Complete.get_user_profile(user_id=user_id)
        if profile is None:
            failed.append(user_id)
            continue
        if "user_id" not in profile:
            profile["user_id"] = user_id
        profiles.append(profile)

    if profiles:
        save_dataframe(
            data=profiles,
            filename=filename,
            default_name=f"complete-by-type-{user_type}",
            output_format=fmt,
        )

    print(f"[green]{len(profiles)} profile(s) retrieved[/green]")
    if failed:
        print_error_panel(
            f"Failed to retrieve {len(failed)} profile(s): {', '.join(map(str, failed))}",
            title="Failed Profiles",
        )
        raise typer.Exit(code=1)

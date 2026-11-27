import typer
from requests import Session, HTTPError

from src.utils import get_headers
from src.decorators import api_caller

app = typer.Typer(
    name="lab", no_args_is_help=True, help="Section for micellaneous activities"
)


@app.command(name="get-groups")
def super_get_groups():
    @api_caller
    def get_group(**kwargs):
        try:
            session: Session = kwargs["session"]
            token: str = kwargs["token"]
            root_url: str = kwargs["root_url"]

            response = session.get(
                f"{root_url.rstrip('/')}/lab/groups",
                headers=get_headers(token),
            )
            response.raise_for_status()

            print(response.json())

        except Exception as e:
            print(e)
    get_group()

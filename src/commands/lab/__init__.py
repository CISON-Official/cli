import typer
from requests import Session, HTTPError

from src.utils import get_headers
from src.decorators import api_caller

app = typer.Typer(
    name="lab", no_args_is_help=True, help="Section for micellaneous activities"
)

import hmac
import mimetypes
from pathlib import Path
import uuid
import typer
import random
import string
import hashlib

import ssl
from requests import Session

from src.config import setting
from src.decorators import api_caller
from src.commands.certificates.conference import app as conference_app
from src.commands.certificates.fellowship import app as fellowship_app
from src.commands.certificates.membership import app as membership_app
from src.commands.certificates.preconference import app as preconference_app
from src.commands.certificates.prs import app as prs_app
from src.commands.certificates.student import app as student_app
from src.utils import get_headers

app = typer.Typer(name="certificates")


class Custom:

    @staticmethod
    @api_caller
    def certification(
        name: str,
        user_name: str,
        user_email: str,
        certificate: Path = typer.Argument(
            ..., exists=True, file_okay=True, dir_okay=False, readable=True
        ),
        **kwargs,
    ) -> None:
        pass


app.add_typer(membership_app)
app.add_typer(prs_app)
app.add_typer(preconference_app)
app.add_typer(conference_app)
app.add_typer(fellowship_app)
app.add_typer(student_app)

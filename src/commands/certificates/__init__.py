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
        session: Session = kwargs["session"]
        token: str = kwargs["token"]
        root_url: str = kwargs["root_url"]

        mime_type, _ = mimetypes.guess_type(certificate)
        mime_type = (
            mime_type or "application/pdf"
        )  # Fallback to application/pdf or image/png

        cert_key = str(setting.CERT_AUTH_KEY).encode()
        message = (
            "".join([str(uuid.uuid4()) for _ in range(2)])
            .replace("-", random.choice(list(string.ascii_letters)))
            .encode()
        )
        hmac_key = hmac.new(cert_key, message, hashlib.sha256).hexdigest()

        print(name, user_name, user_email, certificate, setting.CERT_AUTH_KEY)

        with open(certificate, "rb") as cert_file:
            response = session.post(
                root_url + "certification/create",
                data=dict(
                    name=str(name),
                    cert_key=message.decode("utf-8"),
                    hmac_key=str(hmac_key),
                    user_name=str(user_name),
                    user_email=str(user_email),
                ),
                files={"certificate_file": cert_file},
                headers={
                    "Authorization": f"Bearer {token}",
                    # "Content-Type": "application/json",
                },
            )
            if response.ok:
                resp = response.json()
                print(f"""
                Certificate has been uploaded for {resp['user_name']}. The details include:
                    - Certificate Name: {resp['cert_name']}
                    - Certificate Email: {resp['user_email']}
                    - Certificate key: {resp['key']}
                    - Certificate Index: {resp['id']}
                """)
                return
            # logger.error(response.text)
            print(f"Certificate did not upload\n{response.text}")
            return

    @api_caller
    def upload_certificate(
        certificate: str,
        *args,
        **kwargs,
    ) -> None:
        session: Session = kwargs["session"]
        token: str = kwargs["token"]
        root_url: str = kwargs["root_url"]

        response = session.post(
            root_url + "certification/upload",
            files=dict(certificate_file=open(certificate, "rb")),
            headers=get_headers(token),
        )
        if response.ok:
            print(response.text)
            print("Created and sent the   certificates")
            return
        print(response.text)
        return


app.add_typer(membership_app)
app.add_typer(prs_app)
app.add_typer(preconference_app)
app.add_typer(conference_app)
app.add_typer(fellowship_app)
app.add_typer(student_app)


@app.command("upload", help="Command for creating custom certification")
def certification(name: str, user_name: str, user_email: str, certificate: str) -> None:

    Custom.certification(name, user_name, user_email, certificate)

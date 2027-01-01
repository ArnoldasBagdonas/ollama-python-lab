"""Recover a local administrator using the installed Open WebUI auth models."""

import asyncio
import getpass
import os
import sys
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    if not sys.stdin.isatty():
        raise ValueError("Run account recovery from an interactive host terminal.")
    data = Path(os.environ["DATA_DIR"])
    if not (data / "webui.db").is_file():
        raise ValueError("Create an Open WebUI admin account in the browser first.")
    if os.environ.get("DATABASE_URL"):
        raise ValueError("This command requires the lab's local Open WebUI database.")
    if not os.environ.get("WEBUI_SECRET_KEY"):
        os.environ["WEBUI_SECRET_KEY"] = (data / ".webui_secret_key").read_text().strip()

    # Match the packaged CLI's frontend lookup. Config initialization writes
    # static assets, so give this process its own temporary directory.
    os.environ["FROM_INIT_PY"] = "true"
    with TemporaryDirectory(prefix="lab-webui-recovery-") as static:
        os.environ["STATIC_DIR"] = static
        asyncio.run(recover())


async def recover():
    from sqlalchemy import select

    from open_webui.internal.db import get_async_db_context
    from open_webui.models.auths import Auth, AuthModel, Auths
    from open_webui.models.users import User
    from open_webui.utils.auth import get_password_hash, validate_password

    query = (
        select(Auth.id, Auth.email)
        .join(User, User.id == Auth.id)
        .where(User.role == "admin", Auth.active.is_(True))
        .order_by(Auth.email, Auth.id)
    )
    async with get_async_db_context() as session:
        admins = (await session.execute(query)).all()
    if not admins:
        raise ValueError("No active local Open WebUI admin was found.")
    if len(admins) == 1:
        account_id, email = admins[0]
    else:
        for number, (_, address) in enumerate(admins, 1):
            print(f"{number}. {address!r}")
        choice = input("Choose an administrator by number: ").strip()
        if not choice.isdecimal() or not 1 <= int(choice) <= len(admins):
            raise ValueError("Choose a number from the list of administrators.")
        account_id, email = admins[int(choice) - 1]
    print(f"Open WebUI admin login: {email!r}")

    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("New Open WebUI password: ")
        confirmation = getpass.getpass("Confirm new password: ")
    if not password or password != confirmation:
        raise ValueError("Enter the same non-empty password twice.")
    try:
        validate_password(password)
    except Exception as error:
        raise ValueError(str(error)) from None
    hashed = await get_password_hash(password)

    async with get_async_db_context() as session:
        current_query = (
            select(Auth)
            .join(User, User.id == Auth.id)
            .where(Auth.id == account_id, Auth.email == email, Auth.active.is_(True), User.role == "admin")
        )
        current = (await session.execute(current_query)).scalar_one_or_none()
        if current is None:
            raise ValueError("The selected administrator changed. Run account recovery again.")
        if not await Auths.update_user_password_by_id(
            account_id, hashed, current_auth=AuthModel.model_validate(current), db=session
        ):
            raise ValueError("The selected administrator could not be updated.")
    print("Open WebUI password updated. Sign in with the new password.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError, getpass.GetPassWarning):
        sys.exit("Account recovery cancelled.")
    except ValueError as error:
        sys.exit(str(error))
    except Exception as error:
        sys.exit(f"Open WebUI recovery failed ({type(error).__name__}). Check that the lab database is usable.")

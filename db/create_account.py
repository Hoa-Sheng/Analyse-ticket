"""Crée un compte de connexion dans la base de DATABASE_PATH.

Usage : python db/create_account.py <identifiant>
Le mot de passe est demandé deux fois, sans s'afficher.
"""

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import get_settings
from app.db.connection import connect, init_db
from app.services.auth import create_account


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("login", help="identifiant du compte")
    args = parser.parse_args()
    path = get_settings().database_path
    if not path.exists():
        print(
            f"Refusé : la base {path} n'existe pas. Vérifie DATABASE_PATH dans .env.",
            file=sys.stderr,
        )
        return 1
    password = getpass.getpass("Mot de passe : ")
    if password != getpass.getpass("Mot de passe, encore une fois : "):
        print("Refusé : les deux mots de passe sont différents.", file=sys.stderr)
        return 1
    init_db(path)  # ajoute les tables des comptes à une base créée avant elles
    conn = connect(path)
    try:
        create_account(conn, args.login, password)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        conn.close()
    print(f"Compte « {args.login} » créé.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

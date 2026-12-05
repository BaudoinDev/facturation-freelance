"""Permet de lancer les commandes avec python -m facturation."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())

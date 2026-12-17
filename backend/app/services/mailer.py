"""Envoi d'un email. Seule la simulation existe dans ce lot : rien ne part."""


def deliver(email_id: int) -> None:
    """Simulation : ne fait rien. Le mode smtp est refusé au démarrage (voir config.check_startup)."""

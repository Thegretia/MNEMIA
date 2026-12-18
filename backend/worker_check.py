"""Vérifie le passage d'une tâche réelle par le broker et le worker."""

from backend.celery_app import celery_app


def main() -> None:
    result = celery_app.send_task("mnemia.ping")
    # Ce programme de diagnostic est lancé depuis l'API ou le terminal,
    # jamais depuis une autre tâche Celery.
    answer = result.get(timeout=20)
    result.forget()
    if answer != "pong":
        raise RuntimeError(f"Réponse inattendue du worker : {answer!r}")
    print(f"Worker disponible : {result.id} → {answer}")


if __name__ == "__main__":
    main()

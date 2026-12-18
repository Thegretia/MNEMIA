"""Diagnostic sans effet métier pour vérifier API → Redis → worker."""

from celery import shared_task


@shared_task(name="mnemia.ping", ignore_result=False)
def ping() -> str:
    return "pong"

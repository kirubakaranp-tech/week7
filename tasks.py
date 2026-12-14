import os
import time

from celery import Celery
from celery.schedules import crontab
from celery.utils.log import get_task_logger

import database

BROKER_URL = os.getenv("CELERY_BROKER_URL", "filesystem://")
for folder in ["celery_data/queue", "celery_data/control"]:
    os.makedirs(folder, exist_ok=True)

celery_app = Celery("tasks", broker=BROKER_URL)
celery_app.conf.broker_transport_options = {
    "data_folder_in": "celery_data/queue",
    "data_folder_out": "celery_data/queue",
    "control_folder": "celery_data/control",
}
celery_app.conf.timezone = "Asia/Kolkata"
celery_app.conf.beat_schedule = {
    "nightly-reindex": {"task": "tasks.nightly_reindex", "schedule": crontab(hour=2, minute=0)},
}
log = get_task_logger(__name__)


@celery_app.task
def reindex_tenant(tenant_id):
    start = time.time()
    log.info(f"[celery] reindex tenant={tenant_id} started")
    with database.connect(tenant_id) as connection:
        rows = connection.execute("SELECT id, title FROM documents ORDER BY id").fetchall()
    for row in rows:
        time.sleep(3)
        log.info(f"[celery] indexed document {row['id']}: {row['title']}")
    log.info(f"[celery] reindex tenant={tenant_id} finished ({time.time() - start:.0f} s)")
    return len(rows)


@celery_app.task
def nightly_reindex():
    log.info("[celery beat] nightly reindex started")
    for tenant_id, name in database.TENANTS:
        reindex_tenant.delay(tenant_id)
    log.info("[celery beat] nightly reindex finished, jobs queued for all tenants")

"""Durable background quota-alert worker. Alerts print to stdout; failures print to stderr.
Production delivery via email is deliberately out of scope and documented in README.
"""
import logging
import time
from sqlalchemy import select
from app.db import SessionLocal
from app.models import BackgroundJob
logging.basicConfig(level=logging.INFO)
log=logging.getLogger('metering.worker')

def run_once():
    with SessionLocal.begin() as db:
        jobs=db.scalars(select(BackgroundJob).where(BackgroundJob.status.in_(['pending','retry'])).order_by(BackgroundJob.id).with_for_update(skip_locked=True).limit(20)).all()
        for job in jobs:
            try:
                job.attempts+=1
                log.info('QUOTA ALERT tenant=%s month=%s threshold=%d%%',job.tenant_id,job.period,job.threshold)
                job.status='complete';job.error=None
            except Exception as exc:
                job.error=str(exc)[:500]
                job.status='failed' if job.attempts>=3 else 'retry'
                log.error('ALERT DELIVERY FAILURE job=%s error=%s',job.id,job.error)
                if job.status=='failed': log.critical('ACTION REQUIRED failed alert job=%s',job.id)

def main():
    while True:
        try: run_once()
        except Exception: log.exception('Worker cycle failed; retrying')
        time.sleep(5)
if __name__=='__main__':main()

"""
Calculate All started by another run, with trigger Auto.

A Control Center Fill or Replace of one type that ends Success or Partial,
Fill All / Replace All before their Backup, and a Pull that neither crashed
nor left tabs unread each end by running Calculate All. It is part of the run
that started it: that run already holds the lock that keeps every other Fill,
Replace, Calculate, Pull and Backup out (worker.py), so it claims nothing and
is never refused as "already running". It logs as a run of its own, trigger
Auto.
"""

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import DataControlLog
from app.services import calculation


def run_auto_calculate(db: Session) -> dict:
    """
    Calculate All, logged with trigger Auto. Raises what Calculate All raises,
    after its rows are logged.

    run_calculate_all logs its own rows as Manual; the rows it wrote are
    retagged afterwards rather than threaded through it. They are the
    Calculate All run row written after `before` and the step rows under it:
    the caller's lock means no other Calculate All can have written one.
    """
    before = db.query(func.max(DataControlLog.id)).scalar() or 0
    try:
        return calculation.run_calculate_all(db)
    finally:
        _retag_auto(db, before)


def _retag_auto(db: Session, before: int) -> None:
    run_ids = [
        row_id
        for (row_id,) in db.query(DataControlLog.id).filter(
            DataControlLog.id > before,
            DataControlLog.parent_id.is_(None),
            DataControlLog.action_specific == "Calculate All",
        )
    ]
    if not run_ids:
        return
    db.query(DataControlLog).filter(
        or_(DataControlLog.id.in_(run_ids), DataControlLog.parent_id.in_(run_ids))
    ).update({DataControlLog.type: "Auto"}, synchronize_session=False)
    db.commit()

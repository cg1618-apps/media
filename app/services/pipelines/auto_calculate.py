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

from sqlalchemy.orm import Session

from app.services import calculation


def run_auto_calculate(db: Session) -> dict:
    """
    Calculate All, logged with trigger Auto: its run row and every step row
    under it. Raises what Calculate All raises, after its rows are logged.
    """
    return calculation.run_calculate_all(db, action_type="Auto")

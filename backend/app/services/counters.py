"""Reference counters (portable replacement for database sequences, works the same on Oracle).

`lock_counter` returns the counter row locked FOR UPDATE until the transaction ends, so two users
saving at the same moment get consecutive numbers. If two transactions create the same new counter
at once (first number of a new year), the loser's insert is rolled back to a savepoint and it waits
for the winner's row instead of failing.
"""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.scenario import ReferenceCounter


def lock_counter(db: Session, key: str) -> ReferenceCounter:
    stmt = select(ReferenceCounter).where(ReferenceCounter.counter_key == key).with_for_update()
    c = db.scalar(stmt)
    if c is None:
        try:
            with db.begin_nested():
                db.add(ReferenceCounter(counter_key=key, last_value=0))
        except IntegrityError:
            pass  # created by a concurrent transaction: lock that row below
        c = db.scalar(stmt)
    return c

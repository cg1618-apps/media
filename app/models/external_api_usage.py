"""ExternalApiUsage ORM model: requests spent per day on a quota-limited source."""

from sqlalchemy import Boolean, Column, Date, Integer, String, text

from app.database import Base


class ExternalApiUsage(Base):
    """
    One row per (source, Taipei day): how many requests this database has
    made to a source with a daily quota, and whether the source itself has
    said the day's quota is spent. OMDb is the only source counted.

    Written only by app/services/integrations/api_usage.py, in transactions
    of its own. Per-machine state: it is not a sheet tab, so Backup and Pull
    never carry it, and each database counts only its own requests.
    """

    __tablename__ = "external_api_usage"

    source = Column(String, primary_key=True)
    day = Column(Date, primary_key=True)
    count = Column(Integer, nullable=False, server_default=text("0"))
    spent = Column(Boolean, nullable=False, server_default=text("false"))

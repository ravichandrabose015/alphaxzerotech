"""Compatibility helpers for the manual content phase.

Routes retain the original exception type while the catalogue is stored in a
local JSON file.  No PostgreSQL connection or external database is required.
"""


class MarketplaceUnavailable(RuntimeError):
    pass


def is_configured() -> bool:
    return True


def init_app(_application) -> None:
    return None

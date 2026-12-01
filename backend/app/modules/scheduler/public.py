from datetime import datetime
from typing import Protocol


class JobsPort(Protocol):
    async def failed_since(self, since: datetime) -> int: ...

from typing import Any, Protocol


class SystemSettingsPort(Protocol):
    async def get(self, key: str) -> Any: ...


class FxPort(Protocol):
    async def usd_to_pkr(self) -> float: ...

import asyncio
from abc import ABC, abstractmethod

import structlog
from pydantic import BaseModel

logger = structlog.get_logger()


class ToolError(Exception):
    def __init__(self, code: str, retryable: bool, message: str) -> None:
        self.code = code
        self.retryable = retryable
        self.message = message
        super().__init__(message)


class BaseTool(ABC):
    name: str
    timeout_seconds: int = 10
    max_retries: int = 2

    async def run(self, args: BaseModel, trace_id: str) -> BaseModel:
        logger.info("tool.start", tool=self.name, trace_id=trace_id)
        for attempt in range(self.max_retries + 1):
            try:
                result = await asyncio.wait_for(
                    self._execute(args), timeout=self.timeout_seconds
                )
                logger.info("tool.success", tool=self.name, trace_id=trace_id)
                return result
            except asyncio.TimeoutError:
                if attempt == self.max_retries:
                    raise ToolError(
                        "TIMEOUT",
                        retryable=True,
                        message=f"{self.name} timed out after {self.timeout_seconds}s",
                    )
                logger.warning(
                    "tool.timeout_retry", tool=self.name, attempt=attempt, trace_id=trace_id
                )
            except ToolError:
                raise
            except Exception as e:
                raise ToolError("UNEXPECTED", retryable=False, message=str(e)) from e
        # unreachable — loop always raises on last attempt
        raise ToolError("TIMEOUT", retryable=True, message=f"{self.name} timed out")

    @abstractmethod
    async def _execute(self, args: BaseModel) -> BaseModel:
        ...

import asyncio
from pathlib import Path

from fastapi.staticfiles import StaticFiles
from iat_service.iat_app import IATApp
from iat_service.models import (
    IATAppRouters,
    IATRequest,
    IATResponse,
    IATRouterArgs,
    IATServiceConfig,
)
from iat_service.router import IATRouter
from pydantic import ConfigDict, Field

from agent_pipeline.run_agent import build_agent, run_investigation


class ChatRequest(IATRequest):
    model_config = ConfigDict(populate_by_name=True, alias_generator=None)

    message: str = Field(min_length=1)


class ChatResponse(IATResponse):
    model_config = ConfigDict(populate_by_name=True, alias_generator=None)

    answer: str
    investigation: dict | None


class InvestigationService:
    def __init__(self):
        self.pipeline = None
        self.lock = asyncio.Lock()

    async def chat(self, message: str) -> ChatResponse:
        async with self.lock:
            if self.pipeline is None:
                self.pipeline = await build_agent()
            answer, report = await run_investigation(self.pipeline, message)

        return ChatResponse(answer=answer, investigation=report)


class ChatRouter(IATRouter):
    async def __call__(self, request: ChatRequest) -> ChatResponse:
        service = self.additional_kwargs["investigation_service"]
        return await service.chat(request.message)


config = IATServiceConfig(
    routers={
        "chat": IATAppRouters(
            label="chat",
            router_class=ChatRouter,
            router_args=IATRouterArgs(
                path="/chat",
                methods=["POST"],
                response_model=ChatResponse,
            ),
            additional_kwargs={
                "investigation_service": InvestigationService(),
            },
        )
    }
)

iat_application = IATApp(
    config=config,
    router_args=list(config.routers.values()),
    middlewares=[],
    shutdown_hooks={},
    health_checks_calls={},
)

app = iat_application.app

frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
app.mount("/ui", StaticFiles(directory=frontend_dir, html=True), name="ui")
import json

from iat_agent.lambdas.lambda_type import LambdaFunction
from pydantic import BaseModel, Field

from analysis_pipeline.incident_analysis import analyze_incident
from retrieval_pipeline.incident_retrieval import fetch_incident_events


class InvestigateOperationInput(BaseModel):
    operation_id: str = Field(
        min_length=1,
        description="Exact operation ID to investigate, such as OP-1001.",
    )


def investigate_operation(operation_id: str) -> dict:
    events = fetch_incident_events(operation_id)

    if not events:
        return {
            "status": "NOT_FOUND",
            "operation_id": operation_id,
        }

    return {
        "status": "COMPLETE",
        "operation_id": operation_id,
        "findings": analyze_incident(events),
        "events": events,
    }

# tool(operation_id="OP-1001")
class InvestigateOperation(LambdaFunction):
    def __call__(self, operation_id: str) -> str:
        report = investigate_operation(operation_id)
        return json.dumps(report, default=str)
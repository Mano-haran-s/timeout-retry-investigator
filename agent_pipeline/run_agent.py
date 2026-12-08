import argparse
import asyncio
import json
from pathlib import Path

import yaml
from iat_agent.interfaces.interfaces import ConfigCrate, InputCrate
from iat_agent.pipelines.pipeline import IATAgentPipeline
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent_pipeline.incident_tools import InvestigateOperationInput


CONFIG_PATH = Path(__file__).with_name("agent_config.yaml")


async def build_agent():
    with CONFIG_PATH.open(encoding="utf-8") as file:
        config = ConfigCrate(**yaml.safe_load(file))

    config.lambdas["investigate_operation"].lambda_schema = InvestigateOperationInput
    return await IATAgentPipeline.instantiate(config)


async def run_investigation(pipeline, question):
    result = await asyncio.wait_for(
        pipeline.lowcode_pipeline_async(
            pipeline_input=InputCrate(
                pipeline_placeholders={
                    "messages": [HumanMessage(content=question)]
                }
            ),
            predefined_runtime_graph_label="incident_graph",
            framework_config={"recursion_limit": 8},
        ),
        timeout=420,
    )

    messages = result.output["messages"]
    report = None
    print("**********",messages,"**********")

    for message in messages:
        if isinstance(message, ToolMessage) and message.name == "investigate_operation":
            if message.status == "error":
                raise RuntimeError(message.content)
            report = json.loads(message.content)

    final = messages[-1]
    print("final",final,"final")
    if not isinstance(final, AIMessage) or not isinstance(final.content, str):
        raise RuntimeError("The agent did not return a text answer.")

    user_question = question.rsplit("\nUser question: ", 1)[-1].strip()

    if report and report.get("status") == "COMPLETE":
        operation_id = report["operation_id"]
        if user_question.casefold() == f"investigate {operation_id}".casefold():
            findings = report["findings"]
            timing_ids = ", ".join(findings["timing_evidence"]) or "none"
            duplicate_ids = ", ".join(findings["duplicate_evidence"]) or "none"

            answer = (
                f"Original committed before the retry: "
                f"{findings['committed_before_retry']} (evidence: {timing_ids}).\n"
                f"Retry created a duplicate order: "
                f"{findings['duplicate_order']} (evidence: {duplicate_ids})."
            )
            return answer, report

    answer = final.content.rsplit("</think>", 1)[-1].strip()
    if final.response_metadata.get("finish_reason") == "length" or "<think>" in answer or not answer:
        answer = "The agent did not finish its answer. You can review any returned evidence below."

    return answer, report


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    args = parser.parse_args()

    pipeline = await build_agent()
    answer, report = await run_investigation(pipeline, args.question)

    if report is not None:
        print(f"[Tool result] investigate_operation: {report['status']}")
    print(answer)


if __name__ == "__main__":
    asyncio.run(main())
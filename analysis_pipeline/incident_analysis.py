import argparse
import json

from retrieval_pipeline.incident_retrieval import fetch_incident_events


def find_event(events, source, event_type, request_id=None):
    matches = [
        event
        for event in events
        if event["event_source"] == source
        and event["event_type"] == event_type
        and (request_id is None or event["request_id"] == request_id)
    ]
    if len(matches) == 1:
        return matches[0]
    return None

def analyze_incident(events):
    result = {
        "committed_before_retry": "UNKNOWN",
        "duplicate_order": "UNKNOWN",
        "timing_evidence": [],
        "duplicate_evidence": [],
    }
    # E3 — client timeout
    timeout = find_event(events, "client", "timeout")
    # E4 — client sent the retry
    retry = find_event(events, "client", "retry_sent")
    if timeout is None or retry is None:
        return result
    
    # E2 — database committed the original request
    original_commit = find_event(
        events, "database", "commit", timeout["request_id"]
    )
    # E5 — database committed the retry
    retry_commit = find_event(
        events, "database", "commit", retry["request_id"]
    )
   


    if original_commit is not None:
        commit_time = original_commit["event_time_utc"]
        retry_time = retry["event_time_utc"]
        if commit_time < retry_time:
            result["committed_before_retry"] = "YES"
        elif commit_time > retry_time:
            result["committed_before_retry"] = "NO"
        result["timing_evidence"] = [original_commit["event_id"], retry["event_id"]]

    if original_commit is not None and retry_commit is not None:
        original_order = original_commit["effect_id"]
        retry_order = retry_commit["effect_id"]
        if original_order and retry_order:
            result["duplicate_order"] = "YES" if original_order != retry_order else "NO"
            result["duplicate_evidence"] = [
                original_commit["event_id"],
                retry_commit["event_id"],
            ]

    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation_id")
    args = parser.parse_args()

    events = fetch_incident_events(args.operation_id)
    print(json.dumps(analyze_incident(events), indent=2))
import json
import os
from pathlib import Path

import oracledb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INCIDENT_FILE = PROJECT_ROOT / "data" / "incidents" / "OP-1001.json"

INSERT_EVENT = """
MERGE INTO incident_events target
USING (
    SELECT :operation_id AS operation_id, :event_id AS event_id
    FROM dual
) incoming
ON (
    target.operation_id = incoming.operation_id
    AND target.event_id = incoming.event_id
)
WHEN NOT MATCHED THEN
    INSERT (
        operation_id, event_id, request_id, event_source,
        event_type, event_time, transaction_id, effect_id
    )
    VALUES (
        incoming.operation_id, incoming.event_id, :request_id, :event_source,
        :event_type, TO_TIMESTAMP_TZ(:event_time, 'YYYY-MM-DD HH24:MI:SS TZH:TZM'),
        :transaction_id, :effect_id
    )
"""


def main():
    incident = json.loads(INCIDENT_FILE.read_text(encoding="utf-8-sig"))
    operation_id = incident["operation_id"]
    rows = []

    for event in incident["events"]:
        rows.append({
            "operation_id": operation_id,
            "event_id": event["event_id"],
            "request_id": event["request_id"],
            "event_source": event["source"],
            "event_type": event["type"],
            "event_time": event["timestamp"].replace("T", " ").replace("Z", " +00:00"),
            "transaction_id": event.get("transaction_id"),
            "effect_id": event.get("effect_id"),
        })

    with oracledb.connect(
        user=os.environ["IAT_IT_USER"],
        password=os.environ["IAT_IT_PASSWORD"],
        dsn=os.environ["IAT_IT_DSN"],
    ) as connection:
        with connection.cursor() as cursor:
            cursor.executemany(INSERT_EVENT, rows)
            inserted = cursor.rowcount
        connection.commit()

    print(f"{operation_id}: {inserted} new events stored in INCIDENT_EVENTS.")


if __name__ == "__main__":
    main()
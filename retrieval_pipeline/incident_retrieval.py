import argparse
import json
import os

import oracledb


SELECT_EVENTS = """
SELECT event_id, request_id, event_source, event_type,
       SYS_EXTRACT_UTC(event_time) AS event_time_utc,
       transaction_id, effect_id
FROM incident_events
WHERE operation_id = :operation_id
ORDER BY event_time, event_id
"""


def fetch_incident_events(operation_id):
    with oracledb.connect(
        user=os.environ["IAT_IT_USER"],
        password=os.environ["IAT_IT_PASSWORD"],
        dsn=os.environ["IAT_IT_DSN"],
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(SELECT_EVENTS, operation_id=operation_id)
# [ cur description
#     ("EVENT_ID", ...),
#     ("REQUEST_ID", ...),
#     ("EVENT_TYPE", ...),
# ]
            columns = [column[0].lower() for column in cursor.description]
            # ["event_id", "request_id", "event_type"]
            return [dict(zip(columns, row)) for row in cursor]
            # ("event_id", "E2")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation_id")
    args = parser.parse_args()

    events = fetch_incident_events(args.operation_id)
    print(json.dumps(events, indent=2, default=str))
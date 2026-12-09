"""Map the weekly trigger to its Amsterdam reporting Thursday."""

import json
import os
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from campervan_search.state_store import api

CRONS = ("0 13 * * 4", "0 14 * * 4")
AMSTERDAM = ZoneInfo("Europe/Amsterdam")
THURSDAY = 3
MAX_SCHEDULE_DELAY = timedelta(hours=36)


def scheduled_period(cron, now):
    if now.tzinfo is None:
        raise ValueError("Schedule evaluation requires an aware timestamp")
    if cron not in CRONS:
        raise ValueError("Unknown production cron")
    # GitHub can create Thursday's run on Friday. Attribute it to the
    # most recent Amsterdam Thursday, but reject overly stale starts.
    local = now.astimezone(AMSTERDAM)
    thursday = local.date() - timedelta(days=(local.weekday() - THURSDAY) % 7)
    intended = datetime.combine(thursday, time(15), AMSTERDAM).astimezone(
        timezone.utc
    )
    delay = now.astimezone(timezone.utc) - intended
    if not timedelta(0) <= delay <= MAX_SCHEDULE_DELAY:
        return None
    if int(cron.split()[1]) != intended.hour:
        return None
    return thursday.isoformat()


def main():
    with open(os.environ["GITHUB_EVENT_PATH"]) as stream:
        event = json.load(stream)
    kind = os.environ["GITHUB_EVENT_NAME"]
    if kind == "schedule":
        # created_at belongs to the original run, even if rerun on
        # another day
        # or after a DST transition. Today's date would silently skip
        # recovery.
        run = api(
            os.environ["GITHUB_REPOSITORY"],
            "actions/runs/" + os.environ["GITHUB_RUN_ID"],
        )
        created = datetime.fromisoformat(
            run["created_at"].replace("Z", "+00:00")
        )
        period = scheduled_period(event["schedule"], created)
        mode = "production"
    else:
        period = "development-" + os.environ["GITHUB_RUN_ID"]
        mode = "development"
    output = (
        "enabled="
        + str(period is not None).lower()
        + "\nmode="
        + mode
        + "\nperiod="
        + (period or "")
        + "\n"
    )
    with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
        stream.write(output)
    print(output, end="")


if __name__ == "__main__":
    main()

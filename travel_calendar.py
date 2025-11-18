from datetime import date, datetime, timedelta
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

BASE_DIR = Path(__file__).parent
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
TOKEN_PATH = BASE_DIR / "token.json"


def get_calendar_service():
    """Authorize and return a Google Calendar API service."""
    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_PATH), SCOPES
            )
            creds = flow.run_local_server(port=0)
        with TOKEN_PATH.open("w") as token:
            token.write(creds.to_json())

    service = build("calendar", "v3", credentials=creds)
    return service


def get_travel_dates_for_range(start_date: date, end_date: date):
    """
    Return a set of date strings (YYYY-MM-DD) that are 'travel days'
    between start_date (inclusive) and end_date (exclusive).
    """
    service = get_calendar_service()

    # Time range in RFC3339 format
    time_min = datetime.combine(start_date, datetime.min.time()).isoformat() + "Z"
    time_max = datetime.combine(end_date, datetime.min.time()).isoformat() + "Z"

    # Use 'primary' calendar or replace with a specific calendarId if you have a dedicated Travel calendar
    calendar_id = "primary"

    events_result = (
        service.events()
        .list(
            calendarId=calendar_id,
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )
    events = events_result.get("items", [])

    travel_dates = set()
    TRAVEL_KEYWORDS = ["travel", "flight", "trip", "airport", "fly"]

    for event in events:
        summary = (event.get("summary") or "").lower()

        if not any(keyword in summary for keyword in TRAVEL_KEYWORDS):
            continue

        start = event["start"].get("dateTime") or event["start"].get("date")
        # Handle all-day events (date) or dateTime with timezone
        if "T" in start:
            event_date_str = start.split("T")[0]
        else:
            event_date_str = start

        travel_dates.add(event_date_str)

    return travel_dates


if __name__ == "__main__":
    # Quick manual test: next 7 days from today
    today = date.today()
    end = today + timedelta(days=7)
    travel = get_travel_dates_for_range(today, end)
    print("Travel dates in next 7 days:", travel)

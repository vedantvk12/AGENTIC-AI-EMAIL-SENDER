# calendar_client.py
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

class CalendarClient:
    def __init__(self, credentials):
        """Initializes the CalendarClient with shared credentials."""
        try:
            self.service = build('calendar', 'v3', credentials=credentials)
        except HttpError as error:
            print(f'An error occurred building the Calendar service: {error}')
            self.service = None

    def create_event(self, summary, start_time, end_time, attendees):
        """Creates a new event on the user's primary calendar."""
        if not self.service: return False
        event = {
            'summary': summary,
            'start': {'dateTime': start_time.isoformat(), 'timeZone': 'Asia/Kolkata'},
            'end': {'dateTime': end_time.isoformat(), 'timeZone': 'Asia/Kolkata'},
            'attendees': [{'email': email} for email in attendees],
            'reminders': {'useDefault': True},
        }
        try:
            event = self.service.events().insert(calendarId='primary', body=event).execute()
            print(f'Event created: {event.get("htmlLink")}')
            return True
        except HttpError as error:
            print(f'An error occurred creating event: {error}')
            return False
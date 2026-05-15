# email_client.py
import base64
from email.mime.text import MIMEText
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

class EmailClient:
    def __init__(self, credentials):
        """Initializes the EmailClient with shared credentials."""
        try:
            self.service = build('gmail', 'v1', credentials=credentials)
        except HttpError as error:
            print(f'An error occurred building the Gmail service: {error}')
            self.service = None

    def fetch_unread_emails(self, max_results=5):
        if not self.service: return []
        try:
            results = self.service.users().messages().list(userId='me', labelIds=['INBOX', 'UNREAD'], maxResults=max_results).execute()
            messages = results.get('messages', [])
            email_list = []
            if not messages:
                print('No unread messages found.')
                return []
            for message in messages:
                msg = self.service.users().messages().get(userId='me', id=message['id'], format='full').execute()
                email_data = {'id': message['id'], 'threadId': msg['threadId']}
                headers = msg['payload']['headers']
                for header in headers:
                    if header['name'] == 'Subject': email_data['subject'] = header['value']
                    if header['name'] == 'From': email_data['from'] = header['value']
                    if header['name'] == 'To': email_data['to'] = header['value']
                
                if 'parts' in msg['payload']:
                    for part in msg['payload']['parts']:
                        if part['mimeType'] == 'text/plain':
                            data = part['body'].get('data')
                            if data:
                                email_data['body'] = base64.urlsafe_b64decode(data).decode('utf-8')
                                break
                else:
                    data = msg['payload']['body'].get('data')
                    if data:
                        email_data['body'] = base64.urlsafe_b64decode(data).decode('utf-8')
                
                if 'body' not in email_data: email_data['body'] = msg['snippet'] # Fallback
                email_list.append(email_data)
            return email_list
        except HttpError as error:
            print(f'An error occurred fetching emails: {error}')
            return []
            
    def send_email(self, to, subject, message_text):
        if not self.service: return False
        try:
            message = MIMEText(message_text)
            message['to'] = to
            message['subject'] = subject
            encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
            create_message = {'raw': encoded_message}
            
            send_message = (self.service.users().messages().send(userId="me", body=create_message).execute())
            print(f"Message Id: {send_message['id']} sent successfully.")
            return True
        except HttpError as error:
            print(f'An error occurred sending email: {error}')
            return False

    def archive_email(self, msg_id):
        if not self.service: return False
        try:
            self.service.users().messages().modify(userId='me', id=msg_id, body={'removeLabelIds': ['INBOX']}).execute()
            print(f"Archived message {msg_id}.")
            return True
        except HttpError as error:
            print(f'An error occurred during archival: {error}')
            return False
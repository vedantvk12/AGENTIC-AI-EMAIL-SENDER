import csv
from datetime import datetime, timedelta, date
import auth
from email_client import EmailClient
from calendar_client import CalendarClient
from llm_handler import LLMHandler
import threading

from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
import pymysql
from urllib.parse import quote_plus

app = Flask(__name__)
CORS(app)

DB_USER = "root"
DB_PASSWORD = "Vedantvk@12"  
DB_HOST = "localhost"
DB_NAME = "ai_agent_db"
safe_password = quote_plus(DB_PASSWORD)
app.config['SQLALCHEMY_DATABASE_URI'] = f'mysql+pymysql://{DB_USER}:{safe_password}@{DB_HOST}/{DB_NAME}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class ActionLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    action = db.Column(db.String(100), nullable=False)
    email_id = db.Column(db.String(200), nullable=True)
    details = db.Column(db.Text, nullable=True)

class Task(db.Model):
    __tablename__ = 'tasks'
    id = db.Column(db.Integer, primary_key=True)
    task_description = db.Column(db.Text, nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(50), default='pending')
    related_email_id = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmailAgent:
    def __init__(self):
        print("Initializing Advanced AI Agent...")
        credentials = auth.get_credentials()
        self.email_client = EmailClient(credentials)
        self.calendar_client = CalendarClient(credentials)
        self.llm = LLMHandler()
        self.last_fetched_emails = []

    def log_action(self, action, email_id, details):
        timestamp = datetime.now().isoformat()
        print(f"LOG: {action} - {details}") 
        try:
            log_entry = ActionLog(action=action, email_id=email_id, details=details)
            db.session.add(log_entry)
            db.session.commit()
        except Exception as e:
            print(f"DATABASE ERROR: Failed to log action. {e}")
            db.session.rollback()

    def check_pending_tasks(self):
        print("Checking for pending tasks...")
        today = date.today()
        task_list_str = ""
        try:
            pending_tasks = Task.query.filter(
                Task.status == 'pending',
                Task.due_date <= today
            ).all()

            if pending_tasks:
                task_list_str = "--- Pending Tasks For Today ---\n"
                for i, task in enumerate(pending_tasks):
                    task_list_str += f"{i+1}. {task.task_description} (Due: {task.due_date.strftime('%Y-%m-%d')})\n"
                task_list_str += "\n"
            return task_list_str
        except Exception as e:
            print(f"DATABASE ERROR: Could not check tasks. {e}")
            return "Error: Could not connect to tasks database.\n\n"

    def fetch_and_summarize_emails(self):
        print("Fetching and summarizing emails...")
        task_summary = self.check_pending_tasks()

        unread_emails = self.email_client.fetch_unread_emails(max_results=5)
        if not unread_emails:
            self.last_fetched_emails = []
            return f"{task_summary}Inbox is clear. No new emails to process."
        
        for email in unread_emails:
            email['analysis'] = self.llm.analyze_email_advanced(email)
        
        sorted_emails = sorted(unread_emails, key=lambda e: e.get('analysis', {}).get('priority_score', 0), reverse=True)
        self.last_fetched_emails = sorted_emails
        
        email_summary = "--- Prioritized Email Digest ---\n"
        for i, email in enumerate(sorted_emails):
            analysis = email.get('analysis', {})
            email_summary += (f"{i+1}. [Score: {analysis.get('priority_score', 'N/A')}/10] From: {email.get('from', 'N/A')}\n"
                        f"   Subject: {email.get('subject', 'N/A')}\n"
                        f"   Intent: {analysis.get('intent', 'N/A')}\n\n")
        
        email_summary += "Available Commands: 'reply [num]', 'archive [num]', 'schedule [num]', 'track [num]', 'compose', or 'check emails' to refresh."
        
        return f"{task_summary}{email_summary}"

    def execute_command_in_background(self, full_command_str, data={}):
        with app.app_context():
            print(f"BACKGROUND TASK: Executing '{full_command_str}' with data: {data}")
            parts = full_command_str.lower().strip().split()
            if not parts: return

            cmd, args = parts[0], parts[1:]

            if cmd == 'compose':
                recipient = data.get('recipient')
                subject = data.get('subject')
                intent = data.get('intent')
                email_type = data.get('email_type')
                if not all([recipient, subject, intent, email_type]):
                    print("BACKGROUND ERROR: Missing data for compose command.")
                    return
                
                draft = self.llm.draft_new_email(intent, email_type, recipient, subject)
                if self.email_client.send_email(to=recipient, subject=subject, message_text=draft):
                    self.log_action('COMPOSE_SEND', 'N/A', f"Sent '{email_type}' email to {recipient}")
                else:
                    print("BACKGROUND ERROR: Failed to send email.")
                return

            if not self.last_fetched_emails:
                print("BACKGROUND ERROR: 'check emails' must be run first.")
                return

            try:
                email_num = int(args[0])
                email = self.last_fetched_emails[email_num - 1]
            except (ValueError, IndexError):
                print("BACKGROUND ERROR: Invalid email number.")
                return

            if cmd == 'reply':
                intent = data.get('intent')
                email_type = data.get('email_type')
                if not intent or not email_type:
                    print("BACKGROUND ERROR: Missing intent or email_type for reply.")
                    return
                
                draft = self.llm.draft_reply(email, intent, email_type)
                if self.email_client.send_email(to=email['from'], subject=f"Re: {email['subject']}", message_text=draft):
                    self.log_action('SEND_EMAIL', email['id'], f"Sent '{email_type}' reply to {email['from']}")
                    self.email_client.archive_email(email['id'])
                else:
                    print("BACKGROUND ERROR: Failed to send reply.")

            elif cmd == 'archive':
                self.email_client.archive_email(email['id'])
                self.log_action('ARCHIVE', email['id'], f"Archived email from {email['from']}")

            elif cmd == 'schedule':
                start_str = data.get('start_time')
                duration_min = data.get('duration', 30)
                if not start_str:
                    print("BACKGROUND ERROR: Missing 'start_time' for schedule command.")
                    return
                
                try:
                    start_time = datetime.strptime(start_str, "%Y-%m-%d %H:%M")
                    end_time = start_time + timedelta(minutes=int(duration_min))
                    attendees = [email.get('from')]
                    summary = f"Meeting regarding: {email.get('subject')}"
                    
                    if self.calendar_client.create_event(summary, start_time, end_time, attendees):
                        self.log_action('SCHEDULE_MEETING', email['id'], f"Scheduled meeting with {attendees[0]}")
                    else:
                        print(f"BACKGROUND ERROR: Failed to create calendar event.")
                except Exception as e:
                    print(f"BACKGROUND ERROR: An unexpected error occurred during scheduling: {e}")
            
            elif cmd == 'track':
                description = data.get('description')
                due_date_str = data.get('due_date') # Expects "YYYY-MM-DD"
                if not description or not due_date_str:
                    print("BACKGROUND ERROR: Missing description or due_date for track command.")
                    return
                try:
                    due_date_obj = datetime.strptime(due_date_str, "%Y-%m-%d").date()
                    new_task = Task(
                        task_description=description,
                        due_date=due_date_obj,
                        status='pending',
                        related_email_id=email['id']
                    )
                    db.session.add(new_task)
                    db.session.commit()
                    self.log_action('TRACK_TASK', email['id'], f"New task created: '{description}'")
                except Exception as e:
                    print(f"DATABASE ERROR: Could not create task. {e}")
                    db.session.rollback()
            
            else:
                print(f"BACKGROUND ERROR: Unknown command '{cmd}'")


# --- WEB SERVER SETUP ---
agent = EmailAgent()

@app.route('/api/command', methods=['POST'])
def handle_command():
    try:
        data = request.get_json()
        command_str = data.get('command')
        if not command_str:
            return jsonify({'error': 'No command provided'}), 400
        
        if command_str.lower().strip() == 'check emails':
            response_text = agent.fetch_and_summarize_emails()
            return jsonify({'reply': response_text})
        
        else:
            thread = threading.Thread(
                target=agent.execute_command_in_background,
                args=(command_str, data)
            )
            thread.start()
            if "track" in command_str:
                 return jsonify({'reply': f"OK. The agent is now tracking that task."})
            else:
                 return jsonify({'reply': f"Acknowledged. The agent is now working on: '{command_str}'..."})

    except Exception as e:
        print(f"An error occurred in the API endpoint: {e}")
        return jsonify({'error': 'An internal server error occurred'}), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    print("--- SERVER READY ---")
    app.run(host='0.0.0.0', port=5000, debug=False)
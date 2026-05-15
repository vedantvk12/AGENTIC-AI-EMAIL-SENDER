import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

class LLMHandler:
    def __init__(self):
        try:
            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                raise ValueError("GROQ_API_KEY not found in .env file or is empty.")
            
            self.client = Groq(api_key=api_key)
            
            # --- THIS IS THE ONLY LINE I CHANGED ---
            self.model_name = "llama-3.1-8b-instant" 
            # --- END OF CHANGE ---
            
            print(f"LLM Handler initialized with active model: {self.model_name}")

        except Exception as e:
            print(f"Error initializing LLM Handler: {e}")
            self.client = None

    def _generate_content(self, prompt):
        if not self.client: return "Error: LLM client not initialized."
        try:
            chat_completion = self.client.chat.completions.create(messages=[{"role": "user", "content": prompt}], model=self.model_name)
            return chat_completion.choices[0].message.content
        except Exception as e:
            print(f"Error during LLM content generation: {e}")
            return f"Error during generation: {e}"

    def analyze_email_advanced(self, email):
        """
        Analyzes email using a direct prompt, but truncates the body to prevent errors.
        """
        if not self.client: return {"priority_score": 3, "intent": "Unknown"}
        
        body = email.get('body', 'N/A')
        truncated_body = body[:3000] # Limit to 3000 characters
        
        email_content = f"From: {email.get('from', 'N/A')}\nSubject: {email.get('subject', 'N/A')}\n\n{truncated_body}..."
        
        prompt = f"""Analyze the following email and provide a JSON object with two keys: 'priority_score' (an integer from 1 to 10) and 'intent' (a short string describing the sender's goal).

        Email:
        ---
        {email_content}
        ---

        JSON Response:"""

        try:
            response_text = self._generate_content(prompt)
            # Find the JSON block
            json_start = response_text.find('{')
            json_end = response_text.rfind('}') + 1
            if json_start == -1 or json_end == -1:
                raise ValueError("No JSON object found in response")
            
            clean_json_str = response_text[json_start:json_end]
            json_response = json.loads(clean_json_str)
            return json_response
        except Exception as e:
            print(f"Error during advanced analysis: {e}")
            return {"priority_score": 3, "intent": "Analysis Failed"}

    def draft_reply(self, original_email, intent, email_type):
        prompt = f"""You are a professional email assistant. Your task is to draft a "{email_type}" style reply to the following email.
        The user wants to convey this intent in the reply: "{intent}"

        Here is the original email you are replying to:
        ---
        From: {original_email.get('from', 'N/A')}
        Subject: {original_email.get('subject', 'N/A')}
        Body: {original_email.get('body', 'N/A')[:2000]}
        ---
        
        Please draft the reply body now. Be helpful and clear. Only output the message body text."""
        return self._generate_content(prompt)
    
    def draft_new_email(self, intent, email_type, recipient, subject):
        prompt = f"""You are a professional email assistant.
        Your task is to draft a new email with the following details:
        - Recipient: {recipient}
        - Subject: {subject}
        - Style: {email_type}
        - User's Core Intent: "{intent}"

        Please draft the email body now. Be professional and clear. Only output the message body, do not include the subject line in your response."""
        return self._generate_content(prompt)

    def adjust_tone(self, text, target_tone):
        prompt = f"""Rewrite the following text to have a '{target_tone}' tone.
        Do not add any extra commentary, just provide the rewritten text.
        
        Original Text:
        ---
        {text}
        ---
        
        Rewritten Text:"""
        return self._generate_content(prompt)
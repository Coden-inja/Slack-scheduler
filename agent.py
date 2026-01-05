import os
import json
import datetime
import requests
import sys
from slack_sdk.socket_mode import SocketModeClient
from slack_sdk.web import WebClient
from slack_sdk.socket_mode.response import SocketModeResponse
from slack_sdk.socket_mode.request import SocketModeRequest
import ollama
from threading import Event

# --- CONFIGURATION (YOUR KEYS) ---
SLACK_APP_TOKEN = "xapp-..."
SLACK_BOT_TOKEN = "xoxb-..."
APPS_SCRIPT_URL = "https://script..." 

# --- DYNAMIC PROMPT ---
def get_system_prompt():
    now = datetime.datetime.now()
    # Explicitly providing date context ensures accuracy for "tomorrow", "next Friday", etc.
    return f"""
    You are a scheduler agent. Current Date: {now.strftime('%Y-%m-%d')} ({now.strftime('%A')}).
    Current Time: {now.strftime('%H:%M')}.
    
    Task: Extract scheduling details into JSON.
    1. 'summary': The title of the meeting.
    2. 'start_time': ISO format (YYYY-MM-DDTHH:MM:SS). Calculate strictly based on Current Date.
    3. 'intent': 'schedule' or 'chat'.
    
    Example Output: {{"intent": "schedule", "summary": "Call with Dave", "start_time": "2026-01-05T09:00:00"}}
    ONLY OUTPUT JSON.
    """

def process(client: SocketModeClient, req: SocketModeRequest):
    if req.type == "events_api":
        # Acknowledge immediately so Slack doesn't retry/duplicate
        client.send_socket_mode_response(SocketModeResponse(envelope_id=req.envelope_id))
        
        event = req.payload["event"]
        
        if event["type"] == "app_mention":
            user_text = event.get("text", "")
            channel_id = event["channel"]
            event_ts = event["ts"]

            print(f"🧠 Hearing: {user_text}")

            # --- UX FIX 1: IMMEDIATE FEEDBACK ---
            # React with eyes 👀 to tell user "I am working on it"
            try:
                client.web_client.reactions_add(
                    channel=channel_id,
                    name="eyes",
                    timestamp=event_ts
                )
            except:
                pass # Ignore if already reacted

            # --- AI PROCESSING ---
            try:
                response = ollama.chat(model='llama3.2', messages=[
                    {'role': 'system', 'content': get_system_prompt()},
                    {'role': 'user', 'content': user_text},
                ], format="json")
                
                ai_data = json.loads(response['message']['content'])
                print(f"🤖 Thinking: {ai_data}")

                if ai_data.get("intent") == "schedule":
                    # --- ACTION: CALL GOOGLE APPS SCRIPT ---
                    client.web_client.chat_postMessage(channel=channel_id, text="📅 Checking Calendar...")
                    
                    try:
                        api_response = requests.post(APPS_SCRIPT_URL, json=ai_data)
                        
                        if api_response.status_code == 200:
                             client.web_client.chat_postMessage(
                                channel=channel_id, 
                                text=f"✅ **Done!** Scheduled: {ai_data['summary']} for {ai_data['start_time']}"
                            )
                        else:
                            client.web_client.chat_postMessage(channel=channel_id, text="❌ Error connecting to Calendar.")
                    except Exception as req_err:
                        client.web_client.chat_postMessage(channel=channel_id, text=f"❌ Connection Failed: {req_err}")

                else:
                    # Just chat
                    client.web_client.chat_postMessage(channel=channel_id, text=ai_data.get("reply", "I heard you."))

            except Exception as e:
                print(f"Error: {e}")
                # FIX: Added quotes around the emoji text string
                client.web_client.chat_postMessage(channel=channel_id, text="⚠️ My brain hurt trying to process that.")

            # --- UX FIX 2: REMOVE EYES ---
            # Remove the reaction to show we are done
            try:
                client.web_client.reactions_remove(
                    channel=channel_id,
                    name="eyes",
                    timestamp=event_ts
                )
            except:
                pass

if __name__ == "__main__":
    web_client = WebClient(token=SLACK_BOT_TOKEN)
    socket_client = SocketModeClient(app_token=SLACK_APP_TOKEN, web_client=web_client)
    socket_client.socket_mode_request_listeners.append(process)
    
    socket_client.connect()
    print("🔴 Agent is Online. Press Ctrl+C to stop.")
    
    # FIX: Handles Ctrl+C properly so you can exit the terminal
    try:
        Event().wait()
    except KeyboardInterrupt:
        print("\n🛑 Stopping Agent...")
        socket_client.close()
        sys.exit(0)

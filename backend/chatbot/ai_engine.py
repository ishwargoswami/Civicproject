"""
AI Engine for Civic Platform Chatbot
Supports both OpenAI (paid) and Google Gemini (free)
"""
import os
import json
import time
from typing import Dict, List, Optional, Tuple
from django.conf import settings


class CivicChatbotAI:
    """
    AI-powered chatbot for civic platform
    Supports OpenAI GPT and Google Gemini
    """
    
    def __init__(self):
        self.openai_key = os.getenv('OPENAI_API_KEY')
        self.gemini_key = os.getenv('GEMINI_API_KEY')
        
        # Determine which AI service to use
        if self.openai_key:
            self.ai_service = 'openai'
            self._init_openai()
        elif self.gemini_key:
            self.ai_service = 'gemini'
            self._init_gemini()
        else:
            self.ai_service = 'fallback'
            print("[!] No AI API key found. Using fallback responses.")
    
    def _init_openai(self):
        """Initialize OpenAI client"""
        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.openai_key)
            self.model = "gpt-3.5-turbo"  # or "gpt-4" for better quality
            print("[OK] OpenAI initialized")
        except ImportError:
            print("[!] OpenAI package not installed. Run: pip install openai")
            self.ai_service = 'fallback'
        except Exception as e:
            print(f"[!] OpenAI initialization error: {e}")
            self.ai_service = 'fallback'
    
    def _init_gemini(self):
        """Initialize Google Gemini client"""
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.gemini_key)
            self.client = genai.GenerativeModel('gemini-pro')
            print("[OK] Google Gemini initialized")
        except ImportError:
            print("[!] Google GenAI package not installed. Run: pip install google-generativeai")
            self.ai_service = 'fallback'
        except Exception as e:
            print(f"[!] Gemini initialization error: {e}")
            self.ai_service = 'fallback'
    
    def get_system_context(self, user_data: Optional[Dict] = None) -> str:
        """
        Build system context about the civic platform
        """
        context = """You are a helpful AI assistant for a Civic Issue Reporting Platform.

Your purpose is to help residents and local officials with the core civic issue loop:
- Reporting local issues with a photo, location, and category (Road & Pothole, Garbage, Water & Drainage, Streetlight)
- Supporting nearby issues reported by neighbours
- Tracking issue progress across the status timeline (reported, assigned, in_progress, resolved, reopened, closed)
- Verifying fixes with before-and-after photo proof or reopening an unresolved issue
- Finding issues on the map and managing account/notification settings

Platform Features:
1. **Issue Reporting**: Citizens report local problems with photos, pin location, category, and description
2. **Neighbour Support**: Residents can support existing issues so officials see shared impact
3. **Status Timeline & Proof**: Transparent status history and before/after verification photos
4. **Maps**: Interactive map showing reported issues by location

User Roles:
- Citizens: Report issues, support nearby issues, follow status updates, and verify fixes
- Officials: Update issue status, post progress updates, and upload completion photos
- Admins: Platform oversight

Be friendly, concise, and factual. Provide step-by-step guidance when needed.
Only describe the live core civic issue workflow listed above and do not promise fixed response SLAs.
If asked about reporting an issue, guide them through: Go to Dashboard > Report Issue (/dashboard/issues/new)."""

        if user_data:
            user_info = f"""

Current User Context:
- Name: {user_data.get('name', 'User')}
- Role: {user_data.get('role', 'citizen').title()}"""
            context += user_info
        
        return context
    
    def generate_response(
        self, 
        user_message: str, 
        conversation_history: List[Dict] = None,
        user_data: Optional[Dict] = None
    ) -> Tuple[str, str, float, int]:
        """
        Generate AI response
        Returns: (response_text, intent, confidence, response_time_ms)
        """
        start_time = time.time()
        
        # Detect intent first
        intent = self._detect_intent(user_message)
        
        # Generate response based on AI service
        if self.ai_service == 'openai':
            response = self._generate_openai_response(user_message, conversation_history, user_data)
        elif self.ai_service == 'gemini':
            response = self._generate_gemini_response(user_message, conversation_history, user_data)
        else:
            response = self._generate_fallback_response(user_message, intent)
        
        response_time_ms = int((time.time() - start_time) * 1000)
        confidence = 0.9 if self.ai_service != 'fallback' else 0.5
        
        return response, intent, confidence, response_time_ms
    
    def _detect_intent(self, message: str) -> str:
        """Detect user intent from message"""
        message_lower = message.lower()
        
        # Intent keywords mapping
        intent_keywords = {
            'report_issue': ['report', 'issue', 'problem', 'pothole', 'garbage', 'water', 'drain', 'streetlight', 'broken', 'fix', 'damage'],
            'track_issue': ['status', 'timeline', 'track', 'verify', 'reopen', 'before', 'after', 'support'],
            'account': ['profile', 'account', 'password', 'email', 'settings', 'notification'],
            'how_to': ['how', 'what', 'where', 'when', 'guide', 'help', 'tutorial'],
        }
        
        for intent, keywords in intent_keywords.items():
            if any(keyword in message_lower for keyword in keywords):
                return intent
        
        return 'general'
    
    def _generate_openai_response(
        self, 
        user_message: str, 
        conversation_history: List[Dict],
        user_data: Optional[Dict]
    ) -> str:
        """Generate response using OpenAI GPT"""
        try:
            # Build messages for OpenAI
            messages = [
                {"role": "system", "content": self.get_system_context(user_data)}
            ]
            
            # Add conversation history
            if conversation_history:
                for msg in conversation_history[-10:]:  # Last 10 messages for context
                    role = "user" if msg.get('sender') == 'user' else "assistant"
                    messages.append({"role": role, "content": msg.get('message', '')})
            
            # Add current message
            messages.append({"role": "user", "content": user_message})
            
            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=500,
                temperature=0.7
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            print(f"[ERROR] OpenAI Error: {str(e)}")
            return self._generate_fallback_response(user_message, self._detect_intent(user_message))
    
    def _generate_gemini_response(
        self, 
        user_message: str, 
        conversation_history: List[Dict],
        user_data: Optional[Dict]
    ) -> str:
        """Generate response using Google Gemini"""
        try:
            # Build conversation context
            context = self.get_system_context(user_data)
            
            # Build full prompt with history
            prompt = context + "\n\nConversation:\n"
            
            if conversation_history:
                for msg in conversation_history[-10:]:
                    sender = "User" if msg.get('sender') == 'user' else "Assistant"
                    prompt += f"{sender}: {msg.get('message', '')}\n"
            
            prompt += f"User: {user_message}\nAssistant:"
            
            # Call Gemini API
            response = self.client.generate_content(prompt)
            return response.text.strip()
            
        except Exception as e:
            print(f"[ERROR] Gemini Error: {str(e)}")
            return self._generate_fallback_response(user_message, self._detect_intent(user_message))
    
    def _generate_fallback_response(self, message: str, intent: str) -> str:
        """Generate fallback response when no AI API is available"""
        
        fallback_responses = {
            'report_issue': """To report a civic issue:
1. Go to **Dashboard** > **Report Issue**
2. Fill in:
   - Category (`Road & Pothole`, `Garbage`, `Water & Drainage`, or `Streetlight`)
   - Photo of the problem
   - Location pin or address
   - Short description
3. Submit to place it on the public timeline so neighbours can support it.""",

            'track_issue': """To track or verify an issue:
1. Open **Dashboard** > **Issues** (or **Maps** to browse nearby issues)
2. Click an issue to view its status timeline (`reported`, `assigned`, `in_progress`, `resolved`, `reopened`, `closed`)
3. Support nearby issues or verify a fix using the before/after photos.""",

            'account': """To manage your account:
1. Go to **Dashboard** > **Settings**
2. You can:
   - Update profile information
   - Configure notification preferences

Need help with something specific? Let me know!""",

            'general': """Hi! I'm your Civic Assistant.

I can help you with:
- Reporting a neighbourhood issue with a photo
- Supporting and tracking issues on the status timeline
- Checking before/after verification photos
- Managing your profile and notification settings

What would you like to know about?"""
        }
        
        return fallback_responses.get(intent, fallback_responses['general'])
    
    def get_quick_replies(self, intent: str) -> List[Dict]:
        """Generate quick reply buttons based on intent"""
        
        quick_replies_map = {
            'general': [
                {'text': 'Report Issue', 'action': 'navigate', 'url': '/dashboard/issues/new'},
                {'text': 'Track Issues', 'action': 'navigate', 'url': '/dashboard/issues'},
                {'text': 'Issue Map', 'action': 'navigate', 'url': '/dashboard/maps'},
                {'text': 'Account Settings', 'action': 'navigate', 'url': '/dashboard/settings'},
            ],
            'report_issue': [
                {'text': 'Report an Issue', 'action': 'navigate', 'url': '/dashboard/issues/new'},
                {'text': 'Browse Issues', 'action': 'navigate', 'url': '/dashboard/issues'},
            ],
            'track_issue': [
                {'text': 'Browse Issues', 'action': 'navigate', 'url': '/dashboard/issues'},
                {'text': 'View Map', 'action': 'navigate', 'url': '/dashboard/maps'},
            ],
            'account': [
                {'text': 'Open Settings', 'action': 'navigate', 'url': '/dashboard/settings'},
            ],
        }
        
        return quick_replies_map.get(intent, quick_replies_map['general'])


# Singleton instance
_chatbot_ai = None

def get_chatbot_ai() -> CivicChatbotAI:
    """Get chatbot AI instance (singleton)"""
    global _chatbot_ai
    if _chatbot_ai is None:
        _chatbot_ai = CivicChatbotAI()
    return _chatbot_ai


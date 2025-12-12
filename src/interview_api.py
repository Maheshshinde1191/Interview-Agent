"""
InterviewNinja API client and mock data for automated interview orchestration.
"""

import json
import logging
import requests
from typing import Dict, List, Any, Optional
from datetime import datetime
import time

logger = logging.getLogger("InterviewAPI")

# Load configuration from config.json
with open("config.json", "r") as f:
    config = json.load(f)

# Configuration from config.json
API_SETTINGS = config.get("api_settings", {})
API_BASE_URL = API_SETTINGS.get("base_url", "https://preview.interviewninja.app/api")
COOKIE_JSESSIONID = API_SETTINGS.get("cookie_jsessionid", "")

# Mock data based on the provided API responses
MOCK_BOOKINGS = [
       {
        "id": "2ebe041e-e068-4038-8f2b-f342e53a4fe6",
        "userSlotId": "8e960326-368e-4ee1-a140-ab8513c1e1b4",
        "title": "E1",
        "description": "description",
        "interviewerId": "1010700",
        "interviewerEmailId": "ankit.kumar2@wissen.com",
        "recruiterEmailId": "ankit.kumar2@wissen.com",
        "slotDate": "2025-09-09T12:30:17Z",
        "startDateTime": "2025-09-09T12:30:17Z",
        "endDateTime": "2025-09-09T13:30:17Z",
        "status": "BOOKED",
        "bookedBy": "1010700",
        "bookingDate": "2025-09-07T20:23:08.323513Z",
        "interviewSetId": 2254701,
        "interviewSetName": "testing the interview set",
        "candidateId": "lkyankit98523@gmail.com",
        "candidateEmail": "lkyankit98523@gmail.com",
        "createdBy": "1010700",
        "createdDateTime": "2025-09-07T20:23:08.323516Z",
        "modifiedBy": "1010700",
        "modifiedDateTime": "2025-09-07T20:23:08.323516Z",
        "scheduleinterviewRequestModifiedDateTime": None,
        "scheduleInterviewRequestId": None,
        "scheduleInterviewRequestisActive": False,
        "users": [
            {
                "id": "1010700",
                "name": None,
                "description": None,
                "email": "ankit.kumar2@wissen.com",
                "type": "USER",
                "isActive": True
            }
        ],
        "additionalDetailsList": [],
        "meetingId": None,
        "meetingLink": "https://teams.microsoft.com/l/meetup-join/19%3ameeting_MTM5NmJkYmYtZjNmYi00MTExLTgzMTgtOWI0NmNjZmNiZGM1%40thread.v2/0?context=%7b%22Tid%22%3a%2210e4c8b1-e4b6-4912-96c5-146e5d9c0671%22%2c%22Oid%22%3a%22841a0d06-95f3-4e49-a848-a2a8fee908c9%22%7d",
        "meetingPasscode": None,
        "interviewMeetingId": "ba97cf17-9fe8-4848-8826-090ca38cd1aa",
        "candidateTimeZone": "Asia/Calcutta",
        "additionalRecipients": [],
        "ninjaPadId": "fb7a3c6c-7804-4e7f-89ea-17df2d5d4b2c",
        "candidateName": "ankit 2",
        "candidateKey": "lkyankit98523@gmail.com",
        "levelName": "BEGINNER",
        "isExceptionSlot": False,
        "isActive": True,
        "isAdHocRequest": True
    }
]

MOCK_INTERVIEW_SET = {
    "id": 2254701,
    "name": "testing the interview set",
    "description": "",
    "groupId": 5901,
    "selectionCriterias": None,
    "deletedSelectionCriterias": None,
    "duration": 4,
    "isPublic": False,
    "isActive": True,
    "isFeedbackMandatory": True,
    "showChecks": True,
    "addedBy": "1010700",
    "addedDate": "2025-09-01T14:14:59.00236Z",
    "lastModifiedBy": "1010700",
    "lastModifiedDate": "2025-09-01T14:15:36.648805Z",
    "isLive": True,
    "allowCustomQuestions": True,
    "isRatingsModificationAllowed": True,
    "additionalDetails": {
        "id": "3f5efa5b-c793-4ecb-8443-08b17b94fb61",
        "jobDescription": "",
        "createdBy": "1010700",
        "createdDateTime": "2025-09-01T14:14:59.119117Z",
        "modifiedBy": "1010700",
        "modifiedDateTime": "2025-09-01T14:14:59.119123Z",
        "interviewerInstructions": None
    },
    "groupName": None,
    "customTranscriptTemplateId": None,
    "minQuestFeedbackChar": 50,
    "minFinalFeedbackChar": 200,
    "interviewerInstructions": None,
    "isRecordingMandatory": False,
    "allowRecruiterDisableRecording": False
}

MOCK_QUESTIONS = {
    "interviewQuestions": [
        {
            "questionId": 2254802,
            "description": "what is html ?",
            "expectedAnswers": None,
            "topicName": "Angular",
            "duration": 2,
            "sequence": 0,
            "isActive": False,
            "answerChecks": [
                {
                    "answerCheckId": 2254852,
                    "name": "tells about the html and its uses",
                    "sequence": 1,
                    "isActive": None,
                    "evaluationAreas": ["HTML"]
                },
                {
                    "answerCheckId": 2254853,
                    "name": "tells about semantic tags and non semantic tags in html",
                    "sequence": 2,
                    "isActive": None,
                    "evaluationAreas": ["Angular"]
                }
            ],
            "isMandatory": False,
            "answer": "HTML stands for HyperText Markup Language and is the fundamental markup language used to structure and organize content on the web. It uses a system of tags and elements to define how text, images, and other media are presented on a webpage, with the browser interpreting these elements to display the content",
            "type": "NORMAL",
            "status": "NEW"
        },
        {
            "questionId": 2254801,
            "description": "what is angular ?",
            "expectedAnswers": None,
            "topicName": "Angular",
            "duration": 2,
            "sequence": 0,
            "isActive": False,
            "answerChecks": [
                {
                    "answerCheckId": 2254851,
                    "name": "tells about the front end framework",
                    "sequence": 1,
                    "isActive": None,
                    "evaluationAreas": ["Angular"]
                }
            ],
            "isMandatory": False,
            "answer": "Angular is an open-source, front-end framework and development platform primarily used for building dynamic, single-page web applications (SPAs). Developed and maintained by Google, it provides a structured and efficient way to create complex and interactive user interfaces.",
            "type": "NORMAL",
            "status": "NEW"
        }
    ],
    "customQuestions": []
}


class InterviewAPI:
    def __init__(self, use_mock: bool = True, mock_booking_only: bool = False):
        self.use_mock = use_mock
        self.mock_booking_only = mock_booking_only
        self.session = requests.Session()
        self.session.headers.update({
            'Cookie': f'JSESSIONID={COOKIE_JSESSIONID}',
            'Content-Type': 'application/json'
        })
        logger.info(f"🔧 API initialized - Base URL: {API_BASE_URL}")
        logger.info(f"🔧 Use mock data: {self.use_mock}")
        if mock_booking_only:
            logger.info("🔧 Mock booking only mode: booking API mocked, other APIs real")
        
    def _make_request(self, method: str, url: str, **kwargs) -> requests.Response:
        """Make HTTP request with retry logic and error handling."""
        for attempt in range(3):
            try:
                response = self.session.request(method, url, **kwargs)
                logger.info(f"{method} {url} -> {response.status_code}")
                
                if response.status_code >= 400:
                    logger.error(f"API Error {response.status_code}: {response.text}")
                
                return response
            except Exception as e:
                logger.warning(f"Request attempt {attempt + 1} failed: {e}")
                if attempt == 2:  # Last attempt
                    raise
                time.sleep(2 ** attempt)  # Exponential backoff
        
    def fetch_booking_mock(self) -> Dict[str, Any]:
        """Fetch the first booking from mock data or real API."""
        if self.use_mock or self.mock_booking_only:
            logger.info("📋 Fetching booking (mock mode)")
            return MOCK_BOOKINGS[0]
        else:
            # Real booking API call
            logger.info("📋 Fetching booking (real API mode)")
            url = f"{API_BASE_URL}/bookings/search"
            response = self._make_request('GET', url)
            response.raise_for_status()
            bookings = response.json()
            
            if not bookings or not isinstance(bookings, list):
                logger.error("❌ No bookings found or invalid response")
                raise ValueError("No active bookings found")
            
            # Return the first booking
            return bookings[0]
    
    def get_booking_by_id(self, booking_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific booking by ID."""
        if self.use_mock or self.mock_booking_only:
            logger.info(f"📋 Getting booking by ID: {booking_id} (mock data)")
            return {
                "id": booking_id or "mock-booking-id",
                "candidateName": "Mock Candidate",
                "candidateEmail": "mock@example.com",
                "interviewerEmailId": "interviewer@example.com",
                "meetingLink": "https://teams.microsoft.com/l/meetup-join/19%3ameeting_MTM5NmJkYmYtZjNmYi00MTExLTgzMTgtOWI0NmNjZmNiZGM1%40thread.v2/0?context=%7b%22Tid%22%3a%2210e4c8b1-e4b6-4912-96c5-146e5d9c0671%22%2c%22Oid%22%3a%22841a0d06-95f3-4e49-a848-a2a8fee908c9%22%7d",
                "levelName": "BEGINNER",
                "interviewSetId": 2254701,
                "status": "SCHEDULED",
                "scheduledAt": "2025-09-15T06:30:00Z"
            }
        
        logger.info(f"📋 Getting booking by ID: {booking_id} (real API)")
        url = f"{API_BASE_URL}/bookings/{booking_id}"
        try:
            response = self._make_request('GET', url)
            if response.status_code == 404:
                logger.error(f"❌ Booking with ID {booking_id} not found")
                return None
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"❌ Failed to fetch booking {booking_id}: {e}")
            return None
    
    def get_interview_set(self, interview_set_id: int) -> Dict[str, Any]:
        """Get interview set details by ID."""
        if self.use_mock:
            logger.info(f"📚 Getting interview set {interview_set_id} (mock data)")
            return MOCK_INTERVIEW_SET
        
        logger.info(f"📚 Getting interview set {interview_set_id} (real API)")
        url = f"{API_BASE_URL}/interviewset-detail/{interview_set_id}"
        response = self._make_request('GET', url)
        response.raise_for_status()
        return response.json()
    
    def start_interview(self, interview_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Start a new interview session."""
        if self.use_mock:
            logger.info("🚀 Starting interview (mock data)")
            return {
                "id": 12345,
                "candidate": interview_payload.get("candidate", "Mock Candidate"),
                "interviewer": interview_payload.get("interviewer", "AI Assistant"),
                "level": interview_payload.get("level", "BEGINNER"),
                "status": "STARTED",
                "createdAt": "2025-09-15T06:30:00Z",
                "startedAt": "2025-09-15T06:30:00Z",
                "interviewSet": interview_payload.get("interviewSet"),
                "interviewSetId": interview_payload.get("interviewSetId")
            }
        
        logger.info("🚀 Starting interview (real API)")
        url = f"{API_BASE_URL}/interviews"
        response = self._make_request('POST', url, json=interview_payload)
        response.raise_for_status()
        return response.json()
    
    def get_interview_questions(self, interview_id: int, level_id: int) -> Dict[str, Any]:
        """Get interview questions for specific interview and level."""
        if self.use_mock:
            logger.info(f"❓ Getting questions for interview {interview_id}, level {level_id} (mock data)")
            return MOCK_QUESTIONS
        
        logger.info(f"❓ Getting questions for interview {interview_id}, level {level_id} (real API)")
        url = f"{API_BASE_URL}/interviewquestions1/{interview_id}/{level_id}"
        response = self._make_request('GET', url)
        response.raise_for_status()
        return response.json()
    
    def submit_question_feedback(self, interview_id: int, question_id: int, feedback_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Submit feedback for a specific question."""
        if self.use_mock:
            logger.info(f"💬 Submitting feedback for question {question_id} (mock data)")
            return {
                "id": 101,
                "answerQuality": feedback_payload.get("answerQuality", "GOOD"),
                "interviewId": interview_id,
                "questionId": question_id,
                "description": feedback_payload.get("description", "Mock feedback submitted"),
                "status": "SUCCESS"
            }
        
        logger.info(f"💬 Submitting feedback for question {question_id} (real API)")
        
        # Prepare the complete payload with proper structure according to API specification
        complete_payload = {
            "id": None,
            "answerQuality": feedback_payload.get("answerQuality", "POOR"),
            "interviewId": interview_id,
            "questionId": question_id,
            "description": feedback_payload.get("description", "No feedback provided"),
            "answerCheckFeedbacks": [
                {
                    "id": None,
                    "answerCheckId": check["answerCheckId"], 
                    "answerQuality": check["answerQuality"]
                }
                for check in feedback_payload.get("answerCheckFeedbacks", [])
            ],
            "duration": None,
            "finishedAt": None,
            "startedAt": None,
            "imageFeedbackId": None
        }
        
        logger.info(f"📝 Feedback payload: {json.dumps(complete_payload, indent=2)}")
        
        # Form-data payload as required by the API
        url = f"{API_BASE_URL}/question-full-feedback"
        
        try:
            # Try using requests-toolbelt for proper multipart encoding
            from requests_toolbelt.multipart.encoder import MultipartEncoder
            
            multipart_data = MultipartEncoder(
                fields={
                    'questionFullFeedbackDTO': (
                        'blob', 
                        json.dumps(complete_payload),
                        'application/json'
                    )
                }
            )
            
            # Prepare headers
            headers = {k: v for k, v in self.session.headers.items() if k.lower() != 'content-type'}
            headers['Content-Type'] = multipart_data.content_type
            
            logger.info(f"📤 Sending multipart request to {url}")
            logger.info(f"📤 Content-Type: {multipart_data.content_type}")
            
            response = self._make_request('POST', url, data=multipart_data, headers=headers)
            
        except ImportError:
            # Fallback: use requests' files parameter
            logger.info("📤 Using fallback multipart encoding")
            
            files = {
                'questionFullFeedbackDTO': (
                    'blob',
                    json.dumps(complete_payload),
                    'application/json'
                )
            }
            
            # Remove Content-Type header for fallback method
            headers = {k: v for k, v in self.session.headers.items() if k.lower() != 'content-type'}
            
            response = self._make_request('POST', url, files=files, headers=headers)
        
        except Exception as e:
            logger.error(f"❌ Failed to submit feedback: {e}")
            if hasattr(e, 'response') and e.response:
                logger.error(f"❌ Response status: {e.response.status_code}")
                logger.error(f"❌ Response text: {e.response.text}")
            raise
            
        response.raise_for_status()
        return response.json()
    
    def calculate_scores(self, interview_id: int) -> List[Dict[str, Any]]:
        """Calculate evaluation area scores for interview."""
        if self.use_mock:
            logger.info(f"🧮 Calculating scores for interview {interview_id} (mock data)")
            return [
                {"name": "Technical Knowledge", "rating": 7.5},
                {"name": "Problem Solving", "rating": 8.0},
                {"name": "Communication", "rating": 7.0},
                {"name": "Code Quality", "rating": 6.5}
            ]
        
        logger.info(f"🧮 Calculating scores for interview {interview_id} (real API)")
        url = f"{API_BASE_URL}/calculate-scores/{interview_id}"
        response = self._make_request('GET', url)
        response.raise_for_status()
        return response.json()
    
    def submit_evaluation_scores(self, scores_payload: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Submit evaluation scores for all areas."""
        if self.use_mock:
            logger.info("📊 Submitting evaluation scores (mock data)")
            return [
                {
                    "id": i + 1,
                    "interviewId": score.get("interviewId"),
                    "evaluationAreaName": score.get("evaluationAreaName"),
                    "score": score.get("score"),
                    "status": "SUBMITTED"
                }
                for i, score in enumerate(scores_payload)
            ]
        
        logger.info("📊 Submitting evaluation scores (real API)")
        url = f"{API_BASE_URL}/evaluation-scores/all"
        response = self._make_request('POST', url, json=scores_payload)
        response.raise_for_status()
        return response.json()
    
    def finalize_interview(self, interview_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Finalize interview with result and feedback."""
        if self.use_mock:
            logger.info(f"✅ Finalizing interview {interview_payload['id']} (mock data)")
            return {
                "id": interview_payload.get("id"),
                "candidate": interview_payload.get("candidate"),
                "interviewer": interview_payload.get("interviewer"),
                "result": interview_payload.get("result"),
                "feedback": interview_payload.get("feedback"),
                "status": "COMPLETED",
                "finishedAt": interview_payload.get("finishedAt")
            }
        
        logger.info(f"✅ Finalizing interview {interview_payload['id']} (real API)")
        logger.info(f"📝 Final payload structure: {json.dumps({k: str(v)[:100] + '...' if len(str(v)) > 100 else v for k, v in interview_payload.items()}, indent=2)}")
        
        url = f"{API_BASE_URL}/interviews"
        response = self._make_request('PUT', url, json=interview_payload)
        response.raise_for_status()
        return response.json()

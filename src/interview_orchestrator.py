"""
Interview orchestrator that manages the complete interview flow.
"""

import json
import logging
import time
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from pathlib import Path

from interview_api import InterviewAPI
from answer_evaluator import AnswerEvaluator
from pdf_generator import InterviewPDFGenerator

logger = logging.getLogger("InterviewOrchestrator")


class InterviewOrchestrator:
    """Orchestrates the complete automated interview process."""
    
    def __init__(self, use_mock: bool = True, booking_id: Optional[str] = None, mock_booking_only: bool = False):
        self.api = InterviewAPI(use_mock=use_mock, mock_booking_only=mock_booking_only)
        self.evaluator = AnswerEvaluator()
        self.pdf_generator = InterviewPDFGenerator()
        self.current_interview = None
        self.current_booking = None
        self.booking_id = booking_id
        self.use_mock = use_mock
        self.mock_booking_only = mock_booking_only
        self.current_questions = []
        self.question_feedbacks = []
        self.question_qualities = []
        self.interview_qa_data = []  # Store Q&A data for PDF generation
        self.interview_start_time = None
        
    def fetch_booking_and_meeting_link(self) -> Tuple[str, Dict[str, Any]]:
        """
        Fetch booking information and return meeting link and booking data.
        Uses real API if booking_id is provided, otherwise uses mock data.
        
        Returns:
            Tuple of (meeting_link, booking_data)
        """
        logger.info("📋 Fetching booking information...")
        
        if self.use_mock:
            logger.info("🎭 Using mock booking data")
            # Step 1: Get bookings (mock)
            booking = self.api.fetch_booking_mock()
        else:
            logger.info(f"🌐 Fetching real booking data for booking ID: {self.booking_id}")
            # Step 1: Get real booking by ID
            booking = self.api.get_booking_by_id(self.booking_id)
            if not booking:
                logger.error(f"❌ Booking with ID {self.booking_id} not found")
                raise ValueError(f"Booking with ID {self.booking_id} not found")
        
        self.current_booking = booking
        
        meeting_link = booking.get("meetingLink")
        if not meeting_link:
            raise ValueError("No meeting link found in booking data")
        
        logger.info(f"✅ Found meeting link: {meeting_link[:50]}...")
        logger.info(f"📊 Interview Set ID: {booking.get('interviewSetId')}")
        logger.info(f"👤 Candidate: {booking.get('candidateName')} ({booking.get('candidateEmail')})")
        logger.info(f"📅 Level: {booking.get('levelName')}")
        
        return meeting_link, booking
    
    def prepare_interview(self) -> Dict[str, Any]:
        """
        Prepare interview by fetching interview set details and creating interview session.
        
        Returns:
            Interview data with ID for further processing
        """
        if not self.current_booking:
            raise ValueError("No booking data available. Call fetch_booking_and_meeting_link first.")
        
        logger.info("🚀 Preparing interview session...")
        
        # Step 2: Get interview set details
        interview_set_id = self.current_booking["interviewSetId"]
        interview_set = self.api.get_interview_set(interview_set_id)
        
        # Step 3: Prepare interview payload
        level_map = {
            "BEGINNER": {"id": 1, "name": "Beginner (>=0 and <=4 years)", "value": "BEGINNER"},
            "INTERMEDIATE": {"id": 2, "name": "Intermediate (>=4 and <=8 years)", "value": "INTERMEDIATE"}, 
            "EXPERIENCED": {"id": 3, "name": "Experienced (>=8 years)", "value": "EXPERIENCED"}
        }
        
        level_name = self.current_booking.get("levelName", "BEGINNER")
        level_info = level_map.get(level_name, level_map["BEGINNER"])
        
        interview_payload = {
            "candidate": self.current_booking["candidateEmail"],
            "interviewSet": interview_set,
            "candidateName": self.current_booking["candidateName"],
            "level": level_info,
            "interviewer": self.current_booking["interviewerEmailId"],
            "createdAt": datetime.utcnow().isoformat() + "Z",
            "startedAt": datetime.utcnow().isoformat() + "Z",
            "interviewMeetingId": self.current_booking["interviewMeetingId"],
            "finishedAt": None
        }
        
        # Step 4: Start interview
        interview_response = self.api.start_interview(interview_payload)
        self.current_interview = interview_response
        self.interview_start_time = datetime.utcnow()
        
        logger.info(f"✅ Interview created with ID: {interview_response['id']}")
        
        return interview_response
    
    def fetch_questions(self) -> List[Dict[str, Any]]:
        """
        Fetch interview questions for the current interview.
        
        Returns:
            List of question objects
        """
        if not self.current_interview:
            raise ValueError("No active interview. Call prepare_interview first.")
        
        logger.info("❓ Fetching interview questions...")
        
        interview_id = self.current_interview["id"]
        level_id = self.current_interview["level"]["id"]
        
        questions_response = self.api.get_interview_questions(interview_id, level_id)
        self.current_questions = questions_response.get("interviewQuestions", [])
        
        logger.info(f"📝 Retrieved {len(self.current_questions)} questions")
        
        for i, question in enumerate(self.current_questions):
            logger.info(f"Q{i+1}: {question.get('description', '')}")
        
        return self.current_questions
    
    def process_question_answer(self, question: Dict[str, Any], candidate_transcript: str) -> Dict[str, Any]:
        """
        Process a single question-answer pair.
        
        Args:
            question: Question object from the API
            candidate_transcript: What the candidate said
            
        Returns:
            Feedback response from API
        """
        logger.info(f"🎯 Processing answer for question: {question.get('description', '')}")
        
        # Evaluate the answer
        evaluation_result = self.evaluator.evaluate_answer(question, candidate_transcript)
        
        # Prepare feedback payload for API
        feedback_payload = {
            "id": None,
            "answerQuality": evaluation_result["answerQuality"],
            "interviewId": self.current_interview["id"],
            "questionId": question["questionId"],
            "description": evaluation_result["description"],
            "answerCheckFeedbacks": evaluation_result["answerCheckFeedbacks"],
            "duration": None,
            "finishedAt": None,
            "startedAt": None,
            "imageFeedbackId": None
        }
        
        # Submit feedback to API
        feedback_response = self.api.submit_question_feedback(
            self.current_interview["id"],
            question["questionId"],
            feedback_payload
        )
        
        # Store for final evaluation
        self.question_feedbacks.append(evaluation_result["description"])
        self.question_qualities.append(evaluation_result["answerQuality"])
        
        # Store Q&A data for PDF generation
        qa_data = {
            "question": question.get("description", ""),
            "answer": candidate_transcript,
            "question_feedback": evaluation_result["description"],
            "quality": evaluation_result["answerQuality"],
            "question_id": question.get("questionId", ""),
            "timestamp": datetime.utcnow().isoformat(),
            "answer_checks": evaluation_result.get("answerCheckFeedbacks", []),
            "original_question": question  # Include full question data for answer check descriptions
        }
        self.interview_qa_data.append(qa_data)
        
        logger.info(f"✅ Question feedback submitted: {evaluation_result['answerQuality']}")
        
        return feedback_response
    
    def finalize_interview_evaluation(self) -> Dict[str, Any]:
        """
        Complete the interview evaluation process.
        
        Returns:
            Final interview result
        """
        if not self.current_interview:
            raise ValueError("No active interview to finalize.")
        
        logger.info("🏁 Finalizing interview evaluation...")
        
        interview_id = self.current_interview["id"]
        
        # Step 6: Calculate scores
        evaluation_scores = self.api.calculate_scores(interview_id)
        logger.info(f"📊 Calculated scores for {len(evaluation_scores)} areas")
        
        # Step 7: Submit evaluation scores
        scores_payload = [
            {
                "id": None,
                "interviewId": interview_id,
                "evaluationAreaName": score["name"],
                "score": score["rating"]
            }
            for score in evaluation_scores
        ]
        
        submitted_scores = self.api.submit_evaluation_scores(scores_payload)
        logger.info("✅ Evaluation scores submitted")
        
        # Step 8: Generate final result and feedback
        final_result = self.evaluator.calculate_final_result(evaluation_scores, self.question_qualities)
        final_feedback = self.evaluator.generate_final_feedback(
            evaluation_scores, 
            self.question_qualities, 
            self.question_feedbacks
        )
        
        # Step 9: Finalize interview
        finalize_payload = {
            "id": interview_id,
            "interviewer": self.current_interview["interviewer"],
            "candidate": self.current_interview["candidate"],
            "createdAt": self.current_interview["createdAt"],
            "startedAt": self.current_interview["startedAt"],
            "finishedAt": datetime.utcnow().isoformat() + "Z",
            "status": "STARTED",  # Keep as STARTED per API spec
            "result": final_result,
            "feedback": final_feedback,
            "rationalForChange": None,
            "experience": None,
            "skill": None,
            "interviewSet": self.current_interview.get("interviewSet"),
            "interviewSetId": None,
            "answerCheckFeedbacks": None,
            "customQuestions": None,
            "evaluationScores": None,
            "questionFeedbacks": None,
            "softSkillsFeedback": None,
            "level": self.current_interview["level"],
            "interviewMeetingId": self.current_interview.get("interviewMeetingId")
        }
        
        final_response = self.api.finalize_interview(finalize_payload)
        
        # Generate PDF report if in mock mode
        try:
            with open("config.json", "r") as f:
                config = json.load(f)
            
            if config.get("use_mock_data", False):
                logger.info("📄 Generating PDF report for mock interview...")
                
                # Prepare data for PDF generation
                pdf_filepath = self.pdf_generator.generate_interview_report(
                    interview_data=self.current_interview,
                    questions_data=self.interview_qa_data,
                    evaluation_scores=evaluation_scores,
                    final_feedback=final_feedback,
                    result=final_result
                )
                
                # Also save raw data as JSON for backup
                json_filepath = self.pdf_generator.save_interview_data_json({
                    "interview": self.current_interview,
                    "questions_and_answers": self.interview_qa_data,
                    "evaluation_scores": evaluation_scores,
                    "final_feedback": final_feedback,
                    "final_result": final_result
                })
                
                logger.info(f"✅ Mock interview results saved:")
                logger.info(f"   📄 PDF Report: {pdf_filepath}")
                logger.info(f"   💾 JSON Data: {json_filepath}")
                
        except Exception as e:
            logger.error(f"❌ Failed to generate PDF report: {str(e)}")
        
        logger.info(f"🎉 Interview finalized with result: {final_result}")
        logger.info(f"📝 Final feedback length: {len(final_feedback)} characters")
        
        return final_response
    
    def get_interview_summary(self) -> Dict[str, Any]:
        """Get summary of the current interview session."""
        if not self.current_interview:
            return {}
        
        return {
            "interview_id": self.current_interview["id"],
            "candidate": self.current_interview["candidate"],
            "interviewer": self.current_interview["interviewer"],
            "booking_id": self.current_booking.get("id") if self.current_booking else None,
            "start_time": self.interview_start_time.isoformat() if self.interview_start_time else None,
            "questions_count": len(self.current_questions),
            "question_qualities": self.question_qualities,
            "status": "active" if not self.current_interview.get("finishedAt") else "completed"
        }
    
    def cleanup(self):
        """Clean up interview session data."""
        logger.info("🧹 Cleaning up interview session...")
        
        self.current_interview = None
        self.current_booking = None
        self.current_questions = []
        self.question_feedbacks = []
        self.question_qualities = []
        self.interview_qa_data = []
        self.interview_start_time = None

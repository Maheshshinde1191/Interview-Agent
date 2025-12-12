"""
PDF Generation Module for Interview Results
Generates professional PDF reports for mock interview sessions.
"""

import os
import json
from datetime import datetime
from typing import Dict, List, Any
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.platypus.tableofcontents import TableOfContents
from loguru import logger


class InterviewPDFGenerator:
    """Generates professional PDF reports for interview results."""
    
    def __init__(self, result_folder: str = "./result"):
        """
        Initialize PDF generator.
        
        Args:
            result_folder: Directory to save PDF files
        """
        self.result_folder = result_folder
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
        
        # Ensure result folder exists
        os.makedirs(result_folder, exist_ok=True)
    
    def _setup_custom_styles(self):
        """Setup custom paragraph styles for the PDF."""
        # Title style
        self.styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=self.styles['Title'],
            fontSize=24,
            textColor=colors.darkblue,
            spaceAfter=20,
            alignment=1  # Center
        ))
        
        # Subtitle style
        self.styles.add(ParagraphStyle(
            name='Subtitle',
            parent=self.styles['Heading2'],
            fontSize=16,
            textColor=colors.blue,
            spaceAfter=12
        ))
        
        # Question style
        self.styles.add(ParagraphStyle(
            name='Question',
            parent=self.styles['Normal'],
            fontSize=12,
            textColor=colors.darkgreen,
            fontName='Helvetica-Bold',
            spaceAfter=8
        ))
        
        # Answer style
        self.styles.add(ParagraphStyle(
            name='Answer',
            parent=self.styles['Normal'],
            fontSize=11,
            leftIndent=20,
            spaceAfter=8
        ))
        
        # Feedback style
        self.styles.add(ParagraphStyle(
            name='Feedback',
            parent=self.styles['Normal'],
            fontSize=11,
            textColor=colors.darkred,
            leftIndent=20,
            spaceAfter=12
        ))
        
        # Score style
        self.styles.add(ParagraphStyle(
            name='Score',
            parent=self.styles['Normal'],
            fontSize=11,
            fontName='Helvetica-Bold',
            textColor=colors.purple,
            leftIndent=20,
            spaceAfter=12
        ))
    
    def generate_interview_report(
        self,
        interview_data: Dict[str, Any],
        questions_data: List[Dict[str, Any]],
        evaluation_scores: List[Dict[str, Any]],
        final_feedback: str,
        result: str = None
    ) -> str:
        """
        Generate a comprehensive interview PDF report.
        
        Args:
            interview_data: Basic interview information
            questions_data: List of questions with answers and feedback
            evaluation_scores: Evaluation scores for different areas
            final_feedback: Final overall feedback
            result: Final hiring decision (e.g., MUST_HIRE, HIRE, KNOWLEDGE_GAP, REJECT)
            
        Returns:
            Path to generated PDF file
        """
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        candidate_name = interview_data.get("candidate", "Unknown").replace(" ", "_")
        filename = f"interview_report_{candidate_name}_{timestamp}.pdf"
        filepath = os.path.join(self.result_folder, filename)
        
        logger.info(f"📄 Generating PDF report: {filename}")
        
        # Create PDF document
        doc = SimpleDocTemplate(
            filepath,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18
        )
        
        # Build story content
        story = []
        
        # Title and header
        story.extend(self._build_header(interview_data))
        
        # Interview summary
        story.extend(self._build_summary(interview_data, evaluation_scores))
        
        # Questions and answers section
        story.extend(self._build_questions_section(questions_data))
        
        # Evaluation scores section
        story.extend(self._build_scores_section(evaluation_scores))
        
        # Final feedback section
        story.extend(self._build_final_feedback_section(final_feedback, result))
        
        # Build PDF
        doc.build(story)
        
        logger.info(f"✅ PDF report generated successfully: {filepath}")
        return filepath
    
    def _build_header(self, interview_data: Dict[str, Any]) -> List:
        """Build PDF header section."""
        story = []
        
        # Main title
        story.append(Paragraph("Interview Ninja - Mock Interview Report", self.styles['CustomTitle']))
        story.append(Spacer(1, 20))
        
        # Interview details table
        # Extract level value properly
        level_data = interview_data.get("level", "N/A")
        if isinstance(level_data, dict):
            level_value = level_data.get("value", level_data.get("name", "N/A"))
        else:
            level_value = level_data
            
        interview_info = [
            ["Candidate:", interview_data.get("candidate", "N/A")],
            ["Interviewer:", interview_data.get("interviewer", "N/A")],
            ["Date:", datetime.now().strftime("%B %d, %Y")],
            ["Interview ID:", interview_data.get("id", "N/A")],
            ["Level:", level_value]
        ]
        
        table = Table(interview_info, colWidths=[2*inch, 4*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        story.append(table)
        story.append(Spacer(1, 30))
        
        return story
    
    def _build_summary(self, interview_data: Dict[str, Any], evaluation_scores: List[Dict[str, Any]]) -> List:
        """Build interview summary section."""
        story = []
        
        story.append(Paragraph("Interview Summary", self.styles['Subtitle']))
        
        # Calculate overall score
        if evaluation_scores:
            avg_score = sum(score.get("rating", 0) for score in evaluation_scores) / len(evaluation_scores)
            score_text = f"Overall Score: {avg_score:.1f}/10"
        else:
            score_text = "Overall Score: Not calculated"
        
        story.append(Paragraph(score_text, self.styles['Score']))
        story.append(Spacer(1, 20))
        
        return story
    
    def _build_questions_section(self, questions_data: List[Dict[str, Any]]) -> List:
        """Build questions and answers section.""" 
        story = []
        
        story.append(Paragraph("Questions & Answers", self.styles['Subtitle']))
        
        for i, q_data in enumerate(questions_data, 1):
            # Question
            question_text = f"Q{i}: {q_data.get('question', 'Question not available')}"
            story.append(Paragraph(question_text, self.styles['Question']))
            
            # Question feedback
            question_feedback = q_data.get('question_feedback', 'No question feedback available')
            feedback_text = f"<b>Question Feedback:</b> {question_feedback}"
            story.append(Paragraph(feedback_text, self.styles['Feedback']))
            
            # Answer checks - each answer check separately 
            answer_checks = q_data.get('answer_checks', [])
            if answer_checks:
                original_question = q_data.get('original_question', {})
                for j, check in enumerate(answer_checks, 1):
                    # Get check description from original question data or fallback to mock data
                    check_description = self._get_answer_check_description(check, original_question)
                    check_text = f"<b>Answer Check {j}:</b> {check_description}"
                    story.append(Paragraph(check_text, self.styles['Answer']))
                    
                    # Answer quality for this check
                    quality = check.get('answerQuality', 'N/A')
                    quality_text = f"<b>Answer Quality:</b> {quality}"
                    story.append(Paragraph(quality_text, self.styles['Score']))
                    story.append(Spacer(1, 8))
            else:
                # Fallback to original format if no answer_checks
                answer_text = f"<b>Answer:</b> {q_data.get('answer', 'No answer provided')}"
                story.append(Paragraph(answer_text, self.styles['Answer']))
                
                # Quality score if available
                if 'quality' in q_data:
                    quality_text = f"<b>Answer Quality:</b> {q_data['quality']}"
                    story.append(Paragraph(quality_text, self.styles['Score']))
            
            story.append(Spacer(1, 15))
        
        return story
    
    def _build_scores_section(self, evaluation_scores: List[Dict[str, Any]]) -> List:
        """Build evaluation scores section."""
        story = []
        
        if not evaluation_scores:
            return story
        
        story.append(Paragraph("Evaluation Scores", self.styles['Subtitle']))
        
        # Create scores table
        score_data = [["Evaluation Area", "Score", "Rating"]]
        for score in evaluation_scores:
            area_name = score.get("name", "Unknown Area")
            rating = score.get("rating", 0)
            rating_text = self._get_rating_text(rating)
            score_data.append([area_name, f"{rating}/10", rating_text])
        
        table = Table(score_data, colWidths=[3*inch, 1*inch, 2*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        story.append(table)
        story.append(Spacer(1, 20))
        
        return story
    
    def _build_final_feedback_section(self, final_feedback: str, result: str = None) -> List:
        """Build final feedback section."""
        story = []
        
        story.append(Paragraph("Final Feedback", self.styles['Subtitle']))
        
        # Add the detailed feedback text first
        if final_feedback and final_feedback.strip():
            feedback_paragraph = Paragraph(f"<b>Detailed Feedback:</b><br/>{final_feedback}", self.styles['Normal'])
            story.append(feedback_paragraph)
            story.append(Spacer(1, 15))
        
        # Format and display hiring decision (result) below feedback
        decision_text = self._format_hiring_decision(result or final_feedback)
        story.append(Paragraph(decision_text, self.styles['Score']))
        story.append(Spacer(1, 10))
        
        story.append(Spacer(1, 20))
        
        # Footer
        footer_text = f"Generated by Interview Ninja on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}"
        story.append(Paragraph(footer_text, self.styles['Normal']))
        
        return story
    
    def _get_rating_text(self, rating: float) -> str:
        """Convert numeric rating to text description."""
        if rating >= 9:
            return "Excellent"
        elif rating >= 7:
            return "Good"
        elif rating >= 5:
            return "Average"
        elif rating >= 3:
            return "Below Average"
        else:
            return "Poor"
    
    def _format_hiring_decision(self, result: str) -> str:
        """Format hiring decision result."""
        if not result:
            return "<b>Hiring Decision:</b> Not Available"
        
        # Convert to uppercase for consistency
        result_upper = result.upper().strip()
        
        # Map standard decisions to descriptions
        decision_map = {
            "MUST_HIRE": "<b>Hiring Decision:</b> MUST_HIRE - Excellent candidate, strongly recommended for hire",
            "HIRE": "<b>Hiring Decision:</b> HIRE - Good candidate, recommended for hire", 
            "KNOWLEDGE_GAP": "<b>Hiring Decision:</b> KNOWLEDGE_GAP - Candidate has potential but needs additional training",
            "REJECT": "<b>Hiring Decision:</b> REJECT - Candidate does not meet requirements"
        }
        
        # Return formatted decision or fallback to the raw result
        return decision_map.get(result_upper, f"<b>Hiring Decision:</b> {result_upper}")
    
    def _get_answer_check_description(self, check: Dict[str, Any], question_data: Dict[str, Any] = None) -> str:
        """Get human-readable description for answer check."""
        check_id = check.get('answerCheckId', '')
        
        # Try to find description from original question data
        if question_data and 'answerChecks' in question_data:
            for answer_check in question_data['answerChecks']:
                if str(answer_check.get('answerCheckId', '')) == str(check_id):
                    return answer_check.get('name', answer_check.get('description', ''))
        
        # Mock data mapping for answer check descriptions (fallback)
        mock_answer_checks = {
            "2254802": [  # HTML question
                "tells about the html and its uses",
                "tells about semantic tags and non semantic tags in html"
            ],
            "2254801": [  # Angular question  
                "tells about the front end framework"
            ]
        }
        
        # Try to get description from mock data
        question_id = question_data.get('questionId') if question_data else None
        if question_id and str(question_id) in mock_answer_checks:
            checks = mock_answer_checks[str(question_id)]
            try:
                # Extract index from answerCheckId if it's numeric
                if check_id.isdigit():
                    index = int(check_id) - 1
                    if 0 <= index < len(checks):
                        return checks[index]
                # Otherwise return first available
                return checks[0] if checks else "Answer check description"
            except:
                return checks[0] if checks else "Answer check description"
        
        # Final fallback
        return f"Answer check {check_id}"
    
    def save_interview_data_json(self, interview_data: Dict[str, Any], filename: str = None) -> str:
        """
        Save interview data as JSON for backup/debugging.
        
        Args:
            interview_data: Complete interview data
            filename: Optional custom filename
            
        Returns:
            Path to saved JSON file
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"interview_data_{timestamp}.json"
        
        filepath = os.path.join(self.result_folder, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(interview_data, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"💾 Interview data saved as JSON: {filepath}")
        return filepath

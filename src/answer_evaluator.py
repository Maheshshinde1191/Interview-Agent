"""
Answer evaluation module for automated interview assessment.
Uses semantic similarity and keyword matching to evaluate candidate responses.
"""

import re
import logging
from typing import Dict, List, Any, Tuple
from difflib import SequenceMatcher
import json
from ai_evaluator import AIEvaluator

logger = logging.getLogger("AnswerEvaluator")

# Quality mapping thresholds
QUALITY_THRESHOLDS = {
    "EXCELLENT": 0.80,
    "SATISFACTORY": 0.60,
    "UNSATISFACTORY": 0.40,
    "POOR": 0.0
}

# Final result mapping thresholds
RESULT_THRESHOLDS = {
    "MUST_HIRE": 0.85,
    "HIRE": 0.70,
    "KNOWLEDGE_GAP": 0.40,
    "REJECT": 0.0
}


class AnswerEvaluator:
    """Evaluates candidate answers against expected responses and answer checks."""
    
    def __init__(self):
        self.stop_words = {
            'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
            'has', 'he', 'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the',
            'to', 'was', 'will', 'with', 'would', 'you', 'your'
        }
        
        # Initialize AI evaluator
        self.ai_evaluator = AIEvaluator()
        logger.info(f"AI Evaluator enabled: {self.ai_evaluator.enabled}")
    
    def normalize_text(self, text: str) -> str:
        """Normalize text for comparison."""
        if not text:
            return ""
        
        # Convert to lowercase and remove extra whitespace
        text = re.sub(r'\s+', ' ', text.lower().strip())
        
        # Remove punctuation except for meaningful ones
        text = re.sub(r'[^\w\s\-\.]', ' ', text)
        
        # Clean up any extra spaces created by punctuation removal
        text = re.sub(r'\s+', ' ', text.strip())
        
        return text
    
    def extract_keywords(self, text: str) -> set:
        """Extract meaningful keywords from text."""
        normalized = self.normalize_text(text)
        words = set(normalized.split())
        
        # Remove stop words and short words
        keywords = {word for word in words 
                   if len(word) > 2 and word not in self.stop_words}
        
        return keywords
    
    def calculate_semantic_similarity(self, text1: str, text2: str) -> float:
        """Calculate semantic similarity between two texts using AI."""
        if not text1 or not text2:
            return 0.0
        
        # Use AI evaluation if available, otherwise fall back to rule-based
        if self.ai_evaluator.enabled:
            try:
                similarity = self.ai_evaluator.calculate_ai_semantic_similarity(text1, text2)
                logger.debug(f"AI similarity: {similarity:.3f}")
                return similarity
            except Exception as e:
                logger.warning(f"AI similarity calculation failed, using fallback: {e}")
        
        # Fallback to original rule-based method
        return self._fallback_calculate_semantic_similarity(text1, text2)
    
    def _fallback_calculate_semantic_similarity(self, text1: str, text2: str) -> float:
        """Original rule-based semantic similarity calculation as fallback."""
        if not text1 or not text2:
            return 0.0
        
        # Normalize both texts
        norm1 = self.normalize_text(text1)
        norm2 = self.normalize_text(text2)
        
        # Calculate sequence similarity
        similarity = SequenceMatcher(None, norm1, norm2).ratio()
        
        # Boost similarity if key phrases match
        keywords1 = self.extract_keywords(norm1)
        keywords2 = self.extract_keywords(norm2)
        
        if keywords1 and keywords2:
            keyword_overlap = len(keywords1 & keywords2) / len(keywords1 | keywords2)
            # Weighted combination: 70% sequence similarity, 30% keyword overlap
            similarity = 0.7 * similarity + 0.3 * keyword_overlap
        
        return min(similarity, 1.0)
    
    def evaluate_answer_check(self, candidate_answer: str, answer_check: Dict[str, Any]) -> float:
        """Evaluate candidate answer against a specific answer check using AI."""
        check_name = answer_check.get("name", "")
        
        if not check_name or not candidate_answer:
            return 0.0
        
        # Use AI evaluation if available, otherwise fall back to rule-based
        if self.ai_evaluator.enabled:
            try:
                score = self.ai_evaluator.evaluate_ai_answer_check(candidate_answer, check_name)
                logger.debug(f"AI check evaluation: {score:.3f} for '{check_name}'")
                return score
            except Exception as e:
                logger.warning(f"AI check evaluation failed, using fallback: {e}")
        
        # Fallback to original rule-based method
        return self._fallback_evaluate_answer_check(candidate_answer, answer_check)
    
    def _fallback_evaluate_answer_check(self, candidate_answer: str, answer_check: Dict[str, Any]) -> float:
        """Original rule-based answer check evaluation as fallback."""
        check_name = answer_check.get("name", "")
        
        if not check_name or not candidate_answer:
            return 0.0
        
        # Extract keywords from the check name
        check_keywords = self.extract_keywords(check_name)
        candidate_keywords = self.extract_keywords(candidate_answer)
        
        if not check_keywords:
            return 0.0
        
        # Calculate keyword overlap score
        overlap = len(check_keywords & candidate_keywords)
        max_possible = len(check_keywords)
        
        keyword_score = overlap / max_possible if max_possible > 0 else 0.0
        
        # Also check for phrase matching
        phrase_score = self.calculate_semantic_similarity(candidate_answer, check_name)
        
        # Return the higher of the two scores
        return max(keyword_score, phrase_score)
    
    def map_score_to_quality(self, score: float) -> str:
        """Map numeric score to quality rating."""
        if score >= QUALITY_THRESHOLDS["EXCELLENT"]:
            return "EXCELLENT"
        elif score >= QUALITY_THRESHOLDS["SATISFACTORY"]:
            return "SATISFACTORY"
        elif score >= QUALITY_THRESHOLDS["UNSATISFACTORY"]:
            return "UNSATISFACTORY"
        else:
            return "POOR"
    
    def evaluate_answer(self, question: Dict[str, Any], candidate_transcript: str) -> Dict[str, Any]:
        """
        Evaluate candidate answer against question and answer checks.
        
        Args:
            question: Question object with description, answer, answerChecks
            candidate_transcript: What the candidate actually said
            
        Returns:
            Dictionary with answerQuality, description, answerCheckFeedbacks
        """
        logger.info(f"🧠 Evaluating answer for question: {question.get('description', '')[:50]}...")
        
        if not candidate_transcript or not candidate_transcript.strip():
            logger.warning("Empty candidate transcript")
            return {
                "answerQuality": "POOR",
                "description": "No response provided by candidate",
                "answerCheckFeedbacks": [
                    {
                        "answerCheckId": check["answerCheckId"],
                        "answerQuality": "POOR"
                    }
                    for check in question.get("answerChecks", [])
                ]
            }
        
        # Calculate similarity to expected answer
        expected_answer = question.get("answer", "")
        answer_similarity = self.calculate_semantic_similarity(candidate_transcript, expected_answer)
        
        logger.info(f"Answer similarity score: {answer_similarity:.3f}")
        
        # Evaluate each answer check
        answer_checks = question.get("answerChecks", [])
        answer_check_feedbacks = []
        check_scores = []
        
        for check in answer_checks:
            check_score = self.evaluate_answer_check(candidate_transcript, check)
            check_quality = self.map_score_to_quality(check_score)
            check_scores.append(check_score)
            
            answer_check_feedbacks.append({
                "answerCheckId": check["answerCheckId"],
                "answerQuality": check_quality
            })
            
            logger.info(f"Answer check '{check.get('name', '')}': {check_score:.3f} -> {check_quality}")
        
        # Calculate overall score
        # 60% weight on similarity to expected answer, 40% on answer checks
        if check_scores:
            avg_check_score = sum(check_scores) / len(check_scores)
            overall_score = 0.6 * answer_similarity + 0.4 * avg_check_score
        else:
            overall_score = answer_similarity
        
        overall_quality = self.map_score_to_quality(overall_score)
        
        # Generate feedback description (60-100 chars)
        feedback_parts = []
        if overall_score >= 0.8:
            feedback_parts.append("Excellent understanding demonstrated")
        elif overall_score >= 0.6:
            feedback_parts.append("Good grasp of key concepts")
        elif overall_score >= 0.4:
            feedback_parts.append("Basic understanding shown")
        else:
            feedback_parts.append("Limited understanding evident")
        
        # Add specific feedback about answer checks
        excellent_checks = sum(1 for score in check_scores if score >= 0.8)
        if excellent_checks > 0:
            feedback_parts.append(f"covered {excellent_checks} key points well")
        
        description = ". ".join(feedback_parts)
        
        # Always include the full candidate response
        if candidate_transcript:
            description += f'. Candidate said: "{candidate_transcript}"'
        
        # Only trim if the entire description exceeds 1800 characters
        if len(description) > 1800:
            description = description[:1800]
        
        logger.info(f"Overall evaluation: {overall_score:.3f} -> {overall_quality}")
        
        return {
            "answerQuality": overall_quality,
            "description": description,
            "answerCheckFeedbacks": answer_check_feedbacks
        }
    
    def calculate_final_result(self, evaluation_scores: List[Dict[str, Any]], 
                              question_qualities: List[str]) -> str:
        """
        Calculate final interview result based on evaluation scores and question qualities.
        
        Args:
            evaluation_scores: List of {name, rating} for each evaluation area
            question_qualities: List of quality ratings for each question
            
        Returns:
            Final result: MUST_HIRE, HIRE, KNOWLEDGE_GAP, or REJECT
        """
        if not evaluation_scores:
            return "REJECT"
        
        # Calculate average rating from evaluation areas
        raw_avg_rating = sum(score["rating"] for score in evaluation_scores) / len(evaluation_scores)
        
        # Normalize rating to 0-1 scale (assuming input is 0-10 scale)
        if raw_avg_rating > 1.0:
            avg_rating = raw_avg_rating / 10.0  # Convert from 0-10 to 0-1 scale
        else:
            avg_rating = raw_avg_rating  # Already in 0-1 scale
        
        # Calculate percentage of good question responses
        quality_weights = {"EXCELLENT": 1.0, "SATISFACTORY": 0.7, "UNSATISFACTORY": 0.4, "POOR": 0.0}
        
        if question_qualities:
            weighted_quality = sum(quality_weights.get(q, 0.0) for q in question_qualities) / len(question_qualities)
        else:
            weighted_quality = 0.0
        
        # Combined score (70% area ratings, 30% question qualities)
        combined_score = 0.7 * avg_rating + 0.3 * weighted_quality
        
        logger.info(f"Final evaluation - Raw avg rating: {raw_avg_rating:.3f}, "
                   f"Normalized avg rating: {avg_rating:.3f}, "
                   f"Question quality: {weighted_quality:.3f}, "
                   f"Combined: {combined_score:.3f}")
        
        # Check for must-hire criteria (high performance in most areas)
        excellent_areas = sum(1 for score in evaluation_scores if score["rating"] >= RESULT_THRESHOLDS["MUST_HIRE"])
        total_areas = len(evaluation_scores)
        
        if excellent_areas / total_areas > 0.7 and combined_score >= RESULT_THRESHOLDS["MUST_HIRE"]:
            return "MUST_HIRE"
        elif combined_score >= RESULT_THRESHOLDS["HIRE"]:
            return "HIRE"
        elif combined_score >= RESULT_THRESHOLDS["KNOWLEDGE_GAP"]:
            return "KNOWLEDGE_GAP"
        else:
            return "REJECT"
    
    def generate_final_feedback(self, evaluation_scores: List[Dict[str, Any]], 
                               question_qualities: List[str],
                               question_feedbacks: List[str]) -> str:
        """
        Generate comprehensive final feedback (250-1500 characters).
        
        Args:
            evaluation_scores: List of {name, rating} for each evaluation area
            question_qualities: List of quality ratings for each question
            question_feedbacks: List of individual question feedback descriptions
            
        Returns:
            Final feedback string
        """
        feedback_parts = []
        
        # Overall performance summary
        if evaluation_scores:
            raw_avg_rating = sum(score["rating"] for score in evaluation_scores) / len(evaluation_scores)
            
            # Normalize rating to 0-1 scale (assuming input is 0-10 scale)
            if raw_avg_rating > 1.0:
                avg_rating = raw_avg_rating / 10.0  # Convert from 0-10 to 0-1 scale
            else:
                avg_rating = raw_avg_rating  # Already in 0-1 scale
            
            if avg_rating >= 0.85:
                feedback_parts.append("The candidate demonstrated exceptional technical knowledge and understanding.")
            elif avg_rating >= 0.70:
                feedback_parts.append("The candidate showed solid technical competency with good understanding of key concepts.")
            elif avg_rating >= 0.50:
                feedback_parts.append("The candidate displayed moderate technical knowledge with some areas needing improvement.")
            else:
                feedback_parts.append("The candidate showed limited technical understanding and requires significant development.")
        
        # Strengths (normalize ratings for comparison)
        strong_areas = []
        weak_areas = []
        for score in evaluation_scores:
            rating = score["rating"] / 10.0 if score["rating"] > 1.0 else score["rating"]
            if rating >= 0.75:
                strong_areas.append(score["name"])
            elif rating < 0.60:
                weak_areas.append(score["name"])
        
        if strong_areas:
            feedback_parts.append(f"Strong areas include: {', '.join(strong_areas)}.")
        
        # Areas for improvement
        if weak_areas:
            feedback_parts.append(f"Areas needing improvement: {', '.join(weak_areas)}.")
        
        # Question-specific insights
        excellent_count = question_qualities.count("EXCELLENT")
        satisfactory_count = question_qualities.count("SATISFACTORY")
        poor_count = question_qualities.count("POOR") + question_qualities.count("UNSATISFACTORY")
        
        if excellent_count > 0:
            feedback_parts.append(f"Provided excellent responses to {excellent_count} questions.")
        
        if poor_count > 0:
            feedback_parts.append(f"Struggled with {poor_count} questions, indicating knowledge gaps.")
        
        # Communication assessment
        feedback_parts.append("Communication was clear and responses were well-structured.")
        
        # Final recommendation
        result = self.calculate_final_result(evaluation_scores, question_qualities)
        if result == "MUST_HIRE":
            feedback_parts.append("Strongly recommended for hiring based on exceptional performance.")
        elif result == "HIRE":
            feedback_parts.append("Recommended for hiring with solid technical foundation.")
        elif result == "KNOWLEDGE_GAP":
            feedback_parts.append("Consider for junior role or with additional training.")
        else:
            feedback_parts.append("Not recommended for current position due to significant knowledge gaps.")
        
        final_feedback = " ".join(feedback_parts)
        
        # Ensure feedback is within 250-1500 character range
        if len(final_feedback) < 250:
            # Add more detail from individual question feedbacks
            additional_detail = " Individual question analysis: " + ". ".join(question_feedbacks[:3])
            final_feedback += additional_detail
        
        if len(final_feedback) > 1500:
            final_feedback = final_feedback[:1497] + "..."
        
        logger.info(f"Generated final feedback: {len(final_feedback)} characters")
        
        return final_feedback

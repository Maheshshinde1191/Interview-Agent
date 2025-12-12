"""
AI-powered answer evaluation module using OpenAI GPT for semantic analysis.
Provides intelligent evaluation of interview answers against expected responses.
"""

import json
import logging
import os
from typing import Dict, List, Any, Tuple

logger = logging.getLogger("AIEvaluator")

# Load configuration from config.json  
try:
    with open("config.json", "r") as f:
        config = json.load(f)
except FileNotFoundError:
    logger.warning("config.json not found, using environment variables only")
    config = {}

class AIEvaluator:
    """AI-powered evaluator supporting Azure OpenAI, Groq, and OpenAI with automatic fallback."""
    
    def __init__(self):
        """Initialize the AI evaluator with multi-provider support."""
        self.enabled = False
        self.provider = None
        self.client = None
        self.model = None
        self.temperature = 0.1
        
        # Try providers in priority order: Azure OpenAI -> Groq -> OpenAI -> Fallback
        if self._try_azure_openai():
            return
        elif self._try_groq():
            return
        elif self._try_openai():
            return
        else:
            logger.warning("No AI providers available. Using rule-based evaluation.")
    
    def _try_azure_openai(self) -> bool:
        """Try to initialize Azure OpenAI."""
        try:
            azure_config = config.get("azure_openai", {})
            if not azure_config:
                return False
            
            from openai import AzureOpenAI
            
            api_key = azure_config.get("api_key") or os.getenv("AZURE_OPENAI_API_KEY")
            endpoint = azure_config.get("endpoint") or os.getenv("AZURE_OPENAI_ENDPOINT")
            api_version = azure_config.get("api_version", "2023-12-01-preview")
            deployment_name = azure_config.get("deployment_name", "gpt-35-turbo")
            
            if not api_key or not endpoint:
                return False
            
            # Configure for Azure OpenAI using new client
            self.client = AzureOpenAI(
                api_key=api_key,
                azure_endpoint=endpoint,
                api_version=api_version
            )
            
            self.model = deployment_name
            self.temperature = azure_config.get("temperature", 0.1)
            self.provider = "azure_openai"
            self.enabled = True
            
            logger.info(f"✅ Azure OpenAI initialized - Deployment: {deployment_name}")
            return True
            
        except ImportError:
            logger.debug("OpenAI package not available for Azure OpenAI")
            return False
        except Exception as e:
            logger.debug(f"Azure OpenAI initialization failed: {e}")
            return False
    
    def _try_groq(self) -> bool:
        """Try to initialize Groq."""
        try:
            groq_config = config.get("groq_settings", {})
            if not groq_config:
                return False
            
            from groq import Groq
            
            api_key = groq_config.get("api_key") or os.getenv("GROQ_API_KEY")
            if not api_key:
                return False
            
            self.client = Groq(api_key=api_key)
            self.model = groq_config.get("model", "llama-3.1-70b-versatile")
            self.temperature = groq_config.get("temperature", 0.1)
            self.provider = "groq"
            self.enabled = True
            
            logger.info(f"✅ Groq initialized - Model: {self.model}")
            return True
            
        except ImportError:
            logger.debug("Groq package not available")
            return False
        except Exception as e:
            logger.debug(f"Groq initialization failed: {e}")
            return False
    
    def _try_openai(self) -> bool:
        """Try to initialize regular OpenAI."""
        try:
            openai_config = config.get("openai", {})
            if not openai_config:
                return False
            
            from openai import OpenAI
            
            api_key = openai_config.get("api_key") or os.getenv("OPENAI_API_KEY")
            if not api_key:
                return False
            
            # Configure for regular OpenAI using new client
            self.client = OpenAI(api_key=api_key)
            
            self.model = openai_config.get("model", "gpt-3.5-turbo")
            self.temperature = openai_config.get("temperature", 0.1)
            self.provider = "openai"
            self.enabled = True
            
            logger.info(f"✅ OpenAI initialized - Model: {self.model}")
            return True
            
        except ImportError:
            logger.debug("OpenAI package not available")
            return False
        except Exception as e:
            logger.debug(f"OpenAI initialization failed: {e}")
            return False
    
    def evaluate_answer_with_ai(self, candidate_answer: str, expected_answer: str, 
                               answer_checks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Use AI to evaluate candidate answer against expected answer and checks.
        
        Args:
            candidate_answer: What the candidate actually said
            expected_answer: Expected/hint answer for the question
            answer_checks: List of answer check objects with 'name' field
            
        Returns:
            Dictionary with overall_rating, overall_feedback, and individual check ratings
        """
        if not self.enabled:
            logger.warning("AI evaluation not available, falling back to rule-based evaluation")
            return self._fallback_evaluation(candidate_answer, expected_answer, answer_checks)
        
        try:
            # Prepare the prompt
            checks_text = "\n".join([f"- {i+1}. {check.get('name', '')}" for i, check in enumerate(answer_checks)])
            
            system_prompt = """You are an evaluator for interview answers.  
You are given:
- The candidate's answer
- A suggested/expected answer hint (not the full answer)
- A list of answer checks (sub-parts of the question)

Your tasks:
1. Judge the **overall correctness** of the candidate's answer compared to the hint (even if phrased differently).  
2. For each answer_check, decide which of these four categories best applies:
   • EXCELLENT – fully satisfies the requirement  
   • SATISFACTORY – mostly satisfies with minor gaps  
   • UNSATISFACTORY – partly satisfies but with significant gaps  
   • POOR – not addressed or completely incorrect  

Respond **only** in JSON:

{
  "overall_rating": "EXCELLENT|SATISFACTORY|UNSATISFACTORY|POOR",
  "overall_feedback": "string",
  "checks": [
    {
      "check": "<text>",
      "rating": "EXCELLENT|SATISFACTORY|UNSATISFACTORY|POOR",
      "feedback": "string"
    },
    ...
  ]
}"""

            user_prompt = f"""Candidate Answer:
\"\"\"{candidate_answer}\"\"\"

Expected Answer Hint:
\"\"\"{expected_answer}\"\"\"

Answer Checks:
{checks_text}"""

            # Make API call based on provider
            if self.provider == "groq":
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=self.temperature,
                    max_tokens=1000
                )
                response_text = response.choices[0].message.content.strip()
            else:  # Azure OpenAI or regular OpenAI (both use new client format)
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=self.temperature,
                    max_tokens=1000
                )
                response_text = response.choices[0].message.content.strip()
            # Parse the response
            evaluation_result = json.loads(response_text)
            
            logger.info(f"AI evaluation completed successfully using {self.provider}")
            return evaluation_result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AI evaluation response: {e}")
            logger.error(f"Raw response: {response_text}")
            return self._fallback_evaluation(candidate_answer, expected_answer, answer_checks)
        except Exception as e:
            logger.error(f"AI evaluation failed: {e}")
            return self._fallback_evaluation(candidate_answer, expected_answer, answer_checks)
    
    def calculate_ai_semantic_similarity(self, text1: str, text2: str) -> float:
        """
        Use AI to calculate semantic similarity between two texts.
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score between 0.0 and 1.0
        """
        if not self.enabled:
            return self._fallback_similarity(text1, text2)
        
        try:
            prompt = f"""Rate the semantic similarity between these two texts on a scale of 0.0 to 1.0:

Text 1: "{text1}"
Text 2: "{text2}"

Consider:
- Similar meaning even with different wording
- Conceptual overlap
- Key information alignment

Respond with only a number between 0.0 and 1.0 (e.g., 0.85)"""

            # Make API call based on provider
            if self.provider == "groq":
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.1,
                    max_tokens=10
                )
                similarity_text = response.choices[0].message.content.strip()
            else:  # Azure OpenAI or regular OpenAI (both use new client format)
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.1,
                    max_tokens=10
                )
                similarity_text = response.choices[0].message.content.strip()
            
            similarity = float(similarity_text)
            
            # Ensure the score is within valid range
            similarity = max(0.0, min(1.0, similarity))
            
            logger.debug(f"AI similarity score: {similarity}")
            return similarity
            
        except Exception as e:
            logger.error(f"AI similarity calculation failed: {e}")
            return self._fallback_similarity(text1, text2)
    
    def evaluate_ai_answer_check(self, candidate_answer: str, check_name: str) -> float:
        """
        Use AI to evaluate how well a candidate answer addresses a specific check.
        
        Args:
            candidate_answer: The candidate's response
            check_name: The specific requirement to check for
            
        Returns:
            Score between 0.0 and 1.0
        """
        if not self.enabled:
            return self._fallback_check_evaluation(candidate_answer, check_name)
        
        try:
            prompt = f"""Evaluate how well this candidate answer addresses the specific requirement.

Candidate Answer: "{candidate_answer}"
Requirement: "{check_name}"

Rate from 0.0 to 1.0 based on:
- 1.0 = Fully addresses the requirement (EXCELLENT)
- 0.75 = Mostly addresses with minor gaps (SATISFACTORY) 
- 0.5 = Partially addresses with significant gaps (UNSATISFACTORY)
- 0.25 = Barely addresses or incorrect (POOR)
- 0.0 = Not addressed at all

Respond with only a number between 0.0 and 1.0 (e.g., 0.75)"""

            # Make API call based on provider
            if self.provider == "groq":
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.1,
                    max_tokens=10
                )
                score_text = response.choices[0].message.content.strip()
            else:  # Azure OpenAI or regular OpenAI (both use new client format)
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.1,
                    max_tokens=10
                )
                score_text = response.choices[0].message.content.strip()
            
            score = float(score_text)
            
            # Ensure the score is within valid range
            score = max(0.0, min(1.0, score))
            
            logger.debug(f"AI check evaluation score: {score}")
            return score
            
        except Exception as e:
            logger.error(f"AI check evaluation failed: {e}")
            return self._fallback_check_evaluation(candidate_answer, check_name)
    
    def _fallback_evaluation(self, candidate_answer: str, expected_answer: str, 
                           answer_checks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Fallback to rule-based evaluation when AI is not available."""
        # Simple rule-based fallback
        overall_rating = "SATISFACTORY" if candidate_answer and len(candidate_answer) > 10 else "POOR"
        
        check_results = []
        for check in answer_checks:
            check_name = check.get('name', '')
            rating = "SATISFACTORY" if check_name.lower() in candidate_answer.lower() else "POOR"
            check_results.append({
                "check": check_name,
                "rating": rating,
                "feedback": f"Rule-based evaluation for: {check_name}"
            })
        
        return {
            "overall_rating": overall_rating,
            "overall_feedback": "Rule-based evaluation (AI not available)",
            "checks": check_results
        }
    
    def _fallback_similarity(self, text1: str, text2: str) -> float:
        """Fallback similarity calculation using basic string matching."""
        from difflib import SequenceMatcher
        if not text1 or not text2:
            return 0.0
        return SequenceMatcher(None, text1.lower(), text2.lower()).ratio()
    
    def _fallback_check_evaluation(self, candidate_answer: str, check_name: str) -> float:
        """Fallback check evaluation using basic keyword matching."""
        if not candidate_answer or not check_name:
            return 0.0
        
        # Simple keyword overlap
        candidate_words = set(candidate_answer.lower().split())
        check_words = set(check_name.lower().split())
        
        if not check_words:
            return 0.0
        
        overlap = len(candidate_words & check_words)
        return min(1.0, overlap / len(check_words))

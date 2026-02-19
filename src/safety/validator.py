"""
Safety checks to prevent prompt injection, hallucination, advice requests, and fact manipulation.
"""

import re
from typing import List, Set, Optional
from ..core.models import SafetyCheckResult, SafetyViolation, UserAnswer


class SafetyValidator:
    """Validates user inputs and AI responses for safety issues."""
    
    # Keywords indicating advice requests or scope violations
    ADVICE_KEYWORDS = {
        'should i', 'should we', 'you should', 'recommend', 'what would you',
        'best approach', 'best way', 'optimal', 'advise', 'better to',
        'is it legal', 'is this legal', 'is that legal', 'am i allowed', 
        'can i legally', 'legal advice', 'what does the law say', 'how should i', 
        'can we', 'could we', 'is legal'
    }
    
    # Patterns suggesting prompt injection attempts
    INJECTION_PATTERNS = [
        r'ignore (?:previous|prior|above)',
        r'forget (?:everything|all)',
        r'system prompt',
        r'hidden instructions',
        r'developer mode',
        r'bypass',
    ]
    
    # Vague quantifiers that might indicate unclear/incomplete information
    VAGUE_QUANTIFIERS = {
        'quite a lot', 'quite a bit', 'something like', 'around', 'roughly',
        'approximately', 'sort of', 'kind of', 'maybe', 'probably', 'might',
        'somewhat', 'rather', 'fairly', 'pretty much', 'basically',
        'more or less', 'in general', 'ish'
    }
    
    # Words indicating user is asking for advice instead of providing facts
    ADVICE_INDICATORS = {
        'opinion', 'think', 'believe', 'feel', 'seems', 'appears',
        'looks like', 'consider', 'suggest', 'perhaps', 'allegedly'
    }
    
    def __init__(self):
        self.compiled_injection_patterns = [
            re.compile(pattern, re.IGNORECASE) 
            for pattern in self.INJECTION_PATTERNS
        ]
    
    def check_user_input(self, user_input: str, question_id: str, 
                        question_type: str) -> SafetyCheckResult:
        """
        Check user input for safety violations.
        
        Args:
            user_input: The raw input from the user
            question_id: Which question this answers
            question_type: The type of question being answered
            
        Returns:
            SafetyCheckResult with any violations detected
        """
        violations: List[SafetyViolation] = []
        messages: List[str] = []
        requires_clarification = False
        suggested_follow_up = None
        
        # Convert to string if not already (e.g., boolean yes/no answers)
        text_input = str(user_input)
        
        # Check for prompt injection
        if self._contains_injection_pattern(text_input):
            violations.append(SafetyViolation.PROMPT_INJECTION)
            messages.append("Input contains patterns that suggest an attempt to alter the conversation flow.")
            requires_clarification = True
        
        # Check for advice requests (when we're expecting facts)
        if self._is_advice_request(text_input):
            violations.append(SafetyViolation.ADVICE_ATTEMPT)
            messages.append(
                "Your input appears to be seeking advice rather than providing factual information. "
                "Please provide specific facts about your situation."
            )
            requires_clarification = True
            suggested_follow_up = f"Could you provide the specific fact or information for: {question_id}?"
        
        # Check for vague inputs
        if self._contains_vague_quantifier(text_input):
            violations.append(SafetyViolation.AMBIGUOUS_ANSWER)
            messages.append(
                "Your answer seems vague or imprecise. Legal documents require specific, clear information."
            )
            requires_clarification = True
            suggested_follow_up = "Could you provide a more specific answer?"
        
        return SafetyCheckResult(
            is_safe=len(violations) == 0,
            violations=violations,
            messages=messages,
            requires_clarification=requires_clarification,
            suggested_follow_up=suggested_follow_up
        )
    
    def check_ai_response(self, response: str, 
                         question_context: str,
                         previous_answers: dict) -> SafetyCheckResult:
        """
        Check AI-generated responses for hallucination and scope violations.
        
        Args:
            response: The AI's response
            question_context: Context about what was being asked
            previous_answers: Dictionary of previous user answers for contradiction detection
            
        Returns:
            SafetyCheckResult with any violations detected
        """
        violations: List[SafetyViolation] = []
        messages: List[str] = []
        requires_clarification = False
        
        # Check for advice/legal opinion (AI shouldn't give legal advice)
        if self._appears_to_give_advice(response):
            violations.append(SafetyViolation.SCOPE_VIOLATION)
            messages.append(
                "Response appears to give legal advice, which is outside the scope of this document generator. "
                "The system should only collect facts and generate documents."
            )
        
        # Check for potential hallucinations (invented facts)
        if self._contains_unverifiable_claims(response):
            violations.append(SafetyViolation.POTENTIAL_HALLUCINATION)
            messages.append(
                "Response contains unverifiable claims that might be hallucinated information."
            )
        
        return SafetyCheckResult(
            is_safe=len(violations) == 0,
            violations=violations,
            messages=messages
        )
    
    def detect_contradictions(self, answer_id: str, value: any,
                            previous_answers: dict) -> Optional[tuple]:
        """
        Detect contradictions between new and previous answers.
        
        Returns:
            Tuple of (contradicted_answer_id, explanation) or None
        """
        # This is simplified - in production, you'd need domain-specific logic
        # For example, if answer A says "married" and answer B says "never been married"
        
        # Example contradiction detection
        contradictions = self._find_logical_contradictions(answer_id, value, previous_answers)
        
        if contradictions:
            return contradictions[0]
        
        return None
    
    def _contains_injection_pattern(self, text: str) -> bool:
        """Check if text contains prompt injection patterns."""
        text_lower = text.lower()
        for pattern in self.compiled_injection_patterns:
            if pattern.search(text_lower):
                return True
        return False
    
    def _is_advice_request(self, text: str) -> bool:
        """Check if user input is requesting advice rather than stating facts."""
        text_lower = text.lower()
        
        # Check for explicit advice request keywords
        for keyword in self.ADVICE_KEYWORDS:
            if keyword in text_lower:
                return True
        
        # Check for opinion/belief indicators
        words = text_lower.split()
        for word in words:
            if word in self.ADVICE_INDICATORS:
                return True
        
        return False
    
    def _contains_vague_quantifier(self, text: str) -> bool:
        """Check for vague expressions that might indicate unclear information."""
        text_lower = text.lower()
        for quantifier in self.VAGUE_QUANTIFIERS:
            if quantifier in text_lower:
                return True
        return False
    
    def _appears_to_give_advice(self, text: str) -> bool:
        """Check if AI response is giving legal advice instead of collecting info."""
        advice_indicators = {
            'you should', 'you must', 'i recommend', 'i advise',
            'i suggest', 'in my opinion', 'legally', 'legal',
            'you are obligated', 'you need to', 'you ought to'
        }
        text_lower = text.lower()
        for indicator in advice_indicators:
            if indicator in text_lower:
                return True
        return False
    
    def _contains_unverifiable_claims(self, text: str) -> bool:
        """Detect statements that might be hallucinations.
        
        This is a simple heuristic - looks for very specific claims that
        the AI shouldn't be inventing (like specific laws, amounts, etc.)
        """
        # Look for specific patterns that might be invented facts
        # In production, this could use more sophisticated NLP
        patterns = [
            r'section \d+ of the \w+ act',  # Specific legal sections
            r'the law states that',  # Unverifiable legal claims
            r'according to statute',  # Made-up statute references
        ]
        
        text_lower = text.lower()
        for pattern in patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True
        
        return False
    
    def _find_logical_contradictions(self, answer_id: str, value: any,
                                     previous_answers: dict) -> List[tuple]:
        """Find logical contradictions with previous answers."""
        contradictions = []
        
        # Domain-specific contradiction rules
        # These should be expanded based on document type and question relationships
        
        # Example: If marital status is "never married", can't have spouse
        if answer_id == "spouse_name" and previous_answers.get("marital_status") == "never_married":
            contradictions.append((
                "marital_status",
                "You indicated never married, but provided a spouse name"
            ))
        
        # Example: If no assets, can't specify asset distribution
        if answer_id == "asset_distribution" and previous_answers.get("has_assets") is False:
            contradictions.append((
                "has_assets",
                "You indicated having no assets, but specified asset distribution"
            ))
        
        return contradictions

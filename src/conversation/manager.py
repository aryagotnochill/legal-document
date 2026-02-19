"""
Conversation manager for structured interviews with users.
Handles the flow of questions, validation, and state management.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid

from ..core.models import (
    ConversationState, Question, UserAnswer, DocumentTemplate, SafetyViolation
)
from ..safety.validator import SafetyValidator


class ConversationManager:
    """Manages the interview/conversation flow with a user."""
    
    def __init__(self, template: DocumentTemplate, user_id: str):
        self.template = template
        self.user_id = user_id
        self.session_id = str(uuid.uuid4())
        self.safety_validator = SafetyValidator()
        
        # Initialize conversation state
        self.state = ConversationState(
            document_type=template.id,
            user_id=user_id,
            session_id=self.session_id
        )
    
    def get_next_question(self) -> Optional[Question]:
        """
        Get the next question to ask the user.
        Handles conditional questions based on dependencies.
        """
        # Iterate through sections and questions to find the next one to ask
        for section_idx, section in enumerate(self.template.sections):
            for question in section.questions:
                if question.id not in self.state.answers:
                    # Check if this question's dependencies are satisfied
                    if self._dependencies_satisfied(question):
                        self.state.current_section_index = section_idx
                        return question
        
        return None  # All questions answered
    
    def get_current_section(self) -> Optional[str]:
        """Get the title of the current section being worked on."""
        if self.state.current_section_index < len(self.template.sections):
            return self.template.sections[self.state.current_section_index].title
        return None
    
    def submit_answer(self, question_id: str, user_input: str) -> Dict[str, Any]:
        """
        Process a user's answer to a question.
        
        Returns:
            Dict with keys:
            - valid: bool - whether the answer passed validation
            - message: str - feedback message for user
            - requires_clarification: bool - needs follow-up
            - violation_types: List[SafetyViolation] - any violations found
        """
        # Find the question being answered
        question = self._find_question(question_id)
        if not question:
            return {
                'valid': False,
                'message': 'Unknown question ID',
                'requires_clarification': False,
                'violation_types': []
            }
        
        # Run safety checks on user input
        safety_result = self.safety_validator.check_user_input(
            user_input,
            question_id,
            question.type.value
        )
        
        if not safety_result.is_safe:
            return {
                'valid': False,
                'message': safety_result.suggested_follow_up or safety_result.messages[0],
                'requires_clarification': safety_result.requires_clarification,
                'violation_types': safety_result.violations
            }
        
        # Validate based on question type
        parsed_value, validation_valid = self._validate_and_parse_input(
            user_input, question
        )
        
        if not validation_valid:
            return {
                'valid': False,
                'message': f'Invalid input for {question.type.value}. {question.help_text or ""}',
                'requires_clarification': True,
                'violation_types': [SafetyViolation.AMBIGUOUS_ANSWER]
            }
        
        # Check for contradictions with previous answers
        contradiction = self.safety_validator.detect_contradictions(
            question_id,
            parsed_value,
            self.state.answers
        )
        
        if contradiction:
            contradicted_id, explanation = contradiction
            self.state.validation_errors[question_id] = [explanation]
            
            return {
                'valid': False,
                'message': f'Contradiction detected: {explanation}',
                'requires_clarification': True,
                'violation_types': [SafetyViolation.CONTRADICTION]
            }
        
        # Store the answer
        answer = UserAnswer(
            question_id=question_id,
            value=parsed_value,
            timestamp=datetime.now()
        )
        self.state.answers[question_id] = answer
        
        # Clear any previous validation errors for this question
        if question_id in self.state.validation_errors:
            del self.state.validation_errors[question_id]
        
        return {
            'valid': True,
            'message': 'Answer recorded.',
            'requires_clarification': False,
            'violation_types': []
        }
    
    def get_progress(self) -> Dict[str, Any]:
        """Get conversation progress statistics."""
        total_questions = sum(len(section.questions) for section in self.template.sections)
        necessary_questions = sum(
            1 for section in self.template.sections
            for question in section.questions
            if question.required
        )
        
        answered = len(self.state.answers)
        necessary_answered = sum(
            1 for q_id in self.state.answers
            if self._find_question(q_id).required
        )
        
        return {
            'total_questions': total_questions,
            'necessary_questions': necessary_questions,
            'answered': answered,
            'necessary_answered': necessary_answered,
            'progress_percent': int((answered / total_questions * 100) if total_questions > 0 else 0),
            'conversation_complete': answered >= necessary_questions,
            'open_errors': len(self.state.validation_errors)
        }
    
    def can_generate_document(self) -> bool:
        """Check if all required questions have been answered."""
        for section in self.template.sections:
            for question in section.questions:
                if question.required and question.id not in self.state.answers:
                    # Check if question should be asked (dependencies satisfied)
                    if self._dependencies_satisfied(question):
                        return False
        
        return len(self.state.validation_errors) == 0
    
    def export_answers(self) -> Dict[str, Any]:
        """Export all answers in a structured format."""
        return {
            'document_type': self.state.document_type,
            'user_id': self.state.user_id,
            'session_id': self.state.session_id,
            'timestamp': self.state.started_at.isoformat(),
            'answers': {
                q_id: {
                    'value': answer.value,
                    'timestamp': answer.timestamp.isoformat()
                }
                for q_id, answer in self.state.answers.items()
            }
        }
    
    def _dependencies_satisfied(self, question: Question) -> bool:
        """Check if all of a question's dependencies are satisfied."""
        for dependency in question.dependencies:
            if dependency.question_id not in self.state.answers:
                return False
            
            answer_value = self.state.answers[dependency.question_id].value
            if not dependency.is_satisfied(answer_value):
                return False
        
        return True
    
    def _find_question(self, question_id: str) -> Optional[Question]:
        """Find a question by ID in the template."""
        for section in self.template.sections:
            for question in section.questions:
                if question.id == question_id:
                    return question
        return None
    
    def _validate_and_parse_input(self, user_input: str,
                                  question: Question) -> tuple:
        """
        Validate and parse user input according to question type.
        
        Returns:
            Tuple of (parsed_value, is_valid)
        """
        from ..core.models import QuestionType
        
        try:
            if question.type == QuestionType.TEXT:
                # Validate minimum length
                if len(user_input.strip()) == 0:
                    return None, False
                return user_input.strip(), True
            
            elif question.type == QuestionType.NUMERIC:
                value = float(user_input)
                return value, True
            
            elif question.type == QuestionType.DATE:
                # Basic date validation (ISO format or common formats)
                from datetime import datetime
                for fmt in ['%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y']:
                    try:
                        date = datetime.strptime(user_input, fmt)
                        return date.date().isoformat(), True
                    except ValueError:
                        continue
                return None, False
            
            elif question.type == QuestionType.YES_NO:
                normalized = user_input.lower().strip()
                if normalized in ['yes', 'y', 'true', '1']:
                    return True, True
                elif normalized in ['no', 'n', 'false', '0']:
                    return False, True
                else:
                    return None, False
            
            elif question.type == QuestionType.MULTIPLE_CHOICE:
                if user_input in question.options:
                    return user_input, True
                return None, False
            
            elif question.type == QuestionType.MULTI_SELECT:
                selected = [opt.strip() for opt in user_input.split(',')]
                # Validate all are valid options
                if all(opt in question.options for opt in selected):
                    return selected, True
                return None, False
            
            else:
                return user_input, True
        
        except Exception as e:
            return None, False

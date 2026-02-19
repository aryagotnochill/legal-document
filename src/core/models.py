"""
Core data models for the legal document generation system.
These models represent the structure of document types, conversations, and user data.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


class QuestionType(Enum):
    """Types of questions that can be asked during conversation."""
    TEXT = "text"  # Free-form text input
    MULTIPLE_CHOICE = "multiple_choice"  # Single selection from options
    MULTI_SELECT = "multi_select"  # Multiple selections from options
    NUMERIC = "numeric"  # Numeric input
    DATE = "date"  # Date input
    YES_NO = "yes_no"  # Yes/No question
    CONDITIONAL = "conditional"  # Question shown based on previous answers


class DependencyOperator(Enum):
    """Operators for conditional question dependencies."""
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    IN = "in"
    NOT_IN = "not_in"
    GREATER_THAN = "greater_than"
    LESS_THAN = "less_than"


@dataclass
class QuestionDependency:
    """Represents a condition that determines if a question should be shown."""
    question_id: str  # ID of the question to depend on
    operator: DependencyOperator
    value: Any  # The value to compare against
    
    def is_satisfied(self, answer: Any) -> bool:
        """Check if the dependency condition is satisfied."""
        if self.operator == DependencyOperator.EQUALS:
            return answer == self.value
        elif self.operator == DependencyOperator.NOT_EQUALS:
            return answer != self.value
        elif self.operator == DependencyOperator.IN:
            return answer in self.value if isinstance(self.value, (list, tuple)) else False
        elif self.operator == DependencyOperator.NOT_IN:
            return answer not in self.value if isinstance(self.value, (list, tuple)) else False
        elif self.operator == DependencyOperator.GREATER_THAN:
            return answer > self.value if isinstance(answer, (int, float)) else False
        elif self.operator == DependencyOperator.LESS_THAN:
            return answer < self.value if isinstance(answer, (int, float)) else False
        return True


@dataclass
class Question:
    """Represents a single question in the conversation."""
    id: str  # Unique identifier
    type: QuestionType
    text: str  # The question text
    help_text: Optional[str] = None  # Additional context/guidance
    required: bool = True
    options: Optional[List[str]] = None  # For multiple choice/multi-select
    dependencies: List[QuestionDependency] = field(default_factory=list)
    validation_pattern: Optional[str] = None  # Regex for validation
    metadata: Dict[str, Any] = field(default_factory=dict)  # Additional data


@dataclass
class Section:
    """Groups related questions together."""
    id: str
    title: str
    description: Optional[str] = None
    questions: List[Question] = field(default_factory=list)
    order: int = 0


@dataclass
class DocumentTemplate:
    """Configuration for a legal document template."""
    id: str  # e.g., "will", "power_of_attorney"
    name: str  # e.g., "Will"
    description: str
    version: str  # Track template version
    sections: List[Section] = field(default_factory=list)
    template_file: str = ""  # Path to the template file
    output_format: str = "docx"  # docx, pdf, txt, etc.
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UserAnswer:
    """A single user response to a question."""
    question_id: str
    value: Any
    timestamp: datetime = field(default_factory=datetime.now)
    confidence: Optional[float] = None  # If AI-assisted, confidence score
    has_contradiction: bool = False  # Flag if contradicts other answers


@dataclass
class ConversationState:
    """Tracks the current state of a conversation."""
    document_type: str
    user_id: str
    session_id: str
    answers: Dict[str, UserAnswer] = field(default_factory=dict)
    current_section_index: int = 0
    started_at: datetime = field(default_factory=datetime.now)
    completed: bool = False
    validation_errors: Dict[str, List[str]] = field(default_factory=dict)


@dataclass
class GeneratedDocument:
    """Result of document generation."""
    document_type: str
    content: str
    format: str
    user_id: str
    session_id: str
    generated_at: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


class SafetyViolation(Enum):
    """Types of safety violations."""
    POTENTIAL_HALLUCINATION = "potential_hallucination"
    SCOPE_VIOLATION = "scope_violation"
    PROMPT_INJECTION = "prompt_injection"
    ADVICE_ATTEMPT = "advice_attempt"
    FACT_MANIPULATION = "fact_manipulation"
    AMBIGUOUS_ANSWER = "ambiguous_answer"
    CONTRADICTION = "contradiction"


@dataclass
class SafetyCheckResult:
    """Result of a safety check."""
    is_safe: bool
    violations: List[SafetyViolation] = field(default_factory=list)
    messages: List[str] = field(default_factory=list)  # User-friendly messages
    requires_clarification: bool = False  # Does user input need clarification?
    suggested_follow_up: Optional[str] = None  # Question to ask for clarification

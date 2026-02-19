"""
Legal Document Generation System
Modular platform for AI-assisted legal document generation
"""

__version__ = "1.0.0"
__author__ = "Your Company"

from src.core.application import LegalDocumentSystem
from src.core.models import (
    DocumentTemplate, Question, Section, ConversationState,
    GeneratedDocument, SafetyViolation
)

__all__ = [
    'LegalDocumentSystem',
    'DocumentTemplate',
    'Question',
    'Section',
    'ConversationState',
    'GeneratedDocument',
    'SafetyViolation',
]

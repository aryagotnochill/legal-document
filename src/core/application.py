"""
Main application orchestrator for the legal document generation system.
"""

from typing import Dict, Optional, List, Any
import json

from src.config.loader import ConfigurationLoader
from src.conversation.manager import ConversationManager
from src.generation.generator import DocumentGenerator
from src.generation.pdf_generator import PDFGenerator
from src.core.models import GeneratedDocument, SafetyViolation


class LegalDocumentSystem:
    """Main orchestrator for the legal document generation system."""
    
    def __init__(self, config_dir: str = "config", templates_dir: str = "templates"):
        """
        Initialize the system.
        
        Args:
            config_dir: Directory containing document type configurations
            templates_dir: Directory containing document templates
        """
        self.config_loader = ConfigurationLoader(config_dir)
        self.templates_dir = templates_dir
        self.active_conversations: Dict[str, ConversationManager] = {}
    
    def list_available_documents(self) -> List[Dict[str, str]]:
        """List all available document types."""
        documents = []
        for doc_id in self.config_loader.list_templates():
            template = self.config_loader.get_template(doc_id)
            documents.append({
                'id': template.id,
                'name': template.name,
                'description': template.description,
                'version': template.version
            })
        return documents
    
    def start_conversation(self, document_type: str, user_id: str) -> str:
        """
        Start a new conversation for generating a document.
        
        Args:
            document_type: Which document type to generate
            user_id: Identifier for the user
            
        Returns:
            session_id for the conversation
        """
        template = self.config_loader.get_template(document_type)
        if not template:
            raise ValueError(f"Unknown document type: {document_type}")
        
        conversation = ConversationManager(template, user_id)
        self.active_conversations[conversation.session_id] = conversation
        
        return conversation.session_id
    
    def get_next_question(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the next question in the conversation.
        
        Args:
            session_id: The conversation session ID
            
        Returns:
            Dict with question details or None if conversation complete
        """
        conversation = self._get_conversation(session_id)
        question = conversation.get_next_question()
        
        if not question:
            return None
        
        return {
            'question_id': question.id,
            'question_text': question.text,
            'question_type': question.type.value,
            'help_text': question.help_text,
            'required': question.required,
            'options': question.options,
            'section': conversation.get_current_section()
        }
    
    def submit_answer(self, session_id: str, question_id: str, 
                     answer: str) -> Dict[str, Any]:
        """
        Submit an answer to a question.
        
        Args:
            session_id: The conversation session ID
            question_id: The question being answered
            answer: The user's answer
            
        Returns:
            Result dict with validation status and any messages
        """
        conversation = self._get_conversation(session_id)
        
        result = conversation.submit_answer(question_id, answer)
        
        return {
            'valid': result['valid'],
            'message': result['message'],
            'requires_clarification': result['requires_clarification'],
            'violation_types': [v.value for v in result['violation_types']],
            'progress': conversation.get_progress()
        }
    
    def get_progress(self, session_id: str) -> Dict[str, Any]:
        """Get the current progress of a conversation."""
        conversation = self._get_conversation(session_id)
        return conversation.get_progress()
    
    def can_generate(self, session_id: str) -> Dict[str, Any]:
        """Check if the conversation is ready for document generation."""
        conversation = self._get_conversation(session_id)
        
        ready = conversation.can_generate_document()
        
        return {
            'can_generate': ready,
            'required_fields_missing': self._get_missing_required_fields(conversation),
            'open_errors': list(conversation.state.validation_errors.keys()),
            'progress': conversation.get_progress()
        }
    
    def generate_document(self, session_id: str) -> GeneratedDocument:
        """
        Generate the legal document from the completed conversation.
        
        Args:
            session_id: The conversation session ID
            
        Returns:
            GeneratedDocument with the content
        """
        conversation = self._get_conversation(session_id)
        
        if not conversation.can_generate_document():
            raise ValueError("Conversation is not ready for document generation")
        
        template = self.config_loader.get_template(conversation.state.document_type)
        generator = DocumentGenerator(template, self.templates_dir)
        
        document = generator.generate(conversation.state)
        
        # Mark conversation as completed
        conversation.state.completed = True
        
        return document
    
    def generate_document_pdf(self, session_id: str, output_dir: str = "output") -> str:
        """
        Generate a PDF document from the completed conversation.
        
        Args:
            session_id: The conversation session ID
            output_dir: Directory to save PDF
            
        Returns:
            Path to the generated PDF file
        """
        # First generate the text document
        text_document = self.generate_document(session_id)
        
        conversation = self._get_conversation(session_id)
        user_id = conversation.state.user_id
        doc_type = conversation.state.document_type
        
        # Create PDF from text content
        pdf_generator = PDFGenerator(output_dir)
        filename = f"{doc_type}_{user_id}"
        
        pdf_path = pdf_generator.create_pdf(
            text_document.content,
            filename,
            doc_type
        )
        
        return pdf_path
    
    def get_conversation_data(self, session_id: str) -> Dict[str, Any]:
        """Export all collected data from a conversation."""
        conversation = self._get_conversation(session_id)
        return conversation.export_answers()
    
    def end_conversation(self, session_id: str) -> None:
        """End a conversation and clean up."""
        if session_id in self.active_conversations:
            del self.active_conversations[session_id]
    
    def reload_configurations(self) -> None:
        """Reload document configurations from disk."""
        self.config_loader.reload()
    
    # Private helper methods
    
    def _get_conversation(self, session_id: str) -> ConversationManager:
        """Get an active conversation by session ID."""
        if session_id not in self.active_conversations:
            raise ValueError(f"Unknown session ID: {session_id}")
        return self.active_conversations[session_id]
    
    def _get_missing_required_fields(self, conversation: ConversationManager) -> List[str]:
        """Get list of unanswered required questions."""
        missing = []
        
        for section in conversation.template.sections:
            for question in section.questions:
                if question.required and question.id not in conversation.state.answers:
                    # Check if question should be asked (dependencies satisfied)
                    if conversation._dependencies_satisfied(question):
                        missing.append(question.id)
        
        return missing


# Example usage function
def example_conversation_flow():
    """
    Example of how to use the system in a conversation interface.
    """
    # Initialize system
    system = LegalDocumentSystem()
    
    # Show available documents
    print("Available documents:")
    for doc in system.list_available_documents():
        print(f"  - {doc['name']}: {doc['description']}")
    
    # Start a conversation
    session_id = system.start_conversation('will', 'user_123')
    print(f"\nStarted conversation: {session_id}")
    
    # Conversation loop
    while True:
        question = system.get_next_question(session_id)
        
        if not question:
            print("\nAll questions answered!")
            break
        
        print(f"\nQuestion ({question['question_type']}): {question['question_text']}")
        if question['help_text']:
            print(f"Help: {question['help_text']}")
        if question['options']:
            print(f"Options: {', '.join(question['options'])}")
        
        # Get user input
        user_input = input("Your answer: ").strip()
        
        # Submit answer
        result = system.submit_answer(session_id, question['question_id'], user_input)
        
        if result['valid']:
            print("✓ Answer recorded")
            progress = result['progress']
            print(f"Progress: {progress['progress_percent']}%")
        else:
            print(f"✗ {result['message']}")
            if result['requires_clarification']:
                print("Please try again with a clearer answer.")
    
    # Check if ready to generate
    status = system.can_generate(session_id)
    
    if status['can_generate']:
        print("\n✓ Ready to generate document!")
        document = system.generate_document(session_id)
        print(f"Document generated: {len(document.content)} characters")
        print(f"Format: {document.format}")
    else:
        print("\n✗ Cannot generate document yet")
        print(f"Missing fields: {status['required_fields_missing']}")
    
    system.end_conversation(session_id)

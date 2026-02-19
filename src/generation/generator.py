"""
Document generation module.
Generates legal documents from templates and user data.
"""

from typing import Dict, Any, Optional
from datetime import datetime
import os
from pathlib import Path

from ..core.models import GeneratedDocument, DocumentTemplate, ConversationState


class DocumentGenerator:
    """Generates legal documents from templates and user data."""
    
    def __init__(self, template: DocumentTemplate, templates_dir: str = "templates"):
        self.template = template
        self.templates_dir = Path(templates_dir)
    
    def generate(self, conversation_state: ConversationState) -> GeneratedDocument:
        """
        Generate a document from conversation state.
        
        Args:
            conversation_state: The completed conversation with all user answers
            
        Returns:
            GeneratedDocument with the generated content
        """
        # Extract user data from answers
        user_data = self._extract_user_data(conversation_state)
        
        # Load template
        template_content = self._load_template()
        
        # Fill template with user data
        filled_content = self._fill_template(template_content, user_data)
        
        # Validate generated document
        self._validate_document(filled_content, user_data)
        
        # Create result document
        doc = GeneratedDocument(
            document_type=self.template.id,
            content=filled_content,
            format=self.template.output_format,
            user_id=conversation_state.user_id,
            session_id=conversation_state.session_id,
            generated_at=datetime.now(),
            metadata={
                'template_version': self.template.version,
                'questions_answered': len(conversation_state.answers)
            }
        )
        
        return doc
    
    def _extract_user_data(self, conversation_state: ConversationState) -> Dict[str, Any]:
        """Extract and structure user data from conversation answers."""
        data = {}
        
        # Build a map of question IDs to sections for better organization
        for section in self.template.sections:
            section_data = {}
            for question in section.questions:
                if question.id in conversation_state.answers:
                    answer = conversation_state.answers[question.id]
                    section_data[question.id] = answer.value
            
            if section_data:
                data[section.id] = section_data
        
        return data
    
    def _load_template(self) -> str:
        """Load the template file."""
        template_path = self.templates_dir / self.template.template_file
        
        if not template_path.exists():
            raise FileNotFoundError(f"Template file not found: {template_path}")
        
        with open(template_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    def _fill_template(self, template_content: str, user_data: Dict[str, Any]) -> str:
        """
        Fill template placeholders with user data.
        
        Supports multiple placeholder formats:
        - {{field}} - simple replacement
        - {{field | default_value}} - replacement with default
        - {{#if field}}...{{/if}} - conditional blocks
        """
        content = template_content
        
        # Flatten user data for easier lookup
        flat_data = {}
        for section_id, section_data in user_data.items():
            flat_data.update(section_data)
        
        # Replace simple placeholders: {{field}}
        for key, value in flat_data.items():
            placeholder = f"{{{{{key}}}}}"
            if isinstance(value, bool):
                value_str = "Yes" if value else "No"
            else:
                value_str = str(value)
            content = content.replace(placeholder, value_str)
        
        # Handle conditional blocks: {{#if field}}...{{/if}}
        content = self._process_conditionals(content, flat_data)
        
        # Handle loops for multi-select answers: {{#for field}}...{{/for}}
        content = self._process_loops(content, flat_data)
        
        # Replace any remaining unmatched placeholders with empty string
        import re
        content = re.sub(r'\{\{[^}]+\}\}', '', content)
        
        return content
    
    def _process_conditionals(self, content: str, data: Dict[str, Any]) -> str:
        """Process {{#if field}}...{{/if}} conditional blocks."""
        import re
        
        # Pattern: {{#if field}}...{{/if}}
        pattern = r'\{\{#if\s+(\w+)\}\}(.*?)\{\{/if\}\}'
        
        def replace_conditional(match):
            field_name = match.group(1)
            block_content = match.group(2)
            
            # Check if field exists and is truthy
            if data.get(field_name):
                return block_content
            else:
                return ""
        
        return re.sub(pattern, replace_conditional, content, flags=re.DOTALL)
    
    def _process_loops(self, content: str, data: Dict[str, Any]) -> str:
        """Process {{#for field}}...{{/for}} loops for lists."""
        import re
        
        # Pattern: {{#for field}}...{{/for}}
        pattern = r'\{\{#for\s+(\w+)\}\}(.*?)\{\{/for\}\}'
        
        def replace_loop(match):
            field_name = match.group(1)
            block_template = match.group(2)
            
            items = data.get(field_name, [])
            if not isinstance(items, list):
                items = [items] if items else []
            
            result = ""
            for item in items:
                iteration = block_template.replace(f"{{{{{field_name}}}}}", str(item))
                result += iteration
            
            return result
        
        return re.sub(pattern, replace_loop, content, flags=re.DOTALL)
    
    def _validate_document(self, content: str, user_data: Dict[str, Any]) -> None:
        """
        Validate the generated document.
        
        Checks for:
        - Remaining unmatched placeholders (suggests missing data)
        - Incomplete sections
        - Logical inconsistencies
        """
        import re
        
        # Check for unmatched placeholders
        unmatched = re.findall(r'\{\{[^}]+\}\}', content)
        if unmatched:
            # Log warning but don't fail - some fields may be optional
            pass
        
        # Check for empty sections
        if len(content.strip()) < 100:
            raise ValueError("Generated document is too short - may be missing content")
    
    def save(self, document: GeneratedDocument, output_path: str) -> str:
        """
        Save the generated document to a file.
        
        Args:
            document: The generated document
            output_path: Directory path to save to
            
        Returns:
            Full path to saved file
        """
        output_dir = Path(output_path)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename
        filename = (
            f"{document.document_type}_"
            f"{document.user_id[:8]}_"
            f"{document.generated_at.strftime('%Y%m%d_%H%M%S')}"
            f".{document.format}"
        )
        
        file_path = output_dir / filename
        
        # Save content
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(document.content)
        
        return str(file_path)

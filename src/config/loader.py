"""
Configuration management system for legal documents.
Loads document type definitions from YAML/JSON files.
"""

import yaml
import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from ..core.models import (
    DocumentTemplate, Section, Question, QuestionType, 
    QuestionDependency, DependencyOperator
)


class ConfigurationLoader:
    """Loads document configurations from files."""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.documents: Dict[str, DocumentTemplate] = {}
        self._load_all_configs()
    
    def _load_all_configs(self) -> None:
        """Load all document configurations from the config directory."""
        if not self.config_dir.exists():
            raise FileNotFoundError(f"Config directory not found: {self.config_dir}")
        
        # Look for YAML and JSON files
        yaml_files = list(self.config_dir.glob("*.yaml")) + list(self.config_dir.glob("*.yml"))
        for config_file in yaml_files:
            self._load_config_file(config_file)
        
        for config_file in self.config_dir.glob("*.json"):
            self._load_config_file(config_file)
    
    def _load_config_file(self, file_path: Path) -> None:
        """Load a single configuration file."""
        try:
            if file_path.suffix.lower() in ['.yaml', '.yml']:
                with open(file_path, 'r') as f:
                    data = yaml.safe_load(f)
            else:  # JSON
                with open(file_path, 'r') as f:
                    data = json.load(f)
            
            if data:
                self._parse_config(data)
        except Exception as e:
            raise ValueError(f"Error loading config file {file_path}: {str(e)}")
    
    def _parse_config(self, data: Dict[str, Any]) -> None:
        """Parse raw configuration data into DocumentTemplate objects."""
        # Validate required fields
        for required in ['id', 'name', 'description', 'version', 'sections']:
            if required not in data:
                raise ValueError(f"Missing required field in config: {required}")
        
        # Parse sections and questions
        sections = []
        for section_data in data.get('sections', []):
            section = self._parse_section(section_data)
            sections.append(section)
        
        # Create DocumentTemplate
        template = DocumentTemplate(
            id=data['id'],
            name=data['name'],
            description=data['description'],
            version=data['version'],
            sections=sections,
            template_file=data.get('template_file', ''),
            output_format=data.get('output_format', 'docx'),
            metadata=data.get('metadata', {})
        )
        
        self.documents[template.id] = template
    
    def _parse_section(self, section_data: Dict[str, Any]) -> Section:
        """Parse a section from config data."""
        questions = []
        for question_data in section_data.get('questions', []):
            question = self._parse_question(question_data)
            questions.append(question)
        
        return Section(
            id=section_data['id'],
            title=section_data['title'],
            description=section_data.get('description'),
            questions=questions,
            order=section_data.get('order', 0)
        )
    
    def _parse_question(self, question_data: Dict[str, Any]) -> Question:
        """Parse a question from config data."""
        # Parse dependencies
        dependencies = []
        for dep_data in question_data.get('dependencies', []):
            operator = DependencyOperator[dep_data['operator'].upper()]
            dependency = QuestionDependency(
                question_id=dep_data['question_id'],
                operator=operator,
                value=dep_data['value']
            )
            dependencies.append(dependency)
        
        # Parse question type
        try:
            question_type = QuestionType[question_data['type'].upper()]
        except KeyError:
            raise ValueError(f"Unknown question type: {question_data['type']}")
        
        return Question(
            id=question_data['id'],
            type=question_type,
            text=question_data['text'],
            help_text=question_data.get('help_text'),
            required=question_data.get('required', True),
            options=question_data.get('options'),
            dependencies=dependencies,
            validation_pattern=question_data.get('validation_pattern'),
            metadata=question_data.get('metadata', {})
        )
    
    def get_template(self, document_type: str) -> Optional[DocumentTemplate]:
        """Retrieve a template by its ID."""
        return self.documents.get(document_type)
    
    def list_templates(self) -> List[str]:
        """List all available document templates."""
        return list(self.documents.keys())
    
    def reload(self) -> None:
        """Reload all configurations."""
        self.documents.clear()
        self._load_all_configs()

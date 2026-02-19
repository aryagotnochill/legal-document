"""
PDF Document Generator
Converts text documents to formatted text files that can be printed as PDF
"""

from datetime import datetime
from pathlib import Path


class PDFGenerator:
    """Generate formatted documents from text content."""
    
    def __init__(self, output_dir="output"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
    
    def create_pdf(self, text_content, filename, document_type="will"):
        """
        Create a formatted PDF-ready document.
        
        Args:
            text_content: The text content to convert
            filename: Output filename (without extension)
            document_type: Type of document (will, power_of_attorney, etc.)
            
        Returns:
            Path to the generated file
        """
        # Create filename with PDF extension
        pdf_filename = f"{filename}.pdf"
        pdf_path = self.output_dir / pdf_filename
        
        # For now, save as formatted text (can be printed as PDF)
        # This includes proper formatting and structure
        
        formatted_content = self._format_for_pdf(text_content)
        
        try:
            with open(pdf_path, 'w', encoding='utf-8') as f:
                f.write(formatted_content)
            return str(pdf_path)
        except Exception as e:
            print(f"Error creating PDF: {e}")
            return None
    
    def _format_for_pdf(self, text_content):
        """Format text content for PDF-like appearance."""
        lines = text_content.strip().split('\n')
        
        formatted_lines = []
        for line in lines:
            # Add proper spacing for sections
            if line.strip().isupper() and "ARTICLE" in line:
                formatted_lines.append('\n')
                formatted_lines.append(line)
                formatted_lines.append('')
            else:
                formatted_lines.append(line)
        
        # Add metadata footer
        formatted_lines.append('\n' + '='*70)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted_lines.append(f"Generated on: {timestamp}")
        formatted_lines.append("="*70)
        formatted_lines.append("\nIMPORTANT: This document should be reviewed by a qualified attorney")
        formatted_lines.append("before execution. Consult with a legal professional to ensure")
        formatted_lines.append("compliance with your jurisdiction's requirements.")
        
        return '\n'.join(formatted_lines)


def generate_pdf_from_text(text_content, user_id, doc_type="will", output_dir="output"):
    """
    Convenience function to generate PDF from text content.
    
    Args:
        text_content: Text document content
        user_id: User identifier
        doc_type: Type of document
        output_dir: Output directory
        
    Returns:
        Path to generated file or None if failed
    """
    generator = PDFGenerator(output_dir)
    filename = f"{doc_type}_{user_id}"
    return generator.create_pdf(text_content, filename, doc_type)

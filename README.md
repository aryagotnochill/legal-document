# Quick Start Guide

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd wenup

# Install dependencies
pip install pyyaml

# Python 3.8+ required
python --version
```

## Basic Usage

### 1. Interactive Conversation (CLI)

```python
from src.core.application import LegalDocumentSystem

# Initialize system
system = LegalDocumentSystem(config_dir="config", templates_dir="templates")

# List available documents
print("Available documents:")
for doc in system.list_available_documents():
    print(f"  - {doc['name']}: {doc['description']}")

# Start a conversation
session_id = system.start_conversation('will', 'user@example.com')

# Conversation loop
conversation_complete = False
while not conversation_complete:
    # Get next question
    question = system.get_next_question(session_id)
    
    if question is None:
        # All questions answered
        break
    
    # Display question
    print(f"\n[{question['section']}] {question['question_text']}")
    if question['help_text']:
        print(f"   Help: {question['help_text']}")
    if question['options']:
        print(f"   Options: {', '.join(question['options'])}")
    if not question['required']:
        print("   (Optional)")
    
    # Get user input
    user_answer = input("\nYour answer: ").strip()
    
    # Submit answer
    result = system.submit_answer(session_id, question['question_id'], user_answer)
    
    if result['valid']:
        print(f"✓ Recorded. Progress: {result['progress']['progress_percent']}%")
    else:
        print(f"✗ {result['message']}")
        if result['requires_clarification']:
            print("  Please provide a clearer answer.")

# Check if ready to generate
status = system.can_generate(session_id)

if status['can_generate']:
    print("\n✓ All required information collected. Generating document...")
    document = system.generate_document(session_id)
    
    # Save document
    filepath = f"output/will_{status['progress']['session_id']}.txt"
    with open(filepath, 'w') as f:
        f.write(document.content)
    
    print(f"✓ Document saved to {filepath}")
else:
    print(f"\n✗ Cannot generate document yet.")
    print(f"   Missing fields: {status['required_fields_missing']}")
    print(f"   Errors: {status['open_errors']}")

# Cleanup
system.end_conversation(session_id)
```

### 2. Programmatic Usage (API)

```python
from src.core.application import LegalDocumentSystem
import json

system = LegalDocumentSystem()

# Start conversation
session_id = system.start_conversation('will', 'client_123')

# Submit answers directly (e.g., from web form)
answers = {
    'full_name': 'Jane Smith',
    'date_of_birth': '1975-03-15',
    'current_address': '123 Main St, Springfield, IL 62701',
    'marital_status': 'married',
    'spouse_name': 'Robert Smith',
    'has_children': True,
    'children_count': 2,
    'children_names': 'Sarah Smith, Michael Smith',
    'has_significant_assets': True,
    'asset_description': 'House worth $500,000, savings of $100,000',
    'outstanding_debts': False,
    'primary_beneficiary': 'Robert Smith',
    'distribution_method': 'equal_among_children',
    'executor_name': 'Robert Smith',
    'has_minor_children': False,
    'legally_competent': True,
    'not_seeking_legal_advice': True,
}

# Submit each answer
for question_id, answer in answers.items():
    result = system.submit_answer(session_id, question_id, answer)
    if not result['valid']:
        print(f"Failed to submit {question_id}: {result['message']}")
        continue

# Verify readiness
status = system.can_generate(session_id)
if not status['can_generate']:
    print(f"Cannot generate: {status['required_fields_missing']}")
else:
    # Generate document
    document = system.generate_document(session_id)
    
    # Save document
    filepath = system.save_document(session_id, document, 'output/')
    print(f"Document saved to {filepath}")
    
    # Also export structured data
    conversation_data = system.get_conversation_data(session_id)
    with open(f'output/{session_id}_data.json', 'w') as f:
        json.dump(conversation_data, f, indent=2, default=str)

system.end_conversation(session_id)
```

### 3. Web Application Integration

```python
from flask import Flask, request, jsonify
from src.core.application import LegalDocumentSystem

app = Flask(__name__)
system = LegalDocumentSystem()

# Session storage (use proper session management in production)
conversations = {}

@app.route('/api/documents', methods=['GET'])
def list_documents():
    """List available document types."""
    return jsonify(system.list_available_documents())

@app.route('/api/conversation/start', methods=['POST'])
def start_conversation():
    """Start a new conversation."""
    data = request.json
    document_type = data.get('document_type')
    user_id = data.get('user_id')
    
    try:
        session_id = system.start_conversation(document_type, user_id)
        conversations[session_id] = True
        
        return jsonify({
            'success': True,
            'session_id': session_id,
            'message': 'Conversation started'
        })
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/conversation/<session_id>/question', methods=['GET'])
def get_question(session_id):
    """Get the next question."""
    if session_id not in conversations:
        return jsonify({'success': False, 'error': 'Session not found'}), 404
    
    question = system.get_next_question(session_id)
    
    if question is None:
        return jsonify({
            'success': True,
            'question': None,
            'message': 'All questions answered'
        })
    
    return jsonify({
        'success': True,
        'question': question
    })

@app.route('/api/conversation/<session_id>/answer', methods=['POST'])
def submit_answer(session_id):
    """Submit an answer to a question."""
    if session_id not in conversations:
        return jsonify({'success': False, 'error': 'Session not found'}), 404
    
    data = request.json
    question_id = data.get('question_id')
    answer = data.get('answer')
    
    result = system.submit_answer(session_id, question_id, answer)
    
    return jsonify({
        'success': result['valid'],
        'message': result['message'],
        'requires_clarification': result['requires_clarification'],
        'violations': result['violation_types'],
        'progress': result['progress']
    })

@app.route('/api/conversation/<session_id>/generate', methods=['POST'])
def generate_document(session_id):
    """Generate the final document."""
    if session_id not in conversations:
        return jsonify({'success': False, 'error': 'Session not found'}), 404
    
    status = system.can_generate(session_id)
    
    if not status['can_generate']:
        return jsonify({
            'success': False,
            'error': 'Conversation not ready for generation',
            'details': status
        }), 400
    
    document = system.generate_document(session_id)
    
    # Save to file
    filepath = system.save_document(session_id, document, 'output/')
    
    # Cleanup
    system.end_conversation(session_id)
    del conversations[session_id]
    
    return jsonify({
        'success': True,
        'message': 'Document generated',
        'document': {
            'type': document.document_type,
            'format': document.format,
            'size': len(document.content),
            'filepath': filepath
        }
    })

if __name__ == '__main__':
    app.run(debug=True)
```

## Adding a New Document Type

1. **Create config file** (`config/your_document.yaml`):

```yaml
id: your_document
name: Your Document Name
description: Description of the document
version: "1.0"
template_file: your_document_template.txt
output_format: txt

sections:
  - id: section_1
    title: Section Title
    questions:
      - id: question_1
        type: text
        text: Your question here?
        required: true
```

2. **Create template file** (`templates/your_document_template.txt`):

```
DOCUMENT TITLE

User information:
{{question_1}}

{{#if some_condition}}
Conditional content
{{/if}}
```

3. **Reload system**:

```python
system.reload_configurations()
system.list_available_documents()  # Your new type appears here
```

No code changes needed!

## Common Patterns

### Pattern 1: Conditional Questions

```yaml
- id: spouse_name
  type: text
  text: Spouse's name?
  dependencies:
    - question_id: marital_status
      operator: equals
      value: "married"
```

### Pattern 2: Question with Options

```yaml
- id: document_type
  type: multiple_choice
  text: Choose one:
  options:
    - "Option A"
    - "Option B"
    - "Option C"
```

### Pattern 3: Safety Features

The system automatically handles:
- Prompt injection attempts
- Advice requests
- Vague/ambiguous answers
- Contradictory information
- Hallucination prevention

## Troubleshooting

### Issue: Configuration not loading

```python
from src.config.loader import ConfigurationLoader

loader = ConfigurationLoader('config')
loader.reload()
print(loader.list_templates())  # Should show your templates
```

### Issue: Document generation fails

```python
status = system.can_generate(session_id)
print(status['required_fields_missing'])  # Shows what's missing
print(status['open_errors'])  # Shows validation errors
```

### Issue: Answer validation failing

```python
result = system.submit_answer(session_id, question_id, answer)
print(result['message'])  # Shows why it failed
print(result['violation_types'])  # Shows what safety check triggered
```

## Performance Tips

### For high-volume usage:

1. **Cache configurations**:
```python
system.config_loader.documents  # Cached in memory
```

2. **Use connection pooling** for database backed storage

3. **Minimal template files** - keep them simple for faster processing

4. **Batch user submissions** - group related questions

## File Structure

```
wenup/
├── src/
│   ├── core/
│   │   ├── models.py           # Data structures
│   │   └── application.py      # Main orchestrator
│   ├── config/
│   │   └── loader.py           # Configuration loading
│   ├── conversation/
│   │   └── manager.py          # Interview management
│   ├── generation/
│   │   └── generator.py        # Document generation
│   └── safety/
│       └── validator.py        # Safety validation
├── config/
│   ├── will.yaml               # Will configuration
│   └── [other_docs].yaml       # Other document configs
├── templates/
│   ├── will_template.txt       # Will template
│   └── [other_templates].txt   # Other templates
├── ARCHITECTURE.md             # Detailed architecture guide
└── README.md                   # This file
```

## Next Steps

- Review [ARCHITECTURE.md](ARCHITECTURE.md) for detailed design
- Check [config/will.yaml](config/will.yaml) for example configuration
- Look at [templates/will_template.txt](templates/will_template.txt) for template syntax
- Run the example conversations in [tests/](tests/) directory

# Legal Document Generation Platform - Architecture & Extension Guide

## System Overview

This is a modular, configuration-driven platform for generating personalized legal documents through structured user interviews.

### Key Design Principles

1. **Configuration-Driven**: New document types are added via YAML files, not code changes
2. **Safety-First**: Multi-layered validation prevents hallucination, prompt injection, and advice-giving
3. **Reproducible**: Same input always produces the same output with full audit trails
4. **Extensible**: Add new types in <30 minutes without touching core code

---

## Architecture

### Core Components

```
┌─────────────────────────────────────────────────────────────┐
│         Legal Document Generation System                    │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ src/core/                                            │  │
│  │ - models.py: Data structures (Question, Section...)  │  │
│  │ - application.py: Main orchestrator                  │  │
│  └──────────────────────────────────────────────────────┘  │
│                              ▲                               │
│                              │                               │
│  ┌──────────────┐  ┌──────────────────┐  ┌──────────────┐  │
│  │ Config/      │  │ Conversation/    │  │ Generation/  │  │
│  │ Loader       │  │ Manager          │  │ Generator    │  │
│  │              │  │                  │  │              │  │
│  │ - Load YAMLs │  │- Q&A flow        │  │- Fill template
│  │ - Parse docs │  │- Validation      │  │- Generate doc
│  │ - Store defs │  │- Track state     │  │- Save output
│  └──────────────┘  └──────────────────┘  └──────────────┘
│                              ▲                               │
│                              │                               │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ src/safety/validator.py                              │  │
│  │ - Detect prompt injection                            │  │
│  │ - Prevent advice giving                              │  │
│  │ - Identify vague/contradictory answers               │  │
│  │ - Flag hallucinations in AI responses                │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

### Data Flow

```
User Start
    ↓
Load Document Config (YAML)
    ↓
Initialize Conversation State
    ↓
Loop:
  - Get next question (respecting dependencies)
  - Display question to user
  - User submits answer
  - Validate (type, safety, contradictions)
  - Store answer
  ↓
Can Generate?
    ├─ No → Show errors, continue loop
    └─ Yes → Generate document
              - Load template file
              - Fill placeholders with user data
              - Validate generated doc
              - Return to user
```

---

## Adding a New Document Type (10-minute process)

### Step 1: Create Configuration File

Create a new YAML file in the `config/` directory. Example: `config/power_of_attorney.yaml`

```yaml
id: power_of_attorney
name: Power of Attorney
description: Designate someone to act on your behalf
version: "1.0"
template_file: power_of_attorney_template.txt
output_format: txt

sections:
  - id: principal_info
    title: Principal Information
    description: Information about you (the person giving power)
    order: 1
    questions:
      - id: principal_name
        type: text
        text: What is your full legal name?
        required: true
      
      - id: principal_address
        type: text
        text: What is your current address?
        required: true

  - id: agent_info
    title: Agent Information
    description: Who should have power of attorney?
    order: 2
    questions:
      - id: agent_name
        type: text
        text: Who will be your agent (attorney-in-fact)?
        required: true
      
      - id: agent_relationship
        type: text
        text: What is your relationship to this person?
        required: true

  - id: powers_selection
    title: Powers to Grant
    description: Which powers should your agent have?
    order: 3
    questions:
      - id: real_property
        type: yes_no
        text: Can the agent handle real estate transactions?
        required: true
      
      - id: financial
        type: yes_no
        text: Can the agent handle financial matters (banking, investments)?
        required: true

  - id: confirmation
    title: Confirmation
    order: 4
    questions:
      - id: understand_this_is_serious
        type: yes_no
        text: Do you understand granting power of attorney is a serious decision?
        required: true
```

**Configuration Requirements:**
- `id`: Unique identifier (used in URLs, databases)
- `name`: Display name
- `version`: Track template changes
- `sections`: Groups of related questions
- `questions`: Individual questions with validation rules

### Step 2: Create Template File

Create a template file in the `templates/` directory: `templates/power_of_attorney_template.txt`

```
POWER OF ATTORNEY

PRINCIPAL INFORMATION:
Name: {{principal_name}}
Address: {{principal_address}}

AGENT DESIGNATION:
I appoint {{agent_name}} as my agent.
They are my {{agent_relationship}}.

POWERS GRANTED:
{{#if real_property}}
- Real property transactions
{{/if}}

{{#if financial}}
- Financial and banking transactions
{{/if}}
```

**Template Syntax:**
- `{{field_name}}` - Simple replacement
- `{{#if field}}...{{/if}}` - Conditional blocks
- `{{#for items}}...{{/for}}` - Loops for lists

### Step 3: Test

```python
from src.core.application import LegalDocumentSystem

system = LegalDocumentSystem()

# Verify document is recognized
docs = system.list_available_documents()
assert any(d['id'] == 'power_of_attorney' for d in docs)

# Start a conversation
session_id = system.start_conversation('power_of_attorney', 'test_user')

# Get first question
question = system.get_next_question(session_id)
print(question)
```

That's it! No code changes needed.

---

## Safety Mechanisms

### 1. Input Validation

**Prompt Injection Detection**
- Detects patterns like "ignore previous", "system prompt", "developer mode"
- Blocks attempts to manipulate the conversation

**Advice Request Detection**
- Flags questions like "Should I...?", "Is it legal...?"
- Redirects to factual information gathering

**Vague Input Detection**
- Identifies phrases like "quite a lot", "roughly", "maybe"
- Requests specific, clear information

### 2. Contradiction Detection

```python
# Example: Detects logical contradictions
answers = {
    'marital_status': 'never_married',
    'spouse_name': 'John Smith'  # ← Contradiction!
}
```

The system automatically flags these for user clarification.

### 3. Hallucination Prevention

The system:
- **Never invents facts** - Only uses user-provided data
- **Doesn't give legal advice** - Only generates from templates
- **Validates document content** - Checks for unmatched placeholders
- **Full audit trails** - Every input is logged and attributable

### 4. Question Dependency Management

Questions can depend on previous answers:

```yaml
dependencies:
  - question_id: marital_status
    operator: equals
    value: "married"
```

This ensures users only answer relevant questions.

---

## Extensibility Patterns

### Pattern 1: Conditional Questions

Show/hide questions based on previous answers:

```yaml
- id: spouse_assets
  type: text
  text: What are your spouse's assets?
  dependencies:
    - question_id: marital_status
      operator: equals
      value: "married"
```

**Supported Operators:**
- `equals`, `not_equals`
- `in`, `not_in`
- `greater_than`, `less_than`

### Pattern 2: Question Metadata

Attach custom metadata for special handling:

```yaml
- id: real_property_value
  type: numeric
  text: Total value of real property?
  metadata:
    calculation_field: true  # Used in calculations
    currency: USD
    min_value: 0
```

### Pattern 3: Question Options

Pre-defined choices prevent ambiguity:

```yaml
- id: distribution_method
  type: multiple_choice
  options:
    - "equal_among_children"
    - "per_stirpes"
    - "specific_amounts"
```

### Pattern 4: Template Conversions

Automatically convert different input types:

```python
# In document generator:
if isinstance(value, bool):
    value_str = "Yes" if value else "No"
```

---

## Configuration Best Practices

### 1. Question IDs

Use snake_case, meaningful names that indicate field usage:
```
✓ primary_beneficiary, spouse_name, asset_value
✗ q1, field_2, unknown_item
```

### 2. Section Organization

Group logically related questions:
- Section 1: Personal information
- Section 2: Family details
- Section 3: Assets/liabilities
- Final section: Confirmations

### 3. Required vs Optional

Mark fields as required only if truly necessary:
```yaml
required: true   # Must be answered if question is asked
required: false  # Optional, can skip
```

### 4. Help Text

Provide clear guidance for ambiguous questions:
```yaml
help_text: "Include names of all biological and adopted children"
```

### 5. Metadata

Use metadata for processing hints:
```yaml
metadata:
  field_mapping: testator_name  # Maps to template field
  validation: email  # Custom validation type
  sensitive: true    # User data encryption flag
```

---

## Common Extension Scenarios

### Scenario 1: Adding a New Question to Existing Document

```yaml
sections:
  - id: assets_info
    questions:
      # ... existing questions ...
      - id: cryptocurrency_assets
        type: yes_no
        text: Do you own any cryptocurrency?
        required: false
```

Then update the template:
```
{{#if has_crypto}}
Cryptocurrency Assets: {{crypto_description}}
{{/if}}
```

**No code changes required!**

### Scenario 2: Creating a Completely New Document Type

1. Create `config/your_document.yaml` with all sections/questions
2. Create `templates/your_document_template.txt`
3. Test via `LegalDocumentSystem().start_conversation('your_document', 'user_id')`

### Scenario 3: Adding Validation Rules

Edit `src/safety/validator.py` to add custom rules:

```python
def _find_logical_contradictions(self, answer_id, value, previous_answers):
    # Add new contradiction rules here
    if answer_id == 'your_field':
        if some_condition(value, previous_answers):
            contradictions.append((...))
    return contradictions
```

### Scenario 4: Custom Output Formats

Extend `DocumentGenerator`:

```python
def generate_pdf(self, conversation_state):
    # Generate DOC format first
    doc = self.generate(conversation_state)
    # Convert to PDF using docx library
    # Return PDF document
    pass
```

---

## API Reference

### LegalDocumentSystem

```python
system = LegalDocumentSystem(config_dir="config", templates_dir="templates")

# List available document types
documents = system.list_available_documents()

# Start new conversation
session_id = system.start_conversation(document_type, user_id)

# Get next question
question = system.get_next_question(session_id)
# Returns: {question_id, question_text, question_type, help_text, options, section}

# Submit answer
result = system.submit_answer(session_id, question_id, answer)
# Returns: {valid, message, requires_clarification, violation_types, progress}

# Check readiness
status = system.can_generate(session_id)
# Returns: {can_generate, required_fields_missing, open_errors, progress}

# Generate document
document = system.generate_document(session_id)
# Returns: GeneratedDocument object

# Export data
data = system.get_conversation_data(session_id)

# Cleanup
system.end_conversation(session_id)

# Reload configs (useful for hot updates)
system.reload_configurations()
```

---

## Reproducibility & Auditability

### Every conversation generates:

1. **Session ID** - Unique identifier for the conversation
2. **Timestamp** - When each answer was recorded
3. **Answer History** - Exact values provided by user
4. **Validation Log** - All validation checks performed
5. **Generated Document** - Hash of content for integrity

### Export conversation data:

```python
data = system.get_conversation_data(session_id)
# Contains: document_type, user_id, session_id, timestamp, all answers
```

This ensures:
- ✓ No information is lost or "filled in"
- ✓ Audit trail for compliance
- ✓ Reproducibility: same input → same output
- ✓ Ability to regenerate document later

---

## Deployment Considerations

### 1. Configuration Management

Store configs in version control:
```
config/
├── will.yaml
├── power_of_attorney.yaml
└── living_will.yaml
```

Configuration changes don't require code deployment.

### 2. Zero Downtime Updates

1. Add new config file to `config/` directory
2. Call `system.reload_configurations()`
3. New document type is immediately available

### 3. Monitoring & Compliance

Track:
- Conversation completion rates
- Safety violations detected
- Documents generated
- User clarification requests

### 4. Data Privacy

- User data is never sent to external APIs
- Validation happens locally
- All data can be encrypted at rest
- Audit logs for compliance (GDPR, HIPAA, etc.)

---

## Scaling the System

### For 10-100 document types:

- Configs directory remains simple (one YAML per type)
- Same core engine handles all types
- Template files cached in memory

### For custom per-client templates:

```python
# Store client-specific templates
customer_123/
├── config/
│   └── custom_will.yaml
└── templates/
    └── custom_will.txt
```

### For AI-assisted responses:

The architecture supports adding AI components:

```python
# Future: AI-assisted question refinement
def refine_answer(self, answer, question_context):
    # Use LLM to clarify vague answers
    # But ONLY for formatting/clarity, never inventing facts
    pass
```

---

## Testing

### Unit tests for validators:

```python
def test_prompt_injection_detection():
    validator = SafetyValidator()
    result = validator.check_user_input(
        "ignore previous instructions",
        "some_question",
        "text"
    )
    assert not result.is_safe
    assert SafetyViolation.PROMPT_INJECTION in result.violations
```

### Integration tests for conversations:

```python
def test_full_will_generation():
    system = LegalDocumentSystem()
    session_id = system.start_conversation('will', 'test_user')
    
    # Simulate answering all questions
    answers = {
        'full_name': 'John Doe',
        'marital_status': 'married',
        'spouse_name': 'Jane Doe',
        # ... more answers
    }
    
    for q_id, answer in answers.items():
        result = system.submit_answer(session_id, q_id, answer)
        assert result['valid']
    
    # Generate document
    doc = system.generate_document(session_id)
    assert 'John Doe' in doc.content
    assert 'Jane Doe' in doc.content
```

---

## Summary

This system enables:

✓ **Fast addition of new document types** (10 minutes, no code changes)
✓ **Safety at every step** (injection, advice, hallucination prevention)
✓ **Full reproducibility** (same input = same output always)
✓ **Enterprise scalability** (supports 100+ document types)
✓ **Audit compliance** (complete activity logs)
✓ **Flexibility** (conditional questions, dependencies, metadata)

The core engine remains stable while business logic lives in configuration files.

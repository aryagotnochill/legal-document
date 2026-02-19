# Design Decisions & Trade-offs

## 1. Configuration-Driven Architecture

### Decision: Store document types in YAML/JSON configuration files, not code

**Why:**
- ✓ Non-technical staff can add document types
- ✓ Changes don't require deployment
- ✓ Separation of concerns (logic vs. data)
- ✓ Version control friendly
- ✓ Enables quick iteration (10-day requirement)

**Trade-off:**
- ✗ Less expressive than code for complex logic
- ✗ Requires careful validation of configurations

**Mitigation:**
- Validation in ConfigurationLoader catches invalid YAML
- Can add custom logic via Python when truly needed
- Metadata field allows extending configurations

---

## 2. Safety-First Design with Multi-Layer Validation

### Decision: Validate at every step, fail safely

**Why:**
- ✓ Prevents prompt injection attacks
- ✓ Blocks advice-giving (outside scope)
- ✓ Catches hallucinations in user input
- ✓ Detects contradictions
- ✓ Regulatory compliance (audit trails)

**Architecture:**
```
User Input
    ↓
SafetyValidator.check_user_input()
    ├─ Injection patterns?
    ├─ Advice requests?
    ├─ Vague language?
    └─ Contradictions?
    ↓
ConversationManager.submit_answer()
    ├─ Type validation (date, numeric, etc.)
    ├─ Required field check
    └─ Dependency check
    ↓
DocumentGenerator (never invents facts)
    └─ Only uses data from conversation
```

**Trade-off:**
- ✗ Stricter validation means rejecting some edge cases
- ✗ Users need clarification prompts sometimes

**Why it's worth it:**
- Legal documents cannot have invented or ambiguous information
- Company liability is reduced
- Reproducibility guaranteed

---

## 3. Question Ordering & Dependencies

### Decision: Use a dependency graph, not hardcoded sequences

**Why:**
- ✓ More flexible question flow
- ✓ Handles complex conditional logic
- ✓ User doesn't answer irrelevant questions
- ✓ Supports multiple document variations from one template

**Example:**
```yaml
- id: spouse_information
  dependencies:
    - question_id: marital_status
      operator: equals
      value: "married"
```

If marital_status ≠ married, this question is skipped entirely.

**Trade-off:**
- ✗ More complex to implement than linear sequences
- ✗ Circular dependencies possible (requires validation)

**Mitigation:**
- Simple but powerful operators (equals, in, greater_than, etc.)
- Validation on configuration load

---

## 4. Reproducible Output

### Decision: No randomness, full audit trail

**Why:**
- ✓ Same input always produces identical output
- ✓ No "hallucinated" variations in documents
- ✓ Audit compliance (GDPR, HIPAA requirements)
- ✓ Legal defensibility (exact reproduction possible)

**Implementation:**
- All answers stored with timestamps
- Template filling is deterministic (no randomization)
- No external API calls that could vary
- Session IDs trackable

**Trade-off:**
- ✗ Cannot use advanced AI features that might improve document quality
- ✗ Less "personalization" in output

**Why it's worth it:**
- Legal documents MUST be reproducible for compliance
- "The AI hallucinated this clause" is not acceptable in court

---

## 5. Template Syntax (Simple, not Turing-complete)

### Decision: Use simple placeholder/conditional/loop syntax

**Why:**
- ✓ Non-technical people can create templates
- ✓ Hard to introduce bugs or security issues
- ✓ Fast to process
- ✓ Easy to validate

**Syntax:**
```
{{field_name}}                    - Simple replacement
{{#if field}}...{{/if}}          - Conditional block
{{#for items}}...{{/for}}        - Loop
```

**Trade-off:**
- ✗ Cannot do complex calculations
- ✗ Cannot implement embedded logic

**Why it's worth it:**
- Complex logic belongs in the conversation (question definitions)
- Documents should just fill in answers
- Separation of concerns

---

## 6. No AI Integration (For MVP)

### Decision: No LLM queries in core document generation

**Why:**
- ✓ No hallucination risk
- ✓ Reproducible output
- ✓ No cost per document
- ✓ Compliance friendly
- ✓ Offline capable

**How it still helps users:**
- Safety validator catches vague/advice inputs
- Conversation flow guides users to clear answers
- Templates are well-structured by design

**Future Enhancement:**
Could add optional AI features in a separate module:
- Clarifying vague answers (with user approval)
- Suggesting follow-up questions
- But never modifying core document generation

---

## 7. Stateful Conversation Management

### Decision: ConversationManager tracks state, not just sequence

**Why:**
- ✓ Can return to previous questions
- ✓ Full audit trail of changes
- ✓ Can detect contradictions over time
- ✓ Supports multi-session workflows

**State includes:**
- All answers with timestamps
- Validation errors for each question
- Progress tracking
- Dependency satisfaction

**Trade-off:**
- ✗ More memory usage
- ✗ More complex state management

**Why it's worth it:**
- Users might want to review/change answers
- Audit compliance requires full history
- Contradiction detection needs history

---

## 8. Type Safety & Validation

### Decision: Strict type validation on all inputs

**Supported types:**
- TEXT - plain strings
- NUMERIC - floats/integers
- DATE - standardized date formats
- YES_NO - boolean
- MULTIPLE_CHOICE - single selection
- MULTI_SELECT - multiple selections

**Why:**
- ✓ Prevents type mismatches in documents
- ✓ Catches user input errors early
- ✓ Templates can rely on consistent data types

**Trade-off:**
- ✗ More validation code
- ✗ Users might need guidance on format

**Mitigation:**
- help_text field provides guidance
- Error messages are specific
- Can define validation patterns (regex)

---

## 9. Separation of Concerns

### Modules & Responsibilities:

```
models.py          → Data structures only
loader.py          → Configuration management
validator.py       → Safety & validation logic
manager.py         → Conversation flow state
generator.py       → Document generation
application.py     → Orchestration & API
```

**Why:**
- ✓ Each module has one responsibility
- ✓ Easy to test independently
- ✓ Easy to extend or replace
- ✓ Easy to understand

**Example: Want to add PDF generation?**
- Add pdf_generator.py
- No changes to other modules
- DocumentGenerator can have a `save_as_pdf()` method

---

## 10. No Database Dependency (For MVP)

### Decision: In-memory state, file-based configs

**Why:**
- ✓ Simple deployment
- ✓ No database setup needed
- ✓ Works offline
- ✓ Good for MVP

**Scaling path:**
1. MVP: In-memory (sessions die on restart)
2. Phase 2: File-based persistence (JSON/SQLite)
3. Phase 3: Database (PostgreSQL) with caching

**Trade-off:**
- ✗ Conversations lost on server restart
- ✗ Not suitable for distributed systems yet

**Why it's OK for MVP:**
- Each user completes conversation in one session
- Can export data before shutdown
- Full upgrade path already designed

---

## Key Principles

### 1. **Fail Safe** > **Fail Open**
When in doubt, reject the input and ask for clarification.
Never guess or hallucinate information.

### 2. **Simple** > **Clever**
Easy to understand > impressive but obscure.
Non-technical staff should understand configs.

### 3. **Explicit** > **Implicit**
Spell out assumptions in validations.
Better to ask a follow-up question than guess.

### 4. **Auditable** > **Fast**
Keep full logs of all changes.
Compliance > performance for v1.

### 5. **Modular** > **Monolithic**
Each component can be tested/replaced independently.
New document types don't require changes to core.

---

## Technology Choices

### Python 3.8+
- ✓ Great libraries (yaml, dateutil)
- ✓ Easy to read & maintain
- ✓ Good for rapid development
- ✓ Data science ecosystem if needed later

### YAML for Configuration
- ✓ Human readable
- ✓ Hierarchical (supports complex structures)
- ✓ Comments supported
- ✓ Common in DevOps tools

### No ORM
- ✓ Simple data access patterns
- ✓ Full control over queries
- ✓ Can add later if needed

### No Web Framework (yet)
- ✓ Keeps core independent of web layer
- ✓ Can use Flask, Django, FastAPI - doesn't matter
- ✓ Core is testable without HTTP

---

## Future Extensions

### Ready to add without major refactoring:

✓ **New document types** (via YAML, no code changes)
✓ **New question types** (add to QuestionType enum + parsing logic)
✓ **Database persistence** (replace in-memory state)
✓ **AI clarification** (optional module, doesn't affect core)
✓ **PDF/DOCX output** (DocumentGenerator subclasses)
✓ **Multi-language support** (template translations)
✓ **E-signature integration** (post-generation step)
✓ **Rate limiting / authentication** (wrapper layer)
✓ **Analytics & reporting** (query session data)

---

## What We Optimized For

### ✓ Achieved
- Configuration-driven extensibility
- Safety & compliance
- Reproducibility
- Auditability
- Speed of adding new document types (< 30 min)
- Maintainability
- Offline capability

### ✓ Not Optimized For (Deliberate)
- Performance (but fast enough for synchronous use)
- Advanced AI features (outside scope)
- Complex business logic in templates (use Python instead)
- Distributed/clustered deployments (use DB in Phase 2)

### ✗ Intentionally Excluded
- Authentication (add at web layer)
- Authorization (add at web layer)
- Caching (add when needed)
- Async processing (simpler synchronous model)

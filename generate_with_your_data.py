"""
Generate document with YOUR actual data, not default data
"""
from src.core.application import LegalDocumentSystem

system = LegalDocumentSystem()

print("="*60)
print("DOCUMENT GENERATION WITH YOUR DATA")
print("="*60)

# Start conversation
print("\nChoose document type: 'will' or 'power_of_attorney'")
doc_type = input("Enter choice (will): ").strip() or "will"

user_id = input("Enter your user ID: ").strip() or "user_" + doc_type
session_id = system.start_conversation(doc_type, user_id)
print(f"\n✓ Conversation started (Session: {session_id[:8]}...)")

# Interview loop - collect YOUR data
question_count = 0
while True:
    question = system.get_next_question(session_id)
    
    if question is None:
        print("\n✓ All questions answered!")
        break
    
    question_count += 1
    
    # Display question
    print(f"\n[{question['section']}] {question['question_text']}")
    if question['help_text']:
        print(f"  Hint: {question['help_text']}")
    if question['options']:
        print(f"  Options: {', '.join(question['options'][:3])}")
        if len(question['options']) > 3:
            print(f"          and {len(question['options']) - 3} more...")
    if not question['required']:
        print("  (Optional - press Enter to skip)")
    
    # Get YOUR answer
    answer = input(f"\nYour answer: ").strip()
    
    if not answer and not question['required']:
        print("  Skipped.")
        continue
    
    if not answer:
        print("  Answer required.")
        continue
    
    # Submit YOUR answer
    result = system.submit_answer(session_id, question['question_id'], answer)
    
    if result['valid']:
        progress = result['progress']['progress_percent']
        print(f"  ✓ Recorded. Progress: {progress}%")
    else:
        print(f"  ✗ {result['message']}")
        if result['requires_clarification']:
            print("  Please try again with a clearer answer.")

# Check if ready to generate
status = system.can_generate(session_id)
print(f"\n\nReady to generate: {'✓ Yes' if status['can_generate'] else '✗ No'}")

if status['can_generate']:
    print("\nGenerating document with YOUR data...")
    document = system.generate_document(session_id)
    
    print(f"\n✓ Document generated!")
    print(f"  Type: {document.document_type}")
    print(f"  Format: {document.format}")
    print(f"  Size: {len(document.content)} characters")
    
    # Show YOUR data in the document
    print(f"\nDocument preview (first 500 characters):")
    print("-" * 60)
    print(document.content[:500] + "...")
    print("-" * 60)
    
    # Save YOUR document
    try:
        filepath = f"output/{doc_type}_{user_id}.txt"
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(document.content)
        print(f"\n✓ Document saved to: {filepath}")
        print(f"  Check the file - your data should be there!")
    except Exception as e:
        print(f"\n✗ Could not save: {e}")
else:
    print(f"\nMissing required fields: {status['required_fields_missing']}")

system.end_conversation(session_id)

"""
Web application for legal document generation
Flask-based server with API endpoints
"""

from flask import Flask, render_template, request, jsonify, send_file, session
from flask_cors import CORS
import uuid
import json
from datetime import datetime
from pathlib import Path

from src.core.application import LegalDocumentSystem

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'
CORS(app)

# Initialize system
system = LegalDocumentSystem()

# Store active sessions in memory (in production, use database)
sessions_data = {}


@app.route('/')
def index():
    """Serve the main page."""
    return render_template('index.html')


@app.route('/api/documents', methods=['GET'])
def list_documents():
    """Get available document types."""
    try:
        documents = system.list_available_documents()
        return jsonify({
            'success': True,
            'documents': documents,
            'count': len(documents)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/session/start', methods=['POST'])
def start_session():
    """Start a new conversation session."""
    try:
        data = request.get_json()
        doc_type = data.get('document_type', 'will')
        user_id = data.get('user_id', 'user_' + str(uuid.uuid4())[:8])
        
        # Start conversation
        session_id = system.start_conversation(doc_type, user_id)
        
        # Store session data
        sessions_data[session_id] = {
            'doc_type': doc_type,
            'user_id': user_id,
            'started_at': datetime.now().isoformat(),
            'answers': {}
        }
        
        return jsonify({
            'success': True,
            'session_id': session_id,
            'user_id': user_id,
            'document_type': doc_type
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/session/<session_id>/question', methods=['GET'])
def get_question(session_id):
    """Get next question for a session."""
    try:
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
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/session/<session_id>/answer', methods=['POST'])
def submit_answer(session_id):
    """Submit an answer to a question."""
    try:
        data = request.get_json()
        question_id = data.get('question_id')
        answer = data.get('answer')
        
        # Submit answer
        result = system.submit_answer(session_id, question_id, answer)
        
        # Store in session data
        if session_id in sessions_data:
            sessions_data[session_id]['answers'][question_id] = answer
        
        return jsonify({
            'success': result['valid'],
            'valid': result['valid'],
            'message': result.get('message', ''),
            'progress': result.get('progress', {}),
            'violations': result.get('violation_types', [])
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/session/<session_id>/status', methods=['GET'])
def session_status(session_id):
    """Get session status and readiness to generate."""
    try:
        status = system.can_generate(session_id)
        
        return jsonify({
            'success': True,
            'can_generate': status['can_generate'],
            'required_fields_missing': status.get('required_fields_missing', []),
            'progress_info': system.get_conversation_data(session_id).get('progress', {})
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/session/<session_id>/generate', methods=['POST'])
def generate_document(session_id):
    """Generate a document from conversation."""
    try:
        status = system.can_generate(session_id)
        
        if not status['can_generate']:
            return jsonify({
                'success': False,
                'error': 'Conversation not complete',
                'missing': status['required_fields_missing']
            }), 400
        
        # Generate document
        document = system.generate_document(session_id)
        
        # Save document
        output_path = Path('output')
        output_path.mkdir(exist_ok=True)
        
        user_id = sessions_data.get(session_id, {}).get('user_id', 'document')
        doc_type = sessions_data.get(session_id, {}).get('doc_type', 'will')
        filename = f"{doc_type}_{user_id}.txt"
        filepath = output_path / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(document.content)
        
        return jsonify({
            'success': True,
            'message': 'Document generated successfully',
            'document': {
                'type': document.document_type,
                'format': document.format,
                'size': len(document.content),
                'filename': filename,
                'preview': document.content[:500] + '...'
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/session/<session_id>/generate-pdf', methods=['POST'])
def generate_document_pdf(session_id):
    """Generate a PDF document from conversation."""
    try:
        status = system.can_generate(session_id)
        
        if not status['can_generate']:
            return jsonify({
                'success': False,
                'error': 'Conversation not complete',
                'missing': status['required_fields_missing']
            }), 400
        
        # Generate PDF document
        pdf_path = system.generate_document_pdf(session_id, 'output')
        
        if not pdf_path:
            return jsonify({
                'success': False,
                'error': 'Failed to generate PDF'
            }), 500
        
        user_id = sessions_data.get(session_id, {}).get('user_id', 'document')
        doc_type = sessions_data.get(session_id, {}).get('doc_type', 'will')
        pdf_filename = f"{doc_type}_{user_id}.pdf"
        
        return jsonify({
            'success': True,
            'message': 'PDF generated successfully',
            'document': {
                'type': doc_type,
                'format': 'PDF',
                'filename': pdf_filename,
                'path': pdf_path
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/session/<session_id>/download-pdf', methods=['GET'])
def download_document_pdf(session_id):
    """Download generated PDF document."""
    try:
        if session_id not in sessions_data:
            return jsonify({'error': 'Session not found'}), 404
        
        user_id = sessions_data[session_id]['user_id']
        doc_type = sessions_data[session_id]['doc_type']
        pdf_filename = f"{doc_type}_{user_id}.pdf"
        pdf_path = Path('output') / pdf_filename
        
        if not pdf_path.exists():
            return jsonify({'error': 'PDF not found. Generate first.'}), 404
        
        return send_file(
            pdf_path,
            as_attachment=True,
            download_name=pdf_filename,
            mimetype='application/pdf'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500



    """Download generated document."""
    try:
        if session_id not in sessions_data:
            return jsonify({'error': 'Session not found'}), 404
        
        user_id = sessions_data[session_id]['user_id']
        doc_type = sessions_data[session_id]['doc_type']
        filename = f"{doc_type}_{user_id}.txt"
        filepath = Path('output') / filename
        
        if not filepath.exists():
            return jsonify({'error': 'Document not found. Generate first.'}), 404
        
        return send_file(
            filepath,
            as_attachment=True,
            download_name=filename,
            mimetype='text/plain'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/session/<session_id>/end', methods=['POST'])
def end_session(session_id):
    """End a session."""
    try:
        system.end_conversation(session_id)
        
        if session_id in sessions_data:
            del sessions_data[session_id]
        
        return jsonify({'success': True, 'message': 'Session ended'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'active_sessions': len(sessions_data),
        'timestamp': datetime.now().isoformat()
    })


if __name__ == '__main__':
    print("="*60)
    print("Legal Document Generation Web Server")
    print("="*60)
    print("\n✓ Starting server on http://localhost:5000")
    print("✓ Open browser and navigate to http://localhost:5000")
    print("\nPress Ctrl+C to stop the server\n")
    
    app.run(debug=True, port=5000)

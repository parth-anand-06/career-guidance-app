import os
import json
import google.generativeai as genai
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import requests

# --- App Configuration ---
app = Flask(__name__)
app.secret_key = 'your_super_secret_key' # Change this in production!

print(f"Attempting to use API Key: {os.getenv('GOOGLE_API_KEY')}")
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

db_user = 'root'
db_password = 'd3code' 
db_host = 'localhost'
db_name = 'career_guidance_db'

app.config['SQLALCHEMY_DATABASE_URI'] = f'mysql+pymysql://{db_user}:{db_password}@{db_host}/{db_name}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class User(db.Model):
    __tablename__ = 'users'
    user_id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)

class QuizResponse(db.Model):
    __tablename__ = 'quiz_responses'
    response_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    quiz_results_json = db.Column(db.Text)
    completed_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)

class ChatHistory(db.Model):
    __tablename__ = 'chat_history'
    message_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    sender = db.Column(db.Enum('user', 'bot'), nullable=False)
    message_text = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.TIMESTAMP, default=datetime.utcnow)

class Counselor(db.Model):
    __tablename__ = 'counselors'
    counselor_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    specialization = db.Column(db.String(100))
    contact_info = db.Column(db.String(100))
    bio = db.Column(db.Text)

# --- NEW: Helper Functions for New Quiz Logic ---
def analyze_quiz_results(answers):
    """Analyzes the 10-question quiz to recommend a stream."""
    scores = {'Science (PCM)': 0, 'Science (PCB)': 0, 'Commerce': 0, 'Arts/Humanities': 0}
    mapping = {
        'q1': {'Mathematics': ['Science (PCM)', 'Commerce'], 'Science': ['Science (PCM)', 'Science (PCB)'], 'Social Studies': ['Arts/Humanities'], 'Languages': ['Arts/Humanities'], 'Computers': ['Science (PCM)']},
        'q2': {'Solving puzzles': ['Science (PCM)'], 'Experiments': ['Science (PCM)', 'Science (PCB)'], 'Reading': ['Arts/Humanities'], 'Creative': ['Arts/Humanities'], 'Practical': ['Commerce', 'Science (PCM)']},
        'q3': {'Building model': ['Science (PCM)'], 'Science experiment': ['Science (PCM)', 'Science (PCB)'], 'Debating': ['Arts/Humanities'], 'Art': ['Arts/Humanities'], 'Creating app': ['Science (PCM)', 'Commerce']},
        'q4': {'Engineer': ['Science (PCM)'], 'Doctor': ['Science (PCB)'], 'Lawyer': ['Arts/Humanities'], 'Journalist': ['Arts/Humanities'], 'Entrepreneur': ['Commerce', 'Science (PCM)']},
        'q5': {'Logical': ['Science (PCM)', 'Commerce'], 'Observing': ['Science (PCB)'], 'Understanding society': ['Arts/Humanities'], 'Creativity': ['Arts/Humanities'], 'Organizing': ['Commerce']},
        'q6': {'Tech office': ['Science (PCM)'], 'Hospital/Lab': ['Science (PCB)'], 'Govt office': ['Arts/Humanities'], 'Studio': ['Arts/Humanities'], 'Startup': ['Commerce', 'Science (PCM)']},
        'q7': {'Math equations': ['Science (PCM)'], 'Reading science': ['Science (PCM)', 'Science (PCB)'], 'Discussing affairs': ['Arts/Humanities'], 'Writing/Designing': ['Arts/Humanities'], 'Managing project': ['Commerce']},
        'q8': {'Mathematics exam': ['Science (PCM)', 'Commerce'], 'Science exam': ['Science (PCM)', 'Science (PCB)'], 'Social Studies exam': ['Arts/Humanities'], 'Art competition': ['Arts/Humanities'], 'Practical test': ['Science (PCM)', 'Commerce']},
        'q9': {'Finding solutions': ['Science (PCM)'], 'Helping people': ['Science (PCB)'], 'Making changes': ['Arts/Humanities'], 'Expressing ideas': ['Arts/Humanities'], 'Building something': ['Commerce', 'Science (PCM)']},
        'q10': {'Engineering': ['Science (PCM)'], 'Medicine': ['Science (PCB)'], 'Political Science': ['Arts/Humanities'], 'Journalism': ['Arts/Humanities'], 'Business': ['Commerce']}
    }
    for question, answer in answers.items():
        if question in mapping and answer in mapping[question]:
            for stream in mapping[question][answer]:
                scores[stream] += 1
    recommended_stream = max(scores, key=scores.get)
    return recommended_stream

# --- REVISED Helper Function for College API ---
def fetch_local_colleges(stream, location):
    """
    Uses Google Search to find local government and private colleges.
    """
    govt_colleges = []
    private_colleges = []

    try:
        # Map stream to a more specific search term for better results
        query_map = {
            'Science (PCM)': 'Engineering',
            'Science (PCB)': 'Medical',
            'Commerce': 'Commerce',
            'Arts/Humanities': 'Arts'
        }
        search_term = query_map.get(stream, 'college') # Default to 'college'

        # --- Search for Government Colleges ---
        govt_query = f"top government {search_term} colleges near {location}"
        # This is a placeholder for a real search API call.
        # In a real application, you would use a library like `googlesearch-python`
        # or an official Google Search API.
        # For this example, we will simulate results.
        # SIMULATED GOOGLE SEARCH API CALL for Government Colleges
        # response_govt = requests.get(f"https://api.googlesearch.com?q={govt_query}")
        # For now, let's use a placeholder list:
        govt_results = [
            f"Government {search_term.capitalize()} College, {location}",
            f"City Central Institute of Technology ({location})",
            f"State University of Arts and Science, {location}"
        ]
        govt_colleges = [f"{i+1}. {name}" for i, name in enumerate(govt_results[:3])]

        # --- Search for Private Colleges ---
        private_query = f"top private {search_term} colleges near {location}"
        # SIMULATED GOOGLE SEARCH API CALL for Private Colleges
        # response_private = requests.get(f"https://api.googlesearch.com?q={private_query}")
        # Placeholder list:
        private_results = [
            f"National Institute of Business and Technology, {location}",
            f"Prestige {search_term.capitalize()} Institute, {location}",
            f"Global University, {location} Campus"
        ]
        private_colleges = [f"{i+1}. {name}" for i, name in enumerate(private_results[:3])]

    except Exception as e:
        print(f"Error fetching local colleges: {e}")
        return "Could not find government colleges.", "Could not find private colleges."

    if not govt_colleges:
        govt_colleges = ["No specific government colleges found in the search."]
    if not private_colleges:
        private_colleges = ["No specific private colleges found in the search."]
        
    return "\n".join(govt_colleges), "\n".join(private_colleges)
# --- UPDATED: Helper Function for AI API Call ---
def get_ai_response(user_message, quiz_results=None, chat_history=None):
    """
    Calls the Gemini API to get a real AI response, using the NEW quiz results.
    """
    try:
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        system_prompt = "You are 'CareerBot', a friendly and professional career guidance counselor for students in India. Your goal is to provide helpful, encouraging, and accurate advice on courses, colleges, and career paths. **Always use Markdown for formatting (headings, bold, lists).**"
        
        # UPDATED: Use the new quiz result format for better personalization
        if quiz_results and 'recommended_stream' in quiz_results:
            recommended_stream = quiz_results.get('recommended_stream', 'not specified')
            system_prompt += (
                f"\nThe student's quiz results suggest a strong inclination towards the **'{recommended_stream}'** stream. "
                "Tailor your advice based on this recommendation."
            )

        full_prompt = []
        if chat_history:
            for item in chat_history:
                role = "user" if item.sender == 'user' else "model"
                full_prompt.append({'role': role, 'parts': [item.message_text]})

        final_user_message = user_message
        if not chat_history:
            final_user_message = f"{system_prompt}\n\n---\n\n{user_message}"

        full_prompt.append({'role': 'user', 'parts': [final_user_message]})
        
        response = model.generate_content(full_prompt)
        
        if response.parts:
            return response.text
        elif response.prompt_feedback.block_reason:
            return f"I'm sorry, my response was blocked. Please ask something else."
        else:
            return "I'm sorry, I couldn't generate a response. Please try again."

    except Exception as e:
        print(f"Error calling Gemini API: {e}")
        return "Sorry, I'm having trouble connecting to my brain right now. Please try again in a moment."

# --- Routes ---
@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    user = User.query.get(user_id)
    
    quiz_taken = QuizResponse.query.filter_by(user_id=user_id).first()
    if not quiz_taken:
        return redirect(url_for('quiz'))
        
    return render_template('chat.html', user_name=user.full_name)

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        full_name = request.form['full_name']
        email = request.form['email']
        password = request.form['password']
        user_exists = User.query.filter_by(email=email).first()
        if user_exists:
            return "Error: Email already registered."
        hashed_password = generate_password_hash(password)
        new_user = User(full_name=full_name, email=email, password_hash=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.user_id
            return redirect(url_for('home'))
        else:
            return "Error: Invalid credentials."
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

# --- REPLACED: The /quiz route is now completely new ---
# --- REPLACED: The /quiz route now uses the API for the initial prompt ---

# --- REPLACED: The /quiz route now handles location and two college lists ---

@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    if QuizResponse.query.filter_by(user_id=user_id).first():
        return redirect(url_for('home'))

    if request.method == 'POST':
        # 1. Collect quiz answers AND the new location
        answers = {f'q{i}': request.form.get(f'q{i}') for i in range(1, 11)}
        location = request.form.get('location') # Get location from the form
        
        # 2. Analyze results and fetch local colleges
        recommended_stream = analyze_quiz_results(answers)
        govt_list, private_list = fetch_local_colleges(recommended_stream, location)
        
        # 3. Store results for future context
        results_to_store = {
            "answers": answers,
            "location": location,
            "recommended_stream": recommended_stream
        }
        new_response = QuizResponse(user_id=user_id, quiz_results_json=json.dumps(results_to_store))
        db.session.add(new_response)
        
        # 4. Create a more detailed prompt for the Gemini API
        initial_prompt_to_ai = (
            f"A new student from '{location}' has just completed their career quiz. "
            f"Based on their answers, their recommended stream is '{recommended_stream}'.\n\n"
            f"Here are some suggested GOVERNMENT colleges near them:\n{govt_list}\n\n"
            f"Here are some suggested PRIVATE colleges near them:\n{private_list}\n\n"
            # ADD THIS INSTRUCTION:
            f"Please generate a warm, welcoming, and encouraging initial message for this student. "
            f"**Use Markdown for formatting, including headings for the college lists (e.g., ### Government Colleges) and bold text.** "
            f"In your response, you MUST mention their recommended stream and include the two separate lists of colleges. "
            f"Conclude by inviting them to ask more questions."
        )
        
        # 5. Call the Gemini API to generate the very first message
        initial_bot_message = get_ai_response(initial_prompt_to_ai, quiz_results=results_to_store, chat_history=None)
        
        # 6. Save the AI-generated message to the chat history and commit
        initial_chat = ChatHistory(user_id=user_id, sender='bot', message_text=initial_bot_message)
        db.session.add(initial_chat)
        db.session.commit()
        
        return redirect(url_for('home'))
        
    return render_template('quiz.html')
@app.route('/counselors')
def counselors():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    all_counselors = Counselor.query.all()
    return render_template('counselors.html', counselors=all_counselors)

@app.route('/api/clear-history', methods=['POST'])
def clear_history():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    user_id = session['user_id']
    ChatHistory.query.filter_by(user_id=user_id).delete()
    db.session.commit()
    return jsonify({'success': 'Chat history cleared successfully.'})

@app.route('/reset-account', methods=['POST'])
def reset_account():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    ChatHistory.query.filter_by(user_id=user_id).delete()
    QuizResponse.query.filter_by(user_id=user_id).delete()
    db.session.commit()
    return redirect(url_for('home'))

@app.route('/api/chat', methods=['POST'])
def chat():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    user_id = session['user_id']
    user_message = request.json['message']
    
    user_chat = ChatHistory(user_id=user_id, sender='user', message_text=user_message)
    db.session.add(user_chat)
    db.session.commit()

    quiz_results_obj = QuizResponse.query.filter_by(user_id=user_id).first()
    quiz_results = json.loads(quiz_results_obj.quiz_results_json) if quiz_results_obj else None
    
    recent_history = ChatHistory.query.filter_by(user_id=user_id).order_by(ChatHistory.timestamp.desc()).limit(10).all()
    recent_history.reverse()

    bot_message = get_ai_response(user_message, quiz_results, recent_history)
    
    bot_chat = ChatHistory(user_id=user_id, sender='bot', message_text=bot_message)
    db.session.add(bot_chat)
    db.session.commit()
    
    return jsonify({'response': bot_message})

@app.route('/api/history')
def history():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    user_id = session['user_id']
    messages = ChatHistory.query.filter_by(user_id=user_id).order_by(ChatHistory.timestamp).all()
    history_data = [{'sender': msg.sender, 'message': msg.message_text} for msg in messages]
    return jsonify(history_data)

# --- Main Execution ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
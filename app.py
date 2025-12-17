from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import random
import string
from captcha.image import ImageCaptcha

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///election.db'
db = SQLAlchemy(app)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    aadhar_id = db.Column(db.String(12), unique=True, nullable=False)
    pan_id = db.Column(db.String(10), unique=True, nullable=False)
    voter_id = db.Column(db.String(10), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    has_voted = db.Column(db.Boolean, default=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Candidate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    party = db.Column(db.String(100), nullable=False)
    symbol = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(200), nullable=False)

class Vote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    candidate_id = db.Column(db.Integer, db.ForeignKey('candidate.id'), nullable=False)
    vote_timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

# Utility functions
def generate_captcha_text():
    characters = string.ascii_letters + string.digits
    return ''.join(random.choices(characters, k=6))

def generate_otp():
    return str(random.randint(100000, 999999))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        aadhar_id = request.form['aadhar_id'].strip()
        pan_id = request.form['pan_id'].strip()
        voter_id = request.form['voter_id'].strip()
        password = request.form['password']

        # Check if any of the unique fields already exist
        if User.query.filter_by(aadhar_id=aadhar_id).first():
            flash('Aadhar ID already registered!', 'danger')
            return render_template('register.html')
        if User.query.filter_by(pan_id=pan_id).first():
            flash('PAN ID already registered!', 'danger')
            return render_template('register.html')
        if User.query.filter_by(voter_id=voter_id).first():
            flash('Voter ID already registered!', 'danger')
            return render_template('register.html')

        try:
            new_user = User(name=name, aadhar_id=aadhar_id, pan_id=pan_id, voter_id=voter_id)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred during registration. Please try again.', 'danger')
            return render_template('register.html')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        voter_id = request.form['voter_id'].strip()
        password = request.form['password'].strip()
        user = User.query.filter_by(voter_id=voter_id).first()

        if not user:
            flash('No account found with this Voter ID.', 'danger')
            return render_template('login.html')
        
        if not user.check_password(password):
            flash('Incorrect password. Please try again.', 'danger')
            return render_template('login.html')

        # If both checks pass, proceed with login
        session['temp_user_id'] = user.id
        return redirect(url_for('get_otp'))
    return render_template('login.html')


@app.route('/get_otp', methods=['GET', 'POST'])
def get_otp():
    # Ensure the user reached this page from a valid login
    if 'temp_user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        if 'action' in request.form and request.form['action'] == 'generate':
            # Generate OTP on button click and store it in session
            otp = generate_otp()
            session['otp'] = otp
            flash(f"Your OTP is: {otp}", "info")  # For demo purposes; in production, send via SMS/Email
        elif 'otp' in request.form:
            input_otp = request.form['otp']
            if input_otp == session.get('otp'):
                # OTP verified, complete login
                session['user_id'] = session.pop('temp_user_id')
                session.pop('otp', None)
                flash('OTP verified successfully!', 'success')
                return redirect(url_for('home'))
            else:
                flash('Invalid OTP, please try again.', 'danger')
    return render_template('get_otp.html')



@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    if 'temp_user_id' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        input_otp = request.form['otp']
        if input_otp == session.get('otp'):
            # OTP verified, log the user in
            session['user_id'] = session.pop('temp_user_id')
            session.pop('otp')
            flash('OTP verified successfully!', 'success')
            return redirect(url_for('home'))
        else:
            flash('Invalid OTP. Please try again.', 'danger')
    return render_template('verify_otp.html')




@app.route('/home')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('home.html')

@app.route('/vote', methods=['GET', 'POST'])
def vote():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if user.has_voted:
        flash('You have already voted!', 'info')
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        candidate_id = request.form['candidate_id']
        # Mark user as having voted
        user.has_voted = True
        db.session.commit()
        
        vote_record = Vote(user_id=user.id, candidate_id=candidate_id)
        db.session.add(vote_record)
        db.session.commit()
        
        flash('Vote cast successfully!', 'success')
        return redirect(url_for('home'))
    
    candidates = Candidate.query.all()
    return render_template('vote.html', candidates=candidates)

@app.route('/customer_details')
def customer_details():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    return render_template('customer_details.html', user=user)

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# Initialize database and add 4 candidates
def initialize_candidates():
    with app.app_context():
        db.create_all()
        if Candidate.query.count() == 0:
            candidate1 = Candidate(name='Chandra babu naidu', party='Telugu desam party', symbol='cycle', description="Leader of the TDP party")
            candidate2 = Candidate(name='Chandrababunaidu', party='BJP', symbol='lotus', description="Leader for BJP")
            candidate3 = Candidate(name='Pawan Kalyan', party='Janasena', symbol='Star', description="Leader of the Janasena party")
            candidate4 = Candidate(name='Jagan mohan reddy', party='YSRCP', symbol='fan', description="Leader of the YSRCP party")
            db.session.add_all([candidate1, candidate2, candidate3, candidate4])
            db.session.commit()
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    # Query to get vote details joined with user and candidate information
    votes = db.session.query(Vote, User, Candidate) \
             .join(User, Vote.user_id == User.id) \
             .join(Candidate, Vote.candidate_id == Candidate.id) \
             .all()
    return render_template('dashboard.html', votes=votes)

@app.template_filter('party_color')
def party_color_filter(party):
    colors = {
        'Telugu desam party': '#FFD700',  # Gold
        'BJP': '#FF9933',                 # Saffron
        'Janasena': '#FF0000',            # Red
        'YSRCP': '#0000FF'                # Blue
    }
    return colors.get(party, '#808080')

@app.route('/election_board')
def election_board():
    # Get all votes with related information
    votes = db.session.query(
        Vote,
        User,
        Candidate
    ).join(
        User, Vote.user_id == User.id
    ).join(
        Candidate, Vote.candidate_id == Candidate.id
    ).all()

    # Format the data for template
    vote_details = []
    for vote, user, candidate in votes:
        vote_details.append({
            'voter_name': user.name,
            'voter_id': user.voter_id,
            'aadhar_id': user.aadhar_id,
            'candidate_name': candidate.name,
            'party': candidate.party,
            'vote_timestamp': vote.vote_timestamp
        })

    return render_template('election_board.html', vote_details=vote_details)

@app.route('/base')
def base():
    return render_template('base.html')

if __name__ == '__main__':
    initialize_candidates()
    app.run(debug=True, use_reloader=False)




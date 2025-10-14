# direden_game.py
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, create_access_token
from flask_cors import CORS
from datetime import datetime, timedelta

# ---------------------- App Setup ----------------------
app = Flask(__name__)
CORS(app)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///direden.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = 'your-secret-key'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=7)

db = SQLAlchemy(app)
jwt = JWTManager(app)

# ---------------------- Models -------------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(80), unique=True)
    password = db.Column(db.String(200))
    silver_claws = db.Column(db.Integer, default=100)
    gold_claws = db.Column(db.Integer, default=0)
    pack_exp = db.Column(db.Integer, default=0)
    pack_happiness = db.Column(db.Float, default=100.0)
    account_slot = db.Column(db.Integer, default=1)
    parent_email = db.Column(db.String(120), nullable=False)
    wolves = db.relationship('Wolf', backref='owner', lazy=True)

class Wolf(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    name = db.Column(db.String(80))
    gender = db.Column(db.String(10))
    build = db.Column(db.String(50))
    fur = db.Column(db.String(50))
    color = db.Column(db.String(50))
    markings = db.Column(db.String(200))
    mutation = db.Column(db.String(50))
    exp = db.Column(db.Integer, default=0)
    happiness = db.Column(db.Float, default=100)
    hunger = db.Column(db.Integer, default=100)
    is_lead = db.Column(db.Boolean, default=False)
    is_stud = db.Column(db.Boolean, default=False)
    is_pregnant = db.Column(db.Boolean, default=False)
    days_pregnant = db.Column(db.Integer, default=0)
    has_pups = db.Column(db.Boolean, default=False)
    cooldown_days = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ExplorationEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    event_type = db.Column(db.String(50))
    result = db.Column(db.String(200))
    reward_silver = db.Column(db.Integer, default=0)
    reward_gold = db.Column(db.Integer, default=0)
    exp_gain = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Achievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    name = db.Column(db.String(100))
    description = db.Column(db.String(200))
    achieved = db.Column(db.Boolean, default=False)
    reward_silver = db.Column(db.Integer, default=0)
    reward_gold = db.Column(db.Integer, default=0)
    reward_exp = db.Column(db.Integer, default=0)
    achieved_at = db.Column(db.DateTime)

# ---------------------- Routes -------------------------
@app.route('/')
def index():
    return jsonify({"message": "DireDen Backend Online"})

# --- Auth Routes ---
@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    if User.query.filter_by(username=data['username']).first():
        return jsonify({"error": "Username already taken"}), 400
    new_user = User(
        email=data['email'],
        username=data['username'],
        password=data['password'],  # ⚠️ not secure yet
        parent_email=data.get('parent_email', data['email'])
    )
    db.session.add(new_user)
    db.session.commit()
    return jsonify({"message": "User registered successfully"})

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    user = User.query.filter_by(username=data['username'], password=data['password']).first()
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401
    token = create_access_token(identity=user.id)
    return jsonify({"token": token, "username": user.username})

# --- Wolf Routes ---
@app.route('/wolves', methods=['GET'])
def get_wolves():
    wolves = Wolf.query.all()
    return jsonify([{"name": w.name, "gender": w.gender, "happiness": w.happiness} for w in wolves])

@app.route('/wolf/create', methods=['POST'])
def create_wolf():
    data = request.get_json()
    wolf = Wolf(
        user_id=data['user_id'],
        name=data['name'],
        gender=data['gender'],
        fur=data.get('fur', 'Unknown'),
        color=data.get('color', 'Grey')
    )
    db.session.add(wolf)
    db.session.commit()
    return jsonify({"message": f"Wolf {wolf.name} created!"})

# --- Exploration Routes ---
@app.route('/explore/<int:user_id>', methods=['POST'])
def explore(user_id):
    import random
    rewards = [
        {"type": "Found prey", "silver": 20, "exp": 5},
        {"type": "Found treasure", "silver": 50, "gold": 2, "exp": 10},
        {"type": "Fought rival pack", "silver": 0, "exp": 15},
        {"type": "Peaceful walk", "silver": 10, "exp": 2},
    ]
    result = random.choice(rewards)
    event = ExplorationEvent(
        user_id=user_id,
        event_type=result['type'],
        result=f"You {result['type'].lower()}!",
        reward_silver=result.get('silver', 0),
        reward_gold=result.get('gold', 0),
        exp_gain=result.get('exp', 0)
    )
    db.session.add(event)
    db.session.commit()
    return jsonify({
        "event": event.event_type,
        "result": event.result,
        "rewards": {
            "silver": event.reward_silver,
            "gold": event.reward_gold,
            "exp": event.exp_gain
        }
    })

# --- Time Routes ---
@app.route('/next_day', methods=['POST'])
def next_day():
    wolves = Wolf.query.all()
    for wolf in wolves:
        wolf.hunger -= 10
        if wolf.hunger < 0:
            wolf.hunger = 0
            wolf.happiness -= 5
        if wolf.is_pregnant:
            wolf.days_pregnant += 1
            if wolf.days_pregnant >= 7:
                wolf.is_pregnant = False
                wolf.has_pups = True
    db.session.commit()
    return jsonify({"message": "A new day begins!"})

# ---------------------- Run ----------------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)

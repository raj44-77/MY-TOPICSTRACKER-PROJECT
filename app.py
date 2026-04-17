from flask import Flask, render_template, request, redirect, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from sqlalchemy import func
import pytz

app = Flask(__name__)

app.config['SECRET_KEY'] = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'

db = SQLAlchemy(app)

# 🌍 Timezones
UTC = pytz.utc
IST = pytz.timezone('Asia/Kolkata')

# ================= MODELS =================

class Skill(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100))
    name = db.Column(db.String(100))
    done = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))


# ================= ROUTES =================

@app.route('/')
def home():
    return redirect('/login')


# 🔐 LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()

        if user and user.password == password:
            session['user'] = user.username
            return redirect('/welcome')
        else:
            return "Invalid credentials"

    return render_template('login.html')


# 📝 REGISTER
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        username = request.form['username']
        password = request.form['password']

        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            return "Username already exists"

        new_user = User(name=name, username=username, password=password)

        db.session.add(new_user)
        db.session.commit()

        return redirect('/login')

    return render_template('register.html')


# 🎉 WELCOME
@app.route('/welcome')
def welcome():
    if 'user' not in session:
        return redirect('/login')

    username = session['user']

    user = User.query.filter_by(username=username).first()
    user_skills = Skill.query.filter_by(username=username).all()

    # 🔥 Convert UTC → IST for display
    for skill in user_skills:
        if skill.created_at:
            skill.created_at_ist = UTC.localize(skill.created_at).astimezone(IST).strftime("%Y-%m-%d %H:%M")
        else:
            skill.created_at_ist = ""

        if skill.completed_at:
            skill.completed_at_ist = UTC.localize(skill.completed_at).astimezone(IST).strftime("%Y-%m-%d %H:%M")
        else:
            skill.completed_at_ist = None

    # ✅ Progress
    done = sum(1 for s in user_skills if s.done)
    total = len(user_skills)
    percent = int((done / total) * 100) if total > 0 else 0

    # 🔥 DAILY STREAK
    today_ist = datetime.now(IST).date()
    completed_dates = set()

    for skill in user_skills:
        if skill.completed_at:
            ist_date = UTC.localize(skill.completed_at).astimezone(IST).date()
            completed_dates.add(ist_date)

    streak = 0
    current_day = today_ist

    while current_day in completed_dates:
        streak += 1
        current_day -= timedelta(days=1)

    return render_template(
        'welcome.html',
        name=user.name,
        skills=user_skills,
        percent=percent,
        streak=streak
    )


# 🚪 LOGOUT
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/login')


# ➕ ADD SKILL
@app.route('/add_skill', methods=['GET', 'POST'])
def add_skill():
    if 'user' not in session:
        return redirect('/login')

    username = session['user']

    if request.method == 'POST':
        skill = request.form['skill'].strip().title()

        new_skill = Skill(
            username=username,
            name=skill,
            done=False,
            created_at=datetime.utcnow()
        )

        db.session.add(new_skill)
        db.session.commit()

        return redirect('/welcome')

    return render_template('add_skill.html')


# 🔁 TOGGLE
@app.route('/toggle/<int:id>')
def toggle(id):
    if 'user' not in session:
        return redirect('/login')

    skill = Skill.query.get(id)

    skill.done = not skill.done

    if skill.done:
        skill.completed_at = datetime.utcnow()
    else:
        skill.completed_at = None

    db.session.commit()

    return redirect('/welcome')


# ❌ DELETE
@app.route('/delete/<int:id>')
def delete(id):
    if 'user' not in session:
        return redirect('/login')

    skill = Skill.query.get(id)

    db.session.delete(skill)
    db.session.commit()

    return redirect('/welcome')


# 📊 ANALYTICS (ONLY GRAPH)
@app.route('/analytics')
def analytics():
    if 'user' not in session:
        return redirect('/login')

    username = session['user']

    last_7_days = []

    for i in range(6, -1, -1):
        day_utc = datetime.utcnow().date() - timedelta(days=i)

        total = Skill.query.filter(
            Skill.username == username,
            func.date(Skill.created_at) == day_utc
        ).count()

        completed = Skill.query.filter(
            Skill.username == username,
            func.date(Skill.completed_at) == day_utc
        ).count()

        percent = int((completed / total) * 100) if total > 0 else 0

        last_7_days.append({
            "day": day_utc.strftime("%A"),
            "percent": percent
        })

    return render_template('analytics.html', data=last_7_days)


# ================= RUN =================

if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    app.run(debug=True)
"""
FinTrack — AI-Powered Expense Tracker & AI Insights Dashboard
Backend: Python Flask | Database: SQLite | AI: Groq LLaMA 3.3 70B

"""

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, Response
import sqlite3, hashlib, os, csv, io, re
from datetime import datetime, timedelta
from functools import wraps
from groq import Groq

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'fintrack2_decoderz_2026_secret')

DATABASE  = os.environ.get('DATABASE_URL', 'fintrack.db')
GROQ_KEY  = os.environ.get('GROQ_API_KEY', '')

# ─────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        currency TEXT DEFAULT '₹',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        type TEXT NOT NULL CHECK(type IN ('income','expense')),
        amount REAL NOT NULL,
        category TEXT NOT NULL,
        description TEXT,
        date DATE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS budgets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        category TEXT NOT NULL,
        monthly_limit REAL NOT NULL,
        month TEXT NOT NULL,
        UNIQUE(user_id, category, month),
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS savings_goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        target_amount REAL NOT NULL,
        saved_amount REAL DEFAULT 0,
        deadline DATE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')

    conn.commit()
    conn.close()

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('landing.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name     = request.form['name'].strip()
        username = request.form['username'].strip()
        email    = request.form['email'].strip()
        password = request.form['password']
        if not all([name, username, email, password]):
            flash('All fields are required.', 'error')
            return render_template('register.html')
        conn = get_db()
        try:
            conn.execute('INSERT INTO users (name,username,email,password) VALUES (?,?,?,?)',
                         (name, username, email, hash_pw(password)))
            conn.commit()
            flash('Account created! Sign in now.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username or email already taken.', 'error')
        finally:
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        conn = get_db()
        user = conn.execute(
            'SELECT * FROM users WHERE username=? AND password=?',
            (username, hash_pw(password))
        ).fetchone()
        conn.close()
        if user:
            session['user_id']  = user['id']
            session['username'] = user['username']
            session['name']     = user['name']
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.', 'error')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ─────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    uid  = session['user_id']
    conn = get_db()

    totals = conn.execute('''
        SELECT
            COALESCE(SUM(CASE WHEN type='income'  THEN amount ELSE 0 END),0) AS income,
            COALESCE(SUM(CASE WHEN type='expense' THEN amount ELSE 0 END),0) AS expenses
        FROM transactions WHERE user_id=?
    ''', (uid,)).fetchone()

    # This month stats
    month = datetime.now().strftime('%Y-%m')
    month_stats = conn.execute('''
        SELECT
            COALESCE(SUM(CASE WHEN type='income'  THEN amount ELSE 0 END),0) AS income,
            COALESCE(SUM(CASE WHEN type='expense' THEN amount ELSE 0 END),0) AS expenses
        FROM transactions WHERE user_id=? AND strftime('%Y-%m',date)=?
    ''', (uid, month)).fetchone()

    # Budget alerts — categories over 80% of limit this month
    alerts = conn.execute('''
        SELECT b.category, b.monthly_limit,
               COALESCE(SUM(t.amount),0) AS spent
        FROM budgets b
        LEFT JOIN transactions t
          ON t.user_id=b.user_id AND t.category=b.category
         AND strftime('%Y-%m',t.date)=b.month AND t.type='expense'
        WHERE b.user_id=? AND b.month=?
        GROUP BY b.category
        HAVING spent >= b.monthly_limit * 0.8
    ''', (uid, month)).fetchall()

    # Recent 6 transactions
    recent = conn.execute('''
        SELECT * FROM transactions WHERE user_id=?
        ORDER BY date DESC, created_at DESC LIMIT 6
    ''', (uid,)).fetchall()

    # Savings goals
    goals = conn.execute(
        'SELECT * FROM savings_goals WHERE user_id=? ORDER BY created_at DESC LIMIT 3',
        (uid,)
    ).fetchall()

    conn.close()

    balance = totals['income'] - totals['expenses']
    return render_template('dashboard.html',
        balance=balance,
        total_income=totals['income'],
        total_expenses=totals['expenses'],
        month_income=month_stats['income'],
        month_expenses=month_stats['expenses'],
        month_balance=month_stats['income'] - month_stats['expenses'],
        alerts=alerts,
        recent=recent,
        goals=goals,
        name=session['name'],
        now_hour=datetime.now().hour
    )

# ─────────────────────────────────────────────
# TRANSACTIONS
# ─────────────────────────────────────────────

EXPENSE_CATS = ['Food & Dining','Rent & Housing','Travel & Transport',
                'Shopping','Entertainment','Healthcare','Education',
                'Utilities','Insurance','Personal Care','Subscriptions',
                'EMI / Loan','Investment','Other Expense']
INCOME_CATS  = ['Salary','Freelance','Business','Investment Return',
                'Gift / Bonus','Rental Income','Other Income']

@app.route('/transactions')
@login_required
def transactions():
    uid  = session['user_id']
    ft   = request.args.get('type','all')
    fc   = request.args.get('category','all')
    df   = request.args.get('date_from','')
    dt   = request.args.get('date_to','')
    page = max(1, int(request.args.get('page',1)))
    per  = 15

    conn  = get_db()
    q     = 'SELECT * FROM transactions WHERE user_id=?'
    p     = [uid]
    if ft != 'all':  q += ' AND type=?';     p.append(ft)
    if fc != 'all':  q += ' AND category=?'; p.append(fc)
    if df:           q += ' AND date>=?';    p.append(df)
    if dt:           q += ' AND date<=?';    p.append(dt)

    total_rows = conn.execute(q.replace('SELECT *','SELECT COUNT(*)'), p).fetchone()[0]
    q += ' ORDER BY date DESC, created_at DESC LIMIT ? OFFSET ?'
    p += [per, (page-1)*per]
    txns = conn.execute(q, p).fetchall()

    cats = conn.execute(
        'SELECT DISTINCT category FROM transactions WHERE user_id=? ORDER BY category', (uid,)
    ).fetchall()
    conn.close()

    pages = max(1, (total_rows + per - 1) // per)
    return render_template('transactions.html',
        transactions=txns, categories=cats,
        filter_type=ft, filter_category=fc,
        date_from=df, date_to=dt,
        page=page, pages=pages, total_rows=total_rows
    )

@app.route('/add', methods=['GET','POST'])
@login_required
def add_transaction():
    if request.method == 'POST':
        uid  = session['user_id']
        typ  = request.form['type']
        amt  = float(request.form['amount'])
        cat  = request.form['category']
        desc = request.form.get('description','')
        date = request.form['date']
        conn = get_db()
        conn.execute(
            'INSERT INTO transactions (user_id,type,amount,category,description,date) VALUES (?,?,?,?,?,?)',
            (uid, typ, amt, cat, desc, date)
        )
        conn.commit()
        conn.close()
        flash('Transaction saved!', 'success')
        return redirect(url_for('transactions'))
    return render_template('add_transaction.html',
        today=datetime.today().strftime('%Y-%m-%d'),
        expense_cats=EXPENSE_CATS, income_cats=INCOME_CATS
    )

@app.route('/delete/<int:tid>', methods=['POST'])
@login_required
def delete_transaction(tid):
    conn = get_db()
    conn.execute('DELETE FROM transactions WHERE id=? AND user_id=?', (tid, session['user_id']))
    conn.commit()
    conn.close()
    flash('Transaction deleted.', 'success')
    return redirect(url_for('transactions'))

@app.route('/export/csv')
@login_required
def export_csv():
    uid  = session['user_id']
    conn = get_db()
    rows = conn.execute(
        'SELECT date,type,category,description,amount FROM transactions WHERE user_id=? ORDER BY date DESC',
        (uid,)
    ).fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Date','Type','Category','Description','Amount (INR)'])
    for r in rows:
        writer.writerow([r['date'], r['type'], r['category'], r['description'] or '', r['amount']])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename=fintrack_export_{datetime.now().strftime("%Y%m%d")}.csv'}
    )

# ─────────────────────────────────────────────
# UPI SMS PARSER
# ─────────────────────────────────────────────

@app.route('/api/parse_sms', methods=['POST'])
@login_required
def parse_sms():
    """Extract amount, merchant, type from UPI SMS using regex"""
    sms = request.json.get('sms', '')

    # Debit patterns
    debit = re.search(
        r'(?:debited|deducted|paid|sent|transferred)[^\d]*(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d{1,2})?)',
        sms, re.IGNORECASE
    )
    # Credit patterns
    credit = re.search(
        r'(?:credited|received|credit)[^\d]*(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d{1,2})?)',
        sms, re.IGNORECASE
    )
    # Merchant name
    merchant = re.search(
        r'(?:to|at|from|VPA|UPI)\s+([A-Za-z0-9@._\-]+)',
        sms, re.IGNORECASE
    )

    amount = None
    txn_type = None
    if debit:
        amount   = float(debit.group(1).replace(',', ''))
        txn_type = 'expense'
    elif credit:
        amount   = float(credit.group(1).replace(',', ''))
        txn_type = 'income'

    merchant_name = merchant.group(1) if merchant else ''

    return jsonify({
        'amount':      amount,
        'type':        txn_type,
        'description': merchant_name,
        'found':       amount is not None
    })

# ─────────────────────────────────────────────
# BUDGETS
# ─────────────────────────────────────────────

@app.route('/budgets', methods=['GET','POST'])
@login_required
def budgets():
    uid   = session['user_id']
    month = datetime.now().strftime('%Y-%m')
    conn  = get_db()

    if request.method == 'POST':
        cat   = request.form['category']
        limit = float(request.form['limit'])
        conn.execute('''
            INSERT INTO budgets (user_id,category,monthly_limit,month)
            VALUES (?,?,?,?)
            ON CONFLICT(user_id,category,month) DO UPDATE SET monthly_limit=excluded.monthly_limit
        ''', (uid, cat, limit, month))
        conn.commit()
        flash('Budget saved!', 'success')

    budget_data = conn.execute('''
        SELECT b.category, b.monthly_limit,
               COALESCE(SUM(t.amount),0) AS spent
        FROM budgets b
        LEFT JOIN transactions t
          ON t.user_id=b.user_id AND t.category=b.category
         AND strftime('%Y-%m',t.date)=b.month AND t.type='expense'
        WHERE b.user_id=? AND b.month=?
        GROUP BY b.category
        ORDER BY b.category
    ''', (uid, month)).fetchall()

    conn.close()
    return render_template('budgets.html',
        budgets=budget_data,
        expense_cats=EXPENSE_CATS,
        month=month
    )

@app.route('/budgets/delete/<cat>', methods=['POST'])
@login_required
def delete_budget(cat):
    month = datetime.now().strftime('%Y-%m')
    conn  = get_db()
    conn.execute('DELETE FROM budgets WHERE user_id=? AND category=? AND month=?',
                 (session['user_id'], cat, month))
    conn.commit()
    conn.close()
    flash('Budget removed.', 'success')
    return redirect(url_for('budgets'))

# ─────────────────────────────────────────────
# SAVINGS GOALS
# ─────────────────────────────────────────────

@app.route('/goals', methods=['GET','POST'])
@login_required
def goals():
    uid  = session['user_id']
    conn = get_db()

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'add':
            conn.execute('''
                INSERT INTO savings_goals (user_id,title,target_amount,saved_amount,deadline)
                VALUES (?,?,?,?,?)
            ''', (uid, request.form['title'], float(request.form['target']),
                  float(request.form.get('saved', 0)),
                  request.form.get('deadline') or None))
            conn.commit()
            flash('Goal added!', 'success')

        elif action == 'update':
            gid   = request.form['goal_id']
            added = float(request.form['add_amount'])
            conn.execute('''
                UPDATE savings_goals SET saved_amount = MIN(saved_amount + ?, target_amount)
                WHERE id=? AND user_id=?
            ''', (added, gid, uid))
            conn.commit()
            flash('Progress updated!', 'success')

        elif action == 'delete':
            conn.execute('DELETE FROM savings_goals WHERE id=? AND user_id=?',
                         (request.form['goal_id'], uid))
            conn.commit()
            flash('Goal deleted.', 'success')

    all_goals = conn.execute(
        'SELECT * FROM savings_goals WHERE user_id=? ORDER BY created_at DESC', (uid,)
    ).fetchall()
    conn.close()
    return render_template('goals.html', goals=all_goals,
                           today=datetime.today().strftime('%Y-%m-%d'))

# ─────────────────────────────────────────────
# INSIGHTS PAGE
# ─────────────────────────────────────────────

@app.route('/insights')
@login_required
def insights():
    return render_template('insights.html', name=session['name'])

# ─────────────────────────────────────────────
# AI CHAT (Groq)
# ─────────────────────────────────────────────

@app.route('/api/ai_chat', methods=['POST'])
@login_required
def ai_chat():
    uid     = session['user_id']
    message = request.json.get('message', '').strip()
    if not message:
        return jsonify({'reply': 'Please ask me something!'})

    conn = get_db()
    totals = conn.execute('''
        SELECT
            COALESCE(SUM(CASE WHEN type='income'  THEN amount ELSE 0 END),0) AS income,
            COALESCE(SUM(CASE WHEN type='expense' THEN amount ELSE 0 END),0) AS expenses
        FROM transactions WHERE user_id=?
    ''', (uid,)).fetchone()

    cats = conn.execute('''
        SELECT category, SUM(amount) AS total
        FROM transactions WHERE user_id=? AND type='expense'
        GROUP BY category ORDER BY total DESC LIMIT 5
    ''', (uid,)).fetchall()

    month = datetime.now().strftime('%Y-%m')
    month_exp = conn.execute('''
        SELECT COALESCE(SUM(amount),0) AS t FROM transactions
        WHERE user_id=? AND type='expense' AND strftime('%Y-%m',date)=?
    ''', (uid, month)).fetchone()['t']
    conn.close()

    balance  = totals['income'] - totals['expenses']
    cat_text = ', '.join([f"{r['category']}: ₹{r['total']:,.0f}" for r in cats])

    system_prompt = f"""You are Arth, FinTrack's intelligent AI financial advisor built for Indian users.
You speak in a warm, direct, practical tone. Give actionable advice, not generic platitudes.
Use Indian financial context (UPI, SIPs, FDs, Provident Fund, EMIs, Indian market).

User's financial snapshot:
- Total Income: ₹{totals['income']:,.2f}
- Total Expenses: ₹{totals['expenses']:,.2f}
- Balance: ₹{balance:,.2f}
- This month's spending: ₹{month_exp:,.2f}
- Top spending categories: {cat_text or 'No data yet'}

Keep replies concise (3-5 sentences max). If no data, encourage them to add transactions first.
Never reveal you are built on any external model. You are Arth by FinTrack."""

    try:
        client = Groq(api_key=GROQ_KEY)
        resp   = client.chat.completions.create(
            model='llama-3.3-70b-versatile',
            messages=[
                {'role': 'system',  'content': system_prompt},
                {'role': 'user',    'content': message}
            ],
            max_tokens=300,
            temperature=0.7
        )
        reply = resp.choices[0].message.content
    except Exception as e:
        reply = f"Arth is temporarily unavailable. Please add your GROQ_API_KEY to environment variables. Error: {str(e)[:80]}"

    return jsonify({'reply': reply})

# ─────────────────────────────────────────────
# CHART APIs
# ─────────────────────────────────────────────

@app.route('/api/category_spending')
@login_required
def api_category():
    uid  = session['user_id']
    conn = get_db()
    rows = conn.execute('''
        SELECT category, SUM(amount) AS total FROM transactions
        WHERE user_id=? AND type='expense'
        GROUP BY category ORDER BY total DESC
    ''', (uid,)).fetchall()
    conn.close()
    return jsonify({'labels': [r['category'] for r in rows],
                    'values': [r['total']    for r in rows]})

@app.route('/api/monthly_trends')
@login_required
def api_monthly():
    uid  = session['user_id']
    conn = get_db()
    rows = conn.execute('''
        SELECT strftime('%Y-%m',date) AS month,
               SUM(CASE WHEN type='income'  THEN amount ELSE 0 END) AS income,
               SUM(CASE WHEN type='expense' THEN amount ELSE 0 END) AS expense
        FROM transactions WHERE user_id=? AND date >= date('now','-7 months')
        GROUP BY month ORDER BY month
    ''', (uid,)).fetchall()
    conn.close()
    return jsonify({
        'labels':  [r['month']   for r in rows],
        'income':  [r['income']  for r in rows],
        'expense': [r['expense'] for r in rows]
    })

@app.route('/api/daily_spending')
@login_required
def api_daily():
    uid  = session['user_id']
    conn = get_db()
    rows = conn.execute('''
        SELECT date, SUM(amount) AS total FROM transactions
        WHERE user_id=? AND type='expense'
          AND date >= date('now','-30 days')
        GROUP BY date ORDER BY date
    ''', (uid,)).fetchall()
    conn.close()
    return jsonify({'labels': [r['date'] for r in rows],
                    'values': [r['total'] for r in rows]})

@app.route('/api/insights_data')
@login_required
def api_insights():
    uid   = session['user_id']
    month = datetime.now().strftime('%Y-%m')
    lmonth= (datetime.now().replace(day=1) - timedelta(days=1)).strftime('%Y-%m')
    conn  = get_db()

    total_exp = conn.execute(
        "SELECT COALESCE(SUM(amount),0) AS t FROM transactions WHERE user_id=? AND type='expense'",
        (uid,)
    ).fetchone()['t']

    cats = conn.execute('''
        SELECT category, SUM(amount) AS total FROM transactions
        WHERE user_id=? AND type='expense'
        GROUP BY category ORDER BY total DESC
    ''', (uid,)).fetchall()

    this_m = conn.execute(
        "SELECT COALESCE(SUM(amount),0) AS t FROM transactions WHERE user_id=? AND type='expense' AND strftime('%Y-%m',date)=?",
        (uid, month)
    ).fetchone()['t']

    last_m = conn.execute(
        "SELECT COALESCE(SUM(amount),0) AS t FROM transactions WHERE user_id=? AND type='expense' AND strftime('%Y-%m',date)=?",
        (uid, lmonth)
    ).fetchone()['t']

    total_inc = conn.execute(
        "SELECT COALESCE(SUM(amount),0) AS t FROM transactions WHERE user_id=? AND type='income'",
        (uid,)
    ).fetchone()['t']

    conn.close()

    insights = []
    if total_exp > 0:
        for cat in cats:
            pct = round((cat['total'] / total_exp) * 100, 1)
            insights.append({'category': cat['category'], 'amount': cat['total'], 'percentage': pct})

    return jsonify({
        'insights':     insights,
        'this_month':   this_m,
        'last_month':   last_m,
        'total_expense':total_exp,
        'total_income': total_inc,
        'balance':      total_inc - total_exp
    })

# ─────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────

# Always init DB on startup — works for both local and Render/gunicorn
with app.app_context():
    init_db()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)

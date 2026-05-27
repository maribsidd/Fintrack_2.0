# FinTrack — AI-Powered Personal Finance for India

> Know where every rupee goes.

FinTrack is an intelligent personal finance platform built specifically for how India earns, spends, and saves. From gig workers to first jobbers to families managing household budgets — FinTrack gives everyone the financial clarity they deserve.

---

## What FinTrack Does

Most finance apps are built for salaried urban professionals with predictable income and Western spending habits. FinTrack is built for the other 500 million.

- **Live dashboard** — animated balance, income, and expense overview in real time
- **Arth, your AI advisor** — ask anything about your money, get India-specific advice based on your actual data
- **Budget limits** — set monthly caps per category, get alerted before you overspend
- **Savings goals** — create targets with deadlines, track progress with visual rings
- **UPI SMS parser** — paste any bank SMS, auto-extract amount and merchant
- **Deep insights** — four chart types, month-over-month comparisons, category breakdowns
- **CSV export** — download your full transaction history anytime

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python + Flask |
| Database | SQLite |
| AI | Groq API (LLaMA 3.3 70B) |
| WebGL | Three.js with custom GLSL shaders |
| Charts | Chart.js |
| Frontend | HTML, CSS, JavaScript |
| Server | Gunicorn |

---

## Project Structure

```
fintrack/
├── app.py                   # All routes, database logic, AI integration
├── requirements.txt
├── Procfile
├── render.yaml
├── static/
│   └── favicon.svg
└── templates/
    ├── base.html            # Shared layout
    ├── landing.html         # WebGL marketing page with falling money animation
    ├── login.html
    ├── register.html
    ├── dashboard.html       # Main app — stats, charts, Arth AI chat
    ├── transactions.html    # Paginated history with filters
    ├── add_transaction.html # Add entry + UPI SMS parser
    ├── budgets.html         # Monthly budget tracker
    ├── goals.html           # Savings goals with progress rings
    └── insights.html        # Analytics — 4 charts + smart insight cards
```

---

## Getting Started

### Requirements
- Python 3.8+
- A free Groq API key from [console.groq.com](https://console.groq.com)

### Install & Run

```bash
git clone https://github.com/YOUR_USERNAME/fintrack.git
cd fintrack
pip install -r requirements.txt
```

Create a `.env` file (see `.env.example`):
```
SECRET_KEY=your_secret_key
GROQ_API_KEY=your_groq_api_key
```

Run:
```bash
python app.py
```

Open `http://localhost:5000`

---

## Pricing Model

| Plan | Price | Key Features |
|---|---|---|
| Free | ₹0/mo | 50 transactions, 5 budgets, basic charts |
| Pro | ₹99/mo | Unlimited everything, Arth AI, CSV export |
| Business | Custom | Multi-user, API access, white-label |

---

## License

MIT License — see LICENSE file.

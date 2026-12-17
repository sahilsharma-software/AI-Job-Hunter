# 🚀 AI Job Hunter

**An AI-powered job discovery and application management platform built to make job hunting smarter, more organized, and more efficient.**

Finding a job is not just about searching for openings. Candidates also need to evaluate job quality, identify relevant opportunities, choose the right resume, prepare application answers, and track their applications.

AI Job Hunter aims to simplify this process through AI-assisted job discovery, intelligent matching, resume management, and human-controlled application assistance.

## ✨ Key Features

### 1. Job Discovery
- Discover job opportunities through integrated job sources.
- Support for FreeHire and manual job entries.
- Search and filter jobs based on relevant criteria.
- Track discovered opportunities.

### 2. Job Quality Evaluation
- Evaluate job listings before recommending them.
- Categorize jobs as eligible, review required, or rejected.
- Identify missing information and potential duplicate listings.

### 3. AI-Based Job Matching
- Match job requirements against candidate profiles.
- Calculate match scores using:
  - Skills
  - Job role
  - Experience
  - Location
- Provide matching explanations and quality indicators.

### 4. Resume Management
- Upload and manage multiple resumes.
- Organize resumes by category.
- Maintain resume versions and version history.
- Archive resumes when they are no longer needed.
- Select appropriate resume versions for individual applications.

### 5. AI-Powered Application Assistance
- Integrate Google Gemini for application question assistance.
- Generate candidate-specific application answers.
- Review, approve, or reject generated answers.

### 6. Application Tracking
- Track application statuses.
- Maintain application history.
- Monitor approval workflows.
- Associate applications with selected resume versions.

### 7. Browser-Assisted Form Filling
- Inspect application forms using browser automation.
- Identify form fields.
- Map candidate information to approved fields.
- Fill explicitly approved fields using Playwright.

### 8. Authentication and Security
- JWT-based authentication.
- Secure password hashing using Argon2.
- User-specific data ownership and access controls.
- Resume upload validation.
- URL security checks for browser automation.

## 🔐 Human-in-the-Loop Automation

AI Job Hunter is designed around user control and responsible automation.

- Application approval is required.
- Users review AI-generated answers before using them.
- Browser automation only fills explicitly approved fields.
- The application never automatically clicks the final submission button.
- OTP, CAPTCHA, login challenges, and final application submission remain under user control.

**The goal is to assist candidates, not apply on their behalf without permission.**

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Languages | Python, SQL |
| Backend | FastAPI |
| Frontend | Streamlit |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| AI Integration | Google Gemini API |
| Browser Automation | Playwright |
| Authentication | JWT, Argon2 |
| Data Processing | Pandas, NumPy |
| Testing | Pytest |
| Version Control | Git, GitHub |

## 📁 Project Structure

```text
AI-Job-Hunter/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   ├── api/
│   │   ├── core/
│   │   ├── integrations/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   │
│   ├── migrations/
│   ├── tests/
│   ├── alembic.ini
│   └── requirements.txt
│
├── frontend/
│   ├── pages/
│   ├── services/
│   ├── app.py
│   └── requirements.txt
│
├── .gitignore
└── README.md
```

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.11+
- PostgreSQL
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/sahilsharma-software/AI-Job-Hunter.git

cd AI-Job-Hunter
```

### 2. Backend Setup

Open a terminal:

```powershell
cd backend

python -m venv venv

.\venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
```

### 3. Environment Variables

Create a `.env` file inside the backend directory using `.env.example` as a reference.

Configure the required values, including:

- PostgreSQL database connection
- JWT authentication settings
- Google Gemini API key
- Other application configuration

Never commit your actual API keys, passwords, or secrets to GitHub.

### 4. Database Setup

Create the required PostgreSQL database and configure its connection in the environment file.

Run database migrations:

```powershell
alembic upgrade head
```

### 5. Start the Backend Server

From the backend directory:

```powershell
python -m uvicorn app.main:app --reload
```

Backend API:

`http://127.0.0.1:8000`

Interactive API documentation:

`http://127.0.0.1:8000/docs`

### 6. Frontend Setup

Open another terminal from the project root:

```powershell
.\frontend\frontend_env\Scripts\Activate.ps1

python -m streamlit run .\frontend\app.py
```

The Streamlit application will open in your browser.

## 🧪 Testing

The backend uses Pytest for automated testing.

Run tests from the backend directory:

```powershell
python -m pytest -q
```

**Testing milestone:** The project previously achieved 358 passing automated tests.

Run the test suite on the latest version to verify the current result.

## 🔄 Application Workflow

1. Register or log in.
2. Complete the candidate profile.
3. Configure agent settings.
4. Discover relevant job opportunities.
5. Evaluate job quality and eligibility.
6. Review job matching scores.
7. Select an appropriate resume version.
8. Generate and review AI-assisted application answers.
9. Inspect application forms and approve fields for browser-assisted filling.
10. Complete final application submission manually.
11. Track application progress.

## 📌 Current Project Status

The project includes:

- FastAPI backend and REST APIs.
- PostgreSQL database integration.
- JWT-based authentication.
- Candidate profile management.
- Job discovery and quality evaluation.
- AI-based job matching.
- Resume library and version management.
- Gemini-powered application assistance.
- Application tracking and history.
- Playwright-based browser-assisted form filling.
- Streamlit frontend.

## 🚀 Future Improvements

- Expand job-source integrations.
- Improve job recommendation accuracy.
- Enhance duplicate-job detection.
- Support additional application platforms.
- Improve frontend usability and reporting.
- Add more intelligent application workflow features.

## 👨‍💻 Author

**Sahil Sharma**

B.Tech – Computer Science and Engineering

GitHub: [sahilsharma-software](https://github.com/sahilsharma-software)

Project Repository: [AI Job Hunter](https://github.com/sahilsharma-software/AI-Job-Hunter)

---

⭐ If you find this project interesting, feel free to explore the repository and share your feedback.
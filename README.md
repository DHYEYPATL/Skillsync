# Skillsync

A Django web app that compares your GitHub, LinkedIn and resume against a target role and returns a readiness score, skill gaps and a roadmap.

## Problem
Students rarely get specific, honest feedback on whether their profile fits the role they want.

## Features
- Accounts and a target role (10 options, from Backend Developer to Cybersecurity Analyst)
- GitHub sync: non-fork repos, languages, topics and README excerpts
- LinkedIn data-export (ZIP) and resume upload
- LLM analysis: readiness score, gap analysis, roadmap, resume bullets and interview questions
- Report history

## Architecture

```mermaid
flowchart LR
  U[Browser<br/>Django templates] --> V[Django views]
  V -->|REST| GH[GitHub API]
  V --> P[LinkedIn ZIP parser<br/>resume parser, PyPDF2]
  GH --> DB[(SQLite)]
  P --> DB
  DB --> S[Stats + role skill map]
  S --> L[Groq<br/>llama-3.3-70b-versatile]
  L -->|JSON report| DB
  DB --> U
```

## Database schema

```mermaid
erDiagram
  User ||--|| UserProfile : has
  User ||--o{ GitHubRepo : owns
  User ||--o| LinkedInProfile : has
  User ||--o| Resume : has
  User ||--o{ AnalysisReport : generates
  UserProfile {
    string github_username
    string github_token
    string target_role
    datetime last_analyzed
  }
  GitHubRepo {
    string name
    string language
    int stars
    json topics
    json languages_breakdown
    text readme_excerpt
  }
  LinkedInProfile {
    string headline
    json experiences
    json education
    json skills
  }
  Resume {
    string file_name
    text text
    int page_count
  }
  AnalysisReport {
    float readiness_score
    json gap_analysis
    json roadmap
    json resume_bullets
    json interview_report
  }
```

## Tech stack
Python, Django, SQLite, HTML templates, GitHub REST API, Groq API, PyPDF2, python-dotenv.

**Skills shown:** backend design, data modelling, third-party API integration, LLM prompting with structured output.

## Run

```bash
pip install -r requirements.txt
# .env: GROQ_API_KEY=your_key
python manage.py migrate
python manage.py runserver
```

Each user adds their own GitHub username and personal access token on the Setup page.

## Project structure
- `core/` models, views, templates
- `core/utils/` analysis, statistics, role skill requirements
- `skillsync/` project settings

## Limitations
This is a development build. GitHub tokens are stored unencrypted and the Django secret key is in the settings file, so change both before deploying.

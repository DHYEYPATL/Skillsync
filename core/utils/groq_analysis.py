from groq import Groq
from django.conf import settings
from django.utils.timezone import now
from core.models import GitHubRepo, LinkedInProfile, AnalysisReport, Resume
from core.utils.stats import compute_github_stats, compute_linkedin_stats
from core.utils.role_skills import ROLE_REQUIREMENTS
import json
import re

def run_analysis(user):
  repos = list(GitHubRepo.objects.filter(user=user))
  target_role = user.userprofile.target_role
  required_skills = ROLE_REQUIREMENTS.get(target_role, {})
  
  gh_stats = compute_github_stats(user)
  li_stats = compute_linkedin_stats(user)
  
  # Build repo context - detailed, specific
  repo_context = ""
  for r in sorted(repos, key=lambda x: -x.stars)[:15]:
    repo_context += f"""
REPO: {r.name}
  URL: {r.html_url}
  Description: {r.description or 'No description'}
  Languages: {json.dumps(r.languages_breakdown)}
  Topics/Tags: {', '.join(r.topics) or 'none tagged'}
  Stars: {r.stars} | Size: {r.size_kb}KB | Last active: {r.last_pushed}
  README excerpt: {r.readme_excerpt[:600] or 'No README'}
"""
  
  # LinkedIn context
  li_context = ""
  try:
    li = LinkedInProfile.objects.get(user=user)
    exp_text = '\n'.join([
      f"  - {e.get('title', '')} at {e.get('company', '')} ({e.get('started', '')} -> {e.get('finished', '')}): {e.get('description', '')[:200]}"
      for e in li.experiences
    ])
    edu_text = '\n'.join([
      f"  - {e.get('degree', '')} in {e.get('field', '')} from {e.get('school', '')} ({e.get('started', '')}-{e.get('ended', '')})"
      for e in li.education
    ])
    li_context = f"""
NAME: {li.full_name}
HEADLINE: {li.headline}
SUMMARY: {li.summary}
LOCATION: {li.location}

WORK EXPERIENCE ({li_stats.get('years_experience', 0)} years total):
{exp_text}

EDUCATION:
{edu_text}

SKILLS ON LINKEDIN ({len(li.skills)} total): {', '.join(li.skills[:25])}
CERTIFICATIONS: {', '.join(li.certifications) or 'None'}
"""
  except LinkedInProfile.DoesNotExist:
    li_context = "LinkedIn data: Not provided"

  # Resume context (PDF upload)
  resume_context = "Resume/CV: Not uploaded"
  try:
    resume = Resume.objects.get(user=user)
    excerpt = (resume.text or "")[:3000]
    resume_context = f"""
RESUME FILE: {resume.file_name} ({resume.page_count} pages)
RESUME EXCERPT (first 3000 chars):
{excerpt}
"""
  except Resume.DoesNotExist:
    pass
  
  prompt = f"""You are a brutally honest senior engineering hiring manager at a top-tier tech company (Google/Stripe/Zomato equivalent).
  You have access to a candidate's COMPLETE GitHub history and LinkedIn career data.
  You are evaluating them for: {target_role}

REQUIRED SKILLS FOR {target_role} (name: minimum_proficiency_1to5):
{json.dumps(required_skills, indent=2)}

=== GITHUB ANALYSIS ===
Aggregate stats: {json.dumps(gh_stats, indent=2)}

Repository details:
{repo_context}

=== LINKEDIN / CAREER DATA ===
{li_context}

=== RESUME / CV TEXT ===
{resume_context}

YOUR TASK: Produce a precise, personalized career analysis.
RULES:
- Reference SPECIFIC repo names, not generic advice
- If a skill appears in their GitHub, name the exact repo as evidence
- If a skill is missing from both GitHub AND LinkedIn, say so directly
- Readiness score must be honest - most students are 20-45, not 70+
- The brutal_truth must name specific repos, specific weaknesses, and specific strengths
- Resume bullets must be rewritten from their actual README content and tech stacks
- Interview danger zones must name EXACT topics they'll be asked that their GitHub has zero evidence for

Respond ONLY with valid JSON, no markdown, no explanation outside the JSON:

{{
  "readiness_score": <float 0-100, be harsh - 0-30 is junior with gaps, 30-60 is junior ready, 60-80 is mid-level, 80+ is strong>,
  
  "github_summary": "<3 sentences max. What does this person's GitHub ACTUALLY tell you? Name specific repos. What pattern do you see in their work - breadth vs depth, project completion rate, documentation habits>",
  
  "linkedin_summary": "<2 sentences. What does their career/education trajectory tell you. Be specific about their roles and companies>",
  
  "skill_scores": {{
    "<each skill from required_skills>": <inferred score 0-5 based on evidence>
  }},
  
  "gap_analysis": [
    {{
      "skill": "<skill name>",
      "inferred_level": <0-5>,
      "required_level": <from required_skills>,
      "status": "<Missing|Weak|Developing|Sufficient|Strong>",
      "evidence": "<MUST name specific repos or LinkedIn entries. If missing say 'No evidence in GitHub or LinkedIn'. Never be vague.>",
      "gap_size": <required_level minus inferred_level, can be negative if exceeds requirement>,
      "priority_rank": <1=most urgent to fix>,
      "specific_action": "<Concrete action naming their actual repos where relevant. Not 'learn SQL'. Say 'You have zero database repos - build a CRUD app with PostgreSQL, start from your {{repo_name}} project and add a database layer'>"
    }}
  ],
  
  "roadmap": [
    {{
      "week_range": "Week 1-2",
      "skill_focus": "<skill name>",
      "project_to_build": "<exact project description tailored to their existing work - mention their repos by name where relevant>",
      "why_now": "<why this skill first, for THIS person specifically - reference their profile>",
      "success_metric": "<how they'll know they've done it - specific and measurable>"
    }}
  ],
  
  "resume_bullets": [
    {{
      "repo_name": "<name>",
      "repo_url": "<url>",
      "is_resume_worthy": <true/false>,
      "bullets": [
        "Built <specific feature> using <specific tech from their languages_breakdown> achieving <outcome or scale>"
      ],
      "why_worth_adding": "<one sentence: what this project proves to a hiring manager>"
    }}
  ],
  
  "interview_report": {{
    "overall_interview_readiness": "<Weak|Below Average|Average|Above Average|Strong>",
    "ready_topics": [
      {{
        "topic": "<topic they can confidently discuss>",
        "evidence": "<which repos prove this>"
      }}
    ],
    "danger_zones": [
      {{
        "topic": "<topic they WILL be asked for {target_role} but have ZERO evidence for>",
        "why_asked": "<why interviewers ask this for this role>",
        "how_to_prepare": "<specific resource or mini-project, 1 sentence>"
      }}
    ],
    "sample_questions": [
      {{
        "question": "<realistic interview question for {target_role}>",
        "difficulty": "<Easy|Medium|Hard>",
        "can_they_answer": "<Yes/Partially/No>",
        "their_situation": "<honest: what from their background helps or hurts here. Name specific repos.>"
      }}
    ]
  }},
  
  "brutal_truth": "<One paragraph. Hiring manager voice. No softening. What is the single biggest thing holding them back? What would make you reject their resume in 30 seconds? What would make you call them? Name their specific repos. End with one thing they MUST do in the next 30 days.>"
}}"""

  client = Groq(api_key=settings.GROQ_API_KEY)
  response = client.chat.completions.create(
    model='llama-3.3-70b-versatile',
    messages=[{'role': 'user', 'content': prompt}],
    temperature=0.3,
    max_tokens=4000,
  )
  
  raw = response.choices[0].message.content
  tokens_used = response.usage.total_tokens
  
  clean = re.sub(r'^```json\s*|\s*```$', '', raw.strip(), flags=re.MULTILINE)
  data = json.loads(clean)
  
  report = AnalysisReport.objects.create(
    user=user,
    target_role=target_role,
    readiness_score=data['readiness_score'],
    github_stats=gh_stats,
    gap_analysis=data['gap_analysis'],
    roadmap=data['roadmap'],
    resume_bullets=data['resume_bullets'],
    interview_report=data['interview_report'],
    brutal_truth=data['brutal_truth'],
    github_summary=data['github_summary'],
    linkedin_summary=data.get('linkedin_summary',''),
    skill_scores=data.get('skill_scores', {}),
    tokens_used=tokens_used,
  )
  
  user.userprofile.last_analyzed = now()
  user.userprofile.save()
  return report

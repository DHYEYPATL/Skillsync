import json
import base64
import zipfile
import csv
import requests
from PyPDF2 import PdfReader
from datetime import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.contrib import messages
from django.utils.timezone import now
from core.models import UserProfile, GitHubRepo, LinkedInProfile, AnalysisReport, Resume
from core.utils.role_skills import ROLE_REQUIREMENTS
from core.utils.groq_analysis import run_analysis

def landing(request):
    if request.user.is_authenticated:
        return redirect('sync')
    return render(request, 'landing.html')

def register_view(request):
    if request.method == 'POST':
        u = request.POST.get('username')
        p = request.POST.get('password')
        if User.objects.filter(username=u).exists():
            messages.error(request, 'Username already exists')
        else:
            user = User.objects.create_user(username=u, password=p)
            UserProfile.objects.create(user=user)
            login(request, user)
            return redirect('setup')
    return render(request, 'register.html')

def login_view(request):
    if request.method == 'POST':
        u = request.POST.get('username')
        p = request.POST.get('password')
        user = authenticate(request, username=u, password=p)
        if user is not None:
            login(request, user)
            if not getattr(user, 'userprofile', None):
                UserProfile.objects.create(user=user)
            return redirect('sync')
        messages.error(request, 'Invalid credentials')
    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    return redirect('landing')

@login_required
def setup(request):
    if request.method == 'POST':
        gh = request.POST.get('github_username')
        role = request.POST.get('target_role')
        token = (request.POST.get('github_token') or '').strip()
        profile = request.user.userprofile
        profile.github_username = gh
        profile.target_role = role
        if token:
            profile.github_token = token
        profile.save()
        return redirect('sync')
    
    from core.models import TARGET_ROLE_CHOICES
    return render(request, 'setup.html', {'roles': TARGET_ROLE_CHOICES, 'has_token': bool(request.user.userprofile.github_token)})

@login_required
def sync_page(request):
    try:
        li = LinkedInProfile.objects.get(user=request.user)
    except LinkedInProfile.DoesNotExist:
        li = None
    try:
        resume = Resume.objects.get(user=request.user)
    except Resume.DoesNotExist:
        resume = None
    
    context = {
        'profile': request.user.userprofile,
        'linkedin': li,
        'resume': resume,
        'github_repos_count': GitHubRepo.objects.filter(user=request.user).count()
    }
    return render(request, 'sync.html', context)

@login_required
def sync_github(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid method'})
        
    profile = request.user.userprofile
    username = profile.github_username
    if not username:
        return JsonResponse({'success': False, 'error': 'GitHub username not set in profile. Please go to Setup.'})
        
    token = profile.github_token
    if not token:
        return JsonResponse({'success': False, 'error': 'Add a GitHub Personal Access Token in Setup.'})
        
    headers = {
        'Authorization': f'token {token}',
        'Accept': 'application/vnd.github.v3+json'
    }
    
    try:
        url = f'https://api.github.com/users/{username}/repos?per_page=100&sort=updated&type=owner'
        resp = requests.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 401:
            return JsonResponse({'success': False, 'error': 'Invalid GitHub token. Update it in Setup.'})
        if resp.status_code == 404:
            return JsonResponse({'success': False, 'error': f'GitHub user "{username}" not found'})
        if resp.status_code != 200:
            return JsonResponse({'success': False, 'error': f'GitHub API returned error {resp.status_code}'})
        
        repos = resp.json()
        if not isinstance(repos, list):
            return JsonResponse({'success': False, 'error': 'Unexpected response format from GitHub API'})
            
        synced_count = 0
        # Wrap database operations in a try-except to handle lock issues
        try:
            GitHubRepo.objects.filter(user=request.user).delete()
            
            for repo in repos:
                if repo.get('fork'):
                    continue  # skip forks
                    
                langs = {}
                lang_resp = requests.get(repo['languages_url'], headers=headers, timeout=5)
                if lang_resp.status_code == 200:
                    langs = lang_resp.json()
                    
                topics_resp = requests.get(
                    f"https://api.github.com/repos/{username}/{repo['name']}/topics",
                    headers={**headers, 'Accept': 'application/vnd.github.mercy-preview+json'},
                    timeout=5
                )
                topics = topics_resp.json().get('names', []) if topics_resp.status_code == 200 else []
                
                readme_text = ''
                readme_resp = requests.get(
                    f"https://api.github.com/repos/{username}/{repo['name']}/readme",
                    headers=headers,
                    timeout=5
                )
                if readme_resp.status_code == 200:
                    try:
                        content = readme_resp.json().get('content', '')
                        readme_text = base64.b64decode(content).decode('utf-8', errors='ignore')[:2000]
                    except:
                        pass
                        
                last_pushed = None
                if repo.get('pushed_at'):
                    last_pushed = datetime.strptime(repo['pushed_at'][:10], '%Y-%m-%d').date()
                created_at = None
                if repo.get('created_at'):
                    created_at = datetime.strptime(repo['created_at'][:10], '%Y-%m-%d').date()
                    
                GitHubRepo.objects.create(
                    user=request.user,
                    name=repo['name'],
                    description=repo.get('description') or '',
                    language=repo.get('language') or '',
                    html_url=repo['html_url'],
                    stars=repo.get('stargazers_count', 0),
                    forks=repo.get('forks_count', 0),
                    size_kb=repo.get('size', 0),
                    topics=topics,
                    languages_breakdown=langs,
                    readme_excerpt=readme_text,
                    last_pushed=last_pushed,
                    is_fork=repo.get('fork', False),
                    created_at=created_at,
                )
                synced_count += 1
                
            profile = request.user.userprofile
            profile.github_synced = True
            profile.save()
            return JsonResponse({'success': True, 'repos_synced': synced_count})
            
        except Exception as db_err:
            return JsonResponse({'success': False, 'error': f'Database error: {str(db_err)}. This often happens if the database file is locked by OneDrive.'})
            
    except requests.exceptions.RequestException as e:
        return JsonResponse({'success': False, 'error': f'Network error: {str(e)}'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Unexpected error: {str(e)}'})

@login_required
def upload_linkedin(request):
    if request.method != 'POST':
        return redirect('sync')
        
    zip_file = request.FILES.get('linkedin_zip')
    if not zip_file:
        messages.error(request, 'Please upload your LinkedIn data ZIP file')
        return redirect('sync')
        
    try:
        with zipfile.ZipFile(zip_file, 'r') as z:
            file_names = z.namelist()
            
            def read_csv(filename_contains):
                match = next((f for f in file_names if filename_contains.lower() in f.lower()), None)
                if not match: return []
                with z.open(match) as f:
                    content = f.read().decode('utf-8', errors='ignore')
                    lines = content.split('\n')
                    csv_start = next((i for i, l in enumerate(lines) if ',' in l), 0)
                    reader = csv.DictReader(lines[csv_start:])
                    return list(reader)
                    
            def read_profile():
                match = next((f for f in file_names if 'Profile.csv' in f or 'profile.csv' in f), None)
                if not match: return {}
                with z.open(match) as f:
                    content = f.read().decode('utf-8', errors='ignore')
                    lines = content.split('\n')
                    csv_start = next((i for i, l in enumerate(lines) if ',' in l), 0)
                    rows = list(csv.DictReader(lines[csv_start:]))
                    return rows[0] if rows else {}
                    
            profile_row = read_profile()
            positions_rows = read_csv('Position')
            education_rows = read_csv('Education')
            skills_rows = read_csv('Skill')
            cert_rows = read_csv('Certification')
            lang_rows = read_csv('Language')
            
            experiences = []
            for row in positions_rows:
                title = row.get('Title') or row.get('title') or ''
                company = row.get('Company Name') or row.get('company') or ''
                if title or company:
                    experiences.append({
                        'title': title,
                        'company': company,
                        'location': row.get('Location', ''),
                        'started': row.get('Started On', ''),
                        'finished': row.get('Finished On', 'Present'),
                        'description': row.get('Description', '')[:500],
                    })
                    
            education = []
            for row in education_rows:
                school = row.get('School Name') or row.get('school', '')
                if school:
                    education.append({
                        'school': school,
                        'degree': row.get('Degree Name', ''),
                        'field': row.get('Field Of Study', ''),
                        'started': row.get('Start Date', ''),
                        'ended': row.get('End Date', ''),
                        'activities': row.get('Activities', '')[:300],
                    })
                    
            skills = [r.get('Name', '') for r in skills_rows if r.get('Name')]
            certifications = [r.get('Name', '') for r in cert_rows if r.get('Name')]
            languages = [r.get('Name', '') for r in lang_rows if r.get('Name')]
            
            first_name = profile_row.get('First Name', '')
            last_name = profile_row.get('Last Name', '')
            headline = profile_row.get('Headline', '')
            summary = profile_row.get('Summary', '')[:800]
            
            LinkedInProfile.objects.update_or_create(
                user=request.user,
                defaults={
                    'full_name': f'{first_name} {last_name}'.strip(),
                    'headline': headline,
                    'summary': summary,
                    'location': profile_row.get('Geo Location', ''),
                    'experiences': experiences,
                    'education': education,
                    'skills': skills,
                    'certifications': certifications,
                    'languages': languages,
                }
            )
            
            request.user.userprofile.linkedin_uploaded = True
            request.user.userprofile.save()
            messages.success(request, f'LinkedIn profile loaded - {len(experiences)} positions, {len(skills)} skills found')
            
    except zipfile.BadZipFile:
        messages.error(request, 'Invalid ZIP file. Download fresh from LinkedIn.')
    except Exception as e:
            messages.error(request, f'Parse error: {str(e)}')
        
    return redirect('sync')


@login_required
def upload_resume(request):
    if request.method != 'POST':
        return redirect('sync')
        
    pdf_file = request.FILES.get('resume_pdf')
    if not pdf_file:
        messages.error(request, 'Please upload your resume as a PDF file')
        return redirect('sync')
    if not pdf_file.name.lower().endswith('.pdf'):
        messages.error(request, 'Only PDF files are supported for resumes')
        return redirect('sync')

    try:
        reader = PdfReader(pdf_file)
        pages = []
        for page in reader.pages:
            pages.append(page.extract_text() or '')
        text = '\n'.join(pages)[:30000]  # cap to keep prompt size reasonable

        Resume.objects.update_or_create(
            user=request.user,
            defaults={
                'file_name': pdf_file.name,
                'text': text,
                'page_count': len(reader.pages),
            }
        )
        request.user.userprofile.resume_uploaded = True
        request.user.userprofile.save()
        messages.success(request, f'Resume uploaded - {len(reader.pages)} pages parsed')
    except Exception as e:
        messages.error(request, f'Could not read PDF: {str(e)}')
    return redirect('sync')

@login_required
def analyze(request):
    if request.method != 'POST':
        return redirect('sync')
        
    profile = request.user.userprofile
    if not profile.github_synced:
        messages.error(request, 'Sync your GitHub first')
        return redirect('sync')
        
    try:
        report = run_analysis(request.user)
        return redirect('report_detail', pk=report.pk)
    except json.JSONDecodeError:
        messages.error(request, 'AI response parse error - try again')
        return redirect('sync')
    except Exception as e:
        messages.error(request, f'Analysis failed: {str(e)}')
        return redirect('sync')

@login_required
def latest_report(request):
    rep = AnalysisReport.objects.filter(user=request.user).first()
    if rep:
        return redirect('report_detail', pk=rep.pk)
    messages.info(request, 'No reports yet.')
    return redirect('sync')

@login_required
def report_detail(request, pk):
    report = get_object_or_404(AnalysisReport, pk=pk, user=request.user)
    role_reqs = ROLE_REQUIREMENTS.get(report.target_role, {})
    skill_scores = report.skill_scores or {}
    required_scores = [role_reqs.get(skill, 3) for skill in skill_scores.keys()]
    
    context = {
        'report': report,
        'required_scores': json.dumps(required_scores),
    }
    return render(request, 'report.html', context)

@login_required
def history(request):
    reports = AnalysisReport.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'history.html', {'reports': reports})

from core.models import GitHubRepo, LinkedInProfile
from datetime import date, timedelta, datetime

def compute_github_stats(user):
  repos = GitHubRepo.objects.filter(user=user)
  if not repos.exists():
    return {}
  
  all_langs = {}
  for r in repos:
    for lang, bytes_count in r.languages_breakdown.items():
      all_langs[lang] = all_langs.get(lang, 0) + bytes_count
  
  total_bytes = sum(all_langs.values()) or 1
  lang_percentages = {lang: round(b/total_bytes*100, 1) for lang, b in 
                      sorted(all_langs.items(), key=lambda x: -x[1])[:10]}
  
  all_topics = []
  for r in repos:
    all_topics.extend(r.topics)
  topic_freq = {}
  for t in all_topics:
    topic_freq[t] = topic_freq.get(t, 0) + 1
  
  recent_cutoff = date.today() - timedelta(days=180)
  active_repos = [r for r in repos if r.last_pushed and r.last_pushed >= recent_cutoff]
  
  starred = sorted(repos, key=lambda r: -r.stars)[:3]
  
  return {
    'total_repos': repos.count(),
    'active_last_6mo': len(active_repos),
    'language_breakdown_percent': lang_percentages,
    'primary_language': max(all_langs, key=all_langs.get) if all_langs else 'None',
    'top_topics': sorted(topic_freq.items(), key=lambda x: -x[1])[:10],
    'total_stars': sum(r.stars for r in repos),
    'has_readme_count': sum(1 for r in repos if len(r.readme_excerpt) > 100),
    'top_starred_repos': [{'name': r.name, 'stars': r.stars, 'desc': r.description[:100]} for r in starred],
    'avg_repo_size_kb': round(sum(r.size_kb for r in repos) / repos.count()),
    'diversity_score': len(all_langs),  # how many different languages used
  }

def compute_linkedin_stats(user):
  try:
    li = LinkedInProfile.objects.get(user=user)
  except LinkedInProfile.DoesNotExist:
    return {}
  
  def parse_year(date_str):
    if not date_str:
      return None
    for fmt in ['%b %Y', '%Y', '%m/%Y']:
      try:
        return datetime.strptime(date_str.strip(), fmt).year
      except:
        continue
    return None
  
  years_experience = 0
  roles = []
  for exp in li.experiences:
    roles.append(exp.get('title', ''))
    start = parse_year(exp.get('started', ''))
    end_str = exp.get('finished', 'Present')
    end = datetime.now().year if end_str == 'Present' else parse_year(end_str)
    if start and end:
      years_experience += max(0, end - start)
  
  return {
    'name': li.full_name,
    'headline': li.headline,
    'total_positions': len(li.experiences),
    'years_experience': years_experience,
    'roles_held': roles,
    'companies': [e.get('company', '') for e in li.experiences],
    'education': li.education,
    'skills_count': len(li.skills),
    'skills_listed': li.skills[:30],
    'certifications': li.certifications,
    'languages': li.languages,
    'has_summary': bool(li.summary),
  }

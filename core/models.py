from django.db import models
from django.contrib.auth.models import User


TARGET_ROLE_CHOICES = [
    ('Backend Developer', 'Backend Developer'),
    ('Frontend Developer', 'Frontend Developer'),
    ('Full Stack Developer', 'Full Stack Developer'),
    ('Data Analyst', 'Data Analyst'),
    ('ML Engineer', 'ML Engineer'),
    ('DevOps Engineer', 'DevOps Engineer'),
    ('Android Developer', 'Android Developer'),
    ('iOS Developer', 'iOS Developer'),
    ('Cloud Engineer', 'Cloud Engineer'),
    ('Cybersecurity Analyst', 'Cybersecurity Analyst'),
]


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='userprofile')
    github_username = models.CharField(max_length=100, blank=True)
    github_token = models.CharField(max_length=200, blank=True)
    target_role = models.CharField(max_length=50, choices=TARGET_ROLE_CHOICES, default='Full Stack Developer')
    linkedin_uploaded = models.BooleanField(default=False)
    resume_uploaded = models.BooleanField(default=False)
    github_synced = models.BooleanField(default=False)
    last_analyzed = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.target_role}"


class GitHubRepo(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='github_repos')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default='')
    language = models.CharField(max_length=100, blank=True, default='')
    html_url = models.URLField(max_length=500)
    stars = models.IntegerField(default=0)
    forks = models.IntegerField(default=0)
    size_kb = models.IntegerField(default=0)
    topics = models.JSONField(default=list)
    languages_breakdown = models.JSONField(default=dict)
    readme_excerpt = models.TextField(blank=True, default='')
    last_pushed = models.DateField(null=True, blank=True)
    is_fork = models.BooleanField(default=False)
    created_at = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['-stars', '-last_pushed']

    def __str__(self):
        return f"{self.name} ({self.language})"


class LinkedInProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='linkedin_profile')
    full_name = models.CharField(max_length=200, blank=True)
    headline = models.CharField(max_length=300, blank=True)
    summary = models.TextField(blank=True)
    location = models.CharField(max_length=200, blank=True)
    experiences = models.JSONField(default=list)
    education = models.JSONField(default=list)
    skills = models.JSONField(default=list)
    certifications = models.JSONField(default=list)
    languages = models.JSONField(default=list)
    uploaded_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.full_name} - LinkedIn"


class Resume(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='resume')
    file_name = models.CharField(max_length=255, blank=True)
    text = models.TextField(blank=True)
    page_count = models.IntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - Resume"


class AnalysisReport(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='analysis_reports')
    created_at = models.DateTimeField(auto_now_add=True)
    target_role = models.CharField(max_length=50)
    readiness_score = models.FloatField(default=0)
    github_stats = models.JSONField(default=dict)
    gap_analysis = models.JSONField(default=list)
    roadmap = models.JSONField(default=list)
    resume_bullets = models.JSONField(default=list)
    interview_report = models.JSONField(default=dict)
    brutal_truth = models.TextField(blank=True)
    github_summary = models.TextField(blank=True)
    linkedin_summary = models.TextField(blank=True)
    skill_scores = models.JSONField(default=dict)
    groq_model_used = models.CharField(max_length=100, default='llama-3.3-70b-versatile')
    tokens_used = models.IntegerField(default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.target_role} - {self.readiness_score}%"

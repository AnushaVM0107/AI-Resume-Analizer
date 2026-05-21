from flask import Flask, render_template, request, redirect, session, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename

import os
import re
import time
import pdfplumber

from google import genai
import requests

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer
)

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter

app = Flask(__name__)

# =========================================
# SECRET KEY
# =========================================

app.secret_key = "secretkey123"

# =========================================
# GEMINI API KEY
# =========================================

GEMINI_API_KEY = "AIzaSyA6Dvl5elZekJ89p67oiFxRO6aMUDrzVjI"

ADZUNA_APP_ID = "b434be6d"

ADZUNA_APP_KEY = "d13771f61a65cccce59488974fb98f43"

# =========================================
# UPLOAD FOLDER
# =========================================

UPLOAD_FOLDER = 'static/uploads'

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# =========================================
# DATABASE CONFIG
# =========================================

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# =========================================
# USER MODEL
# =========================================

class User(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    email = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    password = db.Column(
        db.String(100),
        nullable=False
    )

# =========================================
# RESUME MODEL
# =========================================

class Resume(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_email = db.Column(
        db.String(100)
    )

    filename = db.Column(
        db.String(200)
    )

    score = db.Column(
        db.Integer
    )

    skills = db.Column(
        db.Text
    )

    candidate_name = db.Column(
        db.String(200)
    )

    candidate_email = db.Column(
        db.String(200)
    )

    candidate_phone = db.Column(
        db.String(100)
    )

    education = db.Column(
        db.Text
    )

    experience = db.Column(
        db.Text
    )

# =========================================
# HOME PAGE
# =========================================

@app.route('/')
def home():

    return render_template('index.html')

# =========================================
# REGISTER
# =========================================

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        email = request.form['email']

        password = request.form['password']

        existing_user = User.query.filter_by(
            email=email
        ).first()

        if existing_user:

            return "User already exists!"

        new_user = User(
            email=email,
            password=password
        )

        db.session.add(new_user)

        db.session.commit()

        return redirect('/login')

    return render_template('register.html')

# =========================================
# LOGIN
# =========================================

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form['email']

        password = request.form['password']

        user = User.query.filter_by(
            email=email,
            password=password
        ).first()

        if user:

            session['user'] = user.email

            return redirect('/dashboard')

        else:

            return "Invalid Email or Password"

    return render_template('login.html')

# =========================================
# DASHBOARD
# =========================================

@app.route('/dashboard')
def dashboard():

    if 'user' not in session:

        return redirect('/login')

    resumes = Resume.query.filter_by(
        user_email=session['user']
    ).all()

    return render_template(
        'dashboard.html',
        resumes=resumes
    )

# =========================================
# ANALYZE RESUME
# =========================================

@app.route('/analyze', methods=['POST'])
def analyze():

    if 'user' not in session:

        return redirect('/login')

    # =========================================
    # FILE VALIDATION
    # =========================================

    if 'resume' not in request.files:

        return "No File Uploaded"

    file = request.files['resume']

    if file.filename == '':

        return "No Selected File"

    if not file.filename.endswith('.pdf'):

        return "Only PDF Files Allowed"

    # =========================================
    # SAVE FILE
    # =========================================

    unique_filename = str(
        int(time.time())
    ) + "_" + secure_filename(file.filename)

    filepath = os.path.join(
        app.config['UPLOAD_FOLDER'],
        unique_filename
    )

    file.save(filepath)

    # =========================================
    # PDF EXTRACTION
    # =========================================

    extracted_text = ""

    try:

        with pdfplumber.open(filepath) as pdf:

            for page in pdf.pages:

                text = page.extract_text()

                if text:

                    extracted_text += text

    except:

        return "Error Reading PDF"

    resume_text = extracted_text.lower()

    # =========================================
    # PROFILE EXTRACTION
    # =========================================

    lines = extracted_text.split('\n')

    candidate_name = "Unknown Candidate"

    if len(lines) > 0:

        candidate_name = lines[0][:50]

    # =========================================
    # EMAIL EXTRACTION
    # =========================================

    email_match = re.search(
        r'[\w\.-]+@[\w\.-]+',
        extracted_text
    )

    if email_match:

        candidate_email = email_match.group(0)

    else:

        candidate_email = "Not Found"

    # =========================================
    # PHONE EXTRACTION
    # =========================================

    phone_match = re.search(
        r'\b\d{10}\b',
        extracted_text
    )

    if phone_match:

        candidate_phone = phone_match.group(0)

    else:

        candidate_phone = "Not Found"

    # =========================================
    # EDUCATION EXTRACTION
    # =========================================

    education = "Education details not detected"

    education_keywords = [

        "btech",
        "b.e",
        "mtech",
        "degree",
        "college",
        "university"
    ]

    for line in lines:

        for keyword in education_keywords:

            if keyword in line.lower():

                education = line

                break

    # =========================================
    # EXPERIENCE EXTRACTION
    # =========================================

    experience = "No experience detected"

    for line in lines:

        if "experience" in line.lower():

            experience = line

            break

    # =========================================
    # JOB DESCRIPTION
    # =========================================

    job_description = request.form.get(
        'job_description',
        ''
    ).lower()

    # =========================================
    # ATS ANALYSIS
    # =========================================

    score = 0

    matched_skills = []

    suggestions = []

    skills = [

        "python",
        "flask",
        "django",
        "sql",
        "mysql",
        "html",
        "css",
        "javascript",
        "react",
        "nodejs",
        "mongodb",
        "machine learning",
        "java",
        "git",
        "github",
        "docker",
        "kubernetes",
        "aws",
        "api"
    ]

    for skill in skills:

        if skill in resume_text:

            matched_skills.append(skill)

            score += 3

    sections = [

        "education",
        "skills",
        "project",
        "experience",
        "internship",
        "certification"
    ]

    for section in sections:

        if section in resume_text:

            score += 5

    word_count = len(resume_text.split())

    if word_count > 500:

        score += 15

    elif word_count > 250:

        score += 10

    else:

        suggestions.append(
            "Resume content is too short"
        )

    # =========================================
    # JOB MATCHING
    # =========================================

    jd_skills = []

    matched_keywords = []

    missing_skills = []

    for skill in skills:

        if skill in job_description:

            jd_skills.append(skill)

    for skill in jd_skills:

        if skill in resume_text:

            matched_keywords.append(skill)

        else:

            missing_skills.append(skill)

    if len(jd_skills) > 0:

        match_percentage = int(

            (
                len(matched_keywords)
                /
                len(jd_skills)
            ) * 100
        )

    else:

        match_percentage = 0

    # =========================================
    # RECRUITER ANALYSIS
    # =========================================

    if match_percentage >= 80:

        recruiter_analysis = (
            "Strong candidate match for this role."
        )

    elif match_percentage >= 60:

        recruiter_analysis = (
            "Candidate partially matches role requirements."
        )

    else:

        recruiter_analysis = (
            "Candidate lacks several required skills."
        )

    # =========================================
    # GEMINI AI CAREER ENGINE
    # =========================================

    ai_prompt = f"""

Analyze this resume.

Resume:
{resume_text[:1000]}

Job Description:
{job_description[:300]}

Return:
- career roles
- missing skills
- salary
- recruiter feedback

Give concise output.
"""

    try:

        client = genai.Client (

            api_key="AIzaSyA6Dvl5elZekJ89p67oiFxRO6aMUDrzVjI"

            
        )

        response = client.models.generate_content(

            model="gemini-2.5-flash-lite",

            contents=ai_prompt
        )

        ai_career_feedback = response.text

    except Exception as e:

        ai_career_feedback = f"""

Gemini quota exceeded or API failed.

Fallback Analysis:

- Candidate has good technical fundamentals
- Improve cloud and DevOps skills
- Strong potential for backend/full stack roles
- Build more production-level projects

Error:
{str(e)}
"""

    # =========================================
    # INTERVIEW QUESTIONS
    # =========================================

    interview_questions = []

    if "python" in matched_skills:

        interview_questions.extend([

            "Explain Python decorators.",

            "Difference between list and tuple.",

            "What is Flask?"
        ])

    if "sql" in matched_skills:

        interview_questions.extend([

            "Explain normalization.",

            "Difference between INNER JOIN and LEFT JOIN."
        ])

    if "react" in matched_skills:

        interview_questions.extend([

            "What are React Hooks?",

            "Explain Virtual DOM."
        ])

    interview_questions.extend([

        "Tell me about yourself.",

        "Why should we hire you?"
    ])

    # =========================================
    # FINAL FEEDBACK
    # =========================================

    if score >= 85:

        suggestions.append(
            "Excellent resume structure and strong technical profile."
        )

    elif score >= 70:

        suggestions.append(
            "Good resume but can be improved further."
        )

    else:

        suggestions.append(
            "Resume needs optimization and better ATS structure."
        )

    # =========================================
    # SAVE HISTORY
    # =========================================

    new_resume = Resume(

        user_email=session['user'],

        filename=unique_filename,

        score=score,

        skills=", ".join(matched_skills),

        candidate_name=candidate_name,

        candidate_email=candidate_email,

        candidate_phone=candidate_phone,

        education=education,

        experience=experience
    )

    db.session.add(new_resume)

    db.session.commit()

    # =========================================
    # RESULT PAGE
    # =========================================

    return render_template(

        'result.html',

        score=score,

        skills=matched_skills,

        suggestions=suggestions,

        match_percentage=match_percentage,

        missing_skills=missing_skills,

        matched_keywords=matched_keywords,

        recruiter_analysis=recruiter_analysis,

        candidate_name=candidate_name,

        candidate_email=candidate_email,

        candidate_phone=candidate_phone,

        education=education,

        experience=experience,

        interview_questions=interview_questions,

        ai_career_feedback=ai_career_feedback
    )

# =========================================
# AI RESUME BUILDER
# =========================================

@app.route('/resume-builder', methods=['GET', 'POST'])
def resume_builder():

    if 'user' not in session:

        return redirect('/login')

    if request.method == 'POST':

        name = request.form['name']

        email = request.form['email']

        phone = request.form['phone']

        skills = request.form['skills']

        education = request.form['education']

        projects = request.form['projects']

        experience = request.form['experience']

        # =========================================
        # PDF GENERATION
        # =========================================

        pdf_path = "static/generated_resume.pdf"

        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=letter
        )

        styles = getSampleStyleSheet()

        content = []

        content.append(

            Paragraph(

                f"<font size=22><b>{name}</b></font>",

                styles['Title']
            )
        )

        content.append(
            Spacer(1, 20)
        )

        content.append(

            Paragraph(

                f"<b>Email:</b> {email}",

                styles['BodyText']
            )
        )

        content.append(

            Paragraph(

                f"<b>Phone:</b> {phone}",

                styles['BodyText']
            )
        )

        content.append(
            Spacer(1, 20)
        )

        content.append(

            Paragraph(

                "<b>Skills</b>",

                styles['Heading2']
            )
        )

        content.append(

            Paragraph(
                skills,
                styles['BodyText']
            )
        )

        content.append(
            Spacer(1, 15)
        )

        content.append(

            Paragraph(

                "<b>Education</b>",

                styles['Heading2']
            )
        )

        content.append(

            Paragraph(
                education,
                styles['BodyText']
            )
        )

        content.append(
            Spacer(1, 15)
        )

        content.append(

            Paragraph(

                "<b>Projects</b>",

                styles['Heading2']
            )
        )

        content.append(

            Paragraph(
                projects,
                styles['BodyText']
            )
        )

        content.append(
            Spacer(1, 15)
        )

        content.append(

            Paragraph(

                "<b>Experience</b>",

                styles['Heading2']
            )
        )

        content.append(

            Paragraph(
                experience,
                styles['BodyText']
            )
        )

        doc.build(content)

        return send_file(
            pdf_path,
            as_attachment=True
        )

    return render_template(
        'resume_builder.html'
    )
# =========================================
# LIVE JOB RECOMMENDATION
# =========================================

@app.route('/jobs')
def jobs():

    if 'user' not in session:

        return redirect('/login')

    latest_resume = Resume.query.filter_by(

        user_email=session['user']

    ).order_by(

        Resume.id.desc()

    ).first()

    if not latest_resume:

        return "No Resume Found"

    skills = latest_resume.skills

    search_query = request.args.get(

    'domain',

    skills.split(",")[0]
)

    url = f"https://api.adzuna.com/v1/api/jobs/in/search/1"

    params = {

        "app_id": ADZUNA_APP_ID,

        "app_key": ADZUNA_APP_KEY,

        "results_per_page": 10,

        "what": search_query,

        "content-type": "application/json"
    }

    try:

        response = requests.get(

            url,

            params=params
        )

        data = response.json()

        jobs = data.get(
            'results',
            []
        )

    except Exception as e:

        jobs = []

        print(e)

    return render_template(

        'jobs.html',

        jobs=jobs,

        search_query=search_query
    )
# =========================================
# ADMIN DASHBOARD
# =========================================

@app.route('/admin')
def admin():

    if 'user' not in session:

        return redirect('/login')

    resumes = Resume.query.order_by(
        Resume.score.desc()
    ).all()

    total_candidates = len(resumes)

    avg_score = 0

    if total_candidates > 0:

        avg_score = int(

            sum(r.score for r in resumes)
            /
            total_candidates
        )

    top_candidates = resumes[:5]

    return render_template(

        'admin.html',

        resumes=resumes,

        total_candidates=total_candidates,

        avg_score=avg_score,

        top_candidates=top_candidates
    )

# =========================================
# LOGOUT
# =========================================

@app.route('/logout')
def logout():

    session.pop('user', None)

    return redirect('/login')

# =========================================
# MAIN
# =========================================

if __name__ == '__main__':

    with app.app_context():

        db.create_all()

    app.run(debug=True)
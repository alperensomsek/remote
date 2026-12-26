"""Aday profili (ALgpt profile_data.py'den, 4 Aralık 2026 CV'si) + uzaktan AI eğitimi rolleri.

AI modeli (eslestirici.py) ilanları bu metinlerle karşılaştırır. CV değişirse SADECE bu dosyayı güncelle.
İletişim bilgisi yok: bu bot yalnızca ilan bulur ve Telegram'a yollar.
"""

SUMMARY = "Analytical professional with a Master's in Computer Science (GPA 4.75/5.0), a Bachelor's in Mathematics and 2 years at Amazon as Compliance Associate. Browser-based automation tool that auto-classifies safety policy violations (audit time from 5-10 minutes to 10-15 seconds per case); analyzed 1,000+ cases monthly in Python; Power BI dashboards for EMEA/US risk teams; root cause analysis (5 Whys) of recurring audit errors; OCR translation project across 4+ teams, reporting on 400+ documents, error rates down 90%; product compliance review against EMEA/US regulations and safety standards; SOP-based mentoring. Process improvement, quality assurance, risk management, data validation. SQL, Excel (VBA, macros), JavaScript, AI tools, AI-assisted development, prompt engineering, Agile/Kanban; Git/GitHub, VS Code, Jira, CI/CD, PowerApps, ChatGPT, Claude Code. Junior to mid-level analyst, specialist or associate. English C1, Turkish native, Polish A2. Bachelor's in Mathematics: previously did remote AI training work for Snorkel AI (writing and solving math problems for LLMs)."

TARGET_ROLES = ['Compliance Analyst / Compliance Specialist: compliance checks, policy controls, audits, reporting.',
 'Product Compliance / Policy Specialist: reviewing products against regulations, safety standards and policies.',
 'Risk Analyst: risk team support, controls, audit error analysis, risk reporting, KYC/AML screening.',
 'Operations Analyst: analyze operational data, improve workflows and procedures, reporting in Excel and Power BI.',
 'Process Improvement Specialist: root cause analysis, error rate reduction, workflow automation, service quality.',
 'Data Analyst / Business Analyst: SQL, Python, Power BI dashboards, data analysis and insights for stakeholders.',
 'Quality Analyst / Quality Assurance Specialist: quality audits, policy and safety reviews, error analysis, data '
 'validation.',
 'Automation / QA Automation Specialist: Python scripts, test automation, workflow automation, browser automation.',
 'Turkish-speaking specialist: customer, operations or content role requiring native Turkish and English.',
 'Junior Python Developer: Python, JavaScript, AI-assisted development, automation tools, Git.',
 'AI Trainer / AI Tutor (Mathematics): writing and solving math problems, evaluating LLM answers step by step, RLHF, '
 'grading model reasoning, creating challenging STEM prompts; remote contract work like Snorkel AI, Outlier, Mercor.',
 'Turkish language AI specialist: Turkish annotation, evaluation, transcription, translation review and prompt '
 'writing for LLMs; native Turkish with English.',
 'Data annotator / LLM evaluator / search quality rater: labeling data, rating model outputs, following guidelines, '
 'quality checks, remote freelance.',
 'Trust & Safety / Content Moderation / Fraud Analyst: policy enforcement, investigations, KYC/AML, risk signals.',
 'Online mathematics tutor: teaching math and statistics to students remotely.']

CV_SKILLS = ['5 whys', 'agile', 'ai', 'aml', 'annotation', 'audit', 'auditing', 'automation', 'chatgpt', 'ci/cd', 'claude code',
 'compliance', 'dashboards', 'data analysis', 'data validation', 'data visualization', 'english', 'excel', 'git',
 'github', 'javascript', 'jira', 'kanban', 'kyc', 'llm', 'macros', 'mathematics', 'mentoring', 'microsoft office',
 'ocr', 'power bi', 'powerapps', 'process improvement', 'prompt engineering', 'python', 'quality assurance',
 'reporting', 'risk management', 'rlhf', 'root cause analysis', 'sop', 'sql', 'statistics', 'training', 'turkish',
 'vba', 'vs code']

SKILL_VOCAB = ['.net', '5 whys', 'accounting', 'agile', 'ai', 'airflow', 'alteryx', 'aml', 'android', 'android studio', 'angular',
 'annotation', 'api', 'audit', 'auditing', 'automation', 'aws', 'azure', 'bash', 'bigquery', 'c#', 'c++', 'capa',
 'chatgpt', 'ci/cd', 'claude code', 'compliance', 'confluence', 'css', 'cypress', 'dashboards', 'data analysis',
 'data validation', 'data visualization', 'data warehouse', 'databricks', 'dbt', 'docker', 'english', 'etl', 'excel',
 'fastapi', 'gcp', 'gdpr', 'german', 'git', 'github', 'html', 'ifrs', 'internal audit', 'iso 27001', 'java',
 'javascript', 'jira', 'jupyter', 'kaizen', 'kanban', 'kotlin', 'kpi', 'kubernetes', 'kyc', 'latex', 'lean', 'linux',
 'llm', 'looker', 'machine learning', 'macros', 'mathematics', 'mentoring', 'microsoft office', 'node.js', 'numpy',
 'ocr', 'oracle', 'pandas', 'pareto', 'pivot tables', 'playwright', 'polish', 'postman', 'power bi', 'power query',
 'powerapps', 'process improvement', 'prompt engineering', 'pytest', 'python', 'qlik', 'quality assurance',
 'quality control', 'r', 'react', 'reporting', 'rest api', 'risk assessment', 'risk management', 'rlhf',
 'root cause analysis', 'salesforce', 'sap', 'sas', 'scrum', 'selenium', 'servicenow', 'six sigma', 'sla',
 'snowflake', 'sop', 'sox', 'spark', 'spss', 'sql', 'statistics', 'tableau', 'terraform', 'training', 'turkish',
 'typescript', 'vba', 'vlookup', 'vs code',
 # 26.12.2026: CV'de olmayan yaygın kurumsal programlar ("bilinmeyen araç" cezası için)
 'workday', 'netsuite', 'quickbooks', 'xero', 'hubspot', 'zendesk', 'figma', 'photoshop', 'autocad', 'matlab',
 'stata', 'google ads', 'shopify', 'wordpress', 'dynamics 365', 'guidewire', 'murex', 'bloomberg terminal',
 'veeva', 'medidata', 'actimize', 'fenergo', 'world-check', 'archer', 'onetrust', 'blackline', 'hyperion',
 'anaplan', 'adobe analytics', 'google analytics', 'mixpanel', 'amplitude', 'informatica']

# Yeniden sıralayıcıya (bge-reranker-v2-m3) "soru" olarak verilen kısa profil. Uzun metin bu modelde kötü sonuç verdi
# (23.12.2026 testi): kısa ve yoğun tut.
RERANK_SORGU = (
    "Job seeker: MSc Computer Science, BSc Mathematics, 2 years Amazon Compliance Associate (policy audits, risk, "
    "product compliance), data analysis with SQL, Excel, Power BI, Python; AI trainer experience writing and solving "
    "math problems for LLMs; native Turkish, fluent English; junior to mid level."
)

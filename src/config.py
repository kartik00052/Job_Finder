from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROFILE_PATH = BASE_DIR / "candidate_profile.json"
RESUME_PATH = BASE_DIR / "resume" / "kartikresume.pdf"
DATABASE_DIR = BASE_DIR / "database"
DB_PATH = DATABASE_DIR / "jobs.db"
OUTPUT_DIR = BASE_DIR / "output"
REPORT_PATH = OUTPUT_DIR / "jobs_dashboard.html"
SOURCE_AUDIT_PATH = OUTPUT_DIR / "source_audit.html"
COMPANY_DIRECTORY_PATH = OUTPUT_DIR / "company_directory.html"
PIPELINE_HEALTH_PATH = OUTPUT_DIR / "pipeline_health.html"
PIPELINE_HEALTH_JSON = OUTPUT_DIR / "pipeline_health.json"
LOGS_DIR = BASE_DIR / "logs"
CACHE_DIR = DATABASE_DIR / "cache"

APP_VERSION = "1.1.0"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT_SECONDS = 40.0
REQUEST_RETRIES = 2
MAX_CONCURRENCY = 6
MAX_JOBS_PER_SOURCE = 120
REPORT_LOOKBACK_DAYS = 45

ENABLED_SOURCES = [
    "internshala",
    "interndoor",
    "unstop",
    "hasjob",
    "ats",
    "community",
    "remoteok",
    "weworkremotely",
    "himalayas",
]

INTERNSHALA_CATEGORIES = [
    "python-internship",
    "software-development-internship",
    "machine-learning-internship",
    "artificial-intelligence-internship",
    "data-science-internship",
    "java-internship",
    "backend-development-internship",
    "rest-api-internship",
    "node-js-internship",
    "react-js-internship",
    "generative-ai-internship",
    "full-stack-development-internship",
]

INTERNSHALA_LOCATION_PAGES = [
    "python-internship-in-noida",
    "python-internship-in-delhi",
    "python-internship-in-gurgaon",
    "software-development-internship-in-noida",
    "software-development-internship-in-delhi",
    "software-development-internship-in-gurgaon",
    "machine-learning-internship-in-noida",
    "machine-learning-internship-in-delhi",
    "machine-learning-internship-in-gurgaon",
    "data-science-internship-in-noida",
    "data-science-internship-in-delhi",
    "data-science-internship-in-gurgaon",
    "artificial-intelligence-internship-in-noida",
    "artificial-intelligence-internship-in-delhi",
    "artificial-intelligence-internship-in-gurgaon",
]

ATS_COMPANIES = {
    "greenhouse": ["groww", "porter", "inmobi", "glance"],
    "lever": ["cred", "meesho", "mindtickle"],
    "ashby": ["sarvam", "atlan", "scaler"],
    "smartrecruiters": ["swiggy", "freshworks", "cars24", "unacademy", "whatfix"],
}

COMMUNITY_FEEDS = {
    "sarthz": "https://raw.githubusercontent.com/Sarthzk/internship-tracker/main/data/listings.json",
    "fresherflow": "https://raw.githubusercontent.com/FresherFlow/India-Jobs-Internships/main/data/jobs.json",
    "tivrin": "https://raw.githubusercontent.com/Tivrin/india-fresher-off-campus-jobs-2026/main/data/jobs.json",
}

NCR_CITIES = [
    "Noida",
    "Greater Noida",
    "Gurugram",
    "Gurgaon",
    "Delhi",
    "New Delhi",
    "Ghaziabad",
    "Faridabad",
    "Delhi NCR",
    "NCR",
]

NCR_TERMS = [city.lower() for city in NCR_CITIES] + [
    "gautam buddha nagar",
    "sonipat",
    "rohtak",
    "meerut",
]

INDIA_TERMS = [
    "india",
    "indian",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "pune",
    "mumbai",
    "chennai",
    "kolkata",
    "ahmedabad",
    "jaipur",
    "chandigarh",
    "indore",
    "kochi",
    "coimbatore",
    "noida",
    "gurugram",
    "gurgaon",
    "delhi",
    "ghaziabad",
    "faridabad",
    "asia",
    "worldwide",
    "anywhere",
    "global",
]

REMOTE_TERMS = [
    "remote",
    "work from home",
    "work-from-home",
    "wfh",
    "anywhere",
    "worldwide",
    "distributed",
    "telecommute",
]

TECH_TITLE_TERMS = [
    "software",
    "developer",
    "development",
    "engineer",
    "engineering",
    "programmer",
    "sde",
    "sdet",
    "python",
    "java",
    "javascript",
    "typescript",
    "react",
    "node",
    "backend",
    "back end",
    "frontend",
    "front end",
    "full stack",
    "fullstack",
    "api",
    "machine learning",
    "ml",
    "artificial intelligence",
    "ai",
    "deep learning",
    "data science",
    "data scientist",
    "data analyst",
    "data analytics",
    "data engineer",
    "analytics",
    "nlp",
    "computer vision",
    "llm",
    "generative ai",
    "genai",
    "agentic",
    "rag",
    "mlops",
    "devops",
    "cloud",
    "platform",
    "infrastructure",
    "database",
    "postgresql",
    "sql",
    "qa",
    "test automation",
    "automation",
    "cybersecurity",
    "security engineer",
    "computer science",
    "information technology",
]

ENTRY_TERMS = [
    "intern",
    "internship",
    "trainee",
    "apprentice",
    "apprenticeship",
    "graduate",
    "fresher",
    "entry level",
    "entry-level",
    "junior",
    "associate",
    "new grad",
    "campus",
    "2027",
    "2028",
]

SENIOR_TERMS = [
    "senior",
    "sr.",
    "sr ",
    "lead",
    "principal",
    "staff",
    "manager",
    "mgr",
    "director",
    "head of",
    "architect",
    "vp ",
    "vice president",
    "chief",
    "distinguished",
    "expert",
    "phd",
    "postdoc",
    "postdoctoral",
]

NON_TECH_TITLE_TERMS = [
    "sales",
    "inside sales",
    "business development",
    "marketing",
    "digital marketing",
    "content",
    "copywriter",
    "social media",
    "customer support",
    "customer service",
    "telecall",
    "bpo",
    "recruit",
    "human resources",
    "hr ",
    "finance",
    "accounting",
    "accounts",
    "legal",
    "clinical",
    "pharma",
    "civil",
    "mechanical",
    "electrical",
    "hardware",
    "cad",
    "bim",
    "video",
    "graphic",
    "designer",
    "ui/ux",
    "product design",
    "operations",
    "founder's office",
    "founders office",
    "growth",
    "brand",
    "relationship manager",
    "commission",
    "production",
    "manufacturing",
    "supply chain",
    "procurement",
    "teaching",
    "trainer",
    "faculty",
    "research associate",
    "assistant",
    "people",
    "coordinator",
    "administrative",
    "admin",
    "business analyst",
    "data entry",
    "back office",
    "field engineer",
    "design engineer",
    "sound",
    "process optimization",
    "general management",
    "invites",
    "fellow",
    "backtesting",
    "network engineer",
    "system administrator",
]

NON_TECH_COMPANY_TERMS = [
    "pharmaceutical",
    "pharma",
]

INELIGIBLE_TITLE_TERMS = [
    "post graduate",
    "postgraduate",
    "phd",
    "doctorate",
    "diploma",
]

SKILL_ALIASES = {
    "python": ["python"],
    "java": ["java"],
    "sql": ["sql", "postgresql", "mysql", "database"],
    "postgresql": ["postgresql", "postgres"],
    "pandas": ["pandas"],
    "pyspark": ["pyspark", "spark"],
    "etl": ["etl", "data pipeline", "data pipelines"],
    "eda": ["eda", "exploratory data analysis"],
    "pytorch": ["pytorch"],
    "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "hugging face": ["hugging face", "huggingface", "transformers"],
    "mlflow": ["mlflow"],
    "langgraph": ["langgraph"],
    "langchain": ["langchain"],
    "rag": ["rag", "retrieval augmented generation", "retrieval-augmented generation"],
    "embeddings": ["embedding", "embeddings"],
    "faiss": ["faiss", "vector database", "vector search"],
    "mcp": ["mcp", "model context protocol"],
    "fastapi": ["fastapi"],
    "spring boot": ["spring boot", "springboot"],
    "rest api": ["rest api", "rest apis", "restful", "api development"],
    "kafka": ["kafka"],
    "docker": ["docker", "container"],
    "ci/cd": ["ci/cd", "cicd", "continuous integration", "github actions"],
    "aws": ["aws", "amazon web services", "s3", "ec2", "lambda"],
    "react": ["react", "react.js", "reactjs"],
    "typescript": ["typescript"],
    "git": ["git", "github", "gitlab"],
    "pytest": ["pytest", "unit test", "testing"],
    "linux": ["linux", "unix"],
    "machine learning": ["machine learning", "ml", "supervised learning", "model training"],
    "deep learning": ["deep learning", "neural network", "neural networks"],
    "nlp": ["nlp", "natural language processing"],
    "data science": ["data science", "data scientist"],
    "data analysis": ["data analysis", "data analytics", "data analyst"],
    "generative ai": ["generative ai", "genai", "llm", "large language model"],
    "agentic ai": ["agentic", "ai agent", "ai agents", "langgraph"],
    "backend": ["backend", "back-end", "back end", "server-side"],
    "frontend": ["frontend", "front-end", "front end"],
    "full stack": ["full stack", "fullstack", "full-stack"],
}

TARGET_ROLE_WEIGHTS = {
    "machine learning": 25,
    "artificial intelligence": 24,
    "ai": 22,
    "data science": 22,
    "data analyst": 18,
    "data engineer": 20,
    "python": 20,
    "backend": 20,
    "software engineer": 20,
    "software developer": 20,
    "full stack": 18,
    "sde": 20,
    "sdet": 15,
    "graduate engineer trainee": 18,
    "associate software engineer": 18,
}

SOURCE_TRUST = {
    "greenhouse": 5,
    "lever": 5,
    "ashby": 5,
    "smartrecruiters": 5,
    "interndoor": 4,
    "internshala": 4,
    "unstop": 4,
    "hasjob": 3,
    "community_sarthz": 2,
    "community_fresherflow": 2,
    "community_tivrin": 2,
    "remoteok": 3,
    "weworkremotely": 3,
    "himalayas": 3,
    "hn_hiring": 2,
}

MATCH_WEIGHTS = {
    "skills": 35,
    "role": 25,
    "location": 15,
    "eligibility": 10,
    "employment": 5,
    "recency": 5,
    "trust": 5,
}

# --- Expansion (v1.1) -------------------------------------------------------
# Candidate eligibility used for transparent, explainable match gating.
CANDIDATE_GRAD_YEAR = 2028
MAX_EXPERIENCE_YEARS = 2

# Score -> qualitative tier. Kept in config so UI and tests stay in sync.
MATCH_TIERS = [
    (80, "Excellent match"),
    (65, "Strong match"),
    (50, "Moderate match"),
    (0, "Weak match"),
]

# Verified company registry (HQ / India HQ / NCR engineering office, evidence).
COMPANY_REGISTRY_PATH = BASE_DIR / "data" / "company_registry.json"

# Dedicated PPO classification levels (do not infer from company reputation).
PPO_LEVELS = {
    "confirmed": "Confirmed PPO",
    "conversion": "Full-time conversion mentioned",
    "mentioned": "PPO mentioned (unverified)",
    "unknown": "PPO unknown",
    "none": "No PPO evidence",
}


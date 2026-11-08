
cd E:\Alphax\AlphaX_ZeroTech

python -m venv venv-local

.\venv\Scripts\python.exe -m pip install --upgrade pip

.\venv\Scripts\python.exe -m pip install -r requirements.txt

.\venv\Scripts\python.exe -m flask --app app run --debug

## Manual content control

Public security tools, courses, threat intelligence, research, blogs, case studies,
news and downloads are stored in `data/manual_catalog.json`. PostgreSQL is not
required for the current release.

1. Open `/admin/setup` once to create the first administrator.
2. Sign in at `/admin/login`.
3. Use **Home, Services & Company** for public page copy.
4. Use the publishing sections for tools, courses, intelligence and resources.
5. For a news item, enable **Show headline in homepage live ticker** before publishing.

The administrator account, audit logs and contact enquiries continue to use the
local SQLite database. This separation keeps authentication data out of the public
content file while allowing a future catalogue migration to PostgreSQL.

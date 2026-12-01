
cd E:\Alphax\AlphaX_ZeroTech

uv run --no-project --python 3.12 --with-requirements requirements.txt uv run --python 3.12 --with-requirements requirements.txt app.py

## Upload changes to GitHub

Run these commands in PowerShell from the project folder. Review the files first
and stage only the changes you want to publish:

```powershell
git status --short
git add <file-or-folder>
git status --short
git commit -m "Describe your changes"
git push origin HEAD:main
```

```
git add README.md
git status --short
git commit -m "Document GitHub upload steps"
git push origin HEAD:main
```

Replace `<file-or-folder>` with a changed file or folder, such as `README.md`
or `templates/`, and repeat `git add` for other changes you want to include.
Check the second `git status --short` before committing. Do not stage `.env`,
database files, or logs. The push uploads commits to the GitHub `main` branch;
uncommitted changes are not uploaded.

## Manual content control

Training, its managed media, the Security Tools directory, the Threat Intelligence
Center and LIVE Updates use the existing SQLite database. Security Research, Blog &
Articles and Case Studies use dedicated editorial modules. Legacy threat reports
remain in `data/manual_catalog.json`. The public Resources, News and Downloads
sections have been retired.

1. Open `/admin/setup` once to create the first administrator.
2. Sign in at `/admin/login`.
3. Use **Home, Services & Company** for public page copy.
4. Use **Training Management** for training content and **Media Library** for its
   images, icons, videos and animations.
5. Use **LIVE Updates** to publish announcements on the Home Page.

### Training and media publishing

- `/training` is the public training page. Legacy course URLs redirect and
  legacy lessons remain in the existing catalogue for private reuse.
- Proposed domain, corporate and internship listings start as drafts. In
  **Training Management**, verify the details, select published assets and set
  the record status to **Published**. Internship applications additionally
  require a published opening, available positions, mentorship and a deadline.
- In **Media Library**, upload or edit an asset to create a draft. Preview the
  draft and use **Approve and publish draft** to publish it. Editing a published
  asset preserves its public version until approval. A published asset can be
  assigned to multiple Training records. A used asset requires a published
  replacement before archiving or unpublishing it.
- **Media Permissions** is available to Super Admin. Content Editor download
  and Admin bulk archive can be enabled per account within the role's limits.
  Training enquiry records and resumes require Super Admin access and are
  outside the media library. The Training request is stored even when a mail
  service is unavailable. This project has no configured Training mail sender.
- Video upload validation uses the bundled FFmpeg decoder. An optional
  `ALPHAX_FFPROBE` path can select an installed FFprobe executable instead.
  Set `ALPHAX_MEDIA_SCANNER` to a ClamAV executable if it is not installed as
  `clamscan` on the application PATH. Test uploads after configuring either
  external executable.

### Persistence, migration and recovery

Before upgrading, back up the SQLite database through SQLite's online backup
API and retain a copy of `data/manual_catalog.json` and existing upload
directories. New tables and starter Training records are initialized at app
startup without deleting the legacy course catalogue.

In production, point `ALPHAX_DATABASE` at a file on a persistent writable disk.
Use a single deployment instance for that SQLite database and keep its WAL
files on the same disk. Media bytes, versions, assignments and private
enquiries are included in the SQLite backup. Protect backups as private
administrator data. Restore offline from a matching database and file backup,
then run `PRAGMA integrity_check` and `PRAGMA foreign_key_check` before serving traffic.

Run the focused regression suite with:

```powershell
.venv/Scripts/python.exe -m pytest -q tests/test_training_media_portal.py
```

## Cyber Threat Intelligence Center

The public center is at `/threat-intelligence`. Incident analysis covers
documented cases from 2000 onward. The public dataset controls also provide
access to advisories and vulnerabilities. Older milestones and assessments are
retained in the editorial archive and by their existing direct links.
The curated data is not a global incident census. Counts describe published
records in the selected dataset and filter scope.
Year-only dates are excluded from month charts. A catalog addition date and a
publisher's disclosure date have separate meanings.

Global visualization uses public-domain Natural Earth land geometry. Pins
mark approximate centers of countries with explicitly mapped source regions.
The map caption reports records without a mapped country. The hero animation
and map pulses respect the display toggle and reduced-motion preferences.

Open **Threat Intelligence Center** in the admin sidebar. Editors can add
records manually, import UTF-8 JSON or CSV drafts, review batches, publish,
unpublish, archive, restore, and export JSON. Import accepts a JSON array, an
object containing a `records` array, or CSV with the same field names as JSON.
Required fields are `title`, `summary`, `date`, `source` and HTTPS `reference`.
Use the export to see supported fields and vocabulary. IDs and media attachments
are local to one installation and are excluded from export. Attach a visible,
published Media Library image and record its credit and usage rights.

A Super Admin can configure feed intervals, enable or suspend sources, and change
the hero copy or available chart views. Feeds use fixed publisher endpoints.
CISA KEV provides the current catalog snapshot. RSS and the GitHub reviewed
advisory API provide recent items within each publisher's feed window. At
ingestion, new items go into review and upstream changes remain queued until an
editor accepts or dismisses them. A failed fetch leaves the last published
editions and the last successful check intact.

Run one due-feed pass:

```powershell
uv run --no-project --python 3.12 --with-requirements requirements.txt python -m flask --app app threat-sync
```

For unattended updates, run the command at the top of this README as a
supervised worker with outbound HTTPS access. Alternatively, run the one-pass
command above on a schedule often enough for the configured intervals. The
worker and web process must use the same persistent `ALPHAX_DATABASE` on the
same host for SQLite deployments. The worker uses database leases and persistent backoff so repeated
invocations respect due times. Check **Feed and display settings** for errors and
published source freshness.

The archival Marconi photograph credits its original publication and links to
the Wikimedia Commons license record. The official GitHub wordmark comes from
the [GitHub Brand Toolkit](https://brand.github.com/foundations/logo) and links
to GitHub's advisory database.

```powershell
.venv/Scripts/python.exe -m pytest -q tests/test_intelligence_center.py
```

## Home Page LIVE Updates

Open **LIVE Updates** in the Admin Dashboard as an Admin or Super Admin. Publish a
standalone announcement or select an eligible public item. Authorized staff can use
**Show in LIVE Updates** on eligible publishing forms to use the global automatic
setting, customize the announcement or hide it. Automatic mode derives announcements
from the current published content, and the editor saves overrides in SQLite.
The permanent Threat Intelligence link remains first when the ticker is visible.

Start and expiry values in the editor use UTC. Home renders the initial announcements
on the server. The open page refreshes the feed every 20 seconds while visible and
again when the visitor returns to the tab. Deleting a LIVE item leaves its source
content intact. Icon uploads use Media Library validation and role permissions.

The app creates `live_updates`, `live_settings` and `live_events` when it initializes
the database. The upgrade is additive. Use persistent storage for `ALPHAX_DATABASE`
and for the existing file-backed catalog configured by `ALPHAX_MANUAL_CONTENT_FILE`.

On Threat Intelligence, the AlphaX map and circle chart use published database
records. For a map location, enter a source-reported affected country or provide
an affected location, coordinates and the official reference for those coordinates.
You can attach an approved Media Library asset as a company logo. CSIS is still
available as a separately attributed external snapshot. Imported feed records
require administrator review before public publishing.

## Independent Insights publishing

| Workspace | Admin | Public |
| --- | --- | --- |
| Security Research | /admin/research/ | /research |
| Blog & Articles | /admin/blog/ | /blog |
| Case Studies | /admin/case-studies/ | /case-studies |

Admin and Super Admin accounts manage the three workspaces. Super Admin can
permanently delete a trashed record after typing DELETE. Media actions continue
to honor the separate Media Library permissions. Each editor keeps a saved
draft and a public snapshot. Publishing changes the public record and its
eligible LIVE announcement. Scheduled items become visible at the selected UTC
time. Archive, Trash and Unpublish withdraw the associated announcement.

The SQLite startup migration creates separate records, revisions, taxonomy,
page settings and attachment tables for research, blog and projects. It copies
matching legacy resource records once, preserves the source catalog for recovery,
and redirects eligible legacy detail URLs to the dedicated page. Archived or
unpublished records stay hidden at both URLs. The seed adds six draft starters
per workspace when a matching legacy title is absent. Existing media and source
attachments remain available through the published snapshot. Back up SQLite
and the legacy catalog before the first production startup.

Implementation files include the three models in `database/` and admin
blueprints in `routes/`, the repeatable migration in `database/editorial_seed.py`,
the seed manifest in `data/editorial_starters.json`, editor templates under
`templates/admin/editorial/`, and public presentation under
`templates/editorial/`. Shared editorial helpers handle snapshots, media,
revisions and rendering. `routes/content_hub.py`, `database/content_hub.py`,
`database/live_updates.py` and `database/training_media.py` connect the
workspaces to existing site features.

The formatting toolbar produces escaped Markdown-style content, with separate
table, chart and code blocks. Media uploads create Media Library drafts and
must be approved there before they can be used on a published page. Contributor
details are copied into record snapshots on save. Client consent and evidence
notes stay private. Authorized staff verify the accuracy and publication rights
of the supplied material. Private previews show saved drafts.

### Editorial verification

- The full local suite passed 44 tests. Editorial tests cover the 18 starter
  records, repeatable migration, access control and CSRF, content and settings
  publishing, scheduling, revisions, Trash and permanent deletion, case study
  consent, escaped formatting, Media Library approval and LIVE synchronization.
- Chromium checks at 1440px and 390px exercised all three editors and settings
  screens, including adding, formatting, duplicating, moving and removing a
  section and saving the draft.
- The existing local Flask server returned HTTP 200 for /research, /blog and
  /case-studies with the new public templates. Render deployment is pending.

## Public Insights presentation

- `/research` presents the research introduction, domains with computed counts,
  featured research, filtered publications, reference directory and collaboration
  CTA. `/blog` presents the image-led featured article and searchable article
  library. `/case-studies` presents the portfolio, grouped project records,
  technology directory and project enquiry CTA.
- Each page reads its own published Page Settings and content. Page sections
  can be edited, hidden, reordered and published in the existing editor. The
  directory section types render name, description and link rows. Headings,
  CTA links, image choices and hero text are editable. Directories placed before
  and after the collection use separate section layouts.
- `database/editorial_public_seed.py` adds generated editorial art to the
  existing Media Library and seeds the new presentation for untouched page
  settings. It enriches the unchanged starter records in `data/editorial_public_content.json`
  and leaves them as drafts. Existing approved legacy records remain available.
  The data migration is transactional and repeatable. No new database tables
  were needed. Local database and catalog backups were taken before migration.
- `routes/editorial_public.py`, `templates/editorial/`, and
  `static/{css,js}/editorial_public.*` handle the public views, media, breadcrumbs,
  content navigation, sharing, accessible motion and SEO. `/sitemap.xml`
  includes public records and excludes drafts. Canonicals default to the
  AlphaX Render hostname and can be overridden with the app's PUBLIC_SITE_URL setting.
- Public visuals are conceptual illustrations. The existing official technology
  icons are reused where available. Drafts can be reviewed under each module's
  Page Settings preview, and editorial LIVE announcements require opt-in.
- Chromium verified the three listings and three public details at 1440px,
  768px and 390px. The full test suite passed 45 tests. The screenshot package documents public content only.
  Render production deployment and editorial approval of the new drafts remain pending.

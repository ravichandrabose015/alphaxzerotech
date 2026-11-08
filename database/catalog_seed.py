"""Seed the editable manual catalogue without overwriting administrator work."""

from copy import deepcopy
from datetime import datetime, timezone

from database.content_hub import slugify
from database.manual_store import next_id, update_store


TOOLS = (
    {
        "name": "Nuclei", "version": "3.11", "category": "Vulnerability Scanner", "license": "MIT",
        "os": "Windows, Linux, macOS", "platform": "CLI",
        "image": "/static/images/tools/nuclei.svg",
        "short": "Fast template-based vulnerability scanning for authorised security assessments.",
        "full": "Nuclei helps security teams run repeatable checks against web applications, APIs, networks and cloud services. Its signed community templates make it useful for validation, exposure discovery and continuous security testing.",
        "install": "1. Open the official releases page.\n2. Choose the package for your operating system.\n3. Verify the published checksum or signature.\n4. Install the official nuclei-templates collection.\n5. Test only assets you own or have written permission to assess.",
        "notes": "Starter listing points only to the verified ProjectDiscovery repository and official documentation.",
        "repo": "https://github.com/projectdiscovery/nuclei", "download": "https://github.com/projectdiscovery/nuclei/releases", "docs": "https://docs.projectdiscovery.io/tools/nuclei/overview",
    },
    {
        "name": "OWASP ZAP", "version": "2.17", "category": "Web & API Testing", "license": "Apache-2.0",
        "os": "Windows, Linux, macOS", "platform": "Desktop, CLI, Docker",
        "image": "/static/images/tools/owasp-zap.svg",
        "short": "Open-source web application and API security testing maintained by the ZAP project.",
        "full": "OWASP ZAP provides intercepting proxy, passive scanning, automated scanning and API testing workflows. It is suited to secure development, QA validation and supervised penetration testing.",
        "install": "1. Use the official ZAP download or GitHub release page.\n2. Select the supported installer, package or container image.\n3. Review the official getting-started guide.\n4. Configure a test context and exclude out-of-scope systems.\n5. Begin with passive scanning before any active test.",
        "notes": "Use active scanning only with explicit authorisation and a defined test scope.",
        "repo": "https://github.com/zaproxy/zaproxy", "download": "https://github.com/zaproxy/zaproxy/releases", "docs": "https://www.zaproxy.org/docs/",
    },
    {
        "name": "Wazuh", "version": "4.14", "category": "SIEM & XDR", "license": "GPL-2.0",
        "os": "Linux server; Windows, Linux and macOS agents", "platform": "Server, Agent, Cloud",
        "image": "/static/images/tools/wazuh.svg",
        "short": "Open-source SIEM and XDR for endpoint telemetry, log analysis and threat detection.",
        "full": "Wazuh combines endpoint agents, log collection, file-integrity monitoring, vulnerability visibility and detection rules. It supports central monitoring for organisations building a SOC or improving security operations.",
        "install": "1. Review the official architecture and sizing guidance.\n2. Use the official installation assistant or supported deployment method.\n3. Secure the manager, indexer and dashboard credentials.\n4. Enrol a small pilot group of agents.\n5. Tune rules and retention before wider deployment.",
        "notes": "Plan storage, TLS, role-based access and log retention before production rollout.",
        "repo": "https://github.com/wazuh/wazuh", "download": "https://github.com/wazuh/wazuh/releases", "docs": "https://documentation.wazuh.com/current/index.html",
    },
    {
        "name": "Suricata", "version": "8.0", "category": "Network IDS/IPS", "license": "GPL-2.0",
        "os": "Linux, FreeBSD, Windows", "platform": "Network sensor",
        "image": "/static/images/tools/suricata.svg",
        "short": "High-performance network IDS, IPS and security monitoring engine.",
        "full": "Suricata analyses network traffic using signatures, protocol parsing and flow records. Security teams use it for intrusion detection, network visibility and incident investigation.",
        "install": "1. Follow the official installation guide for your operating system.\n2. Place the sensor at an authorised monitoring point.\n3. Update trusted rules from approved sources.\n4. Start in IDS mode and validate alerts.\n5. Tune noisy rules before considering inline IPS mode.",
        "notes": "Inline blocking can affect production traffic; validate and tune in detection mode first.",
        "repo": "https://github.com/OISF/suricata", "download": "https://github.com/OISF/suricata/releases", "docs": "https://docs.suricata.io/",
    },
    {
        "name": "MISP", "version": "2.5", "category": "Threat Intelligence", "license": "AGPL-3.0",
        "os": "Linux server", "platform": "Web platform, API, TAXII",
        "image": "/static/images/tools/misp.svg",
        "short": "Threat intelligence platform for collecting, correlating and sharing indicators.",
        "full": "MISP organises indicators, events, relationships and taxonomies so analysts can collaborate on threat intelligence. It supports structured sharing and integrations with security platforms.",
        "install": "1. Review the official supported installation options.\n2. Deploy on a dedicated, patched Linux host.\n3. Configure TLS, background workers and restricted administrator access.\n4. Define sharing groups and distribution rules before importing data.\n5. Back up the database, attachments and encryption keys.",
        "notes": "Threat intelligence may contain sensitive operational data; configure sharing permissions carefully.",
        "repo": "https://github.com/MISP/MISP", "download": "https://github.com/MISP/MISP/releases", "docs": "https://www.misp-project.org/documentation/",
    },
)


COURSES = (
    ("C Programming for Beginners", "Beginner", "Programming", "Getting started with C\nDevelopment environment and first program\nData types, operators and control flow\nFunctions, arrays and strings\nPointers and memory management\nStructures, files, debugging and projects"),
    ("Python Programming Path", "Beginner", "Programming", "Python setup and syntax\nVariables, data types and control flow\nCollections and functions\nModules, files and error handling\nObject-oriented Python\nAPIs, automation and portfolio projects"),
    ("JavaScript Web Development", "Beginner", "Web Development", "JavaScript foundations\nControl flow and functions\nArrays, objects and modern syntax\nDOM and browser events\nAsynchronous JavaScript and APIs\nTesting, security and web projects"),
    ("Modern PHP Development", "Beginner", "Web Development", "PHP setup and language basics\nForms, validation and sessions\nFunctions and object-oriented PHP\nDatabases with safe queries\nComposer, APIs and application structure\nSecurity, testing and deployment project"),
    ("Cybersecurity Foundations", "Beginner", "Cybersecurity Fundamentals", "Chapter 1: What cybersecurity protects\nChapter 2: Threats, vulnerabilities and risk\nChapter 3: Identity, passwords and MFA\nChapter 4: Network and endpoint basics\nChapter 5: Data protection and backups\nChapter 6: Incident reporting and career pathways"),
    ("Ethical Hacking & Web Security", "Beginner", "Web Security", "Reconnaissance\nNetwork and web scanning\nOWASP Top 10\nAuthentication and session testing\nSafe vulnerability validation\nProfessional reporting"),
    ("Web Application Penetration Testing", "Intermediate", "Penetration Testing", "Chapter 1: Scope, rules of engagement and lab safety\nChapter 2: Application mapping and information gathering\nChapter 3: Authentication and session review\nChapter 4: Input validation and OWASP testing\nChapter 5: Business-logic assessment\nChapter 6: Evidence, remediation and retesting"),
    ("Network Security & Defense", "Beginner", "Network Security", "Chapter 1: TCP/IP and network architecture\nChapter 2: Secure switching, routing and segmentation\nChapter 3: Firewalls, VPNs and wireless security\nChapter 4: Network monitoring and IDS\nChapter 5: Common attack paths and defensive controls\nChapter 6: Troubleshooting and reporting"),
    ("Windows & Active Directory Security", "Intermediate", "Windows Security", "Chapter 1: Windows security architecture\nChapter 2: Accounts, groups and privilege\nChapter 3: Active Directory fundamentals\nChapter 4: Hardening, patching and logging\nChapter 5: Detection and incident triage\nChapter 6: Secure administration checklist"),
    ("Responsible Bug Bounty", "Intermediate", "Bug Bounty", "Chapter 1: Programme rules and legal scope\nChapter 2: Asset discovery within scope\nChapter 3: Safe validation and evidence\nChapter 4: Severity and business impact\nChapter 5: Writing a reproducible report\nChapter 6: Disclosure, retest and researcher ethics"),
    ("SOC Analyst & SIEM Operations", "Intermediate", "Security Operations", "SOC workflow\nLog sources and parsing\nSIEM dashboards\nAlert triage\nDetection engineering\nIncident escalation and reporting"),
    ("Multi-Cloud & AI Security", "Intermediate", "Cloud Security", "Cloud shared-responsibility model\nAWS, Azure and Google Cloud IAM\nSecure configuration\nCloud logging and monitoring\nContainer security\nAI workload risk controls"),
    ("Incident Response & Threat Hunting", "Intermediate", "Incident Response", "Preparation and playbooks\nEvidence collection\nIOC and behaviour analysis\nThreat-hunting hypotheses\nContainment and recovery\nPost-incident review"),
    ("Digital Forensics & Malware Investigation", "Advanced", "Digital Forensics", "Evidence handling\nDisk and memory fundamentals\nNetwork forensics\nMalware behaviour analysis\nTimeline creation\nForensic reporting"),
)


ETHICAL_HACKING_CURRICULUM = """## Section 1: Cybersecurity & Ethical Hacking Foundations || 24 min
### Why Cybersecurity Matters || 8 min
Cybersecurity protects people, services and information from misuse, disruption and loss. This lesson connects everyday digital activity to confidentiality, integrity and availability.
- Identify the assets a business must protect
- Distinguish threats, vulnerabilities and risk
- Explain security in clear business language
### Ethical Hacking and Authorisation || 8 min
Ethical testing begins with written permission, a defined scope and a safe plan. Learners practise how to recognise boundaries before any technical activity starts.
- Confirm ownership and permission
- Define in-scope systems and test windows
- Stop and report when unexpected data appears
### Security Principles and Hacker Types || 8 min
This lesson compares defensive professionals, authorised researchers and malicious actors without teaching misuse. It introduces least privilege, defence in depth and responsible disclosure.
- Apply least privilege and separation of duties
- Recognise common attacker motivations
- Follow a responsible reporting path
## Section 2: Safe Virtual Lab & Learning Rules || 22 min
### Isolated Lab Design || 7 min
A safe lab keeps training traffic away from production and third-party systems. Learners map a simple isolated environment before installing tools.
- Use intentionally vulnerable practice targets
- Separate lab and business networks
- Keep a written asset inventory
### Virtual Machines and Snapshots || 8 min
Virtual machines provide repeatable systems for defensive practice. Snapshots, updates and resource limits make exercises easier to reset and review.
- Create a clean baseline snapshot
- Patch the host operating system
- Record changes after each exercise
### Legal Scope and Evidence Handling || 7 min
Evidence must be collected carefully and only within the approved scope. This lesson introduces timestamps, notes, secure storage and escalation.
- Capture only necessary evidence
- Protect sensitive screenshots and logs
- Document who approved the activity
## Section 3: Computer Networking & Privacy || 28 min
### How Network Data Travels || 9 min
Devices communicate through layered protocols, addresses and routing decisions. Learners follow a defensive request from endpoint to service.
- Describe packets, frames and sessions
- Identify common network devices
- Relate layers to troubleshooting evidence
### IP, Ports and Protocols || 10 min
IP addresses identify network locations while ports and protocols identify services. The focus is service inventory and exposure reduction.
- Compare private and public addressing
- Match common services to their protocols
- Close or restrict unnecessary exposure
### VPN, Proxy and Tor: Defensive Privacy || 9 min
Privacy tools change how traffic is routed but do not automatically make activity safe or lawful. Learners compare their legitimate defensive uses and limits.
- Explain VPN and proxy trust boundaries
- Recognise logging and DNS considerations
- Follow organisational privacy policy
## Section 4: Information Gathering || 27 min
### Passive vs Active Discovery || 8 min
Passive discovery uses public information, while active discovery interacts with a target. Authorisation determines which approach is appropriate.
- Classify passive and active methods
- Minimise unnecessary interaction
- Record sources and collection dates
### Domain and Technology Intelligence || 9 min
Public registration, DNS and technology information can support asset ownership and exposure reviews. Results must be verified before action.
- Review domain and DNS ownership clues
- Identify externally visible technologies
- Separate confirmed facts from assumptions
### Safe Network Mapping || 10 min
Network mapping supports inventory and monitoring when performed inside an approved environment. Learners document hosts, services and owners without attempting exploitation.
- Define a narrow approved range
- Compare results with the asset register
- Escalate unknown or exposed services
## Section 5: VAPT & OWASP || 29 min
### Vulnerabilities, Risk and VAPT || 9 min
Vulnerability assessment finds and prioritises weaknesses; penetration testing safely validates selected risk. Both require scope, evidence and remediation ownership.
- Explain assessment and validation differences
- Prioritise by likelihood and impact
- Assign findings to accountable owners
### OWASP Web Risks || 10 min
OWASP categories provide a shared language for common application risks. Learners connect each category to secure design and verification questions.
- Review access control and input handling
- Consider authentication and configuration
- Use OWASP as guidance, not a checklist alone
### Vulnerability Lifecycle || 10 min
A finding is useful only when it moves from discovery through remediation and retesting. This lesson builds a repeatable lifecycle.
- Record evidence and business impact
- Recommend practical remediation
- Retest and document closure
## Section 6: Web Application Security || 27 min
### Input Validation || 9 min
Applications should validate data at trust boundaries and use safe APIs. Learners review defensive patterns for validation, encoding and parameter handling.
- Validate type, length and format
- Prefer parameterised data access
- Log rejected input safely
### Authentication and Session Security || 9 min
Strong identity controls protect accounts throughout login, recovery and active sessions. The lesson focuses on MFA, secure cookies and session expiry.
- Protect credential and recovery flows
- Set secure session attributes
- Detect unusual authentication activity
### Business Logic and Secure Remediation || 9 min
Business logic flaws occur when a valid workflow can be abused. Learners model expected behaviour, abuse cases and remediation tests.
- Define allowed workflow states
- Add server-side authorisation checks
- Verify the fix with clear acceptance criteria
## Section 7: Passwords, Cryptography & Steganography || 25 min
### Password Attacks and Defenses || 8 min
Password risk grows through reuse, weak storage and exposed credentials. The defensive response combines strong hashing, rate limits and monitoring.
- Enforce long unique passphrases
- Use modern password hashing
- Detect repeated failed access
### Password Managers and MFA || 8 min
Password managers and multi-factor authentication reduce the impact of reused or stolen credentials when deployed with recovery controls.
- Choose phishing-resistant MFA where possible
- Protect recovery and administrator accounts
- Review device and session lists
### Steganography in Defensive Investigations || 9 min
Steganography hides information inside other media. Analysts should understand the concept for awareness and evidence review without sharing concealment recipes.
- Preserve original evidence files
- Compare metadata and file structure
- Escalate suspicious media through approved forensics
## Section 8: Malware Defense || 26 min
### Malware Types and Delivery || 8 min
Malware may arrive through email, websites, software supply chains or removable media. Recognising delivery patterns improves prevention.
- Identify common malware categories
- Map likely delivery paths
- Reduce script and macro exposure
### Detection and Containment || 9 min
Containment limits harm while preserving evidence. Learners coordinate endpoint, identity and network actions through an incident playbook.
- Isolate affected systems safely
- Preserve logs and volatile evidence
- Reset credentials from a trusted device
### Recovery and Prevention || 9 min
Recovery restores trusted services and closes the path used by the incident. Validation and lessons learned prevent repeat events.
- Rebuild from known-good sources
- Patch the root cause
- Monitor closely after restoration
## Section 9: Social Engineering Defense || 24 min
### Human-Focused Attack Patterns || 8 min
Social engineering uses urgency, trust and authority to influence decisions. Awareness should make verification easy instead of blaming users.
- Recognise urgency and unusual requests
- Verify through a second channel
- Protect help-desk and payment workflows
### Phishing and Identity Protection || 8 min
Phishing defence combines email controls, browser protection, identity hardening and fast reporting.
- Inspect sender and destination carefully
- Use MFA and conditional access
- Report suspicious messages promptly
### Awareness and Reporting || 8 min
Effective awareness is short, relevant and connected to a clear reporting path. Teams learn from reports and improve controls.
- Provide a simple report button or contact
- Acknowledge reporters without blame
- Measure response and repeat patterns
## Section 10: Mobile & Wi-Fi Security || 28 min
### Mobile Platform Risks || 9 min
Mobile security depends on device configuration, application trust, data storage and network use. Learners build a practical protection baseline.
- Keep devices and apps updated
- Limit permissions and sideloading
- Enable encryption and remote recovery
### Secure Wireless Architecture || 9 min
Wireless networks should separate trusted, guest and device traffic. Ownership, logging and coverage planning reduce unmanaged access.
- Use separate guest and business networks
- Protect management interfaces
- Monitor for unknown access points
### WPA2/WPA3, Guest Networks and Monitoring || 10 min
Modern encryption, strong administration and continuous visibility work together. Learners review safe configuration and response steps.
- Prefer WPA3 or well-configured WPA2
- Rotate shared credentials when required
- Review authentication and controller logs
## Section 11: AI & Future of Cybersecurity || 24 min
### AI-Assisted Threat Detection || 8 min
AI can help analysts find unusual patterns in large data sets, but results require context and validation.
- Define the detection goal and data quality
- Review false positives and bias
- Keep human approval for high-impact decisions
### Automation and Incident Response || 8 min
Automation accelerates repetitive enrichment and containment steps when guardrails are clear. Playbooks should be observable and reversible.
- Automate low-risk repeatable tasks first
- Require approval for disruptive actions
- Log every automated decision
### Ethics, Limits and Human Oversight || 8 min
Security teams must protect privacy, explain decisions and avoid over-reliance on generated results. Human accountability remains essential.
- Minimise sensitive data exposure
- Verify generated guidance against trusted sources
- Document limitations and ownership
"""


def _curriculum_from_syllabus(title, syllabus):
    lines = [line.strip() for line in (syllabus or "").splitlines() if line.strip()]
    output = [f"## {title} Roadmap || Self-paced"]
    for line in lines:
        lesson = line.split(":", 1)[-1].strip() if line.lower().startswith("chapter") else line
        output.extend((
            f"### {lesson} || 8 min",
            f"This lesson introduces {lesson.lower()} through a defensive, authorised workflow. Learners connect the concept to practical controls, evidence and clear reporting.",
            "- Understand the core concept and terminology",
            "- Apply the idea safely in an isolated or approved environment",
            "- Record observations and recommended defensive action",
        ))
    return "\n".join(output)


LEARNING_PATHS = {
    "C Programming for Beginners": {
        "icon": "C", "hours": "24 Hours", "accent": "#5965d8",
        "sections": (
            ("Introduction to C Programming", "Getting Started with C", "Setting Up a Safe Development Environment", "Writing Your First C Program"),
            ("Core Concepts in C", "Data Types and Variables", "Operators and Expressions", "Control Flow Statements", "Functions and Recursion"),
            ("Working with Data and Memory", "Arrays and Strings", "Pointers and Memory Safety", "Structures and Unions", "File Input and Output"),
            ("Quality and Debugging", "Coding Standards and Style", "Debugging Techniques", "Memory Management Best Practices"),
            ("Practical Applications", "Build a Simple Calculator", "Develop a To-Do List", "Create a Text File Analyzer"),
        ),
    },
    "Python Programming Path": {
        "icon": "Py", "hours": "32 Hours", "accent": "#3776ab",
        "sections": (
            ("Python Foundations", "Install Python and Create a Workspace", "Variables and Built-in Types", "Input, Output and Operators"),
            ("Program Flow", "Conditions and Boolean Logic", "Loops and Iteration", "Functions and Reusable Code"),
            ("Collections", "Lists and Tuples", "Dictionaries and Sets", "Comprehensions and Data Transformation"),
            ("Reliable Python", "Modules and Packages", "Files and Exceptions", "Object-Oriented Programming"),
            ("Automation and APIs", "JSON and HTTP APIs", "Automation with Standard Libraries", "Logging, Testing and Secure Secrets"),
            ("Portfolio Projects", "Build a Command-Line Utility", "Create an API Data Dashboard", "Package and Document the Project"),
        ),
    },
    "JavaScript Web Development": {
        "icon": "JS", "hours": "36 Hours", "accent": "#d7b600",
        "sections": (
            ("JavaScript Foundations", "Language Setup and Console", "Variables and Data Types", "Operators and Control Flow"),
            ("Functions and Data", "Functions and Scope", "Arrays and Objects", "Modern JavaScript Syntax"),
            ("Browser Programming", "The DOM", "Events and Forms", "Accessible UI Components"),
            ("Async JavaScript", "Promises and Async Await", "Fetch and REST APIs", "Error Handling and Loading States"),
            ("Quality and Security", "Modules and Project Structure", "Testing JavaScript", "Safe DOM and Dependency Practices"),
            ("Web Projects", "Interactive Task Board", "API-Powered Dashboard", "Build and Deployment Review"),
        ),
    },
    "Modern PHP Development": {
        "icon": "PHP", "hours": "36 Hours", "accent": "#777bb4",
        "sections": (
            ("PHP Foundations", "Local PHP Environment", "Syntax, Types and Operators", "Control Flow and Functions"),
            ("Web Requests", "Forms and Validation", "Sessions and Cookies", "File Upload Safety"),
            ("Application Design", "Object-Oriented PHP", "Composer and Autoloading", "Routing and Service Layers"),
            ("Data and APIs", "PDO and Parameterized Queries", "Database Design Basics", "JSON APIs and Error Responses"),
            ("Secure PHP", "Authentication and Authorization", "Output Encoding and CSRF", "Logging, Testing and Configuration"),
            ("Production Project", "Build a Secure Content Portal", "Test and Review the Application", "Deployment and Maintenance Plan"),
        ),
    },
    "Cybersecurity Foundations": {
        "icon": "AX", "hours": "30 Hours", "accent": "#168c35",
        "sections": (
            ("Security Foundations", "What Cybersecurity Protects", "Threats, Vulnerabilities and Risk", "Confidentiality, Integrity and Availability"),
            ("Identity and Access", "Passwords and Authentication", "Multi-Factor Authentication", "Least Privilege and Account Reviews"),
            ("Device and Network Safety", "Endpoint Protection Basics", "Network and Wi-Fi Safety", "Secure Updates and Configuration"),
            ("Data Protection", "Data Classification", "Encryption and Backups", "Privacy and Safe Sharing"),
            ("Security Operations", "Recognise and Report Incidents", "Logs, Alerts and Triage", "Create an Incident Checklist"),
            ("Career Project", "Build a Personal Security Lab", "Prepare a Security Awareness Guide", "Present a Defensive Improvement Plan"),
        ),
    },
    "Ethical Hacking & Web Security": {"icon": "EH", "hours": "44 Hours", "accent": "#1a9b4b"},
    "Network Security & Defense": {
        "icon": "NS", "hours": "34 Hours", "accent": "#0b8ea1",
        "sections": (
            ("Network Foundations", "TCP/IP and Network Layers", "IP Addressing and Subnetting", "Ports, Protocols and Services"),
            ("Secure Architecture", "Switching and Routing Basics", "Segmentation and Security Zones", "Zero Trust Network Principles"),
            ("Protective Controls", "Firewalls and Access Rules", "VPN and Secure Remote Access", "Secure Wireless Networks"),
            ("Visibility and Detection", "Network Logs and Flow Data", "IDS and IPS Fundamentals", "Traffic Analysis and Baselines"),
            ("Response and Recovery", "Investigate Suspicious Traffic", "Contain a Network Incident", "Document and Retest Controls"),
            ("Network Defense Project", "Design a Small Business Network", "Create Monitoring and Firewall Rules", "Present the Security Architecture"),
        ),
    },
}


def _learning_path_curriculum(title):
    config = LEARNING_PATHS.get(title, {})
    sections = config.get("sections")
    if not sections:
        return ""
    output = []
    for section in sections:
        output.append(f"## {section[0]} || Self-paced")
        for lesson in section[1:]:
            output.extend((
                f"### {lesson} || 8 min",
                f"Learn {lesson.lower()} through concise explanations, guided examples and a safe practical activity. The lesson ends with a checkpoint that helps you confirm the skill before moving forward.",
                "- Understand the core concept and vocabulary",
                "- Follow a guided example in your own learning environment",
                "- Complete the checkpoint and record what you learned",
            ))
    return "\n".join(output)


def _paragraphs(*parts):
    return "\n\n".join(part.strip() for part in parts if part and part.strip())


def _enrich_starter_content(row):
    """Expand only untouched starter records into useful, defensive long-form pages."""
    if row.get("created_by") or row.get("updated_by"):
        return
    metadata = row.setdefault("metadata", {})
    title = row.get("title", "This topic")
    summary = row.get("short_description", "")
    source = metadata.get("source") or metadata.get("references") or ""
    module = row.get("module")
    resource_type = str(metadata.get("resource_type", "")).lower()

    if module == "training":
        syllabus = metadata.get("syllabus", "")
        curated_curriculum = ETHICAL_HACKING_CURRICULUM if title == "Ethical Hacking & Web Security" else _learning_path_curriculum(title)
        curriculum = curated_curriculum or metadata.get("course_curriculum") or _curriculum_from_syllabus(title, syllabus)
        row["full_description"] = _paragraphs(
            f"{title} is a practical, defensive learning path designed for students, IT teams and early-career security professionals. It explains the core ideas before moving into guided exercises, documentation and safe validation.",
            "Every activity must be completed in a personal lab or an environment where written permission has been granted. The course does not encourage testing third-party systems, bypassing controls or handling data outside the agreed scope.",
            "By the end of the course, learners should be able to explain the subject in plain language, recognise common risks, choose appropriate defensive controls, capture useful evidence and communicate findings responsibly.",
        )
        metadata.update({
            "course_overview": row["full_description"],
            "learning_objectives": "Explain the core security concepts.\nBuild a safe practice lab.\nRecognise common weaknesses and defensive controls.\nCollect clear evidence without causing harm.\nWrite a professional finding and remediation plan.",
            "prerequisites": metadata.get("prerequisites") or "Basic computer use, a willingness to learn and access to an isolated practice environment.",
            "syllabus": syllabus,
            "modules": syllabus,
            "course_curriculum": curriculum,
            "lessons": "Each chapter includes a concept briefing, defensive example, safe lab task, review questions and a short reporting exercise.",
            "assignments": "Create a lab checklist, document one defensive control, analyse a sample finding and prepare a one-page remediation report.",
            "labs": "Use only local virtual machines, intentionally vulnerable training applications or organisation-approved sandbox systems.",
            "target_audience": "Students, developers, system administrators, SOC beginners and security professionals building structured fundamentals.",
            "learning_path": title in LEARNING_PATHS,
            "course_icon": LEARNING_PATHS.get(title, {}).get("icon", "AX"),
            "estimated_hours": LEARNING_PATHS.get(title, {}).get("hours", "Self-paced"),
            "accent_color": LEARNING_PATHS.get(title, {}).get("accent", "#198f37"),
        })
    elif module == "threat":
        row["full_description"] = _paragraphs(
            summary,
            "This intelligence brief translates the public advisory into practical defensive decisions. Teams should first confirm whether the named product, service or workflow exists in their environment and identify the owners responsible for remediation.",
            "Treat the vendor source as the authority for affected versions and updates. Preserve relevant logs, test changes in a controlled environment, deploy the approved fix through change management and record the validation result.",
        )
        metadata.update({
            "executive_summary": summary,
            "risk_impact": "Potential impact depends on exposure, affected version, identity privileges and available monitoring. Prioritise internet-facing and business-critical systems first.",
            "affected_systems": metadata.get("affected_systems") or "Confirm affected products and versions against the official vendor advisory.",
            "technical_analysis": "Defensive analysis should focus on exposure, authentication boundaries, unusual access patterns, configuration drift and evidence described by the official source. Do not rely on unverified exploit claims.",
            "detection_rules": "Review authentication, process, network and application logs for behaviour outside the normal baseline. Correlate alerts with asset ownership and patch status before escalation.",
            "mitigation_steps": "1. Verify exposure and ownership.\n2. Read the official advisory.\n3. Test the supported update or configuration change.\n4. Deploy through change control.\n5. Monitor for suspicious activity.\n6. Validate remediation and document closure.",
            "references": source,
        })
    elif module == "resource":
        if resource_type == "research paper":
            row["full_description"] = _paragraphs(summary, "Research focus", "This briefing explains the problem being investigated, the defensive value of the work and the questions practitioners should ask before applying the findings.", "Practical use", "Security teams can use the research to improve threat models, design validation tests, identify monitoring gaps and decide where further evidence is required.")
            metadata.update({"research_question": f"What can defenders learn from {title}?", "methodology": "Review the original paper, identify its assumptions and evaluation method, then map the findings to realistic defensive use cases.", "key_findings": summary, "defensive_application": "Translate the findings into architecture review questions, detection opportunities, hardening checks and measurable follow-up work.", "limitations": "This AlphaX page is a practical summary. Read the original paper for complete methods, datasets, results and limitations.", "references": source})
        elif resource_type == "case study":
            row["full_description"] = _paragraphs(summary, "Scenario", "The engagement begins with a clearly approved scope, asset owners and success criteria. Evidence is collected without disrupting production services.", "Outcome", "Findings are prioritised by business impact, assigned to owners and verified through retesting. The result is a repeatable improvement plan rather than a one-time checklist.")
            metadata.update({"client_context": "Illustrative defensive scenario for a growing organisation.", "challenge": summary, "approach": "1. Confirm scope and stakeholders.\n2. Establish the current security baseline.\n3. Validate the highest-risk gaps safely.\n4. Agree remediation owners and dates.\n5. Retest and document measurable improvement.", "results": "Clearer ownership, reduced exposure, better monitoring coverage and evidence that priority fixes were completed.", "lessons_learned": "Keep scope explicit, connect technical findings to business impact, assign accountable owners and always retest critical remediation."})
        elif resource_type == "news":
            row["full_description"] = _paragraphs(summary, "What happened", "This news brief is based on the linked primary source and is written for defensive awareness. Details may change as the source publishes updates.", "Why it matters", "Security and engineering teams should identify relevant products or services, review their exposure and follow the source for confirmed remediation steps.")
            metadata.update({"summary": summary, "why_it_matters": "The update may affect operational risk, software maintenance, credentials, service availability or customer communication.", "recommended_actions": "Read the original source.\nConfirm whether your organisation is affected.\nNotify the responsible owner.\nApply verified remediation.\nMonitor for updates and record the final decision.", "source": source, "references": source, "show_in_ticker": True})
        elif resource_type == "security guide":
            row["full_description"] = _paragraphs(summary, "How to use this guide", "Download the checklist, review it with the relevant team and adapt each action to your organisation's policy, technology and incident contacts.", "Awareness goal", "The guide supports preparation and safer decisions. It does not replace professional incident response, legal advice or product-specific vendor guidance.")
            metadata.update({"topics_covered": "Preparation and ownership\nWarning signs\nImmediate safe actions\nEscalation and evidence\nRecovery and follow-up", "target_audience": "Employees, students, small businesses, IT teams and security-awareness facilitators.", "download_enabled": True})
        else:
            row["full_description"] = _paragraphs(summary, "Why this matters", "Strong security programmes turn guidance into repeatable ownership, evidence and improvement. The recommendations on this page are designed to be adapted to the reader's approved environment.", "Practical checklist", "Define the goal, identify accountable owners, validate official sources, test changes safely, measure the outcome and review the process regularly.")
            metadata.update({"overview": summary, "implementation_steps": "1. Establish the current baseline.\n2. Prioritise the highest-risk gap.\n3. Assign an owner and target date.\n4. Test the change safely.\n5. Measure and document the result.", "common_mistakes": "Unclear ownership, unverified sources, changes without testing, missing evidence and no follow-up review."})


THREATS = (
    ("Critical PHP security updates require immediate patching", "critical", "Application Security", "PHP", "CVE-2026-109618, CVE-2026-109619", "PHP published security releases addressing critical unauthenticated remote-code-execution risk. Inventory supported PHP branches, test the fixed release and patch exposed systems promptly.", "https://www.php.net/"),
    ("Oracle October 2026 Java security update", "critical", "Java Security", "Oracle", "Oracle Java SE CPU October 2026", "Oracle's October 2026 update includes a large set of Java SE security fixes. Organisations should identify deployed JDK and JRE versions, test supported updates and move to the current security baseline.", "https://www.oracle.com/security-alerts/cpuoct2026.html"),
    ("Chainalysis platform security incident", "high", "Crypto Security", "Chainalysis", "Vendor incident notice", "Chainalysis reported an ongoing security response affecting parts of its platform. Customers should follow the vendor's current instructions, rotate reused credentials and review access activity.", "https://www.chainalysis.com/blog/security-incident-october-30/"),
    ("GitHub expands push protection for AI-detected secrets", "medium", "Software Supply Chain", "GitHub", "Secret scanning update", "GitHub introduced a public preview that can block additional secrets based on their surrounding code context. Maintainers can review secret-scanning and push-protection settings for eligible repositories.", "https://github.blog/changelog/2026-10-28-push-protection-beyond-predefined-secret-patterns/"),
)


RESOURCES = (
    ("StackWarp: Confidential VM integrity under cross-core manipulation", "Research", "research paper", "A practical summary of recent research into deterministic stack-pointer manipulation and confidential virtual-machine integrity.", "https://www.usenix.org/conference/usenixsecurity26/cycle1-accepted-papers"),
    ("PHILTER: Security gaps in AI phishing detection research", "Research", "research paper", "A research brief on real-world robustness, privacy and interpretability gaps in AI-based phishing website detection.", "https://www.usenix.org/conference/usenixsecurity26/cycle1-accepted-papers"),
    ("PASSKEYS-RADAR: Measuring passkey deployment security", "Research", "research paper", "A concise review of large-scale passkey deployment findings and the configuration weaknesses identified by researchers.", "https://www.usenix.org/conference/usenixsecurity26/cycle1-accepted-papers"),
    ("Inside the evolution of a Mirai-based DDoS service", "Research", "research paper", "A defensive research note on botnet infrastructure, commercial DDoS operations and lessons for network defenders.", "https://www.usenix.org/conference/usenixsecurity26/cycle1-accepted-papers"),
    ("Building a dependable monthly patch cycle", "Blog", "blog", "A practical AlphaX guide to asset inventory, risk-based testing, maintenance windows and patch verification.", ""),
    ("How to adopt open-source security tools safely", "Blog", "blog", "A checklist for checking official sources, release signatures, permissions, scope and operational ownership.", ""),
    ("Turning threat intelligence into action", "Blog", "blog", "How teams can connect verified intelligence to detection, prioritisation and measurable response decisions.", ""),
    ("Web application assessment for a growing SaaS team", "Case Studies", "case study", "An illustrative case study showing how scoped testing, risk prioritisation and retesting can improve release confidence.", ""),
    ("Reducing cloud exposure through IAM review", "Case Studies", "case study", "An illustrative case study covering identity review, excessive permissions, monitoring and remediation validation.", ""),
    ("Improving incident readiness for a small business", "Case Studies", "case study", "An illustrative case study on playbooks, contacts, backups and a focused tabletop exercise.", ""),
    ("Chainalysis publishes continuing incident updates", "News", "news", "The blockchain analytics provider published continuing updates on a cybersecurity incident and service restoration.", "https://www.chainalysis.com/blog/security-incident-october-30/"),
    ("Mercado Bitcoin response freezes part of stolen funds", "News", "news", "Chainalysis described a coordinated response following a reported incident at Mercado Bitcoin.", "https://www.chainalysis.com/blog/chainalysis-response-mercado-bitcoin/"),
    ("Critical PHP security releases published", "News", "news", "PHP maintainers urged supported users to install current security releases addressing critical vulnerabilities.", "https://www.php.net/"),
    ("Oracle publishes October 2026 Java security baseline", "News", "news", "New Java runtime releases were published as part of Oracle's October 2026 Critical Patch Update.", "https://docs.oracle.com/en-us/iaas/releasenotes/java-management/jdk-cpu-october-2026.htm"),
    ("GitHub extends push protection beyond known patterns", "News", "news", "GitHub announced context-aware protection for additional potential secrets in eligible repositories.", "https://github.blog/changelog/2026-10-28-push-protection-beyond-predefined-secret-patterns/"),
    ("Phishing Identification Checklist", "Downloads", "security guide", "A quick awareness checklist for recognising suspicious messages, links, attachments and login requests.", ""),
    ("Ransomware Response Checklist", "Downloads", "security guide", "A concise first-response checklist covering isolation, escalation, evidence preservation and recovery.", ""),
    ("Password and MFA Security Guide", "Downloads", "security guide", "Practical guidance for unique passwords, password managers, multi-factor authentication and recovery codes.", ""),
    ("Employee Cybersecurity Awareness Guide", "Downloads", "security guide", "Everyday guidance for email, devices, remote work, data handling and incident reporting.", ""),
    ("Small Business Incident Response Checklist", "Downloads", "security guide", "A lightweight preparation and response checklist for small organisations.", ""),
)


DOWNLOAD_FILES = {
    "Phishing Identification Checklist": "phishing-identification-checklist.pdf",
    "Ransomware Response Checklist": "ransomware-response-checklist.pdf",
    "Password and MFA Security Guide": "password-mfa-security-guide.pdf",
    "Employee Cybersecurity Awareness Guide": "employee-cybersecurity-awareness-guide.pdf",
    "Small Business Incident Response Checklist": "small-business-incident-response-checklist.pdf",
}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _tool_record(store, tool, order):
    timestamp = _now()
    return {
        "id": next_id(store, "tool"), "name": tool["name"], "slug": slugify(tool["name"]),
        "thumbnail_path": tool["image"], "banner_path": tool["image"], "gallery_paths": [],
        "short_description": tool["short"], "full_description": tool["full"],
        "version": tool["version"], "category": tool["category"], "price_cents": 0,
        "currency": "USD", "license_name": tool["license"], "operating_system": tool["os"],
        "platform": tool["platform"], "repository_url": tool["repo"], "download_url": tool["download"],
        "documentation_url": tool["docs"], "install_guide": tool["install"],
        "tool_file_path": "", "tool_file_name": "", "tool_file_sha256": "",
        "documentation_path": "", "screenshot_paths": [], "release_notes": tool["notes"],
        "status": "published", "is_featured": True, "is_pinned": order == 1,
        "display_order": order, "view_count": 0, "download_count": 0,
        "created_by": 0, "updated_by": 0, "created_at": timestamp,
        "updated_at": timestamp, "published_at": timestamp, "deleted_at": None,
    }


def _content_record(store, module, title, category, summary, full, metadata, *, severity="", difficulty="", tags=(), order=0, featured=True, asset_paths=None):
    timestamp = _now()
    return {
        "id": next_id(store, "content"), "module": module, "title": title, "slug": slugify(title),
        "short_description": summary, "full_description": full, "category": category,
        "tags": list(tags), "author_name": "AlphaX Editorial Team", "severity": severity,
        "difficulty": difficulty, "access_type": "free", "price_cents": 0, "currency": "USD",
        "version": "2026", "thumbnail_path": None, "banner_path": None,
        "asset_paths": deepcopy(asset_paths or {}), "metadata": deepcopy(metadata),
        "status": "published", "is_featured": featured, "is_pinned": False,
        "display_order": order, "view_count": 0, "download_count": 0,
        "publish_at": None, "published_at": timestamp, "deleted_at": None,
        "created_by": 0, "updated_by": 0, "created_at": timestamp, "updated_at": timestamp,
    }


def seed_starter_catalog():
    """Create starter JSON records once; existing administrator edits win."""
    def seed(store):
        tool_slugs = {row["slug"] for row in store["tools"]}
        for order, tool in enumerate(TOOLS, 1):
            if slugify(tool["name"]) not in tool_slugs:
                store["tools"].append(_tool_record(store, tool, order))

        content_keys = {(row["module"], row["slug"]) for row in store["content"]}
        def add(module, title, category, summary, full, metadata, **options):
            key = (module, slugify(title))
            if key not in content_keys:
                store["content"].append(_content_record(store, module, title, category, summary, full, metadata, **options))
                content_keys.add(key)

        for order, (title, level, category, syllabus) in enumerate(COURSES, 1):
            add("training", title, category, f"A practical {level.lower()} course with an original AlphaX syllabus.", f"This course provides a structured, defensive learning path.\n\nSyllabus\n{syllabus}", {"course_category": category, "level": level, "duration": "Self-paced", "syllabus": syllabus, "prerequisites": "Basic computer and networking knowledge", "learning_objectives": "Understand the topic, practise safely and document findings clearly."}, difficulty=level.lower(), tags=(category, "Cybersecurity Course"), order=order)
        for order, (title, severity, category, vendor, reference, summary, source) in enumerate(THREATS, 1):
            add("threat", title, category, summary, summary + "\n\nDefensive action: verify the affected product and version, follow the vendor advisory, test the update and record completion.", {"vendor": vendor, "cve_id": reference, "source": source, "release_date": "2026", "affected_systems": "Review the official vendor advisory", "mitigation_steps": "Use the official vendor advisory, patch supported systems, monitor for suspicious activity and validate remediation.", "references": source, "status": "Active"}, severity=severity, tags=(vendor, category), order=order)
        for order, (title, category, resource_type, summary, source) in enumerate(RESOURCES, 1):
            filename = DOWNLOAD_FILES.get(title)
            assets = {"resource_file": {"path": f"/static/downloads/{filename}", "name": filename}} if filename else None
            add("resource", title, category, summary, summary + (f"\n\nVerified source: {source}" if source else "\n\nPrepared as original AlphaX ZeroTech awareness content."), {"resource_type": resource_type, "summary": summary, "source": source, "references": source, "target_audience": "Security teams, developers, business owners and learners", "language": "English", "download_enabled": category == "Downloads", "show_in_ticker": category == "News"}, tags=(category, resource_type), order=order, featured=category in {"News", "Research", "Downloads"}, asset_paths=assets)

        for module in ("threat", "resource", "training"):
            names = sorted({row["category"] for row in store["content"] if row["module"] == module})
            existing = {(row["module"], row["slug"]) for row in store["categories"]}
            for name in names:
                key = (module, slugify(name))
                if key not in existing:
                    store["categories"].append({"id": next_id(store, "category"), "module": module, "name": name, "slug": key[1]})
        for row in store["content"]:
            _enrich_starter_content(row)
        return True
    return update_store(seed)

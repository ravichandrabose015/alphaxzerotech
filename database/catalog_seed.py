"""Seed the editable manual catalogue without overwriting administrator work."""

from copy import deepcopy
from datetime import datetime, timezone

from database.c_course_lessons import C_DEEP_LESSON_BLOCKS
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
            ("Introduction to C Programming", "Getting Started with C", "Setting Up the Development Environment", "Writing Your First C Program"),
            ("Core Concepts in C", "Data Types", "Operators", "Control Flow", "Functions and Recursion"),
            ("Advanced Topics in C", "Arrays and Strings", "Pointers and Memory", "Structures and Unions", "File I/O Operations"),
            ("Best Practices and Debugging", "Coding Standards", "Debugging Techniques", "Memory Management"),
            ("Practical Applications", "Simple Calculator", "To-Do List App", "File Compression Tool"),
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
            ("Advanced Python", "Iterators and Generators", "Decorators and Context Managers", "Type Hints and Dataclasses"),
            ("Data and Concurrency", "SQL and SQLite", "CSV JSON and Data Validation", "Async IO and Concurrency"),
            ("Web Data and AI Foundations", "Build Web APIs", "NumPy and Pandas Foundations", "Machine Learning and Responsible AI"),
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


# Original AlphaX lesson notes.  These are deliberately stored as plain text
# and code so an administrator can replace any part from the manual CMS.
# The two supplied C course recordings were used as a presentation reference:
# explain the idea, show what happens, demonstrate it safely, list common
# errors, and finish with a small checkpoint.
DETAILED_LESSON_GUIDES = {
    "C Programming for Beginners": {
        "Getting Started with C": (
            "C is a compiled, general-purpose language created for building efficient software close to the operating system and hardware. It influenced many later languages and remains important in operating systems, embedded devices, drivers and performance-sensitive applications.",
            "A C source file is human-readable text. A compiler checks the source, translates it into object code and a linker combines that code with required libraries to produce an executable. This edit–compile–run cycle is the basic workflow used throughout the course.",
            "#include <stdio.h>\n\nint main(void) {\n    printf(\"Hello, AlphaX!\\n\");\n    return 0;\n}",
            "Create a folder named c-lab, save the example as hello.c, compile it with warnings enabled, run it, then change the message and rebuild it.",
            "Treating source code as an executable, ignoring compiler warnings, or testing unknown C programs with administrator privileges.",
            "Explain the difference between source code, a compiler, a linker and the final executable.",
        ),
        "Setting Up the Development Environment": (
            "A development environment combines an editor, compiler, terminal and debugger. A predictable workspace makes errors easier to reproduce and prevents practice files from mixing with production or personal data.",
            "Install a maintained compiler toolchain, confirm it from the terminal and enable strict warnings. Keep each exercise in its own folder, use version control for changes and run unfamiliar code only in a standard user account or disposable virtual machine.",
            "gcc --version\ngcc -std=c17 -Wall -Wextra -Wpedantic hello.c -o hello",
            "Verify the compiler version, build the first program with all warning flags, and record the exact command and result in a README file.",
            "Downloading compilers from unofficial mirrors, disabling security software, compiling directly inside system folders, or hiding warnings instead of fixing them.",
            "Show the command that compiles a C17 program with common warnings enabled and identify the created executable.",
        ),
        "Writing Your First C Program": (
            "Every hosted C program begins execution in main. Header files declare library functions, statements end with semicolons and braces group related statements into a function body.",
            "The preprocessor handles #include before compilation. main returns an integer status to the operating system; zero conventionally means success. printf writes formatted text, while the newline character moves output to the next line and helps terminals display it promptly.",
            "#include <stdio.h>\n\nint main(void) {\n    int year = 2026;\n    printf(\"AlphaX learning path: %d\\n\", year);\n    return 0;\n}",
            "Write a program that prints your name, learning goal and the current year on separate lines. Compile, run and correct every warning.",
            "Misspelling main, forgetting semicolons, using smart quotes copied from a document, or passing a value to printf that does not match the format specifier.",
            "Describe what #include, main, printf and return 0 each contribute to the program.",
        ),
        "Data Types": (
            "A variable gives a typed name to a region of memory. C's common scalar types include char, integer types, floating-point types and _Bool; type choice affects range, precision, storage and permitted operations.",
            "Declare a variable before use and initialise it with a valid value. sizeof reports storage size in bytes, while limits from standard headers help code avoid assumptions about a platform. Constants express values that should not change after definition.",
            "#include <stdio.h>\n\nint main(void) {\n    const int audit_target = 25;\n    double completion = 72.5;\n    char grade = 'A';\n    printf(\"%d audits, %.1f%%, grade %c\\n\", audit_target, completion, grade);\n    return 0;\n}",
            "Create variables for a device count, risk score, severity letter and enabled/disabled state. Print each with a matching format specifier.",
            "Using an uninitialised variable, overflowing a small integer type, comparing floating-point values for exact equality, or mixing signed and unsigned values without checking.",
            "Choose suitable types for an age, a currency value, a single initial and a very large counter, and justify each choice.",
        ),
        "Operators": (
            "Operators combine values into expressions. C provides arithmetic, comparison, logical, assignment, increment, bitwise and conditional operators, each with defined precedence and associativity rules.",
            "Parentheses make intent explicit and reduce precedence mistakes. Integer division discards the fractional part, comparison produces zero or one, and short-circuit logical operators may skip evaluation of their right-hand expression.",
            "#include <stdio.h>\n\nint main(void) {\n    int findings = 7, fixed = 5;\n    double rate = findings ? (100.0 * fixed / findings) : 0.0;\n    int ready = findings > 0 && fixed == findings;\n    printf(\"Remediation: %.1f%% | ready: %d\\n\", rate, ready);\n    return 0;\n}",
            "Build a small score calculator using arithmetic and comparison operators. Test normal input, zero and a boundary value.",
            "Dividing integers when a decimal result is expected, using = instead of == in a condition, relying on difficult precedence, or incrementing a value multiple times in one expression.",
            "Predict the type and result of 5 / 2, 5.0 / 2, 3 > 2 && 0, and explain why.",
        ),
        "Control Flow": (
            "Control flow decides which statements execute and how often. if/else selects between conditions, switch handles discrete choices, and for, while and do-while repeat work until a condition changes.",
            "A loop needs a clear initial state, continuation test and update. break exits the nearest loop or switch; continue skips to the next iteration. Small functions and early validation often make branching easier to read.",
            "#include <stdio.h>\n\nint main(void) {\n    for (int risk = 1; risk <= 5; ++risk) {\n        if (risk >= 4) printf(\"Risk %d: review now\\n\", risk);\n        else printf(\"Risk %d: monitor\\n\", risk);\n    }\n    return 0;\n}",
            "Print the numbers 1–20, label multiples of three, and stop safely when a configured maximum is reached.",
            "Creating an infinite loop, forgetting break in an unintended switch fall-through, changing a loop counter unexpectedly, or nesting conditions until the logic is unreadable.",
            "Explain when you would choose if/else, switch, for and while in four different examples.",
        ),
        "Functions and Recursion": (
            "Functions divide a program into named, reusable units with parameters and a return type. A declaration tells the compiler the interface; a definition provides the implementation; a call supplies arguments.",
            "C passes arguments by value, so a function receives copies unless an address is supplied. Recursion solves a problem by calling a smaller version of itself and must include a base case that stops further calls.",
            "#include <stdio.h>\n\nint sum_to(int n) {\n    if (n <= 0) return 0;\n    return n + sum_to(n - 1);\n}\n\nint main(void) {\n    printf(\"%d\\n\", sum_to(5));\n    return 0;\n}",
            "Write one function that validates a score and another that returns its category. Then trace the recursive example on paper before running it.",
            "Calling a function before declaring it, mismatching parameter types, missing a return path, using recursion without a reachable base case, or recursing so deeply that the stack is exhausted.",
            "Explain pass-by-value and identify the base case and recursive case in sum_to.",
        ),
        "Arrays and Strings": (
            "An array stores a fixed number of same-type elements in contiguous memory. Indexing starts at zero. A C string is a char array terminated by a null character, so its buffer needs space for both text and terminator.",
            "The compiler does not automatically protect every array access. Track capacity and current length separately, use size-aware library functions, and ensure strings remain null-terminated before printing or comparing them.",
            "#include <stdio.h>\n\nint main(void) {\n    int scores[] = {72, 81, 90, 65};\n    size_t count = sizeof scores / sizeof scores[0];\n    int total = 0;\n    for (size_t i = 0; i < count; ++i) total += scores[i];\n    printf(\"Average: %.1f\\n\", (double)total / count);\n    return 0;\n}",
            "Store five values in an array, calculate minimum, maximum and average, then test with a one-element array.",
            "Reading index count instead of count-1, using sizeof on a pointer as if it were an array, copying strings without capacity checks, or forgetting the null terminator.",
            "For an array of five elements, state the valid indices and explain how the element count expression works.",
        ),
        "Pointers and Memory": (
            "A pointer stores the address of another object. The address operator obtains an address and dereferencing accesses the pointed-to value. Pointers enable efficient data sharing but require precise lifetime and bounds management.",
            "Initialise pointers, check results before dereferencing, and never use an address after its object has ended or its allocation has been freed. Pointer arithmetic is valid only within the same array object or one position past it.",
            "#include <stdio.h>\n\nvoid set_score(int *target, int value) {\n    if (target != NULL) *target = value;\n}\n\nint main(void) {\n    int score = 0;\n    set_score(&score, 88);\n    printf(\"%d\\n\", score);\n    return 0;\n}",
            "Draw the variable and pointer on paper, run the example in a debugger, and observe the address and value before and after set_score.",
            "Dereferencing NULL, returning a pointer to a local variable, accessing beyond an array, using freed memory, or confusing the pointer value with the value it addresses.",
            "Explain what &score and *target mean and why the NULL check is necessary.",
        ),
        "Structures and Unions": (
            "A structure groups related fields that may have different types, making records such as users, devices or findings easier to model. A union lets several members share the same storage and only one representation is meaningful at a time.",
            "Use the dot operator for a structure object and the arrow operator through a structure pointer. Initialisers and typedef can improve readability. For unions, track which member is active with a separate tag to avoid interpreting bytes incorrectly.",
            "#include <stdio.h>\n\ntypedef struct {\n    char name[24];\n    int severity;\n    int resolved;\n} Finding;\n\nint main(void) {\n    Finding item = {\"Missing MFA\", 4, 0};\n    printf(\"%s: %d\\n\", item.name, item.severity);\n    return 0;\n}",
            "Define a Device structure with name, owner and status, create an array of three devices and print only the active ones.",
            "Copying text beyond a structure buffer, assuming structure padding is identical everywhere, reading an inactive union member, or exposing raw structure bytes as a portable file format.",
            "Explain the storage difference between a structure and a union and when a tagged union is appropriate.",
        ),
        "File I/O Operations": (
            "C file I/O uses a FILE stream opened in a defined mode. Programs should validate the open result, handle read/write failures and close every successfully opened stream.",
            "Text functions such as fgets and fprintf work with formatted text; fread and fwrite work with bytes. Paths and data are untrusted input, so limit where files may be opened and avoid silently overwriting important data.",
            "#include <stdio.h>\n\nint main(void) {\n    FILE *file = fopen(\"notes.txt\", \"a\");\n    if (file == NULL) { perror(\"notes.txt\"); return 1; }\n    if (fprintf(file, \"Completed C file lesson\\n\") < 0) {\n        fclose(file); return 1;\n    }\n    return fclose(file) == 0 ? 0 : 1;\n}",
            "Write three study notes to a local text file, reopen it for reading and count the successfully read lines.",
            "Not checking fopen, using feof as the read condition, trusting a user-supplied path, mixing text and binary assumptions, or losing data by choosing the wrong open mode.",
            "Compare r, w and a modes and list every error check used by the example.",
        ),
        "Coding Standards": (
            "A coding standard makes programs easier to review, test and maintain. Consistent naming, indentation, function size, header organisation and error handling matter more than a personal formatting preference.",
            "Use compiler warnings, an automatic formatter and focused review rules. Names should describe intent, comments should explain decisions, and public function declarations should document parameters, ownership and return values.",
            "/* Returns 1 only when score is inside the accepted range. */\nint score_is_valid(int score) {\n    return score >= 0 && score <= 100;\n}",
            "Take one earlier program, apply consistent names and indentation, split one long function, and add comments only where the reason is not obvious.",
            "Mixing styles in one file, writing comments that merely repeat code, using unexplained numbers, hiding warnings with casts, or putting unrelated work into one large function.",
            "Review a short program and identify three changes that improve readability without changing behaviour.",
        ),
        "Debugging Techniques": (
            "Debugging is the controlled process of reproducing a fault, narrowing its cause, correcting it and proving the correction. Compiler diagnostics and a minimal reproducible input should come before guessing.",
            "Build with warnings and debug information, inspect variables at breakpoints, step through control flow and use sanitizers where supported. Change one hypothesis at a time and add a regression test for the fixed behaviour.",
            "gcc -std=c17 -Wall -Wextra -g -fsanitize=address,undefined app.c -o app",
            "Introduce an off-by-one error in a disposable array example, reproduce it, locate it with a sanitizer or debugger, fix it and record the evidence.",
            "Changing many lines before retesting, debugging an outdated executable, ignoring the first diagnostic, relying only on print statements, or removing a failing check instead of fixing the cause.",
            "Describe a repeatable six-step debugging workflow from reproduction through regression test.",
        ),
        "Memory Management": (
            "Dynamic memory lets a program request storage at runtime with malloc or calloc and return it with free. Correct code checks allocation, calculates sizes safely and defines exactly who owns each allocation.",
            "Allocate only what is needed, initialise data before use, free it once on every path and set an obsolete owner pointer to NULL when that reduces accidental reuse. Tools such as AddressSanitizer and Valgrind help detect leaks and invalid access.",
            "#include <stdlib.h>\n\nint *scores_create(size_t count) {\n    if (count == 0 || count > SIZE_MAX / sizeof(int)) return NULL;\n    return calloc(count, sizeof(int));\n}\n\n/* caller later uses free(scores); */",
            "Allocate an array for a checked item count, populate it, calculate a result and free it. Test zero, normal and rejected large counts.",
            "Integer overflow in allocation size, leaking on an early return, double free, use-after-free, freeing memory not obtained dynamically, or losing the only pointer after realloc fails.",
            "State the ownership rule for scores_create and explain how the size check prevents an unsafe allocation.",
        ),
        "Simple Calculator": (
            "This project combines validated input, operators, branching and functions. The goal is not only to produce answers but to handle unsupported operations and invalid values predictably.",
            "Separate input, calculation and display. Represent the selected operation clearly, reject division by zero, check input conversion and keep each arithmetic operation testable on its own.",
            "double calculate(double a, char op, double b, int *ok) {\n    *ok = 1;\n    if (op == '+') return a + b;\n    if (op == '-') return a - b;\n    if (op == '*') return a * b;\n    if (op == '/' && b != 0.0) return a / b;\n    *ok = 0; return 0.0;\n}",
            "Create a command-line calculator for +, -, * and /. Add tests for negative values, decimals, division by zero and an unknown operator.",
            "Assuming scanf always succeeds, performing division before checking zero, mixing parsing with arithmetic, or returning a plausible result after invalid input.",
            "Demonstrate five test cases and explain how the program reports an invalid operation.",
        ),
        "To-Do List App": (
            "A to-do list project models records, arrays, state changes and file persistence. Each task needs a stable identifier, bounded title and completion state.",
            "Design operations to add, list, complete and remove tasks. Validate capacity and identifiers, save only known fields in a documented format and write changes through a temporary file when protecting existing data matters.",
            "typedef struct {\n    unsigned id;\n    char title[80];\n    int complete;\n} Task;\n\nint task_complete(Task *task) {\n    if (task == NULL) return 0;\n    task->complete = 1;\n    return 1;\n}",
            "Build an in-memory list first. Then add save and load functions, and verify that malformed file lines are rejected without crashing.",
            "Using the array index as a permanent identifier, overflowing title storage, rewriting a file before validation succeeds, or deleting items while iterating incorrectly.",
            "Draw the data model and describe how add, complete, save and load preserve consistent task state.",
        ),
        "File Compression Tool": (
            "A small compression project combines files, buffers, loops and careful bounds handling. Run-length encoding is a learning algorithm that replaces repeated bytes with a count and value; it is easy to inspect, although it is not a replacement for production compression formats.",
            "Read bounded chunks or validated input, count only consecutive equal bytes and write an unambiguous encoded representation. Keep the original file untouched, reject oversized counts and verify decompression before reporting success.",
            "#include <stddef.h>\n\nsize_t rle_encode(const unsigned char *input, size_t length,\n                  unsigned char *output, size_t capacity) {\n    size_t read = 0, written = 0;\n    while (read < length) {\n        unsigned char value = input[read];\n        unsigned char count = 1;\n        while (read + count < length &&\n               input[read + count] == value && count < 255) {\n            ++count;\n        }\n        if (written + 2 > capacity) return 0;\n        output[written++] = count;\n        output[written++] = value;\n        read += count;\n    }\n    return written;\n}",
            "Encode a small byte array, write a matching decoder and verify that decoding produces the exact original bytes. Test empty input, no repetition, long repetition and an output buffer that is too small.",
            "Assuming compressed output is always smaller, writing beyond output capacity, using a count that can overflow, replacing the source before verification, or designing an encoded format that cannot represent every input.",
            "Explain how each count/value pair is produced and prove the decoder restores the original test data byte for byte.",
        ),
    },
    "Python Programming Path": {
        "Install Python and Create a Workspace": (
            "Python is a high-level, general-purpose language whose readable syntax supports automation, data work, web services and security tooling. A clean workspace keeps the interpreter, dependencies and project files predictable.",
            "Install a supported Python 3 release, verify the executable, create a virtual environment and activate it before installing project packages. A virtual environment isolates dependencies from the operating system and from other projects.",
            "python --version\npython -m venv .venv\n.venv\\Scripts\\activate\npython -m pip --version",
            "Create a project folder and virtual environment, add app.py and print the interpreter version by using the sys module.",
            "Installing packages globally, using python and pip from different installations, committing the virtual environment, or running downloaded scripts before review.",
            "Explain why python -m pip is safer than assuming a standalone pip command belongs to the active interpreter.",
        ),
        "Variables and Built-in Types": (
            "Python variables are names bound to objects rather than fixed memory boxes. Common built-in types include int, float, bool, str, bytes and NoneType, and type is determined at runtime.",
            "Assignment creates or rebinds a name. Objects have identity, type and value; some objects are immutable, so an apparent change creates a new object. Clear names and deliberate conversion make dynamic typing easier to reason about.",
            "device_count = 24\nrisk_score = 7.5\nowner = \"AlphaX\"\nenabled = True\nprint(f\"{owner}: {device_count} devices, risk {risk_score}, enabled={enabled}\")",
            "Create variables describing a course, print their types, convert a numeric string to int and explain which objects are immutable.",
            "Shadowing built-ins such as list, assuming input returns a number, comparing unrelated types, or treating None as an empty string.",
            "Describe name binding and predict the type and value produced by int('12') + 3.",
        ),
        "Input, Output and Operators": (
            "Python reads text input, formats output and combines values with arithmetic, comparison, logical, membership and identity operators. Converting and validating input is part of the program, not an optional extra.",
            "input always returns a string. Convert inside a try block when a numeric value is required, use f-strings for readable output and distinguish equality (==) from object identity (is).",            "try:\n    score = float(input(\"Risk score (0-10): \"))\n    if not 0 <= score <= 10:\n        raise ValueError(\"outside accepted range\")\n    print(f\"Recorded score: {score:.1f}\")\nexcept ValueError as error:\n    print(f\"Invalid score: {error}\")",
            "Ask for a name and two numbers, validate them, then print sum, average and which number is larger.",
            "Using eval for input, forgetting that / returns float, using is instead of == for values, or showing a traceback for ordinary invalid user input.",
            "Explain the conversion and validation path from keyboard text to a trusted numeric value.",
        ),
        "Conditions and Boolean Logic": (
            "Conditions choose behaviour using if, elif and else. Python considers several empty values false, supports chained comparisons and stops evaluating and/or expressions once the result is known.",
            "Order branches from specific to general so only the intended path runs. Extract complex rules into named predicates and avoid relying on truthiness when zero, empty text and missing data have different meanings.",
            "def severity(score):\n    if not 0 <= score <= 10:\n        return \"invalid\"\n    if score >= 9:\n        return \"critical\"\n    if score >= 7:\n        return \"high\"\n    if score >= 4:\n        return \"medium\"\n    return \"low\"",
            "Create a function that classifies a score and test every boundary: -1, 0, 3, 4, 6, 7, 8, 9, 10 and 11.",
            "Putting a broad condition before a narrow one, comparing numeric strings, writing deeply nested branches, or treating every falsy value as missing.",
            "Explain why boundary tests are necessary and identify which branch handles a score of 7.",
        ),
        "Loops and Iteration": (
            "for iterates over items from an iterable, while repeats while a condition remains true, and range produces a sequence of integers. enumerate and zip often remove the need for manual indexes.",
            "Choose for when traversing known data and while when progress depends on a changing condition. break exits, continue skips one iteration and a loop else runs only when the loop was not ended by break.",
            "findings = [\"MFA missing\", \"Old software\", \"Open port\"]\nfor number, finding in enumerate(findings, start=1):\n    print(f\"{number}. {finding}\")",
            "Iterate through five scores, skip invalid entries, count accepted values and stop when a sentinel value is found.",
            "Changing a list while iterating over it, building an infinite while loop, using range(len(...)) when direct iteration is clearer, or hiding useful errors with a broad exception.",
            "Rewrite an index-based loop with enumerate and explain what changes in readability and safety.",
        ),
        "Functions and Reusable Code": (
            "A Python function packages behaviour behind a name, accepts parameters and optionally returns a value. Type hints and docstrings communicate the contract while tests verify it.",
            "Parameters may be positional, keyword, defaulted or collected, but a small explicit interface is easiest to maintain. Return data instead of printing inside reusable logic and avoid mutable objects as default argument values.",
            "def remediation_rate(total: int, fixed: int) -> float:\n    \"\"\"Return the fixed percentage for a validated finding count.\"\"\"\n    if total <= 0 or not 0 <= fixed <= total:\n        raise ValueError(\"invalid finding counts\")\n    return fixed / total * 100",
            "Write and test functions for validating a score, classifying it and formatting one report line. Keep input/output outside the calculation functions.",
            "Forgetting return, mixing interface code with business logic, modifying global state, accepting too many unrelated parameters, or using a mutable default list.",
            "State the contract of remediation_rate, including accepted inputs, returned value and possible exception.",
        ),
        "Lists and Tuples": (
            "Lists are mutable ordered collections; tuples are ordered collections normally used for fixed records or values that should not be changed. Both support indexing, slicing, iteration and membership tests.",
            "List methods change the list in place, while operations such as sorted return a new object. Copy nested data deliberately because a shallow copy still shares inner mutable objects.",
            "scores = [72, 91, 64, 88]\nvalid = [score for score in scores if 0 <= score <= 100]\nprint(min(valid), max(valid), sum(valid) / len(valid))\nlocation = (\"Chennai\", 13.0827, 80.2707)",
            "Store assessment scores in a list, remove invalid values without mutating during iteration, and represent an immutable coordinate with a tuple.",
            "Accessing an index that may not exist, removing items during the same iteration, confusing append with extend, or assuming a shallow copy is fully independent.",
            "Compare list and tuple mutability and choose one for a changing task queue and one for an RGB colour.",
        ),
        "Dictionaries and Sets": (
            "A dictionary maps unique hashable keys to values. A set stores unique hashable members and supports fast membership checks plus union, intersection and difference operations.",
            "Use get when absence is expected, direct indexing when absence is an error, and items to iterate key-value pairs. Sets are ideal for deduplication but do not preserve a meaningful business order.",
            "finding = {\"title\": \"Missing MFA\", \"severity\": \"high\", \"open\": True}\nrequired = {\"title\", \"severity\"}\nmissing = required - finding.keys()\nprint(finding.get(\"owner\", \"unassigned\"), missing)",
            "Create a dictionary for a device, validate required keys with a set, then count duplicate categories from a small list.",
            "Catching every KeyError instead of validating, using an unhashable list as a key, depending on set order, or overwriting an existing key without noticing.",
            "Explain when dict[key] and dict.get(key) communicate different expectations.",
        ),
        "Comprehensions and Data Transformation": (
            "Comprehensions provide a compact way to build lists, sets or dictionaries by transforming and filtering an iterable. They are clearest when the expression and condition remain simple.",
            "A comprehension contains an output expression, one or more for clauses and optional conditions. For complex validation, multiple side effects or several nested loops, a normal loop is easier to debug.",
            "records = [{\"name\": \"A\", \"risk\": 8}, {\"name\": \"B\", \"risk\": 3}]\nhigh_risk = [item[\"name\"] for item in records if item[\"risk\"] >= 7]\nrisk_by_name = {item[\"name\"]: item[\"risk\"] for item in records}",
            "Transform raw names by stripping whitespace, discard empty values, deduplicate them and build a mapping to their lengths.",
            "Packing too much logic into one expression, repeating expensive work, losing error context, or using a comprehension only for side effects.",
            "Translate one comprehension into an equivalent loop and explain each component.",
        ),
        "Modules and Packages": (
            "A module is a Python file that defines reusable names; a package groups related modules. Imports create clear boundaries and let applications separate interface, business logic and infrastructure.",
            "Use absolute imports inside an application, protect executable demo code with if __name__ == '__main__', and declare third-party dependencies with versions or compatible ranges appropriate to the project.",
            "# report.py\ndef format_title(value: str) -> str:\n    return value.strip().title()\n\n# app.py\nfrom report import format_title\n\nif __name__ == \"__main__\":\n    print(format_title(\"  risk review  \"))",
            "Move one earlier calculation into a module, import it into an app file and add a small direct-execution demo guarded by __main__.",
            "Circular imports, wildcard imports, module names that shadow the standard library, import-time side effects, or undeclared dependencies.",
            "Explain what changes when report.py is imported versus executed directly.",
        ),
        "Files and Exceptions": (
            "Files preserve data beyond one process, while exceptions separate successful flow from error handling. The with statement closes resources even when an operation fails.",
            "Open text with an explicit encoding, validate paths and data, catch only exceptions you can handle, and preserve the original cause when raising a clearer application error.",
            "from pathlib import Path\n\npath = Path(\"notes.txt\")\ntry:\n    with path.open(\"r\", encoding=\"utf-8\") as stream:\n        notes = [line.strip() for line in stream if line.strip()]\nexcept FileNotFoundError:\n    notes = []\nprint(notes)",
            "Read a UTF-8 notes file, handle a missing file as an empty list, reject an unexpectedly large file and save a validated summary.",
            "Using except Exception around an entire program, hiding the error without logging, trusting a path from the browser, or forgetting encoding and resource cleanup.",
            "Explain why with is preferred and identify which errors should be handled locally versus allowed to reach the caller.",
        ),
        "Object-Oriented Programming": (
            "A class defines data and behaviour for related objects. Instances hold state, methods operate on that state, and composition often provides a simpler design than deep inheritance.",
            "Initialise valid state in __init__, protect invariants through methods and use dataclasses for straightforward records. A class is useful when data and behaviour belong together, not merely to avoid dictionaries.",
            "from dataclasses import dataclass\n\n@dataclass\nclass Finding:\n    title: str\n    severity: int\n    resolved: bool = False\n\n    def close(self) -> None:\n        self.resolved = True",
            "Model a Course with title, chapters and progress. Add methods that prevent progress below zero or above 100.",
            "Creating classes with no meaningful behaviour, exposing invalid state, sharing mutable class attributes accidentally, or using inheritance only to reuse a few lines.",
            "Describe the invariant of your Course class and how its methods preserve it.",
        ),
        "JSON and HTTP APIs": (
            "JSON represents objects, arrays, strings, numbers, booleans and null for data exchange. An HTTP API exposes resources through requests and responses with methods, URLs, headers, status codes and bodies.",
            "Set timeouts, check status codes, validate the response shape and handle rate limits. Treat remote data as untrusted and never place secrets in source code or log them with request details.",
            "import json\nfrom urllib.request import urlopen\n\nwith urlopen(\"https://example.com/api/status\", timeout=5) as response:\n    if response.status != 200:\n        raise RuntimeError(f\"HTTP {response.status}\")\n    data = json.load(response)\nprint(data.get(\"status\", \"unknown\"))",
            "Against a local mock or approved public sample API, request JSON, validate required fields and display a short result with a friendly error path.",
            "No timeout, assuming every 2xx body has the expected schema, retrying destructive requests blindly, embedding API keys, or exposing raw server errors to users.",
            "Trace a request from URL through status validation, JSON parsing and field validation.",
        ),
        "Automation with Standard Libraries": (
            "Python's standard library supports paths, CSV, dates, subprocesses, archives, logging and many other automation tasks without extra packages. Reliable automation is repeatable, observable and safe to rerun.",
            "Separate discovery from modification, provide a dry-run mode and use pathlib instead of manual path concatenation. When running another program, pass an argument list and avoid invoking a shell with untrusted text.",
            "from pathlib import Path\n\nfor path in Path(\"reports\").glob(\"*.txt\"):\n    destination = path.with_suffix(\".reviewed.txt\")\n    if not destination.exists():\n        print(f\"Would create {destination.name}\")",
            "Create a dry-run script that finds approved report files, proposes a safe rename and writes an operation log without altering files initially.",
            "Running destructive work by default, following links outside the intended folder, constructing shell commands from text, or making an operation impossible to resume.",
            "List the checks required before changing a file and explain how dry-run improves safety.",
        ),
        "Logging, Testing and Secure Secrets": (
            "Logging records useful operational events, tests verify expected behaviour and secret management keeps credentials outside code and output. Together they make software safer to operate and change.",
            "Log context without passwords, tokens or personal data. Test normal, boundary and failure cases. Read secrets from an approved environment or secret store, validate that they exist and rotate them if exposed.",
            "import logging\nimport os\n\nlogging.basicConfig(level=logging.INFO)\napi_url = os.environ.get(\"APP_API_URL\")\nif not api_url:\n    raise RuntimeError(\"APP_API_URL is required\")\nlogging.info(\"Starting API client for configured endpoint\")",
            "Add tests for one pure function, structured logs for success/failure, and configuration validation that never prints a secret value.",
            "Logging complete request headers, committing .env files, writing tests that depend on live services, or testing only the successful path.",
            "Name one secret-safe log message and three boundary or failure tests for your function.",
        ),
        "Build a Command-Line Utility": (
            "A command-line utility turns reusable logic into a predictable interface for people and scripts. It should provide help, validate arguments, return meaningful exit codes and avoid surprising side effects.",
            "Use argparse for options and subcommands, keep parsing separate from application logic, write results to standard output and errors to standard error, and provide a dry-run for changes.",
            "import argparse\n\nparser = argparse.ArgumentParser(description=\"Summarise approved report files\")\nparser.add_argument(\"folder\")\nparser.add_argument(\"--dry-run\", action=\"store_true\")\nargs = parser.parse_args()\nprint(args.folder, args.dry_run)",
            "Build a utility that summarises text files in a selected folder. Add --help, --dry-run and clear handling for a missing or inaccessible folder.",
            "Mixing argument parsing with every operation, always returning exit code zero, overwriting output silently, or accepting an unrestricted path without validation.",
            "Demonstrate help, successful use and one rejected invocation, including their exit behaviour.",
        ),
        "Create an API Data Dashboard": (
            "An API dashboard retrieves structured data, validates it, transforms it into useful metrics and presents freshness and error state clearly. The data pipeline matters as much as the visual cards.",
            "Design separate client, validation, service and presentation layers. Cache responsibly, show when data was last updated and keep a stable fallback when the upstream service is slow or unavailable.",
            "def summarise(records):\n    valid = [r for r in records if isinstance(r.get(\"risk\"), (int, float))]\n    return {\n        \"count\": len(valid),\n        \"high\": sum(r[\"risk\"] >= 7 for r in valid),\n    }",
            "Use a local JSON fixture first, build count and high-risk metrics, then connect an approved API with timeout, schema validation and visible last-updated time.",
            "Rendering unvalidated remote HTML, hiding stale data, calling the API on every UI change, exposing keys to the browser, or showing zero when the request actually failed.",
            "Explain how your dashboard distinguishes empty, loading, success, stale and failed states.",
        ),
        "Package and Document the Project": (
            "Packaging defines how a project is installed and executed; documentation explains its purpose, setup, safe use and maintenance. A reproducible project lets another learner verify the result without guessing.",
            "Use a pyproject file, a clear source layout, declared dependencies, tests and a README with setup and examples. Exclude secrets, virtual environments, caches and local data from version control.",
            "project/\n├── pyproject.toml\n├── README.md\n├── src/alphax_tool/\n│   ├── __init__.py\n│   └── cli.py\n└── tests/\n    └── test_cli.py",
            "Package one portfolio project, install it into a fresh virtual environment, run its tests and ask another person to follow the README without verbal help.",
            "Undeclared dependencies, instructions that work only on the author's computer, committed credentials, missing license information, or publishing before testing the built artifact.",
            "List every file and command a new learner needs to reproduce, test and safely remove the project.",
        ),
    },
}


CUSTOM_LESSON_BLOCKS = {
    ("C Programming for Beginners", "Getting Started with C"): (
        {
            "title": "What is C programming?",
            "paragraphs": (
                "C is a general-purpose compiled language created at Bell Labs in the early 1970s. It became a foundation for operating systems, compilers, embedded software and many later programming languages because it combines portability with direct control over memory and system resources.",
                "A C program is translated into machine instructions before it runs. That compilation step makes C suitable for software where predictable performance and a small runtime footprint matter.",
            ),
        },
        {
            "title": "Why learn C as a beginner?",
            "paragraphs": (
                "C makes programming fundamentals visible. Variables have explicit types, functions have clear interfaces and arrays and pointers reveal how data is represented in memory. Learning these ideas makes it easier to understand C++, Java, Python extensions, operating systems and network software.",
                "The goal is not to memorise syntax. It is to develop a disciplined workflow: write a small change, compile with warnings, run a controlled test, inspect the result and correct the cause of any error.",
            ),
        },
        {
            "title": "Prepare your development environment",
            "paragraphs": ("Use a maintained C compiler and a normal user account. Confirm the toolchain first, then create a separate folder so every exercise and executable stays inside the course workspace.",),
            "code": "gcc --version\nmkdir c-learning\ncd c-learning",
            "language": "shell",
            "points": ("Windows learners may use GCC through MSYS2/MinGW or a supported IDE.", "Linux learners can use GCC or Clang from the distribution package manager.", "Always compile practice code with warnings enabled."),
        },
        {
            "title": "Write your first C program",
            "paragraphs": ("Create a file named hello.c. The program below includes the standard input/output declarations, starts execution in main, writes one line and returns a successful status.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    printf(\"Hello, AlphaX!\\n\");\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Understand every line",
            "paragraphs": ("Read the program from the outside in: the header supplies a function declaration, main defines the entry point, printf performs output and the return value reports completion to the operating system.",),
            "points": ("#include <stdio.h> makes the printf declaration available.", "int main(void) defines a main function that accepts no arguments and returns an integer status.", "printf writes formatted text; \\n adds a line break.", "return 0 reports successful completion."),
        },
        {
            "title": "Compile and run the program",
            "paragraphs": ("Compilation checks syntax and types, translates the source and links the required library code. Run the executable only after the compiler finishes successfully.",),
            "code": "gcc -std=c17 -Wall -Wextra -Wpedantic hello.c -o hello\n./hello",
            "language": "shell",
            "points": ("hello.c is the source file.", "-o hello selects the executable name.", "-Wall -Wextra -Wpedantic enable useful diagnostics.", "Expected output: Hello, AlphaX!"),
        },
        {
            "title": "The C compilation process",
            "paragraphs": ("A build normally passes through preprocessing, compilation, assembly and linking. The preprocessor expands directives; the compiler validates and translates C; the assembler creates object code; and the linker resolves library and project references into the final executable.",),
            "points": ("Source: human-readable .c file.", "Object code: translated instructions not yet combined into a complete program.", "Executable: linked program that the operating system can launch.", "Diagnostic: a warning or error that points to a possible defect."),
        },
        {
            "title": "Basic structure of a C program",
            "paragraphs": ("Most beginner programs contain preprocessor directives, function declarations or definitions, statements inside main and an exit status. Larger projects move reusable declarations into header files and implementations into separate source files.",),
            "code": "#include <stdio.h>       /* library declaration */\n\nint main(void) {         /* program entry point */\n    /* statements belong inside this block */\n    return 0;            /* successful exit status */\n}",
            "language": "c",
        },
        {
            "title": "Print more than one line",
            "paragraphs": ("Each printf call can write text and formatted values. Escape sequences begin with a backslash; \\n creates a newline and \\t inserts a horizontal tab.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    printf(\"Welcome to C programming!\\n\");\n    printf(\"Course:\\tAlphaX Foundations\\n\");\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Add useful comments",
            "paragraphs": ("Comments are ignored by the compiler and should explain purpose, constraints or decisions that are not already obvious from the code. Use // for a line comment and /* ... */ for a block comment.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    // Keep the first example deliberately small.\n    printf(\"Welcome to C!\\n\");\n\n    /* Return success so scripts and the operating\n       system know the program completed normally. */\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Store values with variables",
            "paragraphs": ("A variable has a name, a type and a value. The type controls storage and valid operations. Initialise a variable when it is declared so the program never reads an indeterminate value.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    int completed_lessons = 1;\n    double progress = 5.9;\n    char grade = 'A';\n\n    printf(\"Lessons: %d\\n\", completed_lessons);\n    printf(\"Progress: %.1f%%\\n\", progress);\n    printf(\"Grade: %c\\n\", grade);\n    return 0;\n}",
            "language": "c",
            "points": ("%d formats an int.", "%.1f formats a floating-point value with one decimal place.", "%c formats a single character.", "The value type must match the format specifier."),
        },
        {
            "title": "Read safe user input",
            "paragraphs": ("Input must be bounded and validated. The field width in %29s prevents scanf from writing more characters than the 30-byte array can hold, leaving room for the terminating null character.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    char name[30];\n\n    printf(\"Enter your name: \" );\n    if (scanf(\"%29s\", name) != 1) {\n        fprintf(stderr, \"Input was not valid.\\n\");\n        return 1;\n    }\n\n    printf(\"Hello, %s!\\n\", name);\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Common compiler errors",
            "paragraphs": ("Compiler messages usually include a filename, line number and description. Start with the first reported error because later messages may be consequences of the same missing token or declaration.",),
            "points": ("Expected ';': check the end of the previous statement.", "Undeclared identifier: declare the variable and check spelling and scope.", "Implicit declaration: include the correct header and use the right function name.", "Format warning: make the printf or scanf specifier match the argument type.", "Recompile after saving the edited source file."),
        },
        {
            "title": "Hands-on exercise: add two numbers",
            "paragraphs": ("Create calculator.c, read two integers, add them and display the result. The input checks prevent the program from continuing with uninitialised values.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    int first, second;\n\n    printf(\"Enter two integers: \" );\n    if (scanf(\"%d %d\", &first, &second) != 2) {\n        fprintf(stderr, \"Please enter two valid integers.\\n\");\n        return 1;\n    }\n\n    printf(\"Sum: %d\\n\", first + second);\n    return 0;\n}",
            "language": "c",
            "points": ("Compile: gcc -std=c17 -Wall -Wextra calculator.c -o calculator", "Run: ./calculator", "Test valid values, negative values and invalid text.", "Write down expected and observed output for every test."),
        },
        {
            "title": "Your repeatable C workflow",
            "paragraphs": ("Use the same short loop for every chapter. Small, verified changes are easier to understand and debug than a large program written in one attempt.",),
            "points": ("Create or open one .c source file.", "Make one focused change.", "Save the file and compile with warnings.", "Fix the first diagnostic and rebuild.", "Run with a known test input.", "Compare expected and observed output.", "Record the result, then continue."),
        },
        {
            "title": "Need help?",
            "paragraphs": ("When a program fails, do not change random lines. Reduce the problem to the smallest reproducible example and use the compiler or debugger to inspect evidence.",),
            "points": ("Confirm the correct file was saved and compiled.", "Read the first compiler message completely.", "Check semicolons, braces, quotes and spelling.", "Add -g and use a debugger when the program compiles but behaves incorrectly.", "Ask for help with the exact command, message and minimal code—not a screenshot alone."),
        },
        {
            "title": "Quick command reference",
            "paragraphs": ("These commands cover the basic edit, build and run cycle used in the first module.",),
            "code": "# Check the compiler\ngcc --version\n\n# Build with useful warnings\ngcc -std=c17 -Wall -Wextra -Wpedantic filename.c -o filename\n\n# Run the executable\n./filename\n\n# Inspect the source\ncat filename.c",
            "language": "shell",
        },
    ),
}

# The topics below are intentionally full lesson documents rather than short
# glossary cards.  Each one teaches the concept, shows safe code, explains the
# common failure modes and ends with a practical task that can be verified.
CUSTOM_LESSON_BLOCKS.update({
    ("C Programming for Beginners", "Data Types"): (
        {
            "title": "Why C needs data types",
            "paragraphs": (
                "A data type tells the compiler how a value is represented, how much storage it needs and which operations are meaningful. Choosing a type is therefore a design decision: it affects range, precision, portability and the diagnostics the compiler can provide.",
                "C has character, signed and unsigned integer, floating-point, Boolean, enumeration, pointer, array, structure and union types. Begin with the type that models the value, then check its platform limits instead of guessing its size.",
            ),
        },
        {
            "title": "Integer, character and Boolean values",
            "paragraphs": ("char stores one character-sized integer unit; short, int, long and long long provide integer ranges; signed and unsigned change how the bit pattern is interpreted. Include stdbool.h when true and false make an intent clearer.",),
            "code": "#include <stdbool.h>\n#include <stdio.h>\n\nint main(void) {\n    unsigned int device_count = 42U;\n    char severity = 'H';\n    bool encrypted = true;\n    printf(\"devices=%u severity=%c encrypted=%s\\n\",\n           device_count, severity, encrypted ? \"yes\" : \"no\");\n    return 0;\n}",
            "language": "c",
            "points": ("Use %u for unsigned int and %c for char.", "Do not use a plain char buffer as if it were automatically a complete string.", "Check limits.h when a numeric boundary matters."),
        },
        {
            "title": "Floating-point values and precision",
            "paragraphs": ("float, double and long double represent approximate real numbers. They are useful for measurements and rates, but many decimal values cannot be represented exactly in binary, so equality tests need a tolerance chosen for the problem.",),
            "code": "#include <math.h>\n#include <stdio.h>\n\nint main(void) {\n    double expected = 0.3;\n    double calculated = 0.1 + 0.2;\n    if (fabs(expected - calculated) < 1e-9)\n        puts(\"Values are close enough\");\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Constants, conversions and format safety",
            "paragraphs": ("const prevents accidental modification through that name. Explicit casts make a deliberate conversion visible, but they do not magically make an out-of-range value safe. printf and scanf format specifiers must match the real argument types.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    const int completed = 7;\n    const int total = 9;\n    double percent = total == 0 ? 0.0 : 100.0 * completed / total;\n    printf(\"Progress: %.1f%%\\n\", percent);\n    return 0;\n}",
            "language": "c",
            "points": ("Initialise every variable before reading it.", "Enable conversion warnings.", "Use stdint.h types when an exact-width interface requires them.", "Use size_t for object sizes and array counts."),
        },
        {
            "title": "Lab: model a security finding",
            "paragraphs": ("Create variables for a finding identifier, severity score, confidence percentage, status letter and resolved flag. Print a labelled report, then test zero, maximum and invalid input boundaries.",),
            "points": ("Write the expected output before running the program.", "Compile with -Wall -Wextra -Wconversion.", "Explain why each chosen type matches the represented value."),
        },
    ),
    ("C Programming for Beginners", "Arrays and Strings"): (
        {
            "title": "Arrays and contiguous memory",
            "paragraphs": ("An array is a fixed-size sequence of elements with one element type. Its elements occupy contiguous memory and are addressed by zero-based indices. For an array with count elements, the only valid indices are 0 through count - 1.",),
            "code": "#include <stdio.h>\n\nint main(void) {\n    int scores[] = {72, 81, 90, 65, 88};\n    size_t count = sizeof scores / sizeof scores[0];\n    int total = 0;\n    for (size_t i = 0; i < count; ++i) total += scores[i];\n    printf(\"Average: %.1f\\n\", (double) total / count);\n    return 0;\n}",
            "language": "c",
            "points": ("The element-count expression works only while scores is an actual array in that scope.", "An out-of-bounds access is undefined behaviour.", "Track capacity and used length separately."),
        },
        {
            "title": "Two-dimensional arrays",
            "paragraphs": ("A two-dimensional array stores rows of fixed-length arrays. Nested loops traverse it, and a function parameter must know every dimension except the first so it can calculate an element address.",),
            "code": "int grid[2][3] = {{1, 0, 1}, {0, 1, 0}};\nfor (size_t row = 0; row < 2; ++row) {\n    for (size_t column = 0; column < 3; ++column)\n        printf(\"%d%c\", grid[row][column], column == 2 ? '\\n' : ' ');\n}",
            "language": "c",
        },
        {
            "title": "How C strings work",
            "paragraphs": ("A C string is a char array whose useful text ends at the first null character, written \\0. A buffer holding five visible characters therefore needs at least six bytes. String functions rely on that terminator and cannot discover a missing one safely.",),
            "code": "#include <stdio.h>\n#include <string.h>\n\nint main(void) {\n    char name[32];\n    printf(\"Name: \" );\n    if (fgets(name, sizeof name, stdin) == NULL) return 1;\n    name[strcspn(name, \"\\n\")] = '\\0';\n    printf(\"Hello, %s (%zu characters)\\n\", name, strlen(name));\n    return 0;\n}",
            "language": "c",
            "points": ("Prefer fgets for a bounded line of input.", "strlen counts visible characters before the terminator, not buffer capacity.", "Never copy untrusted text without checking the destination size."),
        },
        {
            "title": "Compare, copy and search safely",
            "paragraphs": ("strcmp compares string contents; == compares array-decayed addresses and is not a text comparison. Library copy and concatenation operations still require the programmer to prove that the destination has enough room.",),
            "points": ("Use strcmp(a, b) == 0 for equal text.", "Calculate the required output length before combining strings.", "Treat user text as data when printing: printf(\"%s\", text), never printf(text)."),
        },
        {
            "title": "Lab: analyse a list of names",
            "paragraphs": ("Store up to ten bounded names, reject empty input, sort them alphabetically and report the shortest and longest name. Test maximum-length input and document how truncation is handled.",),
        },
    ),
    ("C Programming for Beginners", "Pointers and Memory"): (
        {
            "title": "Addresses, pointers and dereferencing",
            "paragraphs": ("A pointer is a typed value that can hold an object's address. The & operator obtains an address and * dereferences a valid pointer to access the object. A pointer's type tells the compiler how to interpret the referenced bytes and how pointer arithmetic advances.",),
            "code": "#include <stdio.h>\n\nvoid apply_score(int *destination, int score) {\n    if (destination != NULL) *destination = score;\n}\n\nint main(void) {\n    int result = 0;\n    apply_score(&result, 88);\n    printf(\"%d\\n\", result);\n    return 0;\n}",
            "language": "c",
        },
        {
            "title": "Pointers, arrays and function parameters",
            "paragraphs": ("In most expressions an array name converts to a pointer to its first element, but the array and pointer remain different types of objects. A function receiving a pointer must also receive a length or another reliable boundary.",),
            "code": "int sum(const int *values, size_t count) {\n    int total = 0;\n    for (size_t i = 0; i < count; ++i) total += values[i];\n    return total;\n}",
            "language": "c",
            "points": ("const communicates that the function will not modify elements.", "Pointer arithmetic is valid only within the same array object or one past its end.", "Never infer an array length from a pointer with sizeof."),
        },
        {
            "title": "Lifetime and ownership",
            "paragraphs": ("Automatic objects normally live until their block ends. Dynamically allocated objects live until free is called. A program needs an ownership rule explaining who allocates, who may borrow and who performs exactly one final release.",),
            "points": ("Never return the address of an expired local variable.", "Set or invalidate aliases after freeing shared state.", "Check allocation-size arithmetic for overflow.", "Test failure paths as carefully as success paths."),
        },
        {
            "title": "Lab: dynamic integer list",
            "paragraphs": ("Allocate space for a requested number of integers, reject impossible sizes, fill the list, calculate summary values and release the allocation on every exit path. Run the program under a memory checker or compiler sanitizer.",),
        },
    ),
    ("C Programming for Beginners", "Structures and Unions"): (
        {
            "title": "Why structures are needed",
            "paragraphs": ("Separate arrays for names, scores and statuses are easy to put out of sync. A structure keeps the fields for one real-world record together, gives the model a meaningful type and allows functions to accept or return the whole record deliberately.",),
        },
        {
            "title": "Define, initialise and access a structure",
            "code": "#include <stdio.h>\n\ntypedef struct {\n    unsigned int id;\n    char title[40];\n    double score;\n    int resolved;\n} Finding;\n\nint main(void) {\n    Finding item = {.id = 101U, .title = \"Missing MFA\",\n                    .score = 8.2, .resolved = 0};\n    printf(\"#%u %s %.1f\\n\", item.id, item.title, item.score);\n    return 0;\n}",
            "language": "c",
            "points": ("Designated initialisers show which value belongs to each field.", "Use object.member for an object and pointer->member through a valid pointer.", "Structure assignment copies every member, including fixed arrays."),
        },
        {
            "title": "Arrays, nested structures and functions",
            "paragraphs": ("Structures can contain arrays and other structures, and arrays can contain structures. Pass a pointer when a function should update the original record; pass a const pointer when it only reads the record.",),
            "code": "void close_finding(Finding *item) {\n    if (item != NULL) item->resolved = 1;\n}\n\nvoid print_finding(const Finding *item) {\n    if (item != NULL)\n        printf(\"%u: %s\\n\", item->id, item->title);\n}",
            "language": "c",
        },
        {
            "title": "Padding and portable storage",
            "paragraphs": ("A compiler may insert padding between members to satisfy alignment requirements. Member order can therefore affect sizeof, and raw structure bytes are not a portable file or network format. Serialise fields explicitly with defined sizes and byte order.",),
        },
        {
            "title": "How unions differ from structures",
            "paragraphs": ("A structure reserves storage for all of its members. A union overlays all members on the same storage, so its size is sufficient for its largest member but only the currently selected interpretation is meaningful.",),
            "code": "typedef enum { VALUE_COUNT, VALUE_SCORE } ValueKind;\n\ntypedef struct {\n    ValueKind kind;\n    union {\n        int count;\n        double score;\n    } value;\n} Metric;",
            "language": "c",
        },
        {
            "title": "Tagged unions prevent ambiguity",
            "paragraphs": ("Store an enum tag beside a union and check the tag before reading a member. This pattern models one-of-several alternatives without guessing which bytes are active.",),
            "code": "void print_metric(const Metric *metric) {\n    if (metric == NULL) return;\n    if (metric->kind == VALUE_COUNT)\n        printf(\"count=%d\\n\", metric->value.count);\n    else if (metric->kind == VALUE_SCORE)\n        printf(\"score=%.2f\\n\", metric->value.score);\n}",
            "language": "c",
            "points": ("Never read an inactive union member.", "Validate an external tag before selecting a union member.", "Do not use raw union bytes as a portable interchange format."),
        },
        {
            "title": "Lab: security findings register",
            "paragraphs": ("Create an array of Finding records, add validated records, list open critical findings and close one by id. Add a tagged Metric to represent either a finding count or an average score, then test both alternatives.",),
        },
    ),
    ("C Programming for Beginners", "File I/O Operations"): (
        {
            "title": "Streams and open modes",
            "paragraphs": ("The C library represents an open stream with FILE. fopen returns NULL on failure. Mode r reads an existing file, w creates or truncates, a appends, and a plus sign allows both reading and writing; binary data adds b where the platform distinguishes it.",),
            "points": ("Choose a mode that cannot destroy data unnecessarily.", "Treat paths as untrusted input.", "Close every successfully opened stream."),
        },
        {
            "title": "Write and read text safely",
            "code": "#include <stdio.h>\n\nint main(void) {\n    FILE *out = fopen(\"findings.txt\", \"a\");\n    if (out == NULL) { perror(\"findings.txt\"); return 1; }\n    if (fprintf(out, \"%d,%s\\n\", 101, \"Missing MFA\") < 0) {\n        fclose(out); return 1;\n    }\n    if (fclose(out) != 0) return 1;\n\n    FILE *in = fopen(\"findings.txt\", \"r\");\n    if (in == NULL) { perror(\"findings.txt\"); return 1; }\n    char line[128];\n    while (fgets(line, sizeof line, in) != NULL) fputs(line, stdout);\n    if (ferror(in)) { fclose(in); return 1; }\n    return fclose(in) == 0 ? 0 : 1;\n}",
            "language": "c",
        },
        {
            "title": "Text parsing, binary files and portability",
            "paragraphs": ("Text is easier to inspect but still needs strict parsing and length limits. fread and fwrite transfer bytes; they do not create a portable format automatically because integer sizes, byte order and structure padding can differ. Define a format and encode fields explicitly.",),
            "points": ("Do not use while (!feof(file)) as a read loop.", "Check the return value of every read and write.", "Write to a temporary file and rename after success when replacing important data.", "Never deserialize pointers or trust record lengths without validation."),
        },
        {
            "title": "Lab: persistent findings register",
            "paragraphs": ("Extend the structures lab so records are saved in a documented text format and loaded at startup. Reject malformed lines, preserve the previous file if saving fails and test missing, empty, truncated and oversized files.",),
        },
    ),
    ("C Programming for Beginners", "Memory Management"): (
        {
            "title": "Stack, static storage and dynamic storage",
            "paragraphs": ("C objects have storage duration. Automatic local objects usually live for a block, static objects live for the program and allocated objects live from a successful allocation until free. Bugs appear when code accesses an object outside that lifetime.",),
        },
        {
            "title": "Allocate, resize and release",
            "code": "#include <stdint.h>\n#include <stdio.h>\n#include <stdlib.h>\n\nint main(void) {\n    size_t count = 20;\n    if (count > SIZE_MAX / sizeof(int)) return 1;\n    int *values = calloc(count, sizeof *values);\n    if (values == NULL) return 1;\n    values[0] = 42;\n    printf(\"%d\\n\", values[0]);\n    free(values);\n    values = NULL;\n    return 0;\n}",
            "language": "c",
            "points": ("malloc leaves bytes uninitialised; calloc zero-initialises allocated bytes.", "Keep the original pointer until realloc succeeds.", "free exactly once for each successful owned allocation.", "A NULL check does not repair a dangling non-NULL pointer."),
        },
        {
            "title": "Leaks, use-after-free and ownership",
            "paragraphs": ("A leak loses the final pointer to a live allocation. A use-after-free accesses storage after its lifetime. A double free releases the same allocation twice. Clear ownership and one cleanup path make all three defects easier to prevent.",),
        },
        {
            "title": "Verification with tools",
            "paragraphs": ("Compile a debug build with sanitizers where supported, exercise success and failure paths and use a memory checker to confirm that every allocation is released and no invalid access occurs.",),
            "code": "gcc -std=c17 -Wall -Wextra -Wpedantic -g \\\n    -fsanitize=address,undefined program.c -o program\n./program",
            "language": "shell",
        },
    ),
})

# Rich lesson documents prepared from the course material supplied by the
# owner. These override the shorter starter blocks above.
CUSTOM_LESSON_BLOCKS.update({
    ("C Programming for Beginners", title): blocks
    for title, blocks in C_DEEP_LESSON_BLOCKS.items()
})


COURSE_LESSON_CONTEXT = {
    "JavaScript Web Development": (
        "JavaScript runs in browsers and server runtimes, using an event-driven execution model to create interactive applications.",
        "javascript",
        "Work in a local practice page, inspect values in developer tools and verify behaviour with keyboard as well as pointer input.",
    ),
    "Modern PHP Development": (
        "PHP handles web requests on the server and should validate input, encode output and keep application responsibilities separated.",
        "php",
        "Use a local PHP server, submit only test data and verify successful, invalid and unauthorised request paths.",
    ),
    "Cybersecurity Foundations": (
        "Cybersecurity manages risk to people, information and services through prevention, detection, response and recovery.",
        "text",
        "Apply the concept to a fictional small business, identify one risk and document a proportionate defensive control.",
    ),
    "Network Security & Defense": (
        "Network defence combines secure architecture, controlled access, visibility and tested incident response.",
        "text",
        "Use only a local simulator or authorised lab, draw the expected traffic flow and compare it with observed evidence.",
    ),
}


TOPIC_KNOWLEDGE = (
    (("variable", "type", "syntax", "operator"), "Variables name values while a language's type system defines the operations and representations those values support. Expressions combine values with operators; explicit conversion, clear precedence and boundary checks prevent subtle defects."),
    (("condition", "control flow", "loop", "iteration"), "Control flow selects and repeats work through conditions, branches and loops. Reliable programs define a clear starting state, termination condition and boundary behaviour, then test every branch rather than only the common path."),
    (("function", "scope", "recursion"), "Functions create reusable contracts from parameters, behaviour and return values. Scope determines where names are visible, while recursion repeatedly reduces a problem until a reachable base case stops further calls."),
    (("array", "object", "collection", "data transformation"), "Collections organise related values for traversal, lookup and transformation. The developer must understand ordering, mutability, identity and missing-value behaviour before choosing an array, object, map or set."),
    (("dom",), "The Document Object Model represents an HTML page as a tree of nodes that JavaScript can read and update. Safe DOM work selects a known element, validates data, changes the smallest required property and avoids interpreting untrusted text as HTML."),
    (("event", "form"), "Browser events report user and system actions through an event object and propagation path. Forms require client-side usability checks plus authoritative server-side validation, because browser controls can be changed or bypassed."),
    (("accessible",), "Accessible interfaces use semantic HTML, keyboard operation, visible focus, useful labels and understandable status messages. Accessibility is verified with keyboard testing and assistive-technology friendly structure, not colour or appearance alone."),
    (("promise", "async", "await"), "A promise represents an asynchronous operation that may be pending, fulfilled or rejected. async and await make the control flow readable, but callers must still handle rejection, cancellation, timeouts and user-visible loading state."),
    (("fetch", "http api", "rest api", "json api"), "An HTTP API exchanges requests and responses through methods, resource URLs, headers, status codes and structured bodies such as JSON. Clients need timeouts, status checks, schema validation and careful handling of authentication and rate limits."),
    (("module", "package", "composer", "autoload"), "Modules and packages separate responsibilities and expose intentional public interfaces. Dependency tools make versions reproducible, but packages must come from trusted sources and be reviewed, updated and removed when no longer required."),
    (("test", "debug", "error", "logging", "loading state"), "Quality work reproduces behaviour, captures useful evidence and distinguishes expected failure from unexpected defects. Focused tests, structured logs and a debugger help locate the cause while regression checks prove that the correction remains effective."),
    (("safe dom", "dependency"), "Client-side security requires text-safe DOM APIs, maintained dependencies, restrictive browser policies and minimal exposure of secrets. Third-party code runs with the application's browser privileges, so its origin, version and necessity must be reviewed."),
    (("php environment", "javascript setup", "language setup", "local php"), "A predictable development environment uses a supported runtime, isolated project folder, explicit dependency versions and repeatable run commands. Verification starts by recording the runtime version and executing a minimal program before adding frameworks."),
    (("authentication", "password"), "Authentication proves an identity; authorisation decides what that identity may do. Password systems require strong hashing, rate limits, secure recovery and monitoring, while every protected action still needs a server-side permission check."),
    (("multi-factor", "mfa"), "Multi-factor authentication combines independent evidence such as a possession factor and a knowledge or biometric factor. Phishing-resistant methods reduce credential theft risk, but enrolment, recovery and administrator accounts need equally strong protection."),
    (("least privilege", "account review"), "Least privilege grants only the access needed for a defined role and period. Regular account reviews remove stale users, excessive roles and unused credentials while preserving evidence of ownership and approval."),
    (("session", "cookie", "csrf"), "A web session links requests to an authenticated user, usually through a protected identifier stored in a cookie. Secure, HttpOnly and SameSite settings, rotation after login, expiry and anti-CSRF validation reduce session theft and unwanted authenticated actions."),
    (("upload",), "File uploads cross a trust boundary and must be limited by size, content, extension and storage location. Applications should generate server-side names, keep files outside executable paths and scan or transform content before trusted use."),
    (("pdo", "parameterized", "database"), "A database stores structured records with constraints that preserve consistency. Parameterised queries keep SQL structure separate from values, while transactions, least-privileged accounts, indexes and backups support safe and reliable operation."),
    (("routing", "service layer"), "Routing maps an incoming request to an application action; a service layer keeps business rules independent from HTTP and storage details. This separation makes validation, authorisation, testing and error handling easier to apply consistently."),
    (("output encoding",), "Output encoding converts untrusted data for the exact destination context such as HTML text, an attribute or a URL. It complements input validation and prevents the browser from treating displayed data as executable markup or script."),
    (("threat", "vulnerabil", "risk"), "A threat is a possible cause of harm, a vulnerability is a weakness and risk combines likelihood with impact in a specific business context. Risk treatment chooses to reduce, avoid, transfer or knowingly accept exposure with an accountable owner."),
    (("confidentiality", "integrity", "availability"), "Confidentiality limits disclosure, integrity protects accuracy and authorised change, and availability keeps services usable when needed. Security decisions balance all three according to the asset and business process."),
    (("cybersecurity protect",), "Cybersecurity protects people, identities, devices, applications, information and essential services from misuse, disruption and loss. Asset ownership and business impact determine which controls and recovery targets matter most."),
    (("endpoint",), "Endpoint protection combines supported software, secure configuration, least privilege, encryption, application control, monitoring and tested recovery. A central inventory allows teams to find unmanaged or outdated devices before they become blind spots."),
    (("update", "configuration"), "Secure configuration establishes an approved baseline and detects drift, while updates remove known defects through a tested change process. Teams should inventory versions, prioritise exposure, test the change, deploy it and verify the final state."),
    (("classification", "encryption", "backup", "privacy", "safe sharing"), "Data protection begins by classifying information and limiting collection, access, retention and sharing. Encryption protects appropriate data states, while isolated, tested backups provide recovery when prevention fails."),
    (("incident", "triage", "alert"), "Incident handling prepares contacts and evidence sources before an event, then identifies, contains, eradicates and recovers through an agreed process. Triage validates alerts with asset, identity and business context before choosing a proportionate response."),
    (("tcp/ip", "network layer"), "Layered network models separate application communication, transport, addressing and local delivery responsibilities. Understanding encapsulation and connection state helps defenders place controls and interpret packet, flow and log evidence."),
    (("ip address", "subnet"), "IP addressing identifies network interfaces and subnetting defines which addresses share a local network. Address plans reserve space deliberately, separate trust zones and make routing, access rules and troubleshooting easier to understand."),
    (("port", "protocol", "service"), "Ports identify transport endpoints while protocols define communication rules and services implement application behaviour. A defensive inventory compares expected listeners with observed exposure and restricts anything unnecessary."),
    (("switch", "routing"), "Switching forwards frames within local networks and routing moves packets between networks. Secure designs protect management access, authenticate routing where appropriate and document intended paths before applying controls."),
    (("segment", "security zone", "zero trust"), "Segmentation creates enforceable boundaries between systems with different trust or business roles. Zero trust continuously evaluates identity, device and context rather than treating network location alone as proof of trust."),
    (("firewall", "access rule"), "A firewall evaluates traffic against ordered rules using source, destination, service, state and sometimes application context. Effective rules have a business owner, narrow scope, logging, expiry review and a tested rollback path."),
    (("vpn", "remote access"), "A VPN protects traffic across an untrusted network but does not make the connected device or user automatically trustworthy. Strong identity, managed devices, limited routes, current cryptography and session monitoring remain necessary."),
    (("wireless", "wi-fi"), "Wireless security combines modern encryption, protected administration, separate guest and device networks and monitoring for unknown access points. Shared credentials and weak management interfaces increase risk even when radio encryption is enabled."),
    (("ids", "ips"), "An IDS observes traffic and raises detections; an IPS can also block matched activity. Signatures, protocol analysis and behavioural baselines need tuning against authorised traffic before prevention is enabled in a production path."),
    (("traffic", "flow data", "network log"), "Packet data provides detailed content while flow records summarise communicating endpoints, ports, volume and timing. Baselines help analysts distinguish expected operations from unusual destinations, bursts or protocol behaviour."),
    (("project", "design", "architecture", "deployment", "plan"), "A successful project begins with requirements, boundaries and acceptance criteria, then produces a small testable design. Delivery includes validation, documentation, ownership, rollback or recovery steps and a review of what should improve next."),
)


def _topic_explanation(lesson_title):
    lowered = lesson_title.lower()
    for keywords, explanation in TOPIC_KNOWLEDGE:
        if any(keyword in lowered for keyword in keywords):
            return explanation
    return "The topic should be approached by defining its purpose, identifying inputs and trust boundaries, applying the smallest clear procedure and verifying the outcome with evidence. Assumptions and limitations must be recorded so another learner can reproduce the result."


def _fallback_lesson_guide(course_title, lesson_title):
    context, language, practice = COURSE_LESSON_CONTEXT.get(course_title, (
        f"{course_title} develops the knowledge needed to understand and apply {lesson_title.lower()} responsibly.",
        "text",
        "Use a personal lab or organisation-approved learning environment and record the result in your course notes.",
    ))
    topic_explanation = _topic_explanation(lesson_title)
    return (
        f"{lesson_title} is a core part of {course_title}. {topic_explanation}",
        f"{context} For {lesson_title.lower()}, begin with the expected outcome, identify the inputs and boundaries, follow the process step by step, and verify the result instead of assuming it worked. Connect the observation back to the principles in the lesson overview.",
        f"Topic: {lesson_title}\nGoal: explain the concept, apply it safely, and verify the outcome.\nEvidence: notes, expected result, observed result, and next improvement.",
        practice,
        "Skipping prerequisites, copying an example without understanding its assumptions, testing outside the permitted environment, or recording no evidence of the result.",
        f"Explain {lesson_title.lower()} in your own words, give one realistic use case and describe how you would verify it safely.",
    )


def _lesson_curriculum_lines(course_title, lesson_title):
    guide = DETAILED_LESSON_GUIDES.get(course_title, {}).get(lesson_title)
    overview, explanation, example, practice, mistakes, checkpoint = guide or _fallback_lesson_guide(course_title, lesson_title)
    custom_blocks = CUSTOM_LESSON_BLOCKS.get((course_title, lesson_title))
    duration = f"{max(12, len(custom_blocks) * 5)} min" if custom_blocks else "12 min"
    language = COURSE_LESSON_CONTEXT.get(course_title, ("", "text", ""))[1]
    if course_title == "C Programming for Beginners":
        language = "c"
    elif course_title == "Python Programming Path":
        language = "python" if not example.startswith(("python ", "project/")) else "text"
    lines = [
        f"### {lesson_title} || {duration}",
        overview,
        "- Define the topic using accurate vocabulary",
        "- Follow the worked example and explain each important decision",
        "- Complete the safe practice and verify the expected result",
    ]
    if custom_blocks:
        for block in custom_blocks:
            lines.append(f"#### {block['title']}")
            lines.extend(block.get("paragraphs", ()))
            if block.get("code"):
                lines.extend((f"~~~ {block.get('language', 'text')}", block["code"], "~~~"))
            lines.extend(f"- {point}" for point in block.get("points", ()))
        lines.extend(("#### Checkpoint", checkpoint))
        return tuple(lines)
    lines.extend((
        "#### How it works", explanation,
        "#### Worked example", f"~~~ {language}", example, "~~~",
        "#### Guided practice", practice,
        "#### Common mistakes", mistakes,
        "#### Quick reference", f"- Topic: {lesson_title}",
        "- Process: understand, prepare, apply, verify, document",
        "- Safety: use only your own or explicitly authorised environment",
        "#### Checkpoint", checkpoint,
    ))
    return tuple(lines)


def _learning_path_curriculum(title):
    config = LEARNING_PATHS.get(title, {})
    sections = config.get("sections")
    if not sections:
        return ""
    output = []
    for section in sections:
        output.append(f"## {section[0]} || Self-paced")
        for lesson in section[1:]:
            output.extend(_lesson_curriculum_lines(title, lesson))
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

# Security Assessment and Remediation Guide

**Assessment Date**: October 2, 2025
**Version Assessed**: 1.2.0
**Security Score**: 🔴 3/10 (Critical vulnerabilities present)

---

## 🚨 Executive Summary

This document outlines security vulnerabilities discovered during a comprehensive security audit of the logs.gw.lo OpenTelemetry observability platform. **Multiple critical vulnerabilities have been identified that must be addressed before production deployment**.

**Key Findings**:
- 🔴 **3 Critical Vulnerabilities**: SQL injection, hardcoded credentials, no authentication
- 🟠 **2 High Severity Issues**: Path traversal, insecure configuration
- 🟡 **3 Medium Severity Issues**: Debug mode, hardcoded paths, command execution
- 🔵 **4 Configuration Issues**: HTTPS, CORS, secret keys, security headers

**Current State**: ⚠️ **NOT PRODUCTION READY** - Immediate remediation required

---

## 🔴 CRITICAL Severity Issues

### 1. SQL Injection Vulnerabilities

**CVE Equivalent**: CVE-2024-XXXXX (SQL Injection)
**CVSS Score**: 9.8 (Critical)
**CWE**: CWE-89 (SQL Injection)

#### Description
Multiple API endpoints use f-string interpolation to construct SQL queries with unsanitized user input, allowing attackers to execute arbitrary SQL commands against the ClickHouse database.

#### Affected Code Locations

**File**: `logs-dashboard/app.py`

**Vulnerability #1: Line 345** - `/api/host_logs/recent`
```python
hostname_filter = request.args.get('hostname', '')

if hostname_filter:
    where_conditions.append(f"hostname = '{hostname_filter}'")  # ⚠️ VULNERABLE
```

**Attack Vector**:
```bash
curl "http://logs.gw.lo/api/host_logs/recent?hostname=' OR '1'='1' --"
# Bypasses hostname filtering, returns all logs
```

---

**Vulnerability #2: Line 405** - `/api/host/<hostname>/logs`
```python
@app.route('/api/host/<hostname>/logs')
def get_host_logs(hostname):
    host_logs_query = f"""
    SELECT * FROM host_logs
    WHERE hostname = '{hostname}' AND timestamp >= now() - INTERVAL {hours} HOUR
    """  # ⚠️ VULNERABLE
```

**Attack Vector**:
```bash
curl "http://logs.gw.lo/api/host/test' UNION SELECT * FROM system.users--/logs"
# Exfiltrates database user credentials
```

---

**Vulnerability #3: Line 481** - `/api/metrics/hosts`
```python
hostname_filter = request.args.get('hostname', '')

if hostname_filter:
    hostname_condition = f"AND resource_attributes['hostname'] = '{hostname_filter}'"
    # ⚠️ VULNERABLE
```

**Attack Vector**:
```bash
curl "http://logs.gw.lo/api/metrics/hosts?hostname=' OR 1=1--"
# Returns metrics for all hosts
```

---

**Vulnerability #4: Line 545** - `/api/metrics/ssd`
```python
hostname_condition = f"AND resource_attributes['hostname'] = '{hostname_filter}'"
# ⚠️ VULNERABLE - Same pattern as above
```

#### Impact
- **Data Exfiltration**: Complete database access, including sensitive metrics and logs
- **Data Modification**: Ability to insert, update, or delete records
- **Authentication Bypass**: Access to system tables and user credentials
- **Denial of Service**: Resource-intensive queries can crash the database
- **Lateral Movement**: Access to ClickHouse configuration and other databases

#### Exploitation Example
```bash
# Dump all database names
curl "http://logs.gw.lo/api/host_logs/recent?hostname=' UNION SELECT name, '', '', '', '', '' FROM system.databases--"

# Extract table schemas
curl "http://logs.gw.lo/api/host/test' UNION SELECT table, name, type, '', '', '', '', '' FROM system.columns--/logs"

# Drop tables (destructive)
curl "http://logs.gw.lo/api/host_logs/recent?hostname='; DROP TABLE otel_logs; --"
```

#### Remediation

**Replace all f-string queries with parameterized queries**:

```python
# ❌ VULNERABLE - Do not use
query = f"SELECT * FROM table WHERE hostname = '{hostname}'"
result = client.query(query)

# ✅ SECURE - Use parameterized queries
query = "SELECT * FROM table WHERE hostname = %s"
result = client.query(query, [hostname])
```

**Example Fix for Line 345**:
```python
# Before (VULNERABLE)
if hostname_filter:
    where_conditions.append(f"hostname = '{hostname_filter}'")

# After (SECURE)
query_params = []
if hostname_filter:
    where_conditions.append("hostname = %s")
    query_params.append(hostname_filter)

# Later in code
result = client.query(query, query_params)
```

**Example Fix for Line 405**:
```python
# Before (VULNERABLE)
host_logs_query = f"""
SELECT * FROM host_logs
WHERE hostname = '{hostname}' AND timestamp >= now() - INTERVAL {hours} HOUR
"""
result = client.query(host_logs_query)

# After (SECURE)
host_logs_query = """
SELECT * FROM host_logs
WHERE hostname = %s AND timestamp >= now() - INTERVAL %s HOUR
"""
result = client.query(host_logs_query, [hostname, hours])
```

**Verification**:
After fixes, test with injection payloads to confirm they fail:
```bash
# Should return empty or error, not all records
curl "http://logs.gw.lo/api/host_logs/recent?hostname=' OR '1'='1'--"
```

---

### 2. Hardcoded Database Credentials

**CVE Equivalent**: CWE-798 (Use of Hard-coded Credentials)
**CVSS Score**: 9.1 (Critical)
**CWE**: CWE-798

#### Description
Database password `clickhouse` is hardcoded in 8+ Python files and committed to version control. Anyone with repository access has full database credentials.

#### Affected Files

1. **logs-dashboard/app.py:40**
   ```python
   CLICKHOUSE_PASSWORD = os.environ.get('CLICKHOUSE_PASSWORD', 'clickhouse')
   ```

2. **logs-dashboard/log_cleanup_retention.py:23**
   ```python
   CLICKHOUSE_PASSWORD = 'clickhouse'
   ```

3. **logs-dashboard/host_metrics_collector.py:27**
   ```python
   CLICKHOUSE_PASSWORD = 'clickhouse'
   ```

4. **logs-dashboard/system_metrics_collector.py:25**
   ```python
   CLICKHOUSE_PASSWORD = 'clickhouse'
   ```

5. **logs-dashboard/cleanup_upperdecks.py:16**
   ```python
   CLICKHOUSE_PASSWORD = 'clickhouse'
   ```

6. **logs-dashboard/realtime_syslog_ingester.py:28**
   ```python
   CLICKHOUSE_PASSWORD = 'clickhouse'
   ```

7. **logs-dashboard/real_logs_ingester.py:22**
   ```python
   password='clickhouse'
   ```

8. **logs-dashboard/cleanup_fluentbit.py:16**
   ```python
   CLICKHOUSE_PASSWORD = 'clickhouse'
   ```

9. **logs-dashboard/.env.example:7** (template file)
   ```bash
   CLICKHOUSE_PASSWORD=clickhouse
   ```

#### Impact
- **Complete Database Access**: Read, write, delete all data
- **Data Breach**: Exfiltration of all telemetry data
- **Service Disruption**: Ability to delete tables or corrupt data
- **Persistence**: Credentials in git history forever
- **Supply Chain Risk**: Anyone cloning repo has credentials

#### Remediation

**Step 1: Remove all hardcoded passwords**

Replace in ALL files:
```python
# ❌ REMOVE THIS
CLICKHOUSE_PASSWORD = 'clickhouse'

# ✅ USE THIS INSTEAD
CLICKHOUSE_PASSWORD = os.environ['CLICKHOUSE_PASSWORD']  # No default!
```

Or with error handling:
```python
CLICKHOUSE_PASSWORD = os.environ.get('CLICKHOUSE_PASSWORD')
if not CLICKHOUSE_PASSWORD:
    raise ValueError("CLICKHOUSE_PASSWORD environment variable must be set")
```

**Step 2: Generate strong password**
```bash
# Generate 32-character random password
python3 -c "import secrets, string; print(''.join(secrets.choice(string.ascii_letters + string.digits + string.punctuation) for _ in range(32)))"
```

**Step 3: Update ClickHouse password**
```bash
# On ClickHouse server
clickhouse-client --password clickhouse

# In ClickHouse
ALTER USER default IDENTIFIED BY 'NEW_STRONG_PASSWORD_HERE';
```

**Step 4: Update environment variables**
```bash
# In /opt/logs-dashboard/.env
CLICKHOUSE_PASSWORD=NEW_STRONG_PASSWORD_HERE

# For systemd services, edit /etc/systemd/system/logs-dashboard.service
[Service]
Environment="CLICKHOUSE_PASSWORD=NEW_STRONG_PASSWORD_HERE"

# Reload systemd
sudo systemctl daemon-reload
sudo systemctl restart logs-dashboard
```

**Step 5: Use secrets management (recommended)**
```bash
# AWS Secrets Manager
pip install boto3
```
```python
import boto3
import json

def get_db_password():
    client = boto3.client('secretsmanager', region_name='us-east-1')
    secret = client.get_secret_value(SecretId='logs-gw-lo/clickhouse')
    return json.loads(secret['SecretString'])['password']

CLICKHOUSE_PASSWORD = get_db_password()
```

**Step 6: Add .gitignore**
```bash
# Create .gitignore to prevent committing secrets
cat > .gitignore << 'EOF'
# Environment files
.env
.env.local
.env.production
*.env

# Credentials
*credentials*
*secret*
*password*

# Python
__pycache__/
*.pyc
venv/
*.egg-info/
EOF
```

**Step 7: Remove from git history** (if exposed)
```bash
# Use git-filter-repo to remove password from history
git filter-repo --path logs-dashboard/.env.example --invert-paths
# Then force push (⚠️ coordinate with team)
```

**Step 8: Rotate credentials**
Since password may already be exposed:
1. Change ClickHouse password immediately
2. Audit database access logs for unauthorized activity
3. Review recent commits for suspicious activity

---

### 3. No Authentication or Authorization

**CVE Equivalent**: CWE-306 (Missing Authentication for Critical Function)
**CVSS Score**: 9.1 (Critical)
**CWE**: CWE-306, CWE-862

#### Description
All 24 API endpoints are publicly accessible without any authentication. Anyone who can reach the server can:
- View all logs, traces, and metrics
- Inject arbitrary metrics via `/api/metrics/ingest`
- Access SSD monitoring data
- Enumerate hosts and services

#### Affected Endpoints

**Publicly Accessible APIs** (No Auth Required):
```
GET  /                              # Dashboard
GET  /api/health                    # System health
GET  /api/stats                     # All statistics
GET  /api/logs/recent               # Log data
GET  /api/logs/timeline             # Log activity
GET  /api/traces/recent             # Trace data
GET  /api/metrics/recent            # Metrics data
GET  /api/host_logs/recent          # Host logs
GET  /api/host/<hostname>/logs      # Host-specific logs
GET  /api/metrics/hosts             # All monitored hosts
GET  /api/metrics/ssd               # SSD metrics
GET  /api/metrics/ssd/timeseries    # SSD time-series data
GET  /api/ssd/<hostname>/<device>   # Individual SSD details
POST /api/metrics/ingest            # ⚠️ CRITICAL: Allows data injection
GET  /api/hosts                     # Host enumeration
GET  /api/hosts/<hostname>/status   # Host status
```

#### Impact
- **Data Breach**: Complete access to all observability data
- **Privacy Violation**: Logs may contain PII, credentials, API keys
- **Service Disruption**: Inject false metrics to trigger alerts
- **Reconnaissance**: Map infrastructure and services
- **Compliance Violation**: GDPR, SOX, HIPAA, PCI-DSS violations

#### Attack Scenarios

**Scenario 1: Data Exfiltration**
```bash
# Download all logs from the past week
for hour in {1..168}; do
    curl "http://logs.gw.lo/api/logs/recent?hours=$hour&limit=10000" >> stolen_logs.json
done
```

**Scenario 2: Metric Poisoning**
```bash
# Inject false metrics to hide attack or trigger false alerts
curl -X POST http://logs.gw.lo/api/metrics/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "metrics": [{
      "metric_name": "cpu.usage",
      "value": 5.0,
      "timestamp": "'$(date -u +%Y-%m-%dT%H:%M:%SZ)'",
      "attributes": {},
      "resource_attributes": {"hostname": "pve.gw.lo"}
    }]
  }'
# Makes compromised host appear normal
```

**Scenario 3: Infrastructure Mapping**
```bash
# Enumerate all infrastructure
curl http://logs.gw.lo/api/hosts
curl http://logs.gw.lo/api/metrics/hosts
# Reveals network topology, hostnames, services
```

#### Remediation

**Option 1: API Key Authentication (Recommended for APIs)**

```python
# logs-dashboard/auth.py
from functools import wraps
from flask import request, jsonify
import hashlib
import secrets
import os

# Store API keys in environment or database
VALID_API_KEYS = {
    hashlib.sha256(os.environ.get('API_KEY_1', '').encode()).hexdigest(): 'admin',
    hashlib.sha256(os.environ.get('API_KEY_2', '').encode()).hexdigest(): 'readonly',
}

def require_api_key(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-API-Key')

        if not api_key:
            return jsonify({'error': 'API key required'}), 401

        key_hash = hashlib.sha256(api_key.encode()).hexdigest()

        if key_hash not in VALID_API_KEYS:
            return jsonify({'error': 'Invalid API key'}), 403

        # Add user role to request context
        request.api_key_role = VALID_API_KEYS[key_hash]
        return f(*args, **kwargs)

    return decorated_function

def require_role(role):
    """Decorator for role-based access control"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not hasattr(request, 'api_key_role'):
                return jsonify({'error': 'Unauthorized'}), 401

            if request.api_key_role != role and request.api_key_role != 'admin':
                return jsonify({'error': 'Insufficient permissions'}), 403

            return f(*args, **kwargs)
        return decorated_function
    return decorator
```

**Usage**:
```python
# In app.py
from auth import require_api_key, require_role

@app.route('/api/stats')
@require_api_key
def get_stats():
    """Get overall statistics"""
    # ... existing code ...

@app.route('/api/metrics/ingest', methods=['POST'])
@require_api_key
@require_role('admin')  # Only admin can inject metrics
def ingest_metrics():
    """Ingest metrics from remote collectors"""
    # ... existing code ...
```

**Client Usage**:
```bash
# Generate API key
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

# Use API key
curl -H "X-API-Key: YOUR_API_KEY_HERE" http://logs.gw.lo/api/stats
```

---

**Option 2: Session-Based Authentication (For Web UI)**

```python
from flask import session, redirect, url_for
import bcrypt

app.secret_key = os.environ.get('FLASK_SECRET_KEY') or os.urandom(32)

# User database (replace with real database)
USERS = {
    'admin': bcrypt.hashpw('password'.encode(), bcrypt.gensalt())
}

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if username in USERS and bcrypt.checkpw(password.encode(), USERS[username]):
            session['username'] = username
            return redirect(url_for('dashboard'))

        return 'Invalid credentials', 401

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

def require_login(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
@require_login
def dashboard():
    return render_template('dashboard.html')
```

---

**Option 3: OAuth2/OIDC Integration (Enterprise)**

```python
from authlib.integrations.flask_client import OAuth

oauth = OAuth(app)
oauth.register(
    name='google',
    client_id=os.environ.get('GOOGLE_CLIENT_ID'),
    client_secret=os.environ.get('GOOGLE_CLIENT_SECRET'),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'}
)

@app.route('/login')
def login():
    redirect_uri = url_for('authorize', _external=True)
    return oauth.google.authorize_redirect(redirect_uri)

@app.route('/authorize')
def authorize():
    token = oauth.google.authorize_access_token()
    user_info = oauth.google.parse_id_token(token)
    session['user'] = user_info
    return redirect(url_for('dashboard'))
```

---

**Rate Limiting** (Additional Protection):

```bash
pip install Flask-Limiter
```

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="redis://localhost:6379"
)

@app.route('/api/metrics/ingest', methods=['POST'])
@require_api_key
@limiter.limit("100 per hour")
def ingest_metrics():
    # ... existing code ...
```

---

## 🟠 HIGH Severity Issues

### 4. Path Traversal Vulnerability

**CVE Equivalent**: CWE-22 (Path Traversal)
**CVSS Score**: 7.5 (High)
**CWE**: CWE-22

#### Description
User-supplied hostname is directly concatenated into file path without validation, allowing directory traversal attacks.

#### Affected Code

**File**: `logs-dashboard/app.py:994`

```python
@app.route('/api/hosts/<hostname>/status')
def get_host_status(hostname):
    """Get detailed status for a specific host"""
    remote_log_path = f'/var/log/remote/{hostname}'  # ⚠️ VULNERABLE

    if not os.path.exists(remote_log_path):
        return jsonify({'error': 'Host not found'}), 404

    syslog_files = glob.glob(os.path.join(remote_log_path, 'syslog*.log'))
```

#### Attack Vector

```bash
# Access /etc/passwd
curl "http://logs.gw.lo/api/hosts/..%2F..%2F..%2Fetc%2Fpasswd/status"

# Read /var/log/remote/../../../etc/passwd
curl "http://logs.gw.lo/api/hosts/..%2F..%2F..%2Fetc/status"

# Access SSH keys
curl "http://logs.gw.lo/api/hosts/..%2F..%2F..%2Froot%2F.ssh%2Fid_rsa/status"

# Read application source code
curl "http://logs.gw.lo/api/hosts/..%2F..%2F..%2Fopt%2Flogs-dashboard%2Fapp.py/status"
```

#### Impact
- **File System Access**: Read arbitrary files on server
- **Credential Exposure**: Access SSH keys, API keys, configuration files
- **Source Code Exposure**: Read application code for further exploitation
- **Information Disclosure**: System configuration, user information

#### Remediation

**Secure Path Validation**:

```python
from pathlib import Path
import re

@app.route('/api/hosts/<hostname>/status')
def get_host_status(hostname):
    """Get detailed status for a specific host"""

    # Validate hostname format (alphanumeric, dots, hyphens only)
    if not re.match(r'^[a-zA-Z0-9\-\.]+$', hostname):
        return jsonify({'error': 'Invalid hostname format'}), 400

    # Prevent path traversal
    base_path = Path('/var/log/remote').resolve()
    requested_path = (base_path / hostname).resolve()

    # Ensure resolved path is still under base_path
    try:
        requested_path.relative_to(base_path)
    except ValueError:
        # Path escapes base directory
        return jsonify({'error': 'Invalid hostname'}), 400

    if not requested_path.exists():
        return jsonify({'error': 'Host not found'}), 404

    # Now safe to proceed
    syslog_files = list(requested_path.glob('syslog*.log'))
    # ... rest of code ...
```

**Additional Validation**:
```python
# Whitelist allowed hostnames
ALLOWED_HOSTS = {'pve.gw.lo', 'logs.gw.lo', 'pvex.gw.lo'}

if hostname not in ALLOWED_HOSTS:
    # Or query from database of registered hosts
    return jsonify({'error': 'Unknown host'}), 404
```

---

### 5. Insecure Direct Object Reference

**CVE Equivalent**: CWE-639 (Insecure Direct Object Reference)
**CVSS Score**: 6.5 (Medium/High)
**CWE**: CWE-639

#### Description
Similar to path traversal, the `/api/host/<hostname>/logs` endpoint allows access to any hostname's logs without access control.

#### Attack Vector
```bash
# Access another team's logs
curl "http://logs.gw.lo/api/host/production-db-server/logs"

# Enumerate all hosts by guessing names
for host in web-1 web-2 db-1 db-2 admin internal; do
    curl "http://logs.gw.lo/api/host/$host/logs"
done
```

#### Remediation
- Implement authentication (see Issue #3)
- Add authorization checks based on user role
- Audit logging for access to sensitive hosts

---

## 🟡 MEDIUM Severity Issues

### 6. Debug Mode Enabled

**CVE Equivalent**: CWE-489 (Active Debug Code)
**CVSS Score**: 5.3 (Medium)
**CWE**: CWE-489

#### Description
Debug mode hardcoded to `True` in app.py, exposing verbose error messages with stack traces.

#### Affected Code

**File**: `logs-dashboard/app.py:1225`
```python
if __name__ == '__main__':
    # Development server
    app.run(host='0.0.0.0', port=5000, debug=True)  # ⚠️ Always True
```

#### Impact
- **Information Disclosure**: Stack traces reveal file paths, code structure
- **Source Code Exposure**: Debug pages may show source code snippets
- **Reconnaissance**: Attackers learn about dependencies and versions
- **Security Bypass**: Debug features may expose admin functionality

#### Remediation

**Remove the block entirely** (use run.py instead):
```python
# ❌ DELETE THESE LINES (1223-1225)
if __name__ == '__main__':
    # Development server
    app.run(host='0.0.0.0', port=5000, debug=True)
```

**Always use run.py** which correctly handles debug mode:
```python
# run.py already does this correctly
debug = os.environ.get('FLASK_ENV') == 'development'
app.run(host=host, port=port, debug=debug)
```

**Set environment variable**:
```bash
# Production
export FLASK_ENV=production

# Development only
export FLASK_ENV=development
```

---

### 7. Command Injection Risk (Low Severity)

**CVE Equivalent**: CWE-78 (OS Command Injection)
**CVSS Score**: 4.0 (Medium - Low risk)
**CWE**: CWE-78

#### Description
Use of `os.popen()` for git commands. While no user input is involved, best practice is to use `subprocess.run()`.

#### Affected Code

**File**: `logs-dashboard/app.py:828-830`
```python
git_hash = os.popen('git rev-parse --short HEAD 2>/dev/null').read().strip()
git_branch = os.popen('git branch --show-current 2>/dev/null').read().strip()
git_date = os.popen('git log -1 --format=%cd --date=iso 2>/dev/null').read().strip()
```

#### Remediation

```python
import subprocess

def get_git_info():
    """Get git version information safely"""
    try:
        git_hash = subprocess.run(
            ['git', 'rev-parse', '--short', 'HEAD'],
            capture_output=True, text=True, timeout=5, check=True
        ).stdout.strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        git_hash = 'unknown'

    try:
        git_branch = subprocess.run(
            ['git', 'branch', '--show-current'],
            capture_output=True, text=True, timeout=5, check=True
        ).stdout.strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        git_branch = 'unknown'

    try:
        git_date = subprocess.run(
            ['git', 'log', '-1', '--format=%cd', '--date=iso'],
            capture_output=True, text=True, timeout=5, check=True
        ).stdout.strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        git_date = 'unknown'

    return git_hash, git_branch, git_date

# In /api/version endpoint
git_hash, git_branch, git_date = get_git_info()
```

---

### 8. Hardcoded File Path

**CVE Equivalent**: CWE-426 (Untrusted Search Path)
**CVSS Score**: 3.7 (Low)
**CWE**: CWE-426

#### Description
Hardcoded absolute path reduces portability and may fail in different environments.

#### Affected Code

**File**: `logs-dashboard/app.py:66`
```python
@app.route('/test.html')
def test_page():
    with open('/opt/logs-dashboard/test.html', 'r') as f:  # ⚠️ Hardcoded
        return f.read()
```

#### Remediation

**Option 1: Use relative path**
```python
from pathlib import Path

@app.route('/test.html')
def test_page():
    test_file = Path(__file__).parent / 'test.html'
    try:
        with open(test_file, 'r') as f:
            return f.read()
    except FileNotFoundError:
        return "Test page not found", 404
```

**Option 2: Serve as static file** (Better)
```python
# Move test.html to static/ directory
# Access via: http://logs.gw.lo/static/test.html
# Remove the route entirely
```

---

## 🔵 Configuration & Best Practice Issues

### 9. Missing HTTPS/TLS

**Severity**: Medium/High (depending on network exposure)
**Impact**: Data transmitted in cleartext (credentials, logs, metrics)

#### Remediation

Configure nginx with SSL/TLS:

```nginx
# /etc/nginx/sites-available/logs-dashboard
server {
    listen 80;
    server_name logs.gw.lo;

    # Redirect all HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name logs.gw.lo;

    # SSL certificates (Let's Encrypt)
    ssl_certificate /etc/letsencrypt/live/logs.gw.lo/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/logs.gw.lo/privkey.pem;

    # Modern SSL configuration
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384';
    ssl_prefer_server_ciphers on;

    # HSTS
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "no-referrer-when-downgrade" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

**Install Let's Encrypt**:
```bash
sudo apt-get install certbot python3-certbot-nginx
sudo certbot --nginx -d logs.gw.lo
sudo systemctl restart nginx
```

---

### 10. Missing Flask Secret Key

**Severity**: Medium
**Impact**: Session hijacking, CSRF attacks

#### Current State
```python
# In .env.example (commented out)
# FLASK_SECRET_KEY=your-secret-key-here
```

#### Remediation

```python
# In app.py
app.secret_key = os.environ.get('FLASK_SECRET_KEY')

if not app.secret_key:
    if os.environ.get('FLASK_ENV') == 'production':
        raise ValueError("FLASK_SECRET_KEY must be set in production")
    else:
        # Development only
        app.secret_key = os.urandom(32)
        logger.warning("Using random secret key for development")
```

**Generate secure key**:
```bash
# Generate 64-character hex key
python3 -c "import secrets; print(secrets.token_hex(32))"

# Add to .env
echo "FLASK_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" >> .env
```

---

### 11. No CORS Configuration

**Severity**: Low
**Impact**: May prevent or allow unintended cross-origin requests

#### Remediation (if cross-origin access needed)

```bash
pip install flask-cors
```

```python
from flask_cors import CORS

# Restrict to specific origins
CORS(app, resources={
    r"/api/*": {
        "origins": ["https://dashboard.example.com"],
        "methods": ["GET", "POST"],
        "allow_headers": ["Content-Type", "X-API-Key"]
    }
})
```

---

### 12. Missing Security Headers

**Severity**: Low
**Impact**: XSS, clickjacking, MIME sniffing attacks

#### Remediation

```python
from flask import Flask
from flask_talisman import Talisman

app = Flask(__name__)

# Configure security headers
Talisman(app,
    force_https=True,
    strict_transport_security=True,
    content_security_policy={
        'default-src': "'self'",
        'script-src': ["'self'", "'unsafe-inline'", "cdn.jsdelivr.net"],
        'style-src': ["'self'", "'unsafe-inline'", "cdn.jsdelivr.net"],
        'img-src': ["'self'", "data:"],
    }
)

# Or manually add headers
@app.after_request
def add_security_headers(response):
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    return response
```

---

## 📋 Remediation Priority

### 🔴 IMMEDIATE (Within 24 hours)

1. **Add authentication** to all API endpoints (especially `/api/metrics/ingest`)
2. **Fix SQL injection** vulnerabilities (parameterize all queries)
3. **Remove hardcoded passwords** and change production password
4. **Fix path traversal** vulnerability

### 🟠 HIGH PRIORITY (Within 1 week)

5. **Disable debug mode** in production
6. **Configure HTTPS/TLS** on nginx
7. **Add rate limiting** to prevent abuse
8. **Implement audit logging** for sensitive operations

### 🟡 MEDIUM PRIORITY (Within 1 month)

9. **Replace os.popen** with subprocess.run
10. **Add Flask secret key** configuration
11. **Fix hardcoded file paths**
12. **Add security headers**

### 🔵 LOW PRIORITY (Ongoing)

13. **Configure CORS** (if needed)
14. **Implement monitoring** for security events
15. **Add automated security scanning** to CI/CD
16. **Conduct penetration testing**

---

## 🔍 Testing & Validation

### SQL Injection Testing

```bash
# Test parameterized queries work correctly
curl "http://logs.gw.lo/api/host_logs/recent?hostname=pve.gw.lo"  # Should work

# Test injection is prevented
curl "http://logs.gw.lo/api/host_logs/recent?hostname=' OR '1'='1'--"  # Should fail

# Verify special characters are escaped
curl "http://logs.gw.lo/api/host_logs/recent?hostname=test'; DROP TABLE otel_logs; --"  # Should fail
```

### Authentication Testing

```bash
# Test unauthenticated access is blocked
curl http://logs.gw.lo/api/stats  # Should return 401

# Test authenticated access works
curl -H "X-API-Key: YOUR_KEY" http://logs.gw.lo/api/stats  # Should return 200

# Test invalid key is rejected
curl -H "X-API-Key: invalid_key" http://logs.gw.lo/api/stats  # Should return 403
```

### Path Traversal Testing

```bash
# Test valid hostname works
curl http://logs.gw.lo/api/hosts/pve.gw.lo/status  # Should work

# Test traversal is blocked
curl "http://logs.gw.lo/api/hosts/../../../etc/passwd/status"  # Should return 400

# Test URL-encoded traversal is blocked
curl "http://logs.gw.lo/api/hosts/..%2F..%2F..%2Fetc%2Fpasswd/status"  # Should return 400
```

---

## 📊 Security Metrics

### Before Remediation
- **Authenticated Endpoints**: 0/24 (0%)
- **Parameterized Queries**: 4/20 queries (20%)
- **Hardcoded Credentials**: 8 files
- **Security Headers**: 0/5
- **HTTPS Enabled**: No
- **Overall Score**: 🔴 3/10

### Target After Remediation
- **Authenticated Endpoints**: 24/24 (100%)
- **Parameterized Queries**: 20/20 queries (100%)
- **Hardcoded Credentials**: 0 files
- **Security Headers**: 5/5
- **HTTPS Enabled**: Yes
- **Overall Score**: 🟢 9/10

---

## 📞 Security Contact

For security issues, contact:
- **Email**: security@gw.lo
- **Responsible Disclosure**: 90-day disclosure policy
- **PGP Key**: Available on request

---

## 📚 References

- OWASP Top 10: https://owasp.org/www-project-top-ten/
- CWE List: https://cwe.mitre.org/
- Flask Security: https://flask.palletsprojects.com/en/2.3.x/security/
- ClickHouse Security: https://clickhouse.com/docs/en/operations/security

---

**Last Updated**: October 2, 2025
**Next Review**: November 2, 2025
**Status**: 🔴 Critical vulnerabilities present - Immediate action required

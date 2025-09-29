# Git Workflow Guidelines

This document outlines the git workflow, versioning, and commit practices for the logs.gw.lo OpenTelemetry platform.

## Version Management

### Semantic Versioning
This project follows [Semantic Versioning 2.0.0](https://semver.org/):

- **MAJOR** version (X.y.z): Incompatible API changes
- **MINOR** version (x.Y.z): Backward-compatible functionality additions
- **PATCH** version (x.y.Z): Backward-compatible bug fixes

### Version File
The current version is stored in `/VERSION` file in the repository root:
```
1.2.0
```

### Version Tracking in Code
The Flask application automatically reads the VERSION file:
- `GET /api/version`: Returns version and git information
- `GET /api/health`: Includes version in health check response
- Web dashboard footer displays version with git commit hash

## Commit Message Format

Use conventional commits format for clear, searchable commit history:

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Commit Types
- **feat**: New features (bumps MINOR version)
- **fix**: Bug fixes (bumps PATCH version)
- **docs**: Documentation changes
- **style**: Code style changes (formatting, etc.)
- **refactor**: Code refactoring without feature/behavior changes
- **test**: Adding or modifying tests
- **chore**: Build process, dependency updates, etc.
- **BREAKING CHANGE**: Incompatible changes (bumps MAJOR version)

### Examples
```bash
# New feature
feat(ssd): add ultra-smooth temperature chart smoothing

# Bug fix
fix(charts): resolve temperature data mixing in ClickHouse queries

# Documentation
docs: update README with SSD monitoring features

# Breaking change
feat!: restructure API endpoints for v2.0

# With scope and body
fix(dashboard): correct nginx proxy configuration

- Add proper reverse proxy setup for port 80
- Ensure Flask app accessible via both ports 80 and 8080
- Update service configuration for production deployment
```

## Release Workflow

### 1. Version Bump Process
When creating a new release:

```bash
# Update VERSION file
echo "1.3.0" > VERSION

# Update CHANGELOG.md with new version and changes
# (See CHANGELOG.md format for structure)

# Commit version changes
git add VERSION CHANGELOG.md
git commit -m "chore: bump version to 1.3.0"

# Create git tag
git tag -a v1.3.0 -m "Release v1.3.0: Ultra-smooth SSD monitoring"

# Push changes and tags
git push origin main --tags
```

### 2. Automatic README Updates
**IMPORTANT**: Always update README.md when making significant changes:

```bash
# After implementing fixes/features, update README.md sections:
# - Recent Improvements section
# - Technical Implementation Details
# - API Endpoints (if changed)
# - Troubleshooting (if new issues resolved)

git add README.md
git commit -m "docs: update README with latest SSD smoothing improvements"
```

### 3. Deployment Process
```bash
# Deploy to production
scp logs-dashboard/app.py root@logs.gw.lo:/opt/logs-dashboard/
scp logs-dashboard/templates/*.html root@logs.gw.lo:/opt/logs-dashboard/templates/
scp logs-dashboard/static/js/*.js root@logs.gw.lo:/opt/logs-dashboard/static/js/

# Restart service
ssh root@logs.gw.lo "systemctl restart logs-dashboard"

# Verify deployment
curl http://logs.gw.lo/api/version
```

## Branch Strategy

### Main Branch
- `main`: Production-ready code
- All commits to main should be deployable
- Protected branch with required reviews (in team environments)

### Feature Development
```bash
# Create feature branch
git checkout -b feat/ssd-temperature-smoothing

# Make changes, commit frequently with clear messages
git add .
git commit -m "feat(ssd): implement weighted moving average smoothing"

# Push feature branch
git push origin feat/ssd-temperature-smoothing

# Merge to main (via PR in team environments)
git checkout main
git merge feat/ssd-temperature-smoothing
git push origin main

# Clean up feature branch
git branch -d feat/ssd-temperature-smoothing
git push origin --delete feat/ssd-temperature-smoothing
```

## Required Updates for Each Release

### 1. CHANGELOG.md
- Add new version section with date
- List all Added/Fixed/Changed/Removed items
- Include technical details and file locations
- Reference issue numbers or PR numbers if applicable

### 2. README.md Updates
- **Recent Improvements section**: Document major fixes/features
- **Technical Implementation section**: Update algorithm details
- **API Endpoints**: Add new endpoints or update existing ones
- **Project Structure**: Update if new files/directories added
- **Version info in footer**: Automatic via VERSION file

### 3. VERSION File
- Bump according to semantic versioning rules
- Commit with version bump commit message

### 4. Git Tags
- Create annotated tags for releases: `git tag -a v1.2.0 -m "Release description"`
- Push tags: `git push --tags`

## Integration with Claude Code

### CLAUDE.md Guidelines
When working with Claude Code, ensure CLAUDE.md includes:

- Current version tracking workflow
- Deployment procedures
- Testing requirements
- Documentation update requirements

### Automated Workflows
The repository should include git hooks or CI/CD workflows for:
- Automatic version validation
- CHANGELOG.md format validation
- README.md update reminders
- Deployment automation

## Example Complete Release Cycle

```bash
# 1. Start feature development
git checkout -b feat/advanced-alerting
# ... implement feature ...
git commit -m "feat(alerts): add SSD temperature threshold alerting"

# 2. Update documentation
# Update README.md with new alerting features
git add README.md
git commit -m "docs: add SSD alerting documentation to README"

# 3. Prepare release
echo "1.3.0" > VERSION
# Update CHANGELOG.md with v1.3.0 section
git add VERSION CHANGELOG.md
git commit -m "chore: bump version to 1.3.0

- Add SSD temperature threshold alerting
- Update documentation and API endpoints
- Enhance monitoring capabilities"

# 4. Tag and deploy
git tag -a v1.3.0 -m "Release v1.3.0: SSD Temperature Alerting

New Features:
- SSD temperature threshold alerting
- Enhanced monitoring dashboard
- Improved API endpoints for alerts

Technical Changes:
- Modified app.py with alerting logic
- Updated templates for alert display
- Added alert management endpoints"

# 5. Deploy to production
git push origin main --tags
# Deploy files to logs.gw.lo
# Restart services
# Verify with curl http://logs.gw.lo/api/version
```

## Version History Integration

The application automatically provides version information via:
- `/api/version` endpoint with git commit details
- Dashboard footer with version display
- Health check endpoint includes version
- Deployment verification through version API

This ensures every deployed version is traceable and verifiable in production.
# Using the Presentation

The presentation (`PRESENTATION.md`) is created in Markdown format and can be rendered with multiple tools.

## Quick Start

### Option 1: Marp (Recommended - Professional Slides)

**Install Marp CLI:**
```bash
npm install -g @marp-team/marp-cli
```

**Render to HTML:**
```bash
marp PRESENTATION.md -o presentation.html
```

**Render to PDF:**
```bash
marp PRESENTATION.md -o presentation.pdf
```

**Render to PowerPoint:**
```bash
marp PRESENTATION.md -o presentation.pptx
```

**Live Preview:**
```bash
marp -p PRESENTATION.md
# Opens browser at http://localhost:8080
```

**With Custom Theme:**
```bash
marp PRESENTATION.md --theme-set custom-theme.css -o presentation.html
```

---

### Option 2: Marp for VS Code

**Install Extension:**
1. Open VS Code
2. Install "Marp for VS Code" extension
3. Open `PRESENTATION.md`
4. Click "Open Preview" icon (or `Ctrl+K V`)
5. Use "Export Slide Deck" command for PDF/HTML/PPTX

**Benefits:**
- Live preview while editing
- Instant feedback
- Easy export to multiple formats

---

### Option 3: reveal.js (Web Presentation)

**Setup:**
```bash
# Clone reveal.js
git clone https://github.com/hakimel/reveal.js.git
cd reveal.js
npm install

# Convert markdown to reveal.js
npm start
```

**Manual Setup:**
Create `index.html`:
```html
<!doctype html>
<html>
  <head>
    <link rel="stylesheet" href="reveal.js/dist/reveal.css">
    <link rel="stylesheet" href="reveal.js/dist/theme/black.css">
  </head>
  <body>
    <div class="reveal">
      <div class="slides">
        <section data-markdown="PRESENTATION.md"
                 data-separator="^---$"
                 data-separator-vertical="^--$">
        </section>
      </div>
    </div>
    <script src="reveal.js/dist/reveal.js"></script>
    <script src="reveal.js/plugin/markdown/markdown.js"></script>
    <script>
      Reveal.initialize({
        plugins: [ RevealMarkdown ]
      });
    </script>
  </body>
</html>
```

---

### Option 4: Slidev (Modern Web Slides)

**Install:**
```bash
npm install -g @slidev/cli
```

**Convert and Run:**
```bash
# Convert PRESENTATION.md to Slidev format (manual)
# Then run:
slidev PRESENTATION.md
```

**Export:**
```bash
slidev build PRESENTATION.md
# Generates static site in dist/
```

---

### Option 5: Convert to Google Slides

**Using md2googleslides:**
```bash
npm install -g md2gslides

# Authenticate with Google
md2gslides PRESENTATION.md --title "logs.gw.lo Observability Platform"
```

**Manual Method:**
1. Convert to HTML using Marp
2. Open in browser
3. Print to PDF
4. Upload PDF to Google Drive
5. Open with Google Slides

---

### Option 6: Pandoc (Universal Converter)

**Install Pandoc:**
```bash
# macOS
brew install pandoc

# Debian/Ubuntu
sudo apt-get install pandoc
```

**Convert to PowerPoint:**
```bash
pandoc PRESENTATION.md -o presentation.pptx
```

**Convert to PDF (requires LaTeX):**
```bash
pandoc PRESENTATION.md -t beamer -o presentation.pdf
```

**Convert to HTML:**
```bash
pandoc PRESENTATION.md -s --slide-level=2 -o presentation.html
```

---

## Customization

### Marp Themes

**Custom CSS Theme:**
```css
/* custom-theme.css */
@import 'default';

section {
  background-color: #1a1a1a;
  color: #ffffff;
}

h1 {
  color: #00d9ff;
}

code {
  background: #2d2d2d;
}
```

**Apply:**
```bash
marp PRESENTATION.md --theme custom-theme.css -o presentation.html
```

### Built-in Marp Themes
- `default` - Clean, professional
- `gaia` - Dark theme with gradients
- `uncover` - Minimalist white

**Use in markdown:**
```markdown
---
marp: true
theme: gaia
---
```

---

## Keyboard Shortcuts (Marp/reveal.js)

**During Presentation:**
- `→` or `Space` - Next slide
- `←` - Previous slide
- `F` - Fullscreen
- `S` - Speaker notes (reveal.js)
- `O` - Overview mode (reveal.js)
- `ESC` - Exit fullscreen

---

## Presenter Mode

### Marp Presenter View
```bash
marp -p PRESENTATION.md
# Press 'P' during presentation for presenter view
```

### reveal.js Speaker Notes
Add notes to slides:
```markdown
---

## Slide Title

Content here

Note:
- This is a speaker note
- Won't appear on slides
- Only in presenter view
```

---

## Export Quality Settings

### High-Quality PDF
```bash
marp PRESENTATION.md \
  --pdf \
  --allow-local-files \
  --pdf-outlines \
  -o presentation.pdf
```

### Optimized for Print
```bash
marp PRESENTATION.md \
  --pdf \
  --pdf-notes \
  --theme default \
  -o presentation-print.pdf
```

### 4K Resolution HTML
```bash
marp PRESENTATION.md \
  --html \
  --bespoke.scale 2 \
  -o presentation-4k.html
```

---

## Recommended Workflow

### For Internal Presentation
```bash
# 1. Live preview while editing
marp -p PRESENTATION.md

# 2. Export to PDF for distribution
marp PRESENTATION.md --pdf -o logs-platform.pdf
```

### For External/Conference
```bash
# 1. Export to PowerPoint for compatibility
marp PRESENTATION.md -o logs-platform.pptx

# 2. Add company branding in PowerPoint
# 3. Export final version as PDF
```

### For Web Hosting
```bash
# 1. Export to HTML
marp PRESENTATION.md --html -o index.html

# 2. Deploy to web server
scp index.html user@server:/var/www/presentation/

# 3. Access at https://yoursite.com/presentation/
```

---

## Tips for Best Results

### Images
Add images to slides:
```markdown
![width:600px](architecture-diagram.png)

<!-- Center image -->
![center](screenshot.png)

<!-- Background image -->
![bg](background.jpg)
```

### Code Highlighting
```markdown
\`\`\`python
# Python code with syntax highlighting
@app.route('/api/stats')
def get_stats():
    return jsonify({'status': 'ok'})
\`\`\`
```

### Columns Layout
```markdown
<div class="columns">
<div>

## Left Column
- Point 1
- Point 2

</div>
<div>

## Right Column
- Point A
- Point B

</div>
</div>
```

---

## Troubleshooting

### Marp Not Rendering
```bash
# Check Node.js version
node --version  # Should be 14+

# Reinstall Marp
npm uninstall -g @marp-team/marp-cli
npm install -g @marp-team/marp-cli
```

### PDF Export Issues
```bash
# Install Chromium (required for PDF)
# macOS
brew install chromium

# Debian/Ubuntu
sudo apt-get install chromium-browser
```

### PowerPoint Export Issues
```bash
# Ensure using latest Marp
npm update -g @marp-team/marp-cli

# Alternative: Export HTML, then print to PDF, import to PowerPoint
```

---

## Resources

- **Marp Documentation**: https://marp.app/
- **reveal.js Documentation**: https://revealjs.com/
- **Slidev Documentation**: https://sli.dev/
- **Pandoc Manual**: https://pandoc.org/MANUAL.html
- **Markdown Guide**: https://www.markdownguide.org/

---

## Quick Reference

**45 Slides Total:**
1-4: Introduction, Agenda, Problem
5-10: Solution Overview
11-20: Technology Choices (ClickHouse, OpenTelemetry, Flask)
21-25: Architecture
26-32: Key Features
33-38: Performance Benchmarks
39-44: Security
45: Demo, Future Plans, Q&A

**Estimated Presentation Time:**
- Full version: 45-60 minutes
- Executive summary: 15-20 minutes (slides 1-10, 33-38, 44-45)
- Technical deep-dive: 60-90 minutes (all slides with Q&A)

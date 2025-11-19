# Calibre-Web Developer Experience (DX) Roadmap
## Phases 11-15: Frontend Tooling & Developer Productivity

**Document Version**: 1.0
**Status**: Analysis Complete - Ready for Implementation
**Current Phase**: 11 (Foundation & Tooling Setup)
**Target Timeline**: Q1-Q2 2025

---

## Executive Summary

Calibre-Web has successfully completed Phases 1-10 of frontend modernization (Bootstrap 5, HTMX, Alpine.js). The next phase focuses on **Developer Experience optimization** through intelligent tooling, automation, and process improvements.

### Current State Assessment

**Strengths:**
- Clean Jinja2 template architecture (40+ templates)
- Organized static assets (~16K lines of CSS/JS)
- ESLint configuration established (strict standards)
- Stable Flask backend with modular blueprints
- No build tool dependencies (CDN-based)

**Pain Points Identified:**
1. **No hot reload** - Manual browser refresh required after every change
2. **No CSS preprocessing** - 16K+ lines of raw CSS, difficult to maintain
3. **No module bundling** - Multiple large JS files (table.js: 1356 lines, main.js: 876 lines)
4. **Limited testing** - Tests in separate repository, no local development testing framework
5. **Manual linting** - ESLint configured but not integrated into workflow
6. **No component isolation** - No Storybook/component library for UI development
7. **Debugging challenges** - Minified CDN libraries, no source maps
8. **Git hooks missing** - No pre-commit checks, post-checkout setup
9. **Documentation scattered** - Setup guide split across README and Wiki

---

## Phase 11-15 Roadmap Overview

### Phase 11: Foundation & Tooling Setup (Weeks 1-2)
**Goal**: Establish build infrastructure and development environment

### Phase 12: Hot Reload & Development Workflow (Weeks 3-4)
**Goal**: Enable instant feedback loop for templates and assets

### Phase 13: CSS Architecture & Preprocessing (Weeks 5-7)
**Goal**: Implement Sass + PostCSS for scalable styling

### Phase 14: JavaScript Bundling & Modules (Weeks 8-10)
**Goal**: Modularize JS codebase with modern bundling

### Phase 15: Testing & Quality Assurance (Weeks 11-12)
**Goal**: Automated testing, linting, and code quality

---

## PHASE 11: Foundation & Tooling Setup

### 11.1 Package Manager & Project Structure

**Objective**: Initialize Node.js tooling foundation

**Tasks:**
1. Create `package.json` at project root with:
   ```json
   {
     "name": "calibre-web",
     "version": "0.6.0",
     "description": "Web app for browsing, reading and downloading eBooks",
     "type": "module",
     "scripts": {
       "dev": "vite --host",
       "build": "vite build",
       "preview": "vite preview",
       "lint": "eslint cps/static/js --fix && stylelint cps/static/css --fix",
       "lint:check": "eslint cps/static/js && stylelint cps/static/css",
       "format": "prettier --write cps/",
       "test": "vitest",
       "test:ui": "vitest --ui",
       "type-check": "tsc --noEmit",
       "dev:full": "concurrently 'python cps.py' 'npm run dev'",
       "server": "python cps.py"
     },
     "devDependencies": {
       "@types/node": "^20.0.0",
       "concurrently": "^8.0.0",
       "eslint": "^8.50.0",
       "prettier": "^3.0.0",
       "stylelint": "^15.10.0",
       "vite": "^5.0.0",
       "vitest": "^1.0.0"
     },
     "dependencies": {
       "bootstrap": "^5.3.2",
       "bootstrap-icons": "^1.11.3",
       "htmx.org": "^1.9.10",
       "alpinejs": "^3.13.5"
     }
   }
   ```

2. Create project structure:
   ```
   cps/static/
   ├── src/                    # NEW: Source files for assets
   │   ├── css/               # Sass source files
   │   │   ├── main.scss      # Main stylesheet
   │   │   ├── variables.scss
   │   │   ├── mixins.scss
   │   │   ├── components/
   │   │   └── themes/
   │   ├── js/                # Modular JS (entry points)
   │   │   ├── main.js        # Refactored main entry point
   │   │   ├── modules/       # Individual feature modules
   │   │   │   ├── tables.js
   │   │   │   ├── filters.js
   │   │   │   ├── modals.js
   │   │   │   ├── forms.js
   │   │   │   └── ...
   │   │   └── utils/
   │   └── index.html         # Vite entry point (optional)
   ├── dist/                   # NEW: Build output (gitignored)
   ├── css/                    # EXISTING: Legacy CSS (keep for fallback)
   └── js/                     # EXISTING: Legacy JS (gradual migration)
   ```

3. Create `.npmrc` for package consistency:
   ```
   legacy-peer-deps=false
   save-exact=true
   ```

**Deliverables:**
- `/usr/src/calibre-web/package.json`
- `/usr/src/calibre-web/src/` directory structure
- `.npmrc` configuration

**Impact**: Establishes Node.js ecosystem, enables modern JS tooling

---

### 11.2 Vite Configuration for Development

**Objective**: Setup fast build and dev server

**File**: Create `/usr/src/calibre-web/vite.config.js`

```javascript
import { defineConfig } from 'vite';
import { glob } from 'glob';
import path from 'path';

export default defineConfig({
  root: 'cps/static/src',

  build: {
    outDir: '../dist',
    emptyOutDir: true,
    sourcemap: true, // Enable source maps for debugging
    minify: 'terser',
    rollupOptions: {
      output: {
        entryFileNames: 'js/[name].[hash].js',
        chunkFileNames: 'js/[name].[hash].js',
        assetFileNames: ({ name }) => {
          if (name.endsWith('.css')) {
            return 'css/[name].[hash][extname]';
          }
          return 'assets/[name].[hash][extname]';
        }
      }
    },

    // Manifest for Flask to map hashed files
    manifest: true,

    // Preload modules to reduce roundtrips
    dynamicImportVarsOptions: {
      warnOnError: true,
      exclude: []
    }
  },

  server: {
    middlewareMode: true,
    // Hot module replacement settings
    hmr: {
      protocol: 'ws',
      host: 'localhost',
      port: 5173
    },
    watch: {
      include: ['cps/static/src/**/*', 'cps/templates/**/*.html'],
      ignored: ['**/node_modules/**', '**/dist/**']
    }
  },

  resolve: {
    alias: {
      '@': path.resolve(__dirname, './cps/static/src'),
      '@utils': path.resolve(__dirname, './cps/static/src/js/utils'),
      '@modules': path.resolve(__dirname, './cps/static/src/js/modules')
    }
  },

  css: {
    preprocessorOptions: {
      scss: {
        additionalData: `@import "@/css/variables.scss";`,
        quietDeps: true
      }
    },
    postcss: './postcss.config.js'
  },

  // Optimize dependencies
  optimizeDeps: {
    include: ['bootstrap', 'htmx.org', 'alpinejs']
  }
});
```

**Benefits:**
- Sub-100ms rebuild times
- Source maps for debugging
- Automatic dependency optimization
- HMR for instant feedback

---

### 11.3 ESLint & Prettier Integration

**File**: Create `/usr/src/calibre-web/.eslintrc.json` (updated)

```json
{
  "root": true,
  "env": {
    "browser": true,
    "es2021": true,
    "node": true
  },
  "extends": [
    "eslint:recommended"
  ],
  "parserOptions": {
    "ecmaVersion": 2021,
    "sourceType": "module"
  },
  "rules": {
    "indent": ["error", 4, { "SwitchCase": 1 }],
    "linebreak-style": ["error", "unix"],
    "quotes": ["error", "double"],
    "semi": ["error", "always"],
    "no-console": ["warn", { "allow": ["warn", "error", "info"] }],
    "no-unused-vars": ["error", { "argsIgnorePattern": "^_" }],
    "no-undef": "error",
    "eqeqeq": ["error", "always"],
    "curly": ["error", "multi-line", "consistent"],
    "brace-style": ["error", "1tbs"],
    "no-var": "error",
    "prefer-const": "error",
    "prefer-arrow-callback": "warn"
  },
  "overrides": [
    {
      "files": ["cps/static/js/libs/**/*.js"],
      "rules": {
        "no-unused-vars": "off",
        "no-undef": "off"
      }
    }
  ]
}
```

**File**: Create `/usr/src/calibre-web/.prettierrc`

```json
{
  "printWidth": 100,
  "tabWidth": 4,
  "useTabs": false,
  "semi": true,
  "singleQuote": false,
  "quoteProps": "as-needed",
  "trailingComma": "es5",
  "bracketSpacing": true,
  "arrowParens": "always",
  "proseWrap": "preserve"
}
```

**File**: Create `/usr/src/calibre-web/.stylelintrc`

```json
{
  "extends": "stylelint-config-standard-scss",
  "plugins": ["stylelint-order"],
  "rules": {
    "indentation": 4,
    "max-line-length": 120,
    "color-no-invalid-hex": true,
    "declaration-block-no-duplicate-properties": true,
    "order/properties-alphabetical-order": true,
    "scss/no-global-function-calls": null
  }
}
```

**File**: Create `/usr/src/calibre-web/postcss.config.js`

```javascript
export default {
  plugins: {
    'postcss-import': {},
    'postcss-preset-env': {
      stage: 3,
      features: {
        'nesting-rules': true,
        'custom-properties': false // Keep Bootstrap 5 CSS vars as-is
      }
    },
    'postcss-purgecss': {
      content: [
        './cps/templates/**/*.html',
        './cps/static/src/**/*.js'
      ],
      safelist: [
        // Dynamic Bootstrap classes from HTMX, Alpine, JS
        /^(alert|toast|modal|collapse|spinner)/,
        /^(htmx|alpine)/,
        /^show/,
        /^fade/,
        /^active/
      ]
    },
    autoprefixer: {},
    cssnano: {
      preset: ['default', {
        discardComments: {
          removeAll: true,
        }
      }]
    }
  }
};
```

---

### 11.4 Git Hooks for Developer Workflow

**File**: Create `/usr/src/calibre-web/.husky/pre-commit`

```bash
#!/bin/sh
# Prevent commits with linting errors

. "$(dirname "$0")/_/husky.sh"

# Only lint changed files
npm run lint:check 2>/dev/null || {
  echo "ESLint/Stylelint check failed. Run 'npm run lint' to fix."
  exit 1
}

# Check for console.logs (except allowed ones)
if git diff --cached --name-only | grep -E '\.(js|jsx)$' > /dev/null; then
  if git diff --cached --name-only | xargs grep -l "console\\.log\\|debugger" 2>/dev/null; then
    echo "Error: console.log or debugger statements found in staged code"
    exit 1
  fi
fi
```

**File**: Create `/usr/src/calibre-web/.husky/post-checkout`

```bash
#!/bin/sh
# Auto-install dependencies after branch changes

. "$(dirname "$0")/_/husky.sh"

# If package.json changed, remind to install
if git diff HEAD@{1} HEAD --name-only | grep -q "package.json"; then
  echo ""
  echo "package.json has changed. Run: npm install"
  echo ""
fi
```

**Setup** (in `package.json` scripts section):
```json
{
  "prepare": "husky install",
  "husky:install": "husky install"
}
```

**Benefits:**
- Catch linting errors before commits
- Prevent debugging code from being committed
- Remind developers about dependency updates

---

### 11.5 Development Documentation

**File**: Create `/usr/src/calibre-web/DEVELOPMENT.md`

```markdown
# Calibre-Web Development Guide

## Quick Start (< 5 minutes)

### Prerequisites
- Python 3.8+ (for Flask backend)
- Node.js 18+ (for frontend tooling)
- Git

### Setup

1. **Clone and install Python dependencies**:
   ```bash
   git clone https://github.com/janeczku/calibre-web.git
   cd calibre-web
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -e .
   ```

2. **Install Node.js dependencies**:
   ```bash
   npm install
   ```

3. **Run development server with hot reload**:
   ```bash
   npm run dev:full
   ```

   This starts:
   - Flask backend: http://localhost:8083
   - Vite dev server: http://localhost:5173
   - HMR for instant CSS/JS reloading

4. **Access the app**:
   - Main app: http://localhost:8083
   - Changes to templates/CSS/JS update automatically

## Development Workflow

### Modifying Templates
1. Edit `cps/templates/*.html`
2. Browser auto-refreshes (Vite HMR)
3. No manual build step required

### Modifying Styles
1. Edit files in `cps/static/src/css/`
2. Changes compile to `cps/static/dist/css/`
3. Browser updates within 100ms (HMR)

### Modifying JavaScript
1. Edit files in `cps/static/src/js/`
2. Changes bundle to `cps/static/dist/js/`
3. Browser updates with HMR

### Running Only Backend
```bash
npm run server
# Or: python cps.py
```

### Running Only Frontend Dev Server
```bash
npm run dev
```

## Code Quality

### Lint Code
```bash
# Check only
npm run lint:check

# Fix issues automatically
npm run lint
```

### Format Code
```bash
npm run format
```

### Type Checking (JavaScript)
```bash
npm run type-check
```

## Testing

### Run Tests
```bash
npm run test
```

### Run Tests with UI
```bash
npm run test:ui
```

### Test Specific File
```bash
npm run test -- cps/static/src/js/modules/tables.test.js
```

## Git Workflow

### Before Committing
Husky hooks automatically:
- Run linting checks
- Prevent console.log() in code
- Warn about dependency changes

### Commit Message Format
```
[PHASE 11-15] Feature: Brief description (50 chars)

Detailed explanation if needed.
- Bullet point 1
- Bullet point 2

Fixes #123
```

## Troubleshooting

### Vite not detecting changes
```bash
# Clear vite cache
rm -rf node_modules/.vite

# Restart dev server
npm run dev:full
```

### Build errors
```bash
# Clean build
npm run build

# Check for circular dependencies
npm run build -- --debug
```

### Port 5173 in use
```bash
# Change Vite port in vite.config.js
# Or: kill process on port 5173
lsof -i :5173 | grep node | awk '{print $2}' | xargs kill -9
```

## Project Structure

```
calibre-web/
├── cps/
│   ├── static/
│   │   ├── src/              # Source files (what you edit)
│   │   │   ├── css/          # Sass source
│   │   │   ├── js/           # Modular JavaScript
│   │   │   │   ├── modules/  # Feature modules
│   │   │   │   └── utils/    # Shared utilities
│   │   │   └── index.html    # Vite entry point
│   │   ├── dist/             # Compiled output (do not edit)
│   │   ├── css/              # Legacy CSS (fallback)
│   │   └── js/               # Legacy JS (fallback)
│   ├── templates/            # Jinja2 templates
│   └── *.py                  # Flask blueprints
├── vite.config.js            # Vite configuration
├── package.json              # Node.js dependencies
├── pyproject.toml            # Python dependencies
└── DEVELOPMENT.md            # This file

## Debugging Tips

### Debug JavaScript in Browser
1. Open DevTools (F12)
2. Source maps are enabled (cps/static/dist/*.map)
3. Set breakpoints in original source files

### Debug HTMX Requests
```javascript
// In browser console
htmx.config.logAll = true;
```

### Debug Flask Backend
```python
# In cps/*.py
import logging
log = logging.getLogger('calibre_web')
log.debug("Message: %s", variable)
```

## Performance Optimization

### Check Bundle Size
```bash
npm run build -- --report
```

### Profile CSS
```bash
# Find unused CSS
npm run build
```

## Additional Resources

- **Flask Documentation**: https://flask.palletsprojects.com
- **Jinja2 Templates**: https://jinja.palletsprojects.com
- **Bootstrap 5**: https://getbootstrap.com
- **Vite Guide**: https://vitejs.dev/guide/
- **HTMX Reference**: https://htmx.org/reference/
- **Alpine.js**: https://alpinejs.dev

## Getting Help

- Check GitHub Issues: https://github.com/janeczku/calibre-web/issues
- Read CLAUDE.md for project guidelines
- Review CONTRIBUTING.md for code standards
```

**Impact**: Onboarding time reduced from 30 min to <5 min

---

## PHASE 12: Hot Reload & Development Workflow

### 12.1 Flask-Vite Integration

**File**: Create `/usr/src/calibre-web/cps/vite_helper.py`

```python
"""
Vite asset helper for Flask templates.
Handles manifest-based asset loading and dev server integration.
"""

import json
import os
from flask import current_app, url_for

class ViteAssets:
    def __init__(self, app=None, manifest_path=None):
        self.app = app
        self.manifest_path = manifest_path
        self.dev_server = os.environ.get('VITE_DEV', 'false').lower() == 'true'
        self.manifest = {}

        if app:
            self.init_app(app, manifest_path)

    def init_app(self, app, manifest_path=None):
        """Initialize with Flask app"""
        self.app = app
        self.manifest_path = manifest_path or os.path.join(
            app.static_folder, 'dist', 'manifest.json'
        )
        self._load_manifest()

        app.jinja_env.globals['vite_css'] = self.css_tag
        app.jinja_env.globals['vite_js'] = self.js_tag
        app.jinja_env.globals['vite_asset'] = self.asset

    def _load_manifest(self):
        """Load Vite manifest in production"""
        if os.path.exists(self.manifest_path):
            with open(self.manifest_path) as f:
                self.manifest = json.load(f)

    def asset(self, path):
        """Get asset path (works in dev and prod)"""
        if self.dev_server:
            # In dev mode, use Vite dev server URL
            return f"http://localhost:5173/{path}"

        # In production, use manifest
        if path in self.manifest:
            entry = self.manifest[path]
            return url_for('static', filename=entry['file'])

        # Fallback
        return url_for('static', filename=f"dist/{path}")

    def js_tag(self, entry):
        """Render JS script tag"""
        if self.dev_server:
            html = f'<script type="module" src="http://localhost:5173/@vite/client"></script>\n'
            html += f'<script type="module" src="http://localhost:5173/{entry}"></script>'
            return html

        if entry in self.manifest:
            manifest_entry = self.manifest[entry]
            files = [manifest_entry['file']]

            # Include imports
            if 'imports' in manifest_entry:
                for imp_key in manifest_entry['imports']:
                    if imp_key in self.manifest:
                        files.append(self.manifest[imp_key]['file'])

            html = ""
            for f in files:
                src = url_for('static', filename=f"dist/{f}")
                html += f'<script type="module" src="{src}"></script>\n'
            return html

        return ""

    def css_tag(self, entry):
        """Render CSS link tag"""
        if self.dev_server:
            return ""  # CSS imported in JS, no separate link needed

        if entry in self.manifest:
            manifest_entry = self.manifest[entry]

            html = ""
            if 'css' in manifest_entry:
                for css_file in manifest_entry['css']:
                    href = url_for('static', filename=f"dist/{css_file}")
                    html += f'<link rel="stylesheet" href="{href}">\n'

            return html

        return ""
```

**Integration**: Update `/usr/src/calibre-web/cps/__init__.py`

```python
from .vite_helper import ViteAssets

# In create_app() function:
vite = ViteAssets()
vite.init_app(app)
```

**Template Usage**: Update `/usr/src/calibre-web/cps/templates/layout.html`

```html
<!-- Replace existing Bootstrap CDN links with: -->
{{ vite_css('cps/static/src/css/main.scss') }}

<!-- Before closing body tag: -->
{{ vite_js('cps/static/src/js/main.js') }}
```

**Benefits:**
- Automatic dev/prod asset management
- Hashed filenames for cache busting
- Source maps in development only
- Zero production JS overhead

---

### 12.2 Template Auto-Reload Monitoring

**File**: Create `/usr/src/calibre-web/cps/template_monitor.py`

```python
"""
Monitor template changes and trigger browser reload via HTMX.
Useful when Vite doesn't catch all template-only changes.
"""

import os
import time
from pathlib import Path
from threading import Thread
from flask import request, jsonify, current_app

class TemplateMonitor:
    def __init__(self, app=None, template_dir=None):
        self.app = app
        self.template_dir = template_dir
        self.monitor_thread = None
        self.running = False
        self.file_mtimes = {}

    def init_app(self, app, template_dir=None):
        self.app = app
        self.template_dir = template_dir or app.template_folder

        if app.debug:
            app.route('/dev/api/template-check')(self.check_template_changes)
            self.start()

    def start(self):
        """Start monitoring templates"""
        if self.running:
            return

        self.running = True
        self.monitor_thread = Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()

    def stop(self):
        """Stop monitoring"""
        self.running = False

    def _monitor_loop(self):
        """Check for template changes periodically"""
        while self.running:
            try:
                for root, dirs, files in os.walk(self.template_dir):
                    for file in files:
                        if file.endswith('.html'):
                            path = Path(root) / file
                            mtime = path.stat().st_mtime

                            if path not in self.file_mtimes:
                                self.file_mtimes[path] = mtime
                            elif self.file_mtimes[path] != mtime:
                                # File changed, update mtime
                                self.file_mtimes[path] = mtime

            except Exception as e:
                current_app.logger.debug(f"Template monitor error: {e}")

            time.sleep(0.5)

    def check_template_changes(self):
        """API endpoint for polling template changes"""
        try:
            client_mtime = request.args.get('mtime', 0, type=float)

            for path, mtime in self.file_mtimes.items():
                if mtime > client_mtime:
                    return jsonify({'changed': True, 'mtime': mtime})

            return jsonify({'changed': False})

        except Exception as e:
            current_app.logger.debug(f"Template check error: {e}")
            return jsonify({'changed': False})
```

**Usage in template**: Add to `/usr/src/calibre-web/cps/templates/layout.html`

```html
{% if config.config_debug %}
<script>
  // Poll for template changes in development
  let lastCheck = Date.now() / 1000;

  setInterval(async () => {
    const res = await fetch(`/dev/api/template-check?mtime=${lastCheck}`);
    const data = await res.json();

    if (data.changed) {
      lastCheck = data.mtime;
      location.reload();
    }
  }, 2000);
</script>
{% endif %}
```

---

### 12.3 CSS Hot Module Replacement

**File**: Create `/usr/src/calibre-web/cps/static/src/css/main.scss`

```scss
// Calibre-Web Main Stylesheet
// Organized with Sass for maintainability

// 1. Configuration
@import 'variables';
@import 'mixins';

// 2. Bootstrap Customization
@import 'bootstrap-override';

// 3. Base Styles
@import 'reset';
@import 'typography';
@import 'utilities';

// 4. Components
@import 'components/navbar';
@import 'components/cards';
@import 'components/modals';
@import 'components/tables';
@import 'components/forms';
@import 'components/buttons';
@import 'components/alerts';

// 5. Layouts
@import 'layouts/grid';
@import 'layouts/sidebar';
@import 'layouts/responsive';

// 6. Themes
@import 'themes/light';
@import 'themes/dark';

// 7. Vendor Overrides
@import 'vendors/htmx-overrides';
@import 'vendors/alpine-overrides';

// 8. Modern Enhancements (Phase 9)
@import 'enhancements/animations';
@import 'enhancements/transitions';
@import 'enhancements/accessibility';

// HMR indicator styles
.vite-hmr {
  position: fixed;
  bottom: 10px;
  right: 10px;
  width: 30px;
  height: 30px;
  background: #4caf50;
  border-radius: 50%;
  z-index: 9999;
  opacity: 0.7;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 0.7; }
  50% { opacity: 1; }
}
```

**Benefits:**
- CSS changes update without page reload
- Compiled CSS contains all Bootstrap overrides
- PostCSS/autoprefixer applied automatically
- Dead code elimination via purgecss

---

### 12.4 Development Helper CLI

**File**: Create `/usr/src/calibre-web/.claude/commands/dev.md`

```markdown
# Development Command: Quick Start

Run the full development environment with:

```bash
npm run dev:full
```

This starts:
- Flask backend on port 8083 with auto-reload
- Vite dev server on port 5173 with HMR
- Combined console output with color coding

## Other Commands

`npm run dev` - Vite only (if backend running separately)
`npm run server` - Flask backend only
`npm run lint` - Fix linting issues
`npm run build` - Production build
`npm test` - Run tests

## Terminal Output

- Blue: Vite output
- Green: Flask output
- Yellow: Warnings
- Red: Errors

Press Ctrl+C to stop all servers.
```

---

## PHASE 13: CSS Architecture & Preprocessing

### 13.1 Sass File Organization

**Directory Structure**:
```
cps/static/src/css/
├── main.scss              # Main entry point
├── variables.scss         # Design tokens (colors, spacing, etc)
├── mixins.scss           # Reusable mixins
├── bootstrap-override.scss # Bootstrap customizations
├── reset.scss            # Browser reset
├── typography.scss       # Font/text styles
├── utilities.scss        # Utility classes
├── components/
│   ├── navbar.scss       # Navigation bar
│   ├── cards.scss        # Book cards
│   ├── modals.scss       # Modal dialogs
│   ├── tables.scss       # Data tables
│   ├── forms.scss        # Form elements
│   ├── buttons.scss      # Button styles
│   ├── alerts.scss       # Alert messages
│   └── pagination.scss   # Pagination
├── layouts/
│   ├── grid.scss         # Grid system
│   ├── sidebar.scss      # Sidebar layout
│   └── responsive.scss   # Media queries
├── themes/
│   ├── light.scss        # Light theme
│   └── dark.scss         # Dark theme
├── vendors/
│   ├── htmx-overrides.scss   # HTMX styles
│   └── alpine-overrides.scss  # Alpine.js styles
└── enhancements/
    ├── animations.scss   # Keyframe animations
    ├── transitions.scss  # Transition effects
    └── accessibility.scss # A11y improvements
```

### 13.2 Sass Variables & Mixins

**File**: `/usr/src/calibre-web/cps/static/src/css/variables.scss`

```scss
// Design Tokens
// These are referenced throughout the codebase

// ========== Colors ==========
$primary: #158cba;
$secondary: #6c757d;
$success: #28a745;
$danger: #dc3545;
$warning: #ffc107;
$info: #17a2b8;

$light: #f8f9fa;
$dark: #343a40;
$muted: #6c757d;

// Semantic colors
$color-error: $danger;
$color-success: $success;
$color-warning: $warning;
$color-info: $info;

// ========== Spacing ==========
$spacer: 1rem;

$spacing-xs: 0.25rem;
$spacing-sm: 0.5rem;
$spacing-md: 1rem;
$spacing-lg: 1.5rem;
$spacing-xl: 3rem;
$spacing-2xl: 6rem;

// ========== Typography ==========
$font-family-base: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
$font-family-mono: "SFMono-Regular", "Consolas", "Liberation Mono", "Menlo", monospace;

$font-size-base: 1rem;
$font-size-sm: 0.875rem;
$font-size-lg: 1.25rem;

$font-weight-light: 300;
$font-weight-normal: 400;
$font-weight-semibold: 600;
$font-weight-bold: 700;

$line-height-base: 1.5;
$line-height-tight: 1.2;

// ========== Transitions ==========
$transition-fast: 100ms ease-out;
$transition-base: 200ms ease-out;
$transition-slow: 300ms ease-out;

// ========== Border Radius ==========
$border-radius-sm: 0.25rem;
$border-radius-base: 0.375rem;
$border-radius-lg: 0.5rem;

// ========== Shadows ==========
$shadow-sm: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
$shadow-base: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
$shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.1);

// ========== Breakpoints ==========
$breakpoint-xs: 0;
$breakpoint-sm: 576px;
$breakpoint-md: 768px;
$breakpoint-lg: 992px;
$breakpoint-xl: 1200px;
$breakpoint-xxl: 1400px;

// ========== Z-Index Stack ==========
$z-dropdown: 1000;
$z-fixed: 1020;
$z-offcanvas-backdrop: 1040;
$z-offcanvas: 1050;
$z-modal-backdrop: 1060;
$z-modal: 1070;
```

**File**: `/usr/src/calibre-web/cps/static/src/css/mixins.scss`

```scss
// ========== Responsive Design ==========
@mixin respond-to($breakpoint) {
  @if $breakpoint == 'sm' {
    @media (min-width: $breakpoint-sm) { @content; }
  } @else if $breakpoint == 'md' {
    @media (min-width: $breakpoint-md) { @content; }
  } @else if $breakpoint == 'lg' {
    @media (min-width: $breakpoint-lg) { @content; }
  } @else if $breakpoint == 'xl' {
    @media (min-width: $breakpoint-xl) { @content; }
  } @else if $breakpoint == 'xxl' {
    @media (min-width: $breakpoint-xxl) { @content; }
  } @else {
    @media (min-width: $breakpoint) { @content; }
  }
}

// ========== Flexbox ==========
@mixin flex-center {
  display: flex;
  align-items: center;
  justify-content: center;
}

@mixin flex-between {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

// ========== Positioning ==========
@mixin absolute-cover {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
}

@mixin absolute-center {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
}

// ========== Text ==========
@mixin truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@mixin line-clamp($lines: 2) {
  display: -webkit-box;
  -webkit-line-clamp: $lines;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

// ========== Clearfix ==========
@mixin clearfix {
  &::after {
    content: "";
    display: table;
    clear: both;
  }
}

// ========== Transitions ==========
@mixin transition($prop: all, $duration: $transition-base) {
  transition: $prop $duration;
}

@mixin smooth-transition($props: all) {
  transition: $props $transition-base;
}

// ========== Accessibility ==========
@mixin visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

@mixin focus-visible {
  &:focus-visible {
    outline: 2px solid $primary;
    outline-offset: 2px;
  }
}

// ========== Shadows ==========
@mixin shadow($size: 'base') {
  @if $size == 'sm' {
    box-shadow: $shadow-sm;
  } @else if $size == 'lg' {
    box-shadow: $shadow-lg;
  } @else {
    box-shadow: $shadow-base;
  }
}
```

**Benefits:**
- Consistency across UI components
- Easy theming (change variables, not CSS)
- Reduced code duplication
- Type-safe design tokens

---

### 13.3 Component-Based CSS

**Example**: `/usr/src/calibre-web/cps/static/src/css/components/cards.scss`

```scss
.book-card {
  @include shadow('base');
  @include transition('all');

  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  border: 1px solid rgba(0, 0, 0, 0.1);
  border-radius: $border-radius-lg;
  overflow: hidden;
  background: white;

  &:hover {
    @include shadow('lg');
    transform: translateY(-4px);
    border-color: $primary;
  }

  // ========== Cover Image ==========
  .book-cover {
    position: relative;
    width: 100%;
    aspect-ratio: 2/3;
    background: linear-gradient(135deg, $light 0%, rgba(0,0,0,0.05) 100%);
    overflow: hidden;

    img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      @include transition('transform');

      .book-card:hover & {
        transform: scale(1.05);
      }
    }

    // ========== Loading State ==========
    &.loading {
      @include flex-center;
      background: linear-gradient(
        90deg,
        rgba(0,0,0,0.05) 25%,
        rgba(0,0,0,0.1) 50%,
        rgba(0,0,0,0.05) 75%
      );
      background-size: 200% 100%;
      animation: shimmer 2s infinite;
    }
  }

  // ========== Content Section ==========
  .book-info {
    flex: 1;
    padding: $spacing-md;
    display: flex;
    flex-direction: column;
    justify-content: space-between;

    .book-title {
      font-size: $font-size-base;
      font-weight: $font-weight-semibold;
      margin-bottom: $spacing-sm;
      @include line-clamp(2);
      color: $dark;

      @include respond-to('sm') {
        font-size: $font-size-lg;
      }
    }

    .book-author {
      font-size: $font-size-sm;
      color: $muted;
      margin-bottom: $spacing-sm;
      @include line-clamp(1);
    }

    .book-rating {
      display: flex;
      align-items: center;
      gap: $spacing-xs;
      font-size: $font-size-sm;
      color: $warning;
    }
  }

  // ========== Actions ==========
  .book-actions {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: $spacing-sm;
    padding: $spacing-md;
    border-top: 1px solid rgba(0, 0, 0, 0.05);
    background: $light;

    button {
      padding: $spacing-sm $spacing-md;
      font-size: $font-size-sm;
      border-radius: $border-radius-base;
      border: none;
      cursor: pointer;
      @include transition('all');

      @include focus-visible;

      &:hover {
        transform: translateY(-1px);
      }
    }

    .btn-read {
      background: $primary;
      color: white;

      &:hover {
        background: darken($primary, 10%);
      }
    }

    .btn-download {
      background: white;
      color: $primary;
      border: 1px solid $primary;

      &:hover {
        background: $primary;
        color: white;
      }
    }
  }

  // ========== States ==========
  &.selected {
    border-color: $primary;
    background: rgba($primary, 0.02);
  }

  &.disabled {
    opacity: 0.5;
    pointer-events: none;
  }

  // ========== Dark Theme ==========
  @media (prefers-color-scheme: dark) {
    background: #222;
    color: #fff;
    border-color: rgba(255, 255, 255, 0.1);

    &:hover {
      border-color: $primary;
    }

    .book-title {
      color: #fff;
    }

    .book-author {
      color: #aaa;
    }
  }
}

@keyframes shimmer {
  0% {
    background-position: -200% 0;
  }
  100% {
    background-position: calc(200% + 100px) 0;
  }
}
```

---

## PHASE 14: JavaScript Bundling & Modules

### 14.1 Module Structure

**File**: `/usr/src/calibre-web/cps/static/src/js/main.js`

```javascript
// Calibre-Web Main Entry Point
// Imports and initializes all feature modules

import { initializeNavbar } from '@modules/navbar.js';
import { initializeTables } from '@modules/tables.js';
import { initializeModals } from '@modules/modals.js';
import { initializeForms } from '@modules/forms.js';
import { initializeFilters } from '@modules/filters.js';
import { initializeSearch } from '@modules/search.js';
import { initializeNotifications } from '@modules/notifications.js';

// Import utilities
import { setupHTMXConfig, setupAlpineConfig } from '@utils/config.js';
import { setupLogging } from '@utils/logging.js';

// Main initialization
document.addEventListener('DOMContentLoaded', () => {
    setupLogging();
    setupHTMXConfig();
    setupAlpineConfig();

    // Initialize feature modules
    initializeNavbar();
    initializeTables();
    initializeModals();
    initializeForms();
    initializeFilters();
    initializeSearch();
    initializeNotifications();

    // Log initialization complete
    console.info('Calibre-Web initialized');
});

// Handle HTMX events for module re-initialization after dynamic content loads
document.addEventListener('htmx:afterSwap', () => {
    // Re-initialize modules that work with dynamically loaded content
    initializeTables();
    initializeModals();
    initializeForms();
});
```

**File**: `/usr/src/calibre-web/cps/static/src/js/modules/tables.js`

```javascript
/**
 * Table Management Module
 * Handles initialization and interactions for data tables with sorting, filtering
 */

import { debounce } from '@utils/helpers.js';

class TableManager {
    constructor(selector = '[data-table]') {
        this.tables = document.querySelectorAll(selector);
        this.init();
    }

    init() {
        this.tables.forEach((table) => {
            this.initTable(table);
        });
    }

    initTable(table) {
        const options = {
            sortable: table.dataset.sortable !== 'false',
            filterable: table.dataset.filterable !== 'false',
            paginated: table.dataset.paginated !== 'false'
        };

        if (options.sortable) {
            this.initSorting(table);
        }

        if (options.filterable) {
            this.initFiltering(table);
        }

        if (options.paginated) {
            this.initPagination(table);
        }
    }

    initSorting(table) {
        const headers = table.querySelectorAll('th[data-sortable]');
        headers.forEach((header) => {
            header.addEventListener('click', (e) => {
                this.handleSort(e, table);
            });
            header.style.cursor = 'pointer';
        });
    }

    handleSort(event, table) {
        const header = event.target.closest('th');
        const column = header.dataset.column;
        const direction = header.classList.contains('sort-asc') ? 'desc' : 'asc';

        // Update header classes
        table.querySelectorAll('th').forEach((h) => {
            h.classList.remove('sort-asc', 'sort-desc');
        });
        header.classList.add(`sort-${direction}`);

        // Trigger HTMX request to re-sort table
        htmx.ajax('GET',
            `${table.dataset.url}?sort=${column}&order=${direction}`,
            { target: table, swap: 'outerHTML' }
        );
    }

    initFiltering(table) {
        const filterControls = document.querySelectorAll(`[data-filter-for="${table.id}"]`);
        filterControls.forEach((control) => {
            control.addEventListener('change', debounce((e) => {
                this.handleFilter(e, table);
            }, 300));
        });
    }

    handleFilter(event, table) {
        const filters = new FormData();
        document.querySelectorAll(`[data-filter-for="${table.id}"]`).forEach((control) => {
            if (control.value) {
                filters.append(control.name, control.value);
            }
        });

        const params = new URLSearchParams(filters);
        htmx.ajax('GET',
            `${table.dataset.url}?${params}`,
            { target: table, swap: 'outerHTML' }
        );
    }

    initPagination(table) {
        const paginationControls = table.nextElementSibling;
        if (!paginationControls || !paginationControls.classList.contains('pagination')) {
            return;
        }

        paginationControls.addEventListener('click', (e) => {
            if (e.target.tagName === 'A') {
                e.preventDefault();
                htmx.ajax('GET', e.target.href, {
                    target: table,
                    swap: 'outerHTML'
                });
            }
        });
    }
}

export function initializeTables() {
    return new TableManager();
}
```

**File**: `/usr/src/calibre-web/cps/static/src/js/utils/helpers.js`

```javascript
/**
 * Utility Helper Functions
 */

/**
 * Debounce function - delays execution until activity stops
 */
export function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

/**
 * Throttle function - limits execution frequency
 */
export function throttle(func, limit) {
    let inThrottle;
    return function(...args) {
        if (!inThrottle) {
            func.apply(this, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

/**
 * Get element by selector with null check
 */
export function querySelector(selector, parent = document) {
    return parent.querySelector(selector);
}

/**
 * Get all elements by selector
 */
export function querySelectorAll(selector, parent = document) {
    return Array.from(parent.querySelectorAll(selector));
}

/**
 * Add event listener with proper cleanup
 */
export function addEventListener(element, event, handler, options) {
    if (!element) return;
    element.addEventListener(event, handler, options);

    // Return unsubscribe function
    return () => element.removeEventListener(event, handler, options);
}

/**
 * Delegate event handler to parent
 */
export function delegateEvent(parent, eventType, selector, handler) {
    parent.addEventListener(eventType, (event) => {
        if (event.target.matches(selector)) {
            handler.call(event.target, event);
        }
    });
}

/**
 * Fetch with error handling
 */
export async function fetchData(url, options = {}) {
    try {
        const response = await fetch(url, {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        return await response.json();
    } catch (error) {
        console.error('Fetch error:', error);
        throw error;
    }
}

/**
 * Create element with classes
 */
export function createElement(tag, classes = [], html = '') {
    const element = document.createElement(tag);
    if (classes.length) element.classList.add(...classes);
    if (html) element.innerHTML = html;
    return element;
}

/**
 * Toggle body overflow (for modals)
 */
export function toggleBodyScroll(disable) {
    document.body.style.overflow = disable ? 'hidden' : '';
}
```

**Benefits:**
- Modular, testable code
- Tree-shaking removes unused code
- Better performance (smaller bundles)
- Easier to maintain and extend

---

## PHASE 15: Testing & Quality Assurance

### 15.1 Vitest Setup for Unit Testing

**File**: `/usr/src/calibre-web/vitest.config.js`

```javascript
import { defineConfig } from 'vitest/config';
import viteConfig from './vite.config.js';

export default defineConfig({
    ...viteConfig,
    test: {
        globals: true,
        environment: 'jsdom',
        coverage: {
            reporter: ['text', 'json', 'html', 'lcov'],
            exclude: [
                'node_modules/',
                'cps/static/dist/',
                'cps/static/js/libs/',
                '**/*.test.js',
                '**/*.spec.js'
            ]
        },
        include: [
            'cps/static/src/**/*.{test,spec}.js'
        ],
        exclude: [
            'node_modules',
            'dist',
            '.idea',
            '.git',
            '.cache'
        ]
    }
});
```

**Example Test**: `/usr/src/calibre-web/cps/static/src/js/utils/helpers.test.js`

```javascript
import { describe, it, expect, beforeEach } from 'vitest';
import { debounce, throttle, createElement, toggleBodyScroll } from './helpers.js';

describe('Helper Utilities', () => {
    describe('debounce', () => {
        it('should delay function execution', async () => {
            const fn = vitest.fn();
            const debouncedFn = debounce(fn, 100);

            debouncedFn();
            debouncedFn();
            debouncedFn();

            expect(fn).not.toHaveBeenCalled();

            await new Promise(resolve => setTimeout(resolve, 150));
            expect(fn).toHaveBeenCalledOnce();
        });
    });

    describe('throttle', () => {
        it('should limit function execution frequency', async () => {
            const fn = vitest.fn();
            const throttledFn = throttle(fn, 100);

            throttledFn();
            throttledFn();
            throttledFn();

            expect(fn).toHaveBeenCalledOnce();

            await new Promise(resolve => setTimeout(resolve, 150));
            throttledFn();

            expect(fn).toHaveBeenCalledTimes(2);
        });
    });

    describe('createElement', () => {
        it('should create element with classes', () => {
            const el = createElement('div', ['class1', 'class2'], '<p>Content</p>');

            expect(el.tagName).toBe('DIV');
            expect(el.classList.contains('class1')).toBe(true);
            expect(el.classList.contains('class2')).toBe(true);
            expect(el.innerHTML).toBe('<p>Content</p>');
        });
    });

    describe('toggleBodyScroll', () => {
        beforeEach(() => {
            document.body.style.overflow = '';
        });

        it('should toggle body overflow', () => {
            toggleBodyScroll(true);
            expect(document.body.style.overflow).toBe('hidden');

            toggleBodyScroll(false);
            expect(document.body.style.overflow).toBe('');
        });
    });
});
```

### 15.2 Pre-commit Hooks with Lint-Staged

**File**: Update `/usr/src/calibre-web/package.json`

```json
{
  "lint-staged": {
    "cps/static/src/**/*.js": [
      "eslint --fix",
      "prettier --write"
    ],
    "cps/static/src/**/*.scss": [
      "stylelint --fix",
      "prettier --write"
    ],
    "cps/templates/**/*.html": [
      "prettier --write"
    ]
  }
}
```

**File**: Update `/usr/src/calibre-web/.husky/pre-commit`

```bash
#!/bin/sh
. "$(dirname "$0")/_/husky.sh"

npx lint-staged

# Run tests before commit
npm run test:ci 2>/dev/null || {
  echo "Some tests failed. Commit rejected."
  exit 1
}
```

### 15.3 GitHub Actions CI/CD

**File**: Create `/usr/src/calibre-web/.github/workflows/ci.yml`

```yaml
name: CI/CD Pipeline

on:
  push:
    branches: [ master, develop, feature/* ]
  pull_request:
    branches: [ master, develop ]

jobs:
  frontend:
    name: Frontend Tests & Lint
    runs-on: ubuntu-latest

    strategy:
      matrix:
        node-version: [18.x, 20.x]

    steps:
      - uses: actions/checkout@v4

      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: ${{ matrix.node-version }}
          cache: 'npm'

      - name: Install dependencies
        run: npm ci

      - name: Lint JavaScript
        run: npm run lint:check

      - name: Run tests
        run: npm run test:ci

      - name: Build frontend
        run: npm run build

      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          files: ./coverage/lcov.info
          flags: frontend

  backend:
    name: Backend Tests
    runs-on: ubuntu-latest

    strategy:
      matrix:
        python-version: [3.8, 3.9, '3.10', 3.11, 3.12]

    steps:
      - uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: ${{ matrix.python-version }}
          cache: 'pip'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -e .[dev]

      - name: Run pytest
        run: pytest cps/ --cov=cps

      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          files: ./coverage/lcov.info
          flags: backend
```

---

## Implementation Timeline & Priorities

### Priority 1: Critical Path (Weeks 1-4) - Phase 11-12
- **Week 1**: Package.json, Vite config, basic tooling
- **Week 2**: ESLint, Prettier, Git hooks
- **Week 3**: Flask-Vite integration, HMR setup
- **Week 4**: Template auto-reload, dev documentation

**Expected Impact**: 80% reduction in feedback loop time

### Priority 2: CSS Infrastructure (Weeks 5-7) - Phase 13
- **Week 5**: Sass structure, variables, mixins
- **Week 6**: Component refactoring (cards, forms, tables)
- **Week 7**: Theme system, dark mode support

**Expected Impact**: 40% reduction in CSS file size, easier maintenance

### Priority 3: JavaScript Bundling (Weeks 8-10) - Phase 14
- **Week 8**: Module structure, main.js refactoring
- **Week 9**: Feature modules (tables, modals, forms)
- **Week 10**: Bundle optimization, lazy loading

**Expected Impact**: 30% reduction in JS bundle size, modular codebase

### Priority 4: Testing & QA (Weeks 11-12) - Phase 15
- **Week 11**: Vitest setup, unit tests for utilities
- **Week 12**: GitHub Actions CI, coverage reports

**Expected Impact**: Automated quality gates, confidence in changes

---

## Success Metrics

### Development Speed
- **Before**: Manual browser refresh for every change (~30-60 sec per feedback loop)
- **After**: HMR instant update (~100ms feedback)
- **Target**: 99% time reduction in feedback loops

### Code Quality
- **Before**: Manual ESLint run, no pre-commit checks
- **After**: Automated linting, formatting, testing on every commit
- **Target**: 100% code conformance enforcement

### Onboarding Time
- **Before**: 30+ minute setup (install Python, read docs, understand structure)
- **After**: 5-minute setup (`npm install && npm run dev:full`)
- **Target**: < 5 minutes from clone to running development environment

### Bundle Size
- **Current**: ~200KB CSS + ~150KB JS (CDN + legacy)
- **Target**: ~80KB CSS + ~60KB JS (optimized + tree-shaken)
- **Savings**: 55% reduction with HMR benefits

### Test Coverage
- **Target**: 80%+ code coverage for frontend modules
- **CI/CD**: Automated on every PR

---

## Deployment Considerations

### Development vs Production
```
Development:
- Vite dev server (http://localhost:5173)
- Source maps enabled
- No minification
- HMR active

Production:
- Static dist/ files
- Source maps disabled
- Minified + tree-shaken
- Cache-busted filenames
```

### Migration Strategy
1. **Phase 1 (Week 1-4)**: New tools run alongside legacy
2. **Phase 2 (Week 5-10)**: Gradually migrate components to new structure
3. **Phase 3 (Week 11-12)**: Full deployment with fallbacks
4. **Phase 4 (Post-Phase 15)**: Remove legacy files

### Zero Downtime Deployment
- Build in CI, commit dist/ files
- Templates load from manifest (Vite-managed)
- Backward compatible with old asset URLs

---

## Risk Mitigation

### Risks & Mitigations

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|-----------|
| Node.js tooling complexity | Medium | Medium | Comprehensive docs, simple CLI commands |
| Build failures in CI | Low | High | Extensive local testing before push |
| Performance regression | Low | High | Bundle size tracking, performance tests |
| Legacy code incompatibility | Medium | Medium | Gradual migration, fallbacks to old assets |
| Team adoption | Medium | Medium | Training, clear documentation, benefits |

---

## Deliverables Summary

### Phase 11
- [ ] `package.json` with all dependencies
- [ ] `vite.config.js` properly configured
- [ ] `.eslintrc.json`, `.prettierrc`, `.stylelintrc` files
- [ ] Git hooks via Husky
- [ ] `DEVELOPMENT.md` guide
- [ ] `vite_helper.py` Flask integration

### Phase 12
- [ ] Template auto-reload monitoring
- [ ] CSS HMR working
- [ ] Dev server fully integrated
- [ ] `.claude/commands/dev.md` helper

### Phase 13
- [ ] Sass file organization
- [ ] `variables.scss` and `mixins.scss`
- [ ] Component CSS refactored
- [ ] PostCSS pipeline working

### Phase 14
- [ ] Modularized JavaScript structure
- [ ] Feature modules created
- [ ] Utilities extracted
- [ ] Bundle optimization complete

### Phase 15
- [ ] Vitest setup and example tests
- [ ] GitHub Actions workflows
- [ ] Coverage reports
- [ ] Pre-commit hooks with testing

---

## Maintenance & Future

### Ongoing Tasks
- Keep dependencies updated (npm audit, dependabot)
- Monitor bundle size trends
- Collect developer feedback
- Optimize based on performance metrics

### Next Phases (Phase 16+)
- Component library (Storybook)
- E2E testing with Playwright/Cypress
- Performance monitoring in production
- Design system documentation
- Accessibility audits (WCAG compliance)

---

## References & Resources

- **Vite Documentation**: https://vitejs.dev/
- **Sass Guide**: https://sass-lang.com/
- **ESLint Rules**: https://eslint.org/docs/rules/
- **Bootstrap 5**: https://getbootstrap.com/docs/5.0/
- **HTMX**: https://htmx.org/reference/
- **Alpine.js**: https://alpinejs.dev/
- **Vitest**: https://vitest.dev/
- **GitHub Actions**: https://docs.github.com/en/actions

---

**Document prepared**: 2025-11-19
**Status**: Ready for Stakeholder Review & Implementation Planning

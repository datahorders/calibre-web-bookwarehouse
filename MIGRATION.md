# Frontend Modernization Migration Guide

## Phase 1: Bootstrap 5 + HTMX + Alpine.js

This document guides the migration from Bootstrap 3 + jQuery to Bootstrap 5 + HTMX + Alpine.js.

### Overview

**Goal**: Modernize the frontend while maintaining functionality and allowing incremental migration.

**Current Stack**:
- Bootstrap 3.4.1 (End of Life, no security updates)
- jQuery 3.6.3 + 35+ libraries (~9.5MB)
- Glyphicons (deprecated)

**New Stack**:
- Bootstrap 5.3.2 (active development, security updates)
- HTMX 1.9.10 (AJAX without writing JS, ~14KB)
- Alpine.js 3.13.5 (client-side interactivity, ~15KB)
- Bootstrap Icons 1.11.3 (modern icon system)

**Bundle Size Reduction**: ~95% (9.5MB → ~200KB)

---

## Migration Strategy

### Phase 1 (CURRENT): Foundation Setup ✅
- [x] Add Bootstrap 5, HTMX, Alpine.js to layout.html
- [x] Libraries coexist with Bootstrap 3 (no conflicts)
- [x] Create test page (/test-modern)
- [x] Document migration patterns

### Phase 2: Icon Migration
- [ ] Replace all Glyphicons with Bootstrap Icons
- [ ] Update navbar icons
- [ ] Update button icons
- [ ] Test icon rendering

### Phase 3: Grid System Update
- [ ] Convert col-xs-* to col-*
- [ ] Update responsive breakpoints
- [ ] Test mobile layouts

### Phase 4: Component Migration
- [ ] Migrate modals to Bootstrap 5 API
- [ ] Update forms and validation
- [ ] Fix dropdowns and tooltips
- [ ] Update alerts and badges

### Phase 5: HTMX Integration
- [ ] Convert search forms to HTMX
- [ ] Book detail modal loading
- [ ] Form submissions via HTMX
- [ ] Remove jQuery AJAX calls

### Phase 6: Alpine.js Integration
- [ ] Shelf management interactions
- [ ] Toggle/show/hide components
- [ ] Inline editing
- [ ] Remove jQuery DOM manipulation

### Phase 7: Cleanup
- [ ] Remove jQuery dependency
- [ ] Remove Bootstrap 3
- [ ] Optimize bundle
- [ ] Update documentation

---

## Icon Migration Reference

### Glyphicons → Bootstrap Icons Mapping

| Glyphicon | Bootstrap Icon | HTML |
|-----------|---------------|------|
| `glyphicon-search` | `bi-search` | `<i class="bi bi-search"></i>` |
| `glyphicon-user` | `bi-person` | `<i class="bi bi-person"></i>` |
| `glyphicon-download-alt` | `bi-download` | `<i class="bi bi-download"></i>` |
| `glyphicon-book` | `bi-book` | `<i class="bi bi-book"></i>` |
| `glyphicon-star` | `bi-star` | `<i class="bi bi-star"></i>` |
| `glyphicon-star-empty` | `bi-star` | `<i class="bi bi-star"></i>` |
| `glyphicon-tasks` | `bi-list-task` | `<i class="bi bi-list-task"></i>` |
| `glyphicon-dashboard` | `bi-speedometer2` | `<i class="bi bi-speedometer2"></i>` |
| `glyphicon-log-in` | `bi-box-arrow-in-right` | `<i class="bi bi-box-arrow-in-right"></i>` |
| `glyphicon-log-out` | `bi-box-arrow-right` | `<i class="bi bi-box-arrow-right"></i>` |
| `glyphicon-plus` | `bi-plus-lg` | `<i class="bi bi-plus-lg"></i>` |
| `glyphicon-minus` | `bi-dash-lg` | `<i class="bi bi-dash-lg"></i>` |
| `glyphicon-pencil` | `bi-pencil` | `<i class="bi bi-pencil"></i>` |
| `glyphicon-trash` | `bi-trash` | `<i class="bi bi-trash"></i>` |
| `glyphicon-remove` | `bi-x-lg` | `<i class="bi bi-x-lg"></i>` |
| `glyphicon-ok` | `bi-check-lg` | `<i class="bi bi-check-lg"></i>` |
| `glyphicon-envelope` | `bi-envelope` | `<i class="bi bi-envelope"></i>` |
| `glyphicon-home` | `bi-house` | `<i class="bi bi-house"></i>` |
| `glyphicon-cog` | `bi-gear` | `<i class="bi bi-gear"></i>` |
| `glyphicon-refresh` | `bi-arrow-clockwise` | `<i class="bi bi-arrow-clockwise"></i>` |
| `glyphicon-list` | `bi-list` | `<i class="bi bi-list"></i>` |
| `glyphicon-th-list` | `bi-list-ul` | `<i class="bi bi-list-ul"></i>` |
| `glyphicon-folder-open` | `bi-folder-open` | `<i class="bi bi-folder-open"></i>` |
| `glyphicon-eye-open` | `bi-eye` | `<i class="bi bi-eye"></i>` |
| `glyphicon-eye-close` | `bi-eye-slash` | `<i class="bi bi-eye-slash"></i>` |
| `glyphicon-tag` | `bi-tag` | `<i class="bi bi-tag"></i>` |
| `glyphicon-tags` | `bi-tags` | `<i class="bi bi-tags"></i>` |
| `glyphicon-cloud-download` | `bi-cloud-download` | `<i class="bi bi-cloud-download"></i>` |
| `glyphicon-cloud-upload` | `bi-cloud-upload` | `<i class="bi bi-cloud-upload"></i>` |
| `glyphicon-heart` | `bi-heart` | `<i class="bi bi-heart"></i>` |
| `glyphicon-heart-empty` | `bi-heart` | `<i class="bi bi-heart"></i>` |
| `glyphicon-random` | `bi-shuffle` | `<i class="bi bi-shuffle"></i>` |
| `glyphicon-comment` | `bi-chat` | `<i class="bi bi-chat"></i>` |
| `glyphicon-phone` | `bi-phone` | `<i class="bi bi-phone"></i>` |

**Find and Replace Pattern**:
```bash
# Old (Bootstrap 3 + Glyphicons):
<span class="glyphicon glyphicon-search"></span>

# New (Bootstrap 5 + Bootstrap Icons):
<i class="bi bi-search"></i>
```

---

## Bootstrap Grid Migration

### Responsive Breakpoints

Bootstrap 3:
- `xs`: < 768px
- `sm`: ≥ 768px
- `md`: ≥ 992px
- `lg`: ≥ 1200px

Bootstrap 5:
- `sm`: ≥ 576px
- `md`: ≥ 768px
- `lg`: ≥ 992px
- `xl`: ≥ 1200px
- `xxl`: ≥ 1400px

### Grid Class Migration

| Bootstrap 3 | Bootstrap 5 | Notes |
|-------------|-------------|-------|
| `col-xs-*` | `col-*` | Default mobile-first, no prefix needed |
| `col-sm-*` | `col-sm-*` | Same |
| `col-md-*` | `col-md-*` | Same |
| `col-lg-*` | `col-lg-*` | Same |
| `col-xs-offset-*` | `offset-*` | Changed prefix |
| `col-sm-offset-*` | `offset-sm-*` | Changed prefix |
| `pull-right` | `float-end` | Utility class changed |
| `pull-left` | `float-start` | Utility class changed |
| `hidden-xs` | `d-none d-sm-block` | Utility classes changed |
| `visible-xs` | `d-block d-sm-none` | Utility classes changed |

---

## HTMX Patterns

### Basic AJAX Request

**Old (jQuery)**:
```javascript
$('#search-form').submit(function(e) {
    e.preventDefault();
    $.ajax({
        url: '/api/search',
        method: 'POST',
        data: $(this).serialize(),
        success: function(data) {
            $('#results').html(data);
        }
    });
});
```

**New (HTMX)**:
```html
<form hx-post="/api/search"
      hx-target="#results"
      hx-swap="innerHTML">
    <input type="text" name="q">
    <button type="submit">Search</button>
</form>
<div id="results"></div>
```

### Common HTMX Attributes

- `hx-get="/url"` - Issues a GET request
- `hx-post="/url"` - Issues a POST request
- `hx-target="#id"` - Element to update
- `hx-swap="innerHTML"` - How to swap (innerHTML, outerHTML, beforebegin, afterend)
- `hx-trigger="click"` - What triggers the request (click, change, submit, etc.)
- `hx-indicator="#spinner"` - Show loading indicator

### Loading States

```html
<button hx-post="/api/action" hx-indicator="#spinner">
    Click Me
</button>
<span id="spinner" class="htmx-indicator">
    <span class="spinner-border spinner-border-sm"></span> Loading...
</span>
```

CSS:
```css
.htmx-indicator {
    display: none;
}
.htmx-request .htmx-indicator {
    display: inline;
}
```

---

## Alpine.js Patterns

### Toggle Visibility

**Old (jQuery)**:
```javascript
$('#toggle-btn').click(function() {
    $('#content').toggle();
});
```

**New (Alpine.js)**:
```html
<div x-data="{ open: false }">
    <button @click="open = !open">Toggle</button>
    <div x-show="open" x-transition>Content</div>
</div>
```

### Counter Example

```html
<div x-data="{ count: 0 }">
    <button @click="count++">+</button>
    <span x-text="count"></span>
    <button @click="count--">-</button>
</div>
```

### Form Validation

```html
<div x-data="{ email: '', isValid: false }">
    <input type="email"
           x-model="email"
           @input="isValid = $el.checkValidity()">
    <button :disabled="!isValid">Submit</button>
</div>
```

### Dropdown Menu

```html
<div x-data="{ open: false }" @click.away="open = false">
    <button @click="open = !open">Menu</button>
    <div x-show="open" x-transition>
        <a href="#">Item 1</a>
        <a href="#">Item 2</a>
    </div>
</div>
```

---

## Bootstrap 5 Component Changes

### Modals

**Bootstrap 3**:
```html
<button data-toggle="modal" data-target="#myModal">Open</button>
```

**Bootstrap 5**:
```html
<button data-bs-toggle="modal" data-bs-target="#myModal">Open</button>
```

### Dropdowns

**Bootstrap 3**:
```html
<button data-toggle="dropdown">Dropdown</button>
```

**Bootstrap 5**:
```html
<button data-bs-toggle="dropdown">Dropdown</button>
```

### Tooltips

**Bootstrap 3** (jQuery):
```javascript
$('[data-toggle="tooltip"]').tooltip();
```

**Bootstrap 5** (Vanilla JS):
```javascript
var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'))
var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
    return new bootstrap.Tooltip(tooltipTriggerEl)
})
```

---

## Testing Checklist

### Before Migration
- [ ] Create git branch
- [ ] Backup current state
- [ ] Document current functionality

### During Migration
- [ ] Test on Chrome/Firefox/Safari
- [ ] Test on mobile devices
- [ ] Verify all icons display correctly
- [ ] Test all modals and dropdowns
- [ ] Verify form validation works
- [ ] Test AJAX functionality
- [ ] Check console for errors

### After Migration
- [ ] Cross-browser testing
- [ ] Mobile responsive testing
- [ ] Accessibility testing (screen readers)
- [ ] Performance testing (page load times)
- [ ] eBook reader functionality
- [ ] OPDS feed functionality
- [ ] Kobo sync functionality

---

## Common Issues & Solutions

### Issue: Bootstrap 3 and 5 CSS Conflicts

**Solution**: Use `data-modern` attribute to scope modern styles
```css
/* Scope to modern pages only */
[data-modern] .btn {
    /* Bootstrap 5 specific overrides */
}
```

### Issue: jQuery Dependency

**Solution**: Keep jQuery until Phase 6, then remove gradually
- eBook readers may still need jQuery
- Some plugins require jQuery initially
- Remove after all HTMX/Alpine.js migration complete

### Issue: Icons Not Showing

**Solution**: Verify Bootstrap Icons CSS is loaded
```html
<link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css" rel="stylesheet">
```

---

## Resources

- [Bootstrap 5 Migration Guide](https://getbootstrap.com/docs/5.3/migration/)
- [HTMX Documentation](https://htmx.org/docs/)
- [Alpine.js Documentation](https://alpinejs.dev/)
- [Bootstrap Icons](https://icons.getbootstrap.com/)

---

## Progress Tracking

**Phase 1**: ✅ Complete (Foundation setup)
**Phase 2**: 🔄 In Progress (Icon migration)
**Phase 3-7**: ⏳ Pending

Last updated: 2025-11-19

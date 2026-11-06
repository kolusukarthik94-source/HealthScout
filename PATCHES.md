# HealthScout · Production UI/UX Integration Patches (PATCHES.md)

This file contains the unified diffs required to link the new production design system and component layers into HealthScout.
No dependencies, build steps, or package managers required.

---

## 1. Unified Diff: `frontend/templates/base.html`

```diff
--- frontend/templates/base.html
+++ frontend/templates/base.html
@@ -26,6 +26,9 @@
     {% if request.url.path in ['/hospital-registration','/admin/login'] %}<link rel="stylesheet" href="/static/css/access-pages.css?v=medimitra-single-20261027">{% endif %}
     <link rel="stylesheet" href="/static/css/scout.css?v=assistant-privacy-20261027">
     <link rel="stylesheet" href="/static/css/live-updates.css?v=dynamic-20261027">
+    <link rel="stylesheet" href="/static/css/design-system.css">
+    <link rel="stylesheet" href="/static/css/components.css">
+    <link rel="stylesheet" href="/static/css/interactions.css">
 </head>
 <body class="hs-polished hs-refined {% if auth_screen %}auth-screen{% endif %} {{ 'care-page' if care_page }} {{ 'workspace-page' if staff_workspace and not auth_screen }} page-{{ active_page|default('other') }}" data-live-viewer="{{ live_viewer }}" data-authenticated="{{ 'true' if current_user else 'false' }}">
     <a href="#mainContent" class="skip-to-content">Skip to main content</a>
@@ -73,6 +76,8 @@
     <script src="/static/js/scout-discovery.js?v=official-directory-20261027" defer></script>
     <script src="/static/js/scout.js?v=official-directory-20261027" defer></script>
     <script src="/static/js/live-updates.js?v=dynamic-20261027" defer></script>
+    <script src="/static/js/interactions.js" defer></script>
+    <script src="/static/js/components.js" defer></script>
     {% block scripts %}{% endblock %}
 </body>
 </html>
```

---

## 2. Optional Template Hook: Appointment Slip Copy Button (`frontend/templates/appointment_slip.html`)

Add `data-copy` to enable immediate one-tap copying of the token code with toast feedback:

```diff
--- frontend/templates/appointment_slip.html
+++ frontend/templates/appointment_slip.html
@@ -35,7 +35,7 @@
             <div class="token-value-wrap">
-                <span class="token-code">{{ appointment.id }}</span>
+                <span class="token-code" id="slipToken">{{ appointment.id }}</span>
+                <button type="button" class="btn btn-sm btn-outline" data-copy-target="#slipToken" data-copy-label="Appointment Token" aria-label="Copy token code">Copy Token</button>
             </div>
```

---

## 3. Verification & Deployment Steps
1. Ensure `design-system.css`, `components.css`, `interactions.css` are in `frontend/static/css/`.
2. Ensure `interactions.js` and `components.js` are in `frontend/static/js/`.
3. Apply the 5-line diff to `frontend/templates/base.html`.
4. Hard-refresh the browser (`Ctrl+Shift+R` or `Cmd+Shift+R`).

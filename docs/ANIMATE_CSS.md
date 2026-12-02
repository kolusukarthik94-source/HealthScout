# Animate.css in HealthScout

Pinned version: 4.1.1 from https://github.com/animate-css/animate.css
Distribution: https://cdn.jsdelivr.net/npm/animate.css@4.1.1/animate.min.css
The bundled version's MIT licence is preserved in frontend/static/css/vendor/animate-LICENSE.txt.

Both base templates load the local library and animate-feedback.css. Existing .ops-feedback messages use its fadeIn keyframes for a single 180ms entrance. Reduced-motion disables this effect. Messages remain visible if CSS fails. No script, remote runtime dependency, or data transmission was added. GSAP continues to own card entrances.

To remove: delete the two Animate.css stylesheet links from both base templates, then remove animate-feedback.css and the two vendor files.

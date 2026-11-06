# UI source integrations

- Hover.css 2.3.2: https://github.com/IanLunn/Hover — only the Shadow effect is bundled, applied to the patient/staff portal links. Original effect extracted from https://cdn.jsdelivr.net/npm/hover.css@2.3.2/css/hover.css. Display and transform are overridden to preserve layout; reduced-motion disables transition. See Hover-LICENSE.txt for personal/open-source and commercial terms.
- Dracula: https://github.com/dracula/dracula-theme — palette adapted to the existing dark-mode toggle, using #282a36 background, #44475a subtle surfaces, #f8f8f2 text and #bd93f9 focus colour. This is a palette adaptation, not an editor plugin. Intermediate card/muted/border colours are HealthScout additions.
- uiGradients: https://github.com/ghosh/uiGradients — Bloody Mary (#FF512F to #DD2476) from gradients.json, darkened with an overlay for readable header text. Included once. Not the entire uiGradients website.
- shadcn/ui: https://github.com/shadcn-ui/ui — native CSS adaptation of Alert spacing/border/radius from apps/v4/registry/new-york-v4/ui/alert.tsx. No React runtime, CLI or component package installed. Existing feedback roles, content and semantic colours retained. Full interactive shadcn components would require a separate React integration.

Source files retrieved 2026-10-28. MIT licences for Dracula, uiGradients and shadcn are preserved alongside Hover's licence in frontend/static/css/vendor. All runtime assets are local; no extra network request, tracking or patient data integration was added. GSAP continues to animate cards; Animate.css continues to fade feedback.

Remove the two new links from both base templates and the hvr-shadow class from auth_layout.html to revert the integration. Original templates are backed up in the local Codex work/ui-libraries/backup folder.

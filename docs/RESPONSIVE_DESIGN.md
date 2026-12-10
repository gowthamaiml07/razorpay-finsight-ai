# Responsive design

## Target widths

The application is designed for 1920px, 1440px, 1280px, 768px and 390px viewports.

## Shell behavior

- 1440px and wider: expanded sidebar, global search, status indicators, account menu and assistant panel.
- 1280px: sidebar remains expanded; dense header labels collapse selectively.
- 1024px: status labels collapse to icons while controls remain operable.
- 768px to 1023px: sidebar becomes a sheet; page grids reduce to one or two columns.
- 390px: one-column content, horizontally scrollable wide tables, mobile navigation sheet and visible backend/stream state.

## Layout rules

- Content is centered with a maximum width of 1760px.
- Content padding is 16px on small screens and 24px on large screens.
- Card gaps are 16px; major section spacing is 24px.
- The shell uses one vertical scroll container to avoid double scrollbars.
- Wide data tables remain horizontally scrollable instead of clipping text.
- Recharts containers use `ResponsiveContainer` and fixed-height wrappers.

## Verification

Playwright checks every viewport for `document.documentElement.scrollWidth <= window.innerWidth + 1`, visible navigation controls and no page errors. Screenshots are captured in `storage/` at 1440x900 and 390x844. Pixel-level visual review still requires a human because browser automation cannot inspect rendered image meaning.

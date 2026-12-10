# Accessibility report

## Implemented

- Semantic landmarks: header, main and navigation regions are present in the shared shell.
- Accessible names: icon-only buttons, form fields, selects, search controls and pagination buttons expose names.
- `aria-current="page"` marks the active navigation link.
- Dialogs and sheets provide titles and descriptions.
- Toast styling uses semantic tokens and remains non-blocking.
- Status dots are decorative with `aria-hidden="true"`; text labels carry meaning.
- Loading tables use `role="status"` and `aria-live="polite"`.
- Global search is operable from the keyboard with Ctrl/Cmd+K, arrow keys, Enter and Escape.
- Focus-visible outlines are globally defined using the primary ring token.
- `prefers-reduced-motion` removes animation and transition durations.
- Color pairings use the approved token palette with sufficient contrast for primary and secondary text.

## Remaining manual checks

- Confirm screen-reader announcement quality for live financial event notifications.
- Confirm chart tooltip readability with assistive technology.
- Confirm human review of desktop and mobile screenshots.

## Non-goals for Phase 06

Production authentication, full RAG interaction design and public deployment remain out of scope.

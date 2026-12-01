# UI checklist

Check each item on the built screen, not in the code. Mark pass, or list it as a gap with the reason.

## Capture matrix
| Cell | Viewport | Theme |
|---|---|---|
| Desktop light | 1440×900 | light |
| Desktop dark | 1440×900 | dark |
| Mobile light | 390×844 | light |
| Mobile dark | 390×844 | dark |

Use the project's breakpoints if it defines them. Capture full-page screenshots and name them `<screen>-<state>-<width>-<theme>.png`.

## States
- [ ] **Empty:** explains what goes here and offers the primary action.
- [ ] **Loading:** a skeleton or progress that keeps the layout stable; marked busy for assistive tech.
- [ ] **Error:** says what failed in plain words and offers a retry or next step.
- [ ] **Long content:** long names, many rows and large numbers wrap or truncate without breaking the layout.
- [ ] **No permission:** shows why the action is unavailable, where that state exists.
- [ ] **Success:** confirms the action without hiding the result.

## Keyboard and focus
- [ ] Every interactive element is reachable with Tab, in reading order.
- [ ] Focus is always visible.
- [ ] Enter and Space activate buttons; Escape closes dialogs and menus.
- [ ] Opening a dialog moves focus into it; closing it returns focus to the trigger.
- [ ] Menus, tabs, dialogs, listboxes and comboboxes follow the WAI-ARIA Authoring Practices pattern for that widget.

## Meaning
- [ ] Inputs have visible labels; icon-only buttons have an accessible name.
- [ ] Headings form an outline: one `h1`, no skipped levels.
- [ ] Text contrast is at least 4.5:1 (3:1 for large text and UI boundaries), in both themes.
- [ ] Colour is never the only signal; errors and states also use text or an icon.
- [ ] Images that carry meaning have alt text; decorative ones have empty alt.
- [ ] Motion respects `prefers-reduced-motion`.

## Layout and finish
- [ ] Nothing overflows horizontally at the mobile width.
- [ ] Touch targets are at least 44×44 CSS pixels on mobile.
- [ ] Spacing, radius, type and colour come from the design system's tokens, not one-off values.
- [ ] The console shows no errors or warnings from this screen.

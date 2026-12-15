# Diana reader themes

Use **Appearance** to preview a preset, change colors and typography, and apply it across papers opened in this browser's copy of the reader. Cancel or Escape restores the previous look. Reset previews Morning Mist. The reader saves preferences locally when browser storage is available. Browser storage may be separate for each offline HTML file.

To share a look, use **Export theme** and **Import theme**. No paper text, scientific data or personal layout is stored in a theme. A theme can also be edited directly or with Codex. Copy one of the JSON files in this folder, give it a short name, edit its values and import it. No rebuild is needed.

| Field | Values |
| --- | --- |
| `format`, `version` | Keep `"diana.theme"` and `1` |
| `name` | 1–60 characters |
| `mode` | `light` or `dark` for native controls and the editor |
| `typeface` | `serif`, `sans` or `book` |
| `textSize` | 17–26 px for statements. Details scale with them. |
| `spacing` | 85–125 percent of standard card spacing |
| `radius`, `shadow` | Corner radius 0–24 px, shadow opacity 0–40 percent |
| `colors` | Preserve every key and supply a six-digit hex color such as `#19394b`. |

Numeric fields take integers. Files must be valid JSON at most 64 KB. The numbered block colors distinguish groups. Link colors identify relationship types, with `edge-neutral` for combined meanings. Aim for 4.5 to 1 contrast for text on its background. Check labels on all four block colors as well as the card surface. Selecting a theme can adjust card positions to fit a new typeface, text size or spacing. The paper's scientific operators, relationship types and rank do not change.

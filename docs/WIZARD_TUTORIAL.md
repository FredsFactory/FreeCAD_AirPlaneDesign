# Wing wizard tutorial / Tutoriel : l'assistant d'aile

Build a wing in one dialog, then refine it with the wing editor and the structure panel.
*Construire une aile dans une seule boîte de dialogue, puis l'affiner avec l'éditeur d'aile et le panneau de structure.*

## 1. Open the wizard / Ouvrir l'assistant

Select the plane in the tree, then **Airplane Design → Wing Wizard**. The dialog starts from the settings of the last wing you created (name, profile, table, elliptical tab); the first time it starts from an example.

## 2. The Wing tab: one row per panel / L'onglet Wing

![Wing tab](images/wizard-wing-tab.png)

| Column | Meaning |
|---|---|
| Span | length of the panel along the span (mm) |
| Root chord | chord at the root of the panel; only the first panel's is yours to set, the next ones start at the tip chord of the previous panel (the junction rib is shared) |
| Tip chord | chord at the tip (mm) |
| Sweep | shift of the tip nose towards the rear (mm) |
| Dihedral | height gained over the span (mm) |
| Twist | twist at the tip, absolute, degrees (negative = nose down) |
| Ribs | ribs between the root rib and the tip rib of the panel |
| Cavity wall | wall of a hollow panel (mm); empty = solid (NACA profile with enough points) |

The planform and the read-out (half span, area, aspect ratio, number of panels and ribs) update as you type. **+** adds a panel at the tip, **-** removes the selected one, **Fill with an example** restores the demo wing.

### Copy and paste the table / Copier et coller la table

**Copy table** puts the table on the clipboard as tab separated text with a header line, so a spreadsheet can paste it. **Paste table** replaces the table with the text of the clipboard: one panel per line, columns separated by tabs, semicolons or spaces, a decimal comma accepted, a header line optional, missing columns left empty. A line that is not made of numbers is refused with its line number and nothing changes. A typical use: design the panels in a spreadsheet, paste them here.

## 3. The Elliptical wing tab / L'onglet elliptique

![Elliptical tab](images/wizard-elliptical-tab.png)

Give the root chord `c0`, the semi-span `b`, the shape (both edges elliptic, trailing edge only, leading edge only), the number of panels and how they are split (equal spans, or finer towards the tip), the ribs per panel, the dihedral and the twist. The chord follows `c(y) = c0·√(1 − (y/b)²)`; the tip is kept at 1 % of `c0` (1 mm at least). **Use as a table** copies the stations into the Wing tab, with straight edges between them, to edit them by hand.

## 4. Create / Créer

**Create** builds the wing from the tab that is shown and remembers the settings for the next time. A wrong table is refused with a message and the dialog stays open. Then:

* double click the wing for the wing editor (profile, planform, ribs per panel, structure): see [STRUCTURE_TUTORIAL.md](STRUCTURE_TUTORIAL.md);
* double click a rib for the rib editor.

# Lightening and ailerons tutorial / Tutoriel : allègements et ailerons

Take material out of the ribs and of the web of a comb, then cut an aileron out of the wing.
*Enlever de la matière aux nervures et à l'âme d'un peigne, puis découper un aileron dans l'aile.*

![Lightened wing / Aile allégée](images/lightened-wing.png)

The finished wing is `examples/LightenedWing.FCStd`; `examples/lightened-wing.py` builds it again.
*L'aile terminée est `examples/LightenedWing.FCStd` ; `examples/lightened-wing.py` la reconstruit.*

## 1. The wing / L'aile

Make a half wing with the wizard: one panel of 600 mm, chords 220 and 160 mm, 6 intermediate ribs, profile NACA 2412. In the **Wing panel**,
open the **Structure** tab. The elements are added with the toolbar above the list (the name of each picture is in its tooltip).
*Créez une demi-aile avec l'assistant : un tronçon de 600 mm, cordes 220 et 160 mm, 6 nervures intermédiaires, profil NACA 2412. Dans le
**panneau Aile**, ouvrez l'onglet **Structure**. Les éléments s'ajoutent par la barre d'outils au-dessus de la liste (le nom de chaque
image est dans son infobulle).*

Add two strip spars at 30 % of the chord, one flush with the **top** surface and one with the **bottom** (*Height in the profile*), the
**wing key**, and a **comb** at 55 % in *chord* orientation.
*Ajoutez deux longerons plats à 30 % de la corde, l'un affleurant l'**extrados**, l'autre l'**intrados** (*Hauteur dans le profil*), la
**clef d'aile**, et un **peigne** à 55 % en orientation *corde*.*

## 2. Lighten the web of the comb / Alléger l'âme du peigne

Select the comb and set **Lightening holes in the web (shape)** to *profile*: one hole in each bay between two ribs, following the outline
of the web. **Material left around a hole** is 3 mm. The line under the fields says how much of the web is left.
*Sélectionnez le peigne et choisissez **Évidements de l'âme (forme)** = *profil* : un évidement dans chaque travée entre deux nervures, qui
suit le contour de l'âme. La **matière restante autour d'un évidement** est de 3 mm. La ligne sous les champs donne la matière qui reste
dans l'âme.*

| Shape / Forme | Result / Résultat |
|---|---|
| *profile / profil* | follows the outline, rounded corners / suit le contour, coins arrondis |
| *circle / cercle*, *oblong / fente* | round holes or slots / trous ronds ou fentes |
| *rounded, rectangle* | rectangles, with or without rounded corners / rectangles, à coins arrondis ou non |

## 3. Lighten the ribs / Alléger les nervures

Add **Lightening** three times, one for each part of the chord that is free, each with **1** hole:
*Ajoutez trois fois **Allègement**, un par partie libre de la corde, chacun avec **1** évidement :*

| First hole starts at / Début | Last hole ends at / Fin | Where / Où |
|---|---|---|
| 6 % | 27 % | ahead of the spars / devant les longerons |
| 34 % | 52 % | between the spars and the comb / entre les longerons et le peigne |
| 59 % | 73 % | behind the comb, ahead of the aileron / derrière le peigne, devant l'aileron |

Keep the shape *profile* and leave 3 mm around each hole. The holes never cut into the spars, the combs or the key: a hole that would is
reduced, or left out, and the panel says so. One lightening with several holes also works (**Holes in a rib**); several lightenings let you
choose exactly where the material stays.
*Gardez la forme *profil* et laissez 3 mm autour de chaque évidement. Les évidements n'entament jamais les longerons, les peignes ni la
clef : celui qui le ferait est réduit, ou omis, et le panneau le dit. Un seul allègement à plusieurs évidements (**Évidements par
nervure**) convient aussi ; plusieurs allègements permettent de choisir exactement où reste la matière.*

The order of the list counts: a lightening keeps its margin to what comes before it (**move up** and **move down**).
*L'ordre de la liste compte : un allègement garde sa marge par rapport à ce qui le précède (**monter** et **descendre**).*

## 4. The aileron / L'aileron

Press **Aileron**, then set its span from 330 to 570 mm and its hinge at 75 % of the chord, the gap staying at 1 mm. The ribs and the skin
are cut, ribs close both ends, and the moving part is a separate body. The holes of the ribs keep their margin to the cut.
*Appuyez sur **Aileron**, puis réglez son envergure de 330 à 570 mm et sa charnière à 75 % de la corde, le jeu restant à 1 mm. Les nervures
et la peau sont coupées, des nervures ferment les deux extrémités, et la partie mobile est un corps à part. Les évidements des nervures
gardent leur marge à la coupe.*

## 5. From a script / Par un script

The same wing, through the automation facade (`airplanedesign/automation.py`); the whole script is `examples/lightened-wing.py`.
*La même aile par la façade d'automatisation ; le script complet est `examples/lightened-wing.py`.*

```python
from airplanedesign import automation as A

A.add_lightening(wing, {"chord_from": 34, "chord_to": 52, "count": 1, "min_material": 3})
A.set_structure(wing, comb, {"HoleShape": "profile", "MinMaterial": 3.0})
A.add_control_surface(wing, "aileron", {"y_start": 330, "y_end": 570, "start_chord": 75})
```

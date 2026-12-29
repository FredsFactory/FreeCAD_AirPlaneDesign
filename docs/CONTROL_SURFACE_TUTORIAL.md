# Control surfaces tutorial: a rudder that goes beyond the fin / Tutoriel des gouvernes : une direction qui dépasse la dérive

On many aircraft the fin is a fixed part and a moving part, and the moving part goes on **below** the fin, or carries a balance horn
**above** it.
*Sur beaucoup d'avions la dérive a une partie fixe et une partie mobile, et la partie mobile continue **sous** la dérive, ou porte une
corne de compensation **au-dessus**.*

![The rudder of the plan goes below the fin / La direction du plan descend sous la dérive](images/rudder-below-fin.png)

The same help is in FreeCAD: select the element, then press **?** in its box, left of the delete cross. Each type of element has its own help.
*La même aide est dans FreeCAD : sélectionnez l'élément, puis appuyez sur **?** dans son cadre, à gauche de la croix de suppression. Chaque type d'élément a son aide.*

## 1. The rudder / La direction

Select the fin, open the **Wing panel**, tab **Structure**, and press **Rudder**. Select the rudder in the list and set
**Chord position at the start** and **at the end** to 65 (the hinge of this example).
*Sélectionnez la dérive, ouvrez le **panneau Aile**, onglet **Structure**, et appuyez sur **Direction**. Sélectionnez la direction dans la
liste et mettez **Position en corde au début** et **à la fin** à 65 (la charnière de cet exemple).*

## 2. The part below the fin / La partie sous la dérive

In **Outline below the root**, type and press Enter:
*Dans **Contour sous l'emplanture**, saisissez puis validez par Entrée :*

```
40 0 78; 90 0 68; 122 0 30
```

Each group is a **station**: *distance front rear*, in mm.
*Chaque groupe est une **station** : *distance avant arrière*, en mm.*

| | Meaning | Signification |
|---|---|---|
| distance | how far below the root (or above the tip) | distance sous l'emplanture (ou au-dessus du saumon) |
| front | where the part starts, from the hinge line; 0 = on the hinge, negative = ahead of it | début de la partie depuis la charnière ; 0 = sur la charnière, négatif = en avant |
| rear | where it ends, from the hinge line | fin de la partie depuis la charnière |

The rudder now starts at the root of the fin (the field *Starts at* follows), goes through it without a gap, and the root rib of the fin
stops at the hinge. A rib is placed at the stations, and the DXF files include them.
*La direction commence alors à l'emplanture de la dérive (le champ *Début* suit), la traverse sans jeu, et la nervure d'emplanture de la
dérive s'arrête à la charnière. Une nervure est placée aux stations, et les fichiers DXF les contiennent.*

## 3. Reading the values off the plan / Relever les valeurs sur le plan

On the side view of your plan, measure with FreeCAD's **Measure** tool, at two or three heights below the root of the fin: how far below
the root, and how far behind the hinge line the drawing ends. The front stays 0.
*Sur la vue de côté du plan, mesurez avec l'outil **Mesure** de FreeCAD, à deux ou trois hauteurs sous l'emplanture de la dérive : la
distance sous l'emplanture, et la distance entre la charnière et le bord du dessin. L'avant reste à 0.*

## 4. A balance horn / Une corne de compensation

In **Outline above the tip**, a negative front reaches ahead of the hinge, over the tip of the fin:
*Dans **Contour au-dessus du saumon**, un avant négatif passe devant la charnière, au-dessus du saumon de la dérive :*

```
10 -20 30; 18 -12 20
```

## 5. Good to know / À savoir

* The distances grow from the end of the surface, and the rear is behind the front and behind the hinge; otherwise the value is refused.
  *Les distances croissent depuis le bout de la surface, et l'arrière est derrière l'avant et derrière la charnière ; sinon la valeur est refusée.*
* Empty the field to remove the part. / *Videz le champ pour retirer la partie.*
* The wing quantities do not count what is beyond the fin. / *Les grandeurs de l'aile ne comptent pas ce qui dépasse.*
* The aircraft wizard and the reading of the plans do not give these outlines yet. / *L'assistant et le relevé sur plan ne les donnent pas encore.*

## 6. From a script / Par un script

```python
from airplanedesign import automation as A

A.add_control_surface(fin, "rudder", {"start_chord": 65, "below": [[40, 0, 78], [90, 0, 68], [122, 0, 30]]})
```

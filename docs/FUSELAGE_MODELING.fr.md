# Modélisation du fuselage

Ce document explique comment l'atelier construit l'enveloppe d'un fuselage, et pourquoi. [English version](FUSELAGE_MODELING.md).

## 1. Ce que vous décrivez : des stations

Un fuselage est une suite de **stations** du nez à la queue. Chacune donne :

| Valeur | Sens |
|---|---|
| `x` | position depuis le nez, le long de l'axe (mm) |
| `width`, `height` | largeur et hauteur de la section (mm) ; 0 et 0 font un point, au nez ou à la queue |
| `z` | hauteur du centre de la section (mm) |
| `shape` | `round`, `ellipse`, `rectangle` (coins arrondis, `corner_radius`) ou `outline` (contour `.dat`) |

Un **tronçon** va d'une station à la suivante. La forme est symétrique gauche-droite. Le repère du fuselage a son origine au nez, X vers la queue, Y
en envergure, Z vers le haut.

## 2. De la station à la section

Chaque station devient un contour fermé dans un plan perpendiculaire à l'axe. Tous les contours tournent dans le même sens et commencent sur le flanc
droit, pour que l'enveloppe ne vrille pas. L'ellipse et le contour libre sont une seule courbe périodique ; le rectangle arrondi est fait de droites et
d'arcs, remplacés par une seule courbe quand le fuselage mélange des sections qui n'ont pas le même nombre d'arêtes.

## 3. La forme lisse : des courbes, puis des bandes

### 3.1 Les courbes

La largeur, la hauteur, la hauteur du centre et l'arrondi suivent chacun une courbe en fonction de `x` : une cubique par tronçon (interpolation de
Hermite monotone, méthode de Fritsch-Carlson). Ses propriétés :

- elle passe **exactement** par chaque station ;
- elle **ne déborde jamais** : entre deux stations, chaque valeur reste entre celles des deux stations, même quand elles sont très rapprochées ;
- elle est plate là où la valeur change de sens (maximum de largeur, par exemple) ;
- la pente est continue d'un tronçon au suivant.

La pente à une station intérieure est la moyenne harmonique pondérée des pentes des deux tronçons voisins (0 si elles sont de signes opposés) ; aux
deux bouts, elle vient des deux premiers tronçons, limitée pour ne pas déborder. Code : `betweenStations` et `tangents` dans
`airplanedesign/core/fuselage.py`.

### 3.2 Les sections intermédiaires

Chaque tronçon est divisé en **4** ; les trois sections ajoutées prennent leurs dimensions sur les courbes. Quand les deux stations d'un tronçon n'ont
pas la même sorte de section (ellipse puis rectangle, par exemple), les deux contours sont dessinés à la taille voulue, puis chaque point de la section
intermédiaire est pris entre les deux, dans la proportion de sa position : la forme passe progressivement de l'une à l'autre.

### 3.3 Les bandes

Les sections sont reliées **en lignes droites** (surface réglée) et fermées en un seul solide. Avec 4 bandes par tronçon, l'écart à une surface courbe
est très faible.

## 4. Pourquoi pas une seule surface courbe

La version précédente tendait **une seule surface spline** du nez à la queue. Les sections coupées dedans étaient justes, mais les découpes booléennes
d'OpenCascade échouaient dessus **sans le signaler** : sur un avion à 14 stations, le logement de l'aile n'était pas découpé, celui de la dérive
presque pas, la face du fuselage n'était dessinée qu'à moitié, et la forme restait déclarée « valide ». Les autres degrés de lissage, des sections
rééchantillonnées et une surface unique de degré 1 échouaient de même. Les bandes droites se découpent correctement.

La surface spline entre des stations rapprochées débordait aussi (126 mm de large au lieu d'environ 108 près du nez sur ce même avion).

## 5. Ce qui est fait avec l'enveloppe

1. **Cône d'hélice** : la partie avant, sur la longueur `SpinnerLength`, est retirée et devient un objet à part, au nez arrondi.
2. **Logements** : le volume pris par l'aile, le stabilisateur et la dérive (leur profil d'emplanture, prolongé) est retiré.
3. **Couples et lisses** : ils sont tirés de l'enveloppe entière, coupée à leur position, puis évidés, encochés et ajustés aux logements.

La longueur, le volume et la surface mouillée sont ceux du fuselage entier, sans les logements ni le cône.

## 6. Le contrôle des logements

Comme OpenCascade peut échouer en silence, chaque découpe de logement est vérifiée :

- chaque face du résultat doit pouvoir être **dessinée en entier** (au moins 90 % de son aire) ;
- des **points témoins**, choisis à la fois dans le fuselage (d'après les stations) et dans le logement, ne doivent plus être dans la matière (test sur
  le maillage, trois rayons).

En cas d'échec, la modification est **refusée** avec le nom de la surface : déplacez une station, ou cochez *Lignes droites entre les stations*. C'est
un contrôle par échantillons : il détecte une découpe manquée, il ne prouve pas que chaque détail est juste. Il porte sur l'enveloppe, pas sur les
couples ni sur les lisses.

## 7. Choisir la forme

| Réglage | Forme | Usage |
|---|---|---|
| *Lignes droites entre les stations* décoché (défaut) | courbes des § 3, en bandes | aspect lisse |
| coché (`Ruled`) | droit d'une station à l'autre | construction à facettes, ou quand une découpe est refusée |

Pour agir sur la forme : **ajoutez ou déplacez des stations**, là où le contour change de direction.

## 8. Limites

- Les bandes montrent une arête à chaque section : en **gris clair** pour les sections calculées, en trait foncé pour vos stations et les découpes.
- Le volume affiché est calculé sur le maillage : celui d'OpenCascade peut être faux de quelques pour cent quand le fuselage mélange des formes de section.
- La forme est lisse à l'œil, pas continue en courbure : ce n'est pas une surface de carénage pour un moule de précision.
- Un fuselage lisse enregistré avant ce changement prend la nouvelle forme à son prochain recalcul ; elle passe par les mêmes stations.

## Pour les développeurs

Le code est dans `airplanedesign/modules/airPlaneFuselage/fuselageObject.py` : `smoothSections`, `buildShape`, `seatFault`. Les constantes
`SECTIONS_PER_BAY` (4) et `SMOOTH_BY_SECTIONS` sont internes ; `SMOOTH_BY_SECTIONS = False` rend l'ancienne surface spline, utilisable seulement
sans logements (le contrôle du § 6 refuse alors les découpes manquées).

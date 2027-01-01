# Créer un avion complet avec Claude : squelette de prompt

[English version](AIRCRAFT_PROMPT.md)

Ce document donne les éléments à décrire et un prompt à copier pour faire construire un avion par Claude avec l'atelier. Il suit l'état de l'atelier : ce qui n'est pas encore fait est signalé, avec son étape de la [feuille de route](ROADMAP.md).

**Il faut :** FreeCAD avec l'atelier AirPlaneDesign, et soit un serveur MCP FreeCAD connecté à Claude (Claude agit dans le FreeCAD ouvert), soit Claude Code avec `freecadcmd` (Claude écrit un script, sans interface). Dans les deux cas Claude passe par `airplanedesign/automation.py`.

## Les éléments à décrire

Ce qui n'est pas donné prend une valeur par défaut ou fait l'objet d'une question.

| # | Élément | À préciser | Par défaut |
|---|---|---|---|
| 1 | **Projet** | nom, description, dossier et nom du fichier | `Aircraft`, non enregistré |
| 2 | **Type d'avion et usage** | entraîneur, voltige, planeur, maquette ; motorisation. Sert à Claude pour proposer des valeurs, l'atelier n'en déduit rien | — |
| 3 | **Dimensions générales** | envergure (100 à 20 000 mm), longueur, ou échelle et cotes de l'avion réel ; masse visée (g) | envergure 1600 mm |
| 4 | **Plan trois vues** | chemin de l'image, cotes connues (envergure, longueur) | proportions de l'envergure |
| 5 | **Aile** | tronçons : envergure, cordes, flèche (mm), dièdre (mm, montée du saumon), vrillage (°), nervures intermédiaires ; profil ; forme (droite ou elliptique) ; incidence | allongement 7, `NACA 2412` |
| 6 | **Empennage** | classique (stabilisateur et dérive) ou en V (angle) ; tronçons et profils ; position du nez et des emplantures | classique, `NACA 0009` |
| 7 | **Parties mobiles** | ailerons, volets, profondeur, direction, ou monobloc ; étendue en envergure, charnière (% de la corde), jeu, débords de la direction | aucune |
| 8 | **Structure de l'aile et de l'empennage** | longerons (plat ou tube), clé d'aile, peignes, allègements, épaisseur des nervures | aucune |
| 9 | **Fuselage** | contours ou stations (largeur, hauteur, hauteur de l'axe, forme de la section) ; aile haute, médiane ou basse ; logements; longueur du cône d'hélice (`spinner`, 0 = aucun) | simple, aile basse, logements découpés |
| 10 | **Structure du fuselage** | couple moteur et couples (position, épaisseur), allègements, lisses (plates ou rondes, rigides ou souples, angle) | couple moteur 4 mm, couples 3 mm, deux lisses 5 × 5 mm |
| 11 | **Fabrication** | méthode par surface, largeur de coupe de l'outil, talons de chantier, dossier d'export | aucune |
| 12 | **Contrôles et livrables** | marge statique, charge alaire visée, CSV des grandeurs, DXF, captures | marge statique 10 % |

**Repère :** millimètres ; X du nez vers la queue, Y vers la droite de l'aile, Z vers le haut.

## Le squelette

Copiez, remplacez les `<...>` et supprimez les lignes inutiles.

```text
Construis un avion complet avec l'atelier FreeCAD AirPlaneDesign.

Règles de travail
- Utilise uniquement les fonctions de airplanedesign/automation.py ; lis leurs docstrings avant de les appeler.
- Vérifie "ok", "warnings" et "invalid" après chaque appel. Si une fonction refuse, donne-moi la raison ; ne contourne pas l'atelier.
- Si une donnée importante manque ou si deux données se contredisent, pose-moi la question. Signale toute valeur que tu as supposée.
- Procède par étapes (surfaces, parties mobiles, structure, fuselage, fabrication) et montre-moi une capture après chacune.
- N'écrase aucun fichier existant sans me le demander.
- Pour modifier un avion déjà construit, garde-le et fais une nouvelle version (build_aircraft avec new_version), sauf si je demande de l'écraser.

Projet
- Nom : <nom> ; description : <...>
- Enregistrer dans : <dossier/fichier.FCStd>
- Type et usage : <...>
- Envergure : <mm> ; longueur : <mm> ; masse visée : <g>
- Plan trois vues : <chemin de l'image> (cotes connues : <...>). Lis les formes sur l'image et donne-moi les valeurs relevées avant de construire.

Aile
- Profil : <NACA 2412 ou fichier .dat> ; incidence : <°> ; forme : <droite | elliptique>
- Tronçon 1 : envergure <mm>, corde emplanture <mm>, corde saumon <mm>, flèche <mm>, dièdre <mm>, vrillage <°>, nervures intermédiaires <n>
- Tronçon 2 : <...>

Empennage
- <classique | en V, angle °>
- Stabilisateur : <tronçons>, profil <...>
- Dérive : <tronçons>, profil <...>

Parties mobiles
- Ailerons : de <mm> à <mm>, charnière <%> , jeu <mm>
- Volets : <...>
- Profondeur : <... | monobloc> ; direction : <... | monobloc>, débord sous l'emplanture ou au-dessus du saumon <...>

Structure de l'aile et de l'empennage
- Longerons : <plat L x h | tube ø x paroi>, à <%> de la corde, de <mm> à <mm>
- Clé d'aile : ø <mm>, longueur <mm>
- Peignes : <...>
- Allègements : <forme, nombre, matière minimale>
- Épaisseur des nervures : <mm par tronçon>

Fuselage
- Forme : <contours relevés sur le plan | stations : x, largeur, hauteur, z, section>
- Aile : <haute | médiane | basse> ; logements : <oui | non>

Structure du fuselage
- Couple moteur à <mm> du nez, épaisseur <mm>
- Couples : <positions, ou nombre par segment>, épaisseur <mm>, allègement <aucun | ouverture | croisillons | trous | passage rectangulaire>
- Lisses : <plates L x e | rondes ø>, <rigides | souples>, angle <°>
- Couple moteur : percé, quatre vis <largeur> x <hauteur> mm, diamètre <mm>, trou central <diamètre> mm.
- Renforts à l'aile et à l'empennage : <doublure collée | couple plus épais | aucun> ; talons de montage (T inversé, construction traditionnelle) : <oui, largeur mm | non>.
- Couples à placer au bord d'attaque ou de fuite de l'aile : <lesquels | aucun>.
- Trappe (bêta, expérimentale) : de <x> à <x> mm, profondeur <mm>, ou aucune.
- Verrière (bêta, expérimentale) : ligne du dessus <points x, z sur le profil>, largeur <mm>, cadres sur les couples, ou aucune.

Fabrication
- Méthode : structure classique ; largeur de coupe <mm> ; talons de chantier : <oui | non>
- Dossier d'export : <...>

Contrôles et livrables
- Marge statique : <%> ; charge alaire visée : <g/dm²>
- Donne le tableau des grandeurs et le centre de gravité ; exporte le CSV et les DXF.
```

## Les fonctions utilisées

| Étape | Fonctions |
|---|---|
| Avion entier | `build_aircraft`, `aircraft_spec`, `describe_plane` |
| Surfaces | `create_wing`, `apply_planform`, `set_root_incidence`, `set_wing_role`, `set_wing_symmetry`, `wrap_wing_in_frame`, `set_frame_placement`, `check_wing`, `wing_quantities` |
| Repères de station (JSON) | `station_schedule`, `section_coords_mm`, `station_point`, `station_points` |
| Tronçons et nervures | `list_panels`, `set_panel`, `insert_panel`, `duplicate_panel`, `delete_panel`, `set_rib`, `set_rib_thickness`, `set_panel_rib_thickness` |
| Structure et parties mobiles | `list_structure`, `add_spar`, `add_key`, `add_comb`, `add_lightening`, `add_control_surface`, `add_all_moving`, `set_structure`, `duplicate_structure`, `move_structure`, `remove_structure` |
| Fuselage | `create_fuselage`, `set_fuselage`, `describe_fuselage`, `fuselage_from_outlines`, `propose_fuselage_outlines`, `assemble_aircraft`, `list_fuselage_segments`, `set_fuselage_segment`, `split_fuselage_segment`, `duplicate_fuselage_segment`, `delete_fuselage_segment` |
| Couples et lisses | `create_fuselage_structure`, `describe_fuselage_structure`, `add_fuselage_former`, `set_fuselage_former`, `delete_fuselage_former`, `set_fuselage_segment_formers`, `make_fuselage_segment_former` (un couple dans un tronçon ; demander avant de le refaire), `add_fuselage_stringer`, `set_fuselage_stringer`, `delete_fuselage_stringer`, `duplicate_fuselage_former`, `move_fuselage_former`, `reinforce_fuselage_formers`, `set_fuselage_building_tabs`, `set_fuselage_hatch`, `delete_fuselage_hatch`, `set_fuselage_canopy`, `delete_fuselage_canopy`, `move_fuselage_former_to_wing`, `regenerate_fuselage_formers` (supprime et refait les couples : à demander explicitement), `set_fuselage_manufacturing` |
| Fabrication | `set_manufacturing`, `make_building_tabs`, `remove_building_tabs`, `export_parts`, `export_fuselage_parts` |
| Grandeurs | `model_quantities`, `set_model_data`, `export_model_quantities` |

Les repères de station utilisent le repère de l'atelier : envergure sur Y, corde et flèche du quart de corde sur X, angles en degrés, et torsion interpolée linéairement de la torsion à l'emplanture à celle à l'extrémité (`TipTwist`). Les nombres non finis et les cordes non positives sont refusés en JSON.

## Pas encore possible

À ne pas demander dans le prompt, ou seulement pour information.

| Sujet | Étape |
|---|---|
| Profils planche (plaque plane) | 8.4.4 |
| Impression 3D, découpe fil chaud (fichiers) | 8.6.7, 8.6.8 |
| Trajectoires d'usinage et G-code (atelier CAM) | 8.6.10 |
| Polaires et analyse aérodynamique des profils (XFoil retiré, FlexFoil à venir) | 0.9.2 |
| Coque de fuselage, motorisation, train | non planifié |
| Ajouter et caler des images de plan par script (dans l'assistant, à la souris) | non planifié |

## Tenir ce document à jour

Une fonctionnalité de la feuille de route n'est terminée que lorsque ce document et sa version anglaise la décrivent : l'élément à préciser, sa ligne dans le squelette, sa fonction, et sa sortie de la liste « Pas encore possible ». `tests/test_aircraft_prompt.py` échoue quand une fonction de l'API n'est citée dans aucune des deux versions.

# Guide utilisateur d'Airplane Design

*English: [user guide](USER_GUIDE.md).*

Pour l'installation et un démarrage rapide, voir le [README](../README.md). Ce guide couvre tout l'atelier ; les tutoriels de l'[assistant d'aile](WIZARD_TUTORIAL.md), de la [structure de l'aile](STRUCTURE_TUTORIAL.md) et des [plans](PLANS_TUTORIAL.md) détaillent davantage (ils sont en anglais). Les noms des commandes et des boîtes de dialogue sont ceux de l'interface en français, avec le nom anglais entre parenthèses quand il peut aider.

## Sommaire

1. [Les commandes](#les-commandes)
2. [Une première aile en cinq étapes](#une-première-aile-en-cinq-étapes)
3. [Créer un avion](#créer-un-avion)
4. [L'assistant de création d'un aéronef](#lassistant-de-création-dun-aéronef)
5. [Créer une aile](#créer-une-aile)
6. [Modifier une aile](#modifier-une-aile)
7. [Grandeurs de l'aile](#grandeurs-de-laile)
8. [Déplacer et modeler une aile avec les poignées 3D](#déplacer-et-modeler-une-aile-avec-les-poignées-3d)
9. [Nervures et profils](#nervures-et-profils)
10. [Structure de l'aile](#structure-de-laile)
11. [Plans : les trois vues d'un modèle](#plans--les-trois-vues-dun-modèle)
12. [Ailes d'exemple](#ailes-dexemple)
13. [Nacelles](#nacelles)
14. [Vides de cavité](#vides-de-cavité)
15. [Langues](#langues)
16. [Documents faits avec une version plus ancienne](#documents-faits-avec-une-version-plus-ancienne)
17. [Recharger le code pendant le développement](#recharger-le-code-pendant-le-développement)

## Les commandes

Le menu **Air Plane Design** contient toutes les commandes, par groupes (le plan ; créer ; éditer ; outils d'aile) avec un sous-menu pour la nacelle et un pour la cavité. Les commandes qui ont une icône sont dans trois barres d'outils : **Aile** (le plan, l'aile, le tronçon, la nervure, l'assistant et les éditeurs), **Nacelle** et **Cavité**.

**Ce que fait une icône d'édition de la sélection.** *Éditer l'aile...* et *Structure de l'aile...* prennent l'aile de la sélection : l'aile elle-même, l'un de ses tronçons, nervures, croquis ou éléments de structure ; sans sélection, l'unique aile du document (grisées s'il y en a plusieurs). *Éditer la nervure...* prend la nervure sélectionnée. Une icône qui ne sait pas quoi éditer est grisée et son infobulle dit ce qu'il lui faut. Le double-clic sur une aile ou une nervure ouvre toujours son éditeur.

| Commande | Ce qu'elle fait |
|---|---|
| **Créer un avion** (*Create a Plane*) | Crée un avion (un groupe qui contient ses ailes, avec les dimensions du fuselage ; il n'est pas dessiné). |
| **Créer / ajouter une aile à l'avion** (*Create/Add a wing to plane*) | Crée une aile avec sa nervure d'emplanture et un premier tronçon, accrochée à l'avion sélectionné. |
| **Créer / ajouter un tronçon d'aile** (*Create/Add a wing panel*) | Ajoute un tronçon en bout de l'aile sélectionnée. |
| **Créer une nervure** (*Create a Rib*) | Crée une nervure seule à partir d'un fichier `.dat` ou d'un code NACA. |
| **Assistant d'aile** (*Wing wizard*) | Crée toute une aile à partir d'une table de tronçons, avec un aperçu. |
| **Afficher/masquer le panneau d'aile** (*Show/hide the wing panel*) | Affiche ou masque un panneau ancrable à côté de l'arbre et de la vue 3D (un double-clic sur une aile l'ouvre aussi) : les tronçons de l'aile sélectionnée à gauche, celui qui est sélectionné à droite. Modifiez sa **corde à l'emplanture** (premier tronçon seulement), **corde en bout**, **envergure**, **flèche**, **dièdre**, **vrillage**, **nervures intermédiaires**, **épaisseur des nervures** et **profil NACA** ; cochez *Appliquer à toute l'aile* pour donner la valeur à chaque tronçon ; *Insérer*, *Dupliquer*, *Supprimer* un tronçon. Une envergure, une flèche ou un dièdre déplace le bout et les tronçons suivants suivent ; une corde en bout ne déplace que le raccord. Un geste (une flèche maintenue, une valeur saisie) est **un pas d'annulation** ; un nombre que vous tapez est prévisualisé sur l'aile dès que vous faites une pause (environ une demi-seconde) sur une valeur valide, Entrée le confirme, Échap l'annule. Les ailes à forme en plan elliptique se règlent avec *Forme en plan*. Le panneau a trois onglets : **Tronçon** (ces valeurs), **Nervures** (les nervures du tronçon sélectionné avec une miniature de chaque profil, et l'éditeur de nervure : *Appliquer à* cette nervure, son tronçon ou toute l'aile ; un double-clic sur une nervure l'ouvre) et **Structure** (les longerons, la clef d'aile et les peignes qui longent le tronçon sélectionné, avec l'aperçu des découpes dans ses nervures racine et de bout ; décochez *Seulement le tronçon sélectionné* pour toute l'aile). |
| **Éditer l'aile...** (*Edit the wing...*) | Ouvre l'éditeur d'aile sur l'aile de la sélection (règle ci-dessus). |
| **Éditer la nervure...** (*Edit the rib...*) | Ouvre l'éditeur de la nervure sélectionnée. |
| **Créer une nacelle** (menu *Air Plane Design > Nacelle* ; aussi dans la barre d'outils *Nacelle*), **Créer un vide de cavité** | Voir [Nacelles](#nacelles) et [Vides de cavité](#vides-de-cavité). |
| *Convertir l'aile en croquis uniques* | Met à jour une aile faite avec une version plus ancienne. |
| *Insérer un tronçon (couper le tronçon sélectionné en deux)* | Coupe le tronçon sélectionné en deux, avec une nervure de plus à la coupure. |
| *Nervures par section...* | Fixe le nombre de nervures des tronçons sélectionnés (ou de chaque tronçon de l'aile sélectionnée). |
| *Forme en plan...* | Donne à l'aile sélectionnée des bords d'attaque et de fuite droits ou elliptiques. |
| *Nouvelle aile elliptique* | Crée une aile de forme en plan elliptique. |
| *Reconstruire le chemin et les bords de l'aile* | Vérifie les croquis de l'aile et reconstruit ce qui a été supprimé ou ne correspond pas. |
| *Mettre l'aile dans son propre repère* | Met l'aile sélectionnée et tout ce qui lui appartient (nervures, tronçons, structure, cavité) dans un conteneur à elle, pour déplacer et tourner la surface d'un bloc (déplacer ce conteneur : son *Placement*). Rien ne bouge au moment de l'opération, et *Annuler* la défait. Une aile qui partage des objets avec une autre, ou une ancienne aile dont les tronçons n'ont pas de nervures, est refusée avec la raison. |
| *Structure de l'aile...* | Ouvre les longerons, la clé d'aile et les peignes de l'aile sélectionnée. |
| *Reload AirPlaneDesign code* | Pour le développement, voir la fin de ce guide. |

## Une première aile en cinq étapes

1. Créez un document et choisissez l'atelier **Air Plane Design**.
2. **Créer un avion**, puis sélectionnez-le dans l'arbre.
3. Ouvrez l'**Assistant d'aile**, appuyez sur **Remplir avec un exemple** si vous le souhaitez, puis sur **Créer**. **Depuis l'aile sélectionnée** remplit le tableau, et la case *Profil* (le code NACA ou le chemin du `.dat`), d'après l'aile sélectionnée dans l'arbre, pour en faire une copie ou une variante (une aile dont les nervures ont des profils différents donne celui de la racine, avec un message), et la colonne *Paroi de cavité* d'après les cavités avec lesquelles l'aile a été faite.
4. **Double-cliquez sur l'aile** pour changer son profil, sa forme en plan et ses nervures, et pour ajouter de la structure.
5. **Double-cliquez sur une nervure** pour changer son profil ou lui donner une épaisseur.

![Une aile faite avec l'assistant](../freecad/AirPlaneDesign/resources/WingResult.png)

## Créer un avion

Utilisez **Créer un avion**. L'avion est un groupe de l'arbre du modèle : sélectionnez-le avant de créer une aile pour que l'aile y soit accrochée. Les dimensions de son fuselage sont des propriétés de l'avion (**Fuselage Length**, **Height**, **Width**), modifiables dans la vue des propriétés ; le fuselage lui-même n'est pas dessiné.

## L'assistant de création d'un aéronef

Pour faire construire l'avion par Claude à partir d'une description, voir le [squelette de prompt](AIRCRAFT_PROMPT.fr.md).

*Air Plane Design > Assistant de création d'un aéronef...* fabrique un avion entier en quatre pages (on peut revenir en arrière) :

1. **L'avion** : nom, description, **envergure cible**, profil de l'aile, du stabilisateur et de la dérive (un code NACA ou un fichier `.dat` ; les profils planche sont annoncés pour plus tard), et l'empennage : **classique** (stabilisateur et dérive) ou **en V** (une surface tournée de l'angle du V, 40 degrés par défaut). La même page propose les **parties mobiles** : ailerons et volets sur l'aile, et pour chaque surface de l'empennage *fixe*, sa gouverne (profondeur, direction) ou *monobloc* ; rien n'est demandé au départ. Une partie impossible à découper est signalée après la construction de l'aéronef.
2. **Les trois vues** (facultatif ; sans elles les surfaces prennent les proportions de l'envergure : une aile d'allongement 7, un stabilisateur de 35 % de l'envergure, une dérive de 14 %) : *a* découper la planche trois vues, *b* mettre les plans à l'échelle (cliquez les deux bouts d'aile : l'envergure cible est la longueur ; puis le nez et la queue sur le plan de dessus et sur le profil), *c* cliquer sur le profil le nez et le bord d'attaque d'emplanture de l'aile, du stabilisateur (ou de l'empennage en V) et de la dérive, *d, e, f* relever la forme de chaque surface (bord d'attaque et de fuite de chaque station). Chaque étape peut être refaite ; les plans vont dans l'arbre de l'avion, créé quand le premier plan arrive.
3. **Le fuselage** (coché par défaut) : l'aile **haute, médiane ou basse**, l'empennage posé dessus, les **logements** des surfaces découpés, et les **couples et lisses** d'une construction classique (chacun peut être écarté). *Relever les contours du fuselage...* suit la ligne du dessus et celle du dessous sur le profil, puis sur la vue de dessus l'**axe de l'avion** (côté nez, côté queue) et un côté, chaque ligne de la pointe du nez à la queue : l'autre côté en est le miroir, montré en bleu avec l'axe, et la largeur est mesurée depuis l'axe, même sur un plan penché ; *Lire le cône d'hélice sur le profil...* est à part : cliquez sa pointe et son arrière, la longueur remplit le champ, que vous pouvez encore modifier. *Prépositionner les points sur les plans...* demande le nez et la queue sur les deux plans, puis pose les points sur le dessin, à tirer (vérifiez la verrière et la queue). Sans rien de tout cela le fuselage est simple. Ce qui ne peut pas être fait est signalé après la construction de l'avion. Par script : la clé `fuselage` de `build_aircraft`.
4. **La génération** : un résumé dit ce qui vient des plans et ce qui vient des proportions ; *Générer l'avion* fait l'aile à l'origine et les surfaces d'empennage, **chacune dans un repère propre** (un conteneur qui porte sa position et sa direction : celui de l'aile est à l'origine, celui de la dérive pointe vers le haut, celui du V est incliné), les repères d'empennage aux points cliqués, en une étape d'annulation. Annuler retire l'avion que l'assistant a fait pour les plans.

**Un point faux ?** Cliquez-le dans la liste du panneau (coché) puis cliquez-le de nouveau sur le plan : le panneau attend ensuite : cliquez un autre point de la liste, ou **Poursuivre la séquence**. Une fois tous les points saisis, on peut aussi les **tirer** sur le plan ; pour une aile, un stabilisateur ou une dérive le contour est dessiné (bord d'attaque, bord de fuite, cordes, et la trajectoire de l'aile sur la vue de face) et suit. *Autre plan* passe d'un plan de l'étape à l'autre. Échap annule un déplacement. Les points sont seulement collectés ; quand tous sont saisis, **Valider** applique l'étape (l'échelle, les points principaux, la forme d'une surface), et une valeur refusée est affichée dans le panneau en gardant les points.

**Pendant que vous cliquez sur les plans** un petit panneau flotte en haut à droite de la fenêtre : il dit **quel point est en cours de saisie** (*Point 2 sur 8 : ...*), liste tous les points de l'étape avec les faits cochés, et a un bouton Annuler (Échap fait pareil). Le même panneau apparaît pour *Étalonner une image de plan* et pour la forme relevée avec l'assistant d'aile.

**Aide** : chaque page a un bouton **Aide** qui dit quoi faire (le guide des trois vues suit votre empennage : pas d'étape de dérive pour un V), et sous les boutons de la page 2 une ligne dit **quelle étape vient ensuite**. Le dialogue de découpe de la planche a son propre bouton Aide.

*Modifier l'avion...* (avion sélectionné) rouvre l'assistant sur un avion qu'il a fait, avec ce qu'il avait reçu : changez l'envergure, les profils, l'empennage ou une forme puis **Régénérer l'avion**. Une étape des plans relancée montre **les points que vous aviez cliqués** : reprenez les faux puis validez. À la fin vous choisissez : un **nouvel avion** (le premier est gardé, masqué, et le nouveau reçoit des copies des plans) ou **écraser** (l'aile et l'empennage sont remplacés, avec ce que vous y aviez ajouté ; les plans restent et restent calés). L'assistant est une fenêtre normale, pas une boîte modale : vous pouvez regarder le modèle pendant qu'il est ouvert.

## Créer une aile

Toute aile faite avec le menu ou la barre d'outils (*Créer une aile*, l'assistant d'aile, *Nouvelle aile elliptique*, l'assistant de création d'un aéronef) est mise dans un **repère propre** : un conteneur dans l'arbre qui porte la position et la direction de la surface. L'aile ne bouge pas (le repère est à l'origine, non tourné) ; sélectionnez le repère pour déplacer ou tourner toute la surface. Une aile faite avec une version plus ancienne n'en a pas : *Repère d'aile* en ajoute un.

### Avec l'assistant d'aile (recommandé)

Sélectionnez l'avion (ou rien), puis ouvrez l'**Assistant d'aile**. La boîte contient un nom, un profil (un code NACA comme `NACA 2412`, ou le chemin d'un fichier `.dat` ; le bouton **...** permet de le chercher) et deux onglets.

![Assistant d'aile, onglet Aile](images/fr/wizard-wing-tab.png)

**Onglet Aile** : une ligne par tronçon.

| Colonne | Signification |
|---|---|
| Envergure | longueur du tronçon le long de l'envergure (mm) |
| Corde emplant. | corde à l'emplanture du tronçon ; seule celle du premier tronçon est à fixer, les suivants partent de la corde en bout du tronçon précédent (ils partagent une nervure) |
| Corde en bout | corde en bout de tronçon (mm) |
| Flèche | décalage vers l'arrière du nez en bout (mm) |
| Dièdre | hauteur gagnée sur l'envergure (mm) |
| Vrillage | vrillage en bout, en degrés, absolu (négatif = nez vers le bas) |
| Nervures | nervures entre la nervure d'emplanture et la nervure de bout du tronçon |
| Paroi de la cavité | épaisseur de paroi d'un tronçon creux (mm) ; vide = tronçon plein |

La forme en plan et une ligne de lecture (demi-envergure, surface, allongement, tronçons et nervures) se mettent à jour pendant la saisie. **+** ajoute un tronçon en bout, **-** supprime le tronçon sélectionné, **Remplir avec un exemple** rétablit l'aile de démonstration. **Copier la table** et **Coller la table** échangent la table avec un tableur (texte séparé par des tabulations ; la virgule décimale est acceptée ; la ligne d'en-tête est facultative). L'assistant **se souvient des réglages de la dernière aile** (nom, profil, table, onglet elliptique).

![Assistant d'aile, onglet Aile elliptique](images/fr/wizard-elliptical-tab.png)

**Onglet Aile elliptique** : donnez la corde à l'emplanture, la demi-envergure, la forme (deux bords elliptiques, ou seulement le bord de fuite ou le bord d'attaque), le nombre de tronçons et leur découpe (envergures égales, ou plus fins vers le bout), les nervures par tronçon, le dièdre et le vrillage. **Utiliser comme table** copie les stations dans l'onglet Aile, avec des bords droits, pour les modifier à la main.

### Pas à pas

**Créer / ajouter une aile à l'avion** fait une aile avec sa nervure d'emplanture et un tronçon ; sélectionnez l'aile et utilisez **Créer / ajouter un tronçon d'aile** pour ajouter des tronçons en bout. **Nouvelle aile elliptique** fait de même avec une forme en plan elliptique. Une aile garde son bord d'attaque, son bord de fuite et son chemin dans **trois croquis uniques** (un segment par tronçon), que vous pouvez aussi modifier directement.

## Modifier une aile

**Double-cliquez sur une aile** dans l'arbre pour ouvrir l'éditeur d'aile. Il a quatre onglets ; **Appliquer** et **OK** effectuent les changements des onglets que vous avez touchés, une étape d'annulation chacun.

![Éditeur d'aile, onglet Profil](images/fr/wing-editor-profile.png)

- **Profil** : le profil (code NACA ou fichier `.dat`) et ses réglages principaux (options de spline), avec un dessin en direct ; il est donné à toutes les nervures de l'aile. **L'épaisseur des nervures n'en fait pas partie : elle se règle par tronçon**, dans l'onglet *Nervures* (une valeur par tronçon), ou depuis une nervure avec la portée *Toutes les nervures de son tronçon*.
- **Forme en plan** : *garder les bords actuels*, *droite*, ou *elliptique* (deux bords, bord de fuite seul, ou bord d'attaque seul). Les croquis des bords d'attaque et de fuite sont réécrits.

![Éditeur d'aile, onglet Forme en plan](images/fr/wing-editor-planform.png)

- **Nervures** : le nombre de nervures intermédiaires de chaque tronçon, ou le même nombre pour tous.

![Éditeur d'aile, onglet Nervures](images/fr/wing-editor-ribs.png)

- **Structure** : les longerons, la clé d'aile et les peignes de l'aile (voir [Structure de l'aile](#structure-de-laile)). Les changements de cet onglet s'appliquent immédiatement.

Les commandes du menu font les mêmes choses sur une sélection : **Forme en plan...**, **Nervures par section...**, **Insérer un tronçon**. Si un croquis de l'aile a été supprimé ou ne correspond plus aux tronçons, **Reconstruire le chemin et les bords de l'aile** le rétablit à partir des nervures.

**Le panneau d'aile** (*Afficher/masquer le panneau d'aile*, ou un double clic sur une aile) modifie l'aile tronçon par tronçon, en quatre onglets : *Grandeurs* (voir [Grandeurs de l'aile](#grandeurs-de-laile)), *Tronçon*, *Nervures* et *Structure*.

![Panneau d'aile, onglet Tronçon](images/fr/wing-panel-panel.png)
![Panneau d'aile, onglet Nervures](images/fr/wing-panel-ribs.png)
![Panneau d'aile, onglet Structure](images/fr/wing-panel-structure.png)

**Supprimer un tronçon.** Sélectionnez-le et supprimez-le. Un tronçon du milieu (ou le premier) est fusionné dans le suivant : le tronçon suivant couvre son envergure, l'aile garde sa longueur, la jonction disparaît. Supprimer le tronçon de bout raccourcit l'aile. Une aile à bords courbes (elliptique) refuse et dit pourquoi. La nervure racine de l'aile et les nervures racine et de bout d'un tronçon sont protégées : supprimez plutôt le tronçon, ou annulez. Dans l'arbre, une **boîte de confirmation** demande d'abord (un tronçon part avec ses nervures ; *Annuler* le rend) ; supprimer une nervure intermédiaire demande aussi, et les nervures racine et de bout d'un tronçon sont refusées avec un message.

## Grandeurs de l'aile

L'onglet **Grandeurs**, le premier du panneau Aile, mesure la surface de l'aile affichée :

* **toute l'aile :** envergure, surface, allongement, effilement (corde au saumon / corde à l'emplanture), corde moyenne, corde moyenne aérodynamique, sa distance à l'emplanture en envergure, et le recul de son bord d'attaque par rapport à celui d'emplanture ;
* **chaque tronçon :** son envergure (un côté), sa surface, sa part de la surface de l'aile et son effilement. Le tronçon sélectionné dans la liste est mis en évidence.

Les valeurs suivent chaque modification, et rien n'est écrit dans le document. La surface est celle vue de dessus : le dièdre ne la change pas, et les surfaces comptent les deux côtés d'une aile symétrique. Les cordes sont mesurées le long de la ligne de corde des nervures : une aile vrillée a donc une surface un peu supérieure à sa projection (+0,04 % à 3°, +0,45 % à 10°). Une ancienne aile sans nervure à son emplanture ne peut pas être mesurée : l'onglet dit pourquoi.

## Déplacer et modeler une aile avec les poignées 3D

Tant que le **panneau d'aile** montre une aile (commande *Afficher/masquer le panneau d'aile*), des billes sont posées au-dessus de l'aile dans la vue 3D. Faites-en glisser une avec le bouton gauche de la souris :

![Animation : une aile, sa structure, puis les poignées 3D utilisées dessus](images/wing-demo.gif)

| Bille | Où | Ce que fait un glissement |
|---|---|---|
| **orange** | le bord d'attaque, au bout de chaque tronçon | **selon Y** l'*envergure* du tronçon, **selon X** sa *flèche*, **selon Z** son *dièdre* |
| **cyan** | le bord de fuite, au bout de chaque tronçon | **selon Y** l'*envergure*, **selon X** la *corde en bout* (la corde de la nervure de jonction), **selon Z** le *dièdre* |
| **verte** | derrière le bord de fuite de la nervure de bout de chaque tronçon, sur sa ligne de corde | **le vrillage** au bout du tronçon : glissez-la **vers le haut ou vers le bas en vue de face ou de côté** (vers le haut = le bord de fuite monte, un vrillage négatif) |
| **violette** | à chaque bout de chaque longeron, de chaque peigne libre et de la clef d'aile, dans la section de la première et de la dernière nervure qu'il traverse | **la position sur la corde** à ce bout (un pourcentage de la corde locale) : glissez-la **selon X**, en vue de dessus ou de face. Un peigne fait contre un longeron suit le longeron : il n'a pas de bille ; la clef d'aile a un seul axe : les deux billes le déplacent |
| **cyan** (avant-dernière) | le bord de fuite de la nervure racine | **selon X** la *corde à l'emplanture* |
| **magenta** | le bord d'attaque de la nervure racine | **toute l'aile**, dans toutes les directions de la vue : cela change le placement du repère de l'aile (un `App::Part` créé au premier déplacement), par exemple pour placer l'aile contre un fuselage pas encore modélisé. Aucune nervure n'est modifiée |

- Un glissement se fait dans le **plan de la vue** : vue de dessus (**Haut**) on a X et Y, vue de face X et Z. Changez de vue pour la troisième direction. Maintenez **Maj** pour ne garder que l'axe principal du mouvement, **Alt** (Option) pour vous déplacer **selon la direction de la vue** au lieu de son plan (vers le haut de l'écran la bille vient vers vous) : cela donne la troisième direction sans changer de vue.
- Pendant le glissement, seules la bille et une **aile fantôme** (un contour en pointillés) bougent. L'aile est recalculée **une seule fois, au relâchement du bouton**, et tout le glissement est **une seule étape d'annulation** (*Ctrl+Z*). **Échap** pendant le glissement l'annule.
- Les valeurs du panneau d'aile suivent. Une valeur hors limites (une corde négative, par exemple) est refusée avec un message et rien ne change.
- **Ailes elliptiques** (bords d'attaque et de fuite courbes) : la forme de l'ellipse se change avec *Forme de l'aile*, donc les billes ne modifient que le **dièdre**, selon Z (utilisez une vue de côté ou de face : vue de dessus, une bille de bout ne fait rien) ; la bille de la corde à l'emplanture n'est pas dessinée. La bille magenta déplace toujours toute l'aile.
- Les billes ne font pas partie du document : l'atelier les dessine tant que le panneau d'aile est ouvert, et elles disparaissent à sa fermeture.

## Nervures et profils

### Créer une nervure

Utilisez **Créer une nervure** et choisissez un profil dans la boîte :

- **Importer un fichier** (*Import DAT File*) : choisissez un profil `.dat` dans la liste et réglez la corde.
- **Générateur NACA** (*NACA Generator*) : saisissez un numéro NACA à 4 ou 5 chiffres, le nombre de points et la corde. La boîte affiche un aperçu.

Un mauvais choix (sélection vide, dossier, code NACA faux, trop peu de points) est refusé par un message et rien n'est créé.

![Boîte de création de nervure](../freecad/AirPlaneDesign/resources/RIBSGUI1.png)

![Générateur NACA](../freecad/AirPlaneDesign/resources/RibGUI.png)

L'atelier fournit des profils dans [`wingribprofil`](../freecad/AirPlaneDesign/wingribprofil/), dont l'[Eppler 205](../freecad/AirPlaneDesign/wingribprofil/e205.dat) et l'[Eppler 207](../freecad/AirPlaneDesign/wingribprofil/e207.dat). Pour ajouter un profil à la liste, placez son fichier `.dat` dans ce dossier.

### Modifier une nervure

**Double-cliquez sur une nervure** pour ouvrir l'éditeur de nervure.

![Éditeur de nervure](images/fr/rib-editor.png)

- **Profil** : un code NACA (avec le nombre de points et un bord de fuite d'épaisseur finie en option) ou un fichier `.dat` (parcourir, ou rechercher parmi les profils fournis avec l'atelier).
- **Corde**, **Épaisseur** et **Côté de l'épaisseur** (`+Y`, `centered`, `-Y`) : une épaisseur transforme la nervure plate en plaque ; le côté dit où se place la plaque par rapport au plan de la nervure. L'épaisseur se règle **par tronçon, jamais pour toute l'aile** : avec la portée *Cette nervure* elle est propre à cette nervure (jusqu'à ce que son tronçon reconstruise ses nervures), avec *Toutes les nervures de son tronçon* elle devient l'*Épaisseur des nervures* du tronçon (ses nervures la gardent quand elles sont reconstruites ; la nervure de jonction partagée avec le tronçon précédent garde l'épaisseur du tronçon précédent), avec *Toute l'aile* les champs d'épaisseur sont désactivés. La corde d'une nervure générée par un tronçon est verrouillée : c'est l'aile qui la fixe.
- **Dessiner le contour en B-splines**, **Une spline par côté** : la façon de dessiner le contour.
- Le dessin montre la corde, la ligne de cambrure et l'épaisseur maximale ; la ligne en dessous donne l'épaisseur, la cambrure et leurs positions.
- **Appliquer à** : cette nervure, toutes les nervures de son tronçon, ou toute l'aile, en une seule étape d'annulation. Un réglage faux est refusé par un message et laisse la nervure comme elle était.
- **Profils différents à l'emplanture et au bout** : appliquez un autre profil à la *seule nervure de bout* (portée *cette nervure*, par exemple NACA 4412 sur une aile NACA 2412). Les nervures entre les deux prennent un profil mélangé entre les deux, en proportion de leur position, et la peau passe en douceur d'un profil à l'autre. Leur éditeur le dit : modifiez la nervure racine ou la nervure de bout, pas celles du milieu. Appliquez de nouveau le même profil aux deux bouts et les nervures du milieu retrouvent exactement ce profil.
- **Enregistrer en .dat...** écrit le profil affiché (NACA ou `.dat`) dans un fichier au format Selig : pour garder un profil NACA sous forme de fichier, le partager ou partir de lui. L'éditeur propose votre propre dossier de profils (`AirPlaneDesign/profiles` dans le dossier de données utilisateur de FreeCAD, que la mise à jour de l'atelier ne touche pas), et sa liste de recherche montre vos profils à côté de ceux de l'atelier.

Donnez une épaisseur aux nervures (par exemple 2 mm, tronçon par tronçon : l'onglet *Nervures* de l'éditeur d'aile a une valeur par tronçon) avant d'ajouter de la structure : les encoches n'ont de sens que dans une plaque.

## Structure de l'aile

Des longerons, une clé d'aile et des peignes découpent les nervures et ont chacun leur solide, prêt à être fabriqué. Ouvrez-les depuis l'onglet **Structure** de l'éditeur d'aile ou avec **Structure de l'aile...**.

![Le panneau de structure](images/fr/structure-editor.png)

- **Longerons** : un *plat* (rectangle) ou un *tube* (tige, ou creux avec une paroi). Choisissez sa place sur la corde, sa hauteur dans le profil (centré sur la ligne moyenne, libre, ou à fleur de l'extrados ou de l'intrados) et son **orientation** : *perpendiculaire* à la nervure d'emplanture (par défaut), *bord d'attaque* (parallèle à lui) ou *corde* (un pourcentage de la corde locale).
- **Clé d'aile** : une tige avec son fourreau depuis l'emplanture, droite ou inclinée comme le bord d'attaque ; elle fait un trou rond dans les nervures qu'elle traverse.
- **Peignes** : une âme mince perpendiculaire aux nervures, fendue à chaque nervure alors que les nervures sont encochées, pour qu'elles s'emboîtent. Un peigne peut se placer autour d'un longeron ou à côté (devant ou derrière), peut suivre le profil de l'intrados à l'extrados, peut ouvrir ses fentes en haut ou en bas, et peut être coupé en plusieurs parties assemblées par des dents.
- **Longerons, peignes et clefs avec une gouverne** : ils traversent ses nervures et les nervures ajoutées aux extrémités de la découpe. Un longeron ou un peigne entièrement derrière la charnière est interrompu aux deux jeux et sa partie centrale part avec la gouverne ; celui qui est à cheval sur la charnière reste entier, avec un avertissement dans la vue Rapport.
- **Fabrication** (onglet du panneau Aile) : choisissez pour chaque surface comment elle est fabriquée (structure classique, impression 3D, fil chaud), ses réglages et le dossier d'export (par défaut `<document>_parts` à côté du document). Ils sont enregistrés avec le document. Pour la structure classique, **Créer les talons de chantier** place des talons sous chaque nervure (2 à 20 et 60 % de la corde, larges de 10 mm, le plus bas haut de 5 mm, tous réglables), dont les pieds sont dans le plan de la planche du tronçon : montez chaque tronçon sur sa planche puis coupez les talons le long du profil. Les nervures ne sont pas modifiées. **Exporter les fichiers (DXF)** écrit dans le dossier d'export, à l'échelle 1 en millimètres : les nervures (évidements, encoches et talons), les nervures des gouvernes, les peignes et longerons plats déroulés, et une liste de débit avec les joncs et tubes. Calques : `CUT` (rouge), `MARK` (bleu : où couper les talons), `TEXT` (étiquettes) ; les contours sont élargis de la moitié de la largeur de coupe. Pour une surface symétrique, découpez chaque pièce en deux exemplaires. Une encoche de peigne ou de longeron sous une nervure se prolonge à travers le talon qui s'y trouve.
- **Peigne au bord de fuite** : choisissez l'orientation *bord de fuite* dans le cadre du peigne, puis la distance en avant du bord de fuite (10 mm au départ). Le peigne garde cette distance sur chaque nervure, quel que soit l'effilement.
- **Empennage** : sur un stabilisateur la barre d'outils propose une **profondeur** (charnière à 65 % de la corde) et sur une dérive une **direction** (60 %), de 8 à 95 % de l'envergure ; l'un ou l'autre peut à la place être **monobloc** : un jonc de pivot droit à 25 % de la corde d'emplanture, qui entre dans les nervures. Un empennage en V est un stabilisateur : ses gouvernes sont sur les deux moitiés.
- **Ailerons et volets** : les deux derniers boutons de la barre d'outils en découpent un dans l'aile (aileron : de 55 à 95 % de la demi-envergure, charnière à 75 % de la corde ; volet : de 5 à 45 %, charnière à 70 % ; jeu de 1 mm), puis son envergure, sa charnière et son jeu se modifient comme pour tout élément. Les nervures et la peau sont coupées, et la partie mobile est un corps à part. Les éléments s'ajoutent avec la **barre d'outils** au-dessus de la liste ; le nom de chaque image est dans son infobulle. Le cadre de l'élément sélectionné a **dupliquer**, **monter** et **descendre** à gauche, et la croix qui le supprime à droite (l'ordre de la liste compte pour les évidements).
- **Une direction qui dépasse la dérive** : dans le cadre de la gouverne, *Contour sous l'emplanture* (ou *au-dessus du saumon*) reçoit des stations `distance avant arrière ; ...` en mm : la distance au-delà de ce bout, puis où la partie commence et finit, mesurées depuis la charnière prolongée en ligne droite (`avant` négatif : corne de compensation). Par exemple `40 0 78; 90 0 68; 122 0 30`. La gouverne va alors jusqu'à ce bout de la dérive, dont la nervure d'extrémité est coupée à la charnière. Il en va de même pour les autres gouvernes ; les grandeurs de l'aile ne comptent pas ce qui dépasse. Voir le [tutoriel des gouvernes](CONTROL_SURFACE_TUTORIAL.md), ou le bouton **?** de l'élément sélectionné (chaque type d'élément a son aide).
- Sélectionnez un élément dans la liste pour modifier tous ses paramètres ; chaque changement est une étape d'annulation. Les nouvelles nervures (quand vous ajoutez des nervures à un tronçon, coupez un tronçon ou changez la forme en plan) sont découpées par les éléments qui les couvrent.

### Alléger les nervures et les peignes

- **Nervures** : le bouton *Allègement* ajoute un motif d'évidements entre deux positions de la corde, sur une plage d'envergure : cercle, fente, rectangle à coins arrondis ou non, ou *profil* (par défaut : l'évidement suit le contour de la nervure). Vous fixez le nombre d'évidements et la **matière restante autour d'un évidement** (mm), au contour, aux longerons, peignes et clef, et entre évidements. Un évidement qui la romprait est réduit ou omis, et le panneau annonce la matière qui reste dans les nervures. L'aile doit avoir des nervures épaisses (3 mm par défaut).
- **Peignes** : dans le cadre d'un peigne, *Évidements de l'âme* place un ou plusieurs évidements dans chaque travée entre deux nervures, avec la même marge.

![Une demi-aile à nervures allégées, peigne allégé et aileron](images/lightened-wing.png)

Le [tutoriel allègements et ailerons](LIGHTENING_TUTORIAL.md) construit cette aile, qui est `examples/LightenedWing.FCStd`.

![Un longeron avec un peigne dessous et dessus, un peigne derrière et la clé d'aile](images/structure-wing.png)

Le [tutoriel de la structure de l'aile](STRUCTURE_TUTORIAL.md) décrit chaque paramètre.

## Fuselage

*Air Plane Design > Fuselage...* fait le fuselage de l'avion et l'affiche dans le **panneau du modèle**, ancré à droite (un double-clic sur le fuselage fait de même). C'est le panneau des ailes : il montre ce qui est sélectionné dans l'arbre, une aile ou un fuselage. Un nouveau fuselage prend les dimensions de référence du plan quand elles sont données, sinon il est proportionné à l'envergure.

À gauche, la liste des **tronçons** du nez à la queue (un tronçon va d'une section à la suivante), la légende des poignées et les boutons *Insérer* (coupe le tronçon en deux), *Dupliquer* (ajoute un tronçon de même longueur) et *Supprimer*. À droite, les onglets :

- **Grandeurs** : longueur, volume, surface mouillée, et l'accès aux grandeurs du modèle.
- **Tronçon** : sa longueur (ce qui est derrière se déplace) et, pour la section de départ et de fin, largeur, hauteur, hauteur du centre, forme (rond, ellipse, rectangle arrondi, contour `.dat`) et arrondi ; deux tronçons voisins partagent une section. Une largeur et une hauteur nulles à un bout font un point. **Relever les contours sur les plans...** refait les tronçons d'après le profil et la vue de dessus (découpés et mis à l'échelle auparavant ; laissez la verrière de côté). *Lignes droites entre les stations* remplace la forme lisse. La forme lisse est faite de bandes entre des sections calculées sur des courbes passant par les stations : [modélisation du fuselage](FUSELAGE_MODELING.fr.md).
- **Couples** : *Créer les couples et les lisses* construit la structure classique. Chaque couple et chaque lisse est un objet, rangé **sous le fuselage** dans l'arbre ; en sélectionner un l'affiche dans le panneau. En haut, le tronçon choisi : le **nombre de couples** entre ses extrémités, leur épaisseur et leur **allègement** (aucun, évidement central, évidement à traverses, trous ronds, passage rectangulaire) avec sa bordure et ses dimensions. En dessous, la liste des couples : position, épaisseur et allègement de chacun ; un couple réglé à la main garde *Ses propres réglages* et n'est plus modifié par son tronçon. **Barre d'outils des couples** : ajouter, dupliquer, avancer ou reculer (à mi-chemin du voisin), supprimer ; le couple choisi dans la liste est sélectionné dans l'arbre et la vue 3D, avec une **boule verte** pour le faire glisser. **Renfort** d'un couple : *doublure* (une seconde pièce collée derrière, autour des logements) ou *couple plus épais* ; *Renforcer à l'aile et à l'empennage* le fait pour tous les couples concernés. **Perçage moteur** (couple moteur) : quatre vis en rectangle et un trou central, avec la hauteur de l'axe. **Talon de montage** : une patte sous le couple jusqu'à une ligne commune. Le couple moteur (C0, 4 mm) est plein ; rien n'est construit devant lui. Un évidement laisse toujours de la matière sous les encoches, et un couple trop petit reste plein. **Cône d'hélice** (onglet *Grandeurs*, l'assistant, ou `spinner` dans `set_fuselage`) : sa longueur est retirée du nez et devient un objet à part ; le fuselage, son volume et ses couples commencent derrière (0 : aucun, un planeur). Avec un cône, la structure reçoit le **couple avant du capot** (*Capot1*) au niveau du cône, distinct du **couple moteur** (*C0*) placé derrière ; chacun se déplace à volonté. Les lisses partent du couple moteur.
- **Structure** : les **lisses**. Section *plate* (largeur, épaisseur) ou *ronde* (diamètre) ; *rigide* (une baguette droite du premier au dernier couple) ou déformable (un lissage qui prend appui sur chaque couple) ; placée par son **angle** autour de la section au début et à la fin (0° : côté, 90° : dessus), sous le revêtement, des deux côtés par défaut. Les couples sont encochés, ou percés si la lisse passe à l'intérieur. Puis l'aile *haute*, *médiane* ou *basse*, l'empennage posé, les logements découpés, et *Assembler*. En dessous : la **trappe** (*bêta, expérimentale* ; début, fin, profondeur sous le dessus) : le haut des couples et des lisses qu'elle couvre en est retiré et forme la pièce *Trappe* ; les **talons de montage** de tous les couples ; la **verrière** (*bêta, expérimentale*) : *Relever la verrière sur les plans...* (cinq points sur le dessus, au profil, puis ses deux côtés en vue de dessus) fait une bulle posée sur le fuselage, avec un cadre sur chaque couple qu'elle couvre.
- **Fabrication** : les couples en DXF à l'échelle 1 (`Fuselage_formers.dxf`), avec la largeur de coupe de l'outil, et la liste des pièces avec la longueur des lisses.

| ![Onglet Couples](images/fuselage-panel-formers.png) | ![Onglet Structure](images/fuselage-panel-structure.png) |
|---|---|
| Couples : barre d'outils, réglages, perçage moteur | Lisses, trappe, talons, verrière |

**Poignées** (tant que le panneau est affiché) : sur chaque section, une boule orange dessus et dessous (hauteur), cyan d'un côté (largeur), magenta de l'autre (déplace la section). Tirez puis relâchez : une étape d'annulation ; Échap annule, Maj ne garde qu'un axe, Alt déplace le long du regard. Clic droit : ajouter ou retirer une section. *Contour* garde le fantôme à l'écran. Le tronçon choisi est marqué d'un trait épais.

Chaque changement est une étape d'annulation ; une forme, des logements ou une structure impossibles à construire sont refusés. Par script : `create_fuselage`, `list_fuselage_segments`, `set_fuselage_segment`, `split_fuselage_segment`, `duplicate_fuselage_segment`, `delete_fuselage_segment`, `set_fuselage`, `fuselage_from_outlines`, `assemble_aircraft`, `create_fuselage_structure`, `describe_fuselage_structure`, `set_fuselage_segment_formers`, `add_fuselage_former`, `set_fuselage_former`, `delete_fuselage_former`, `add_fuselage_stringer`, `set_fuselage_stringer`, `delete_fuselage_stringer`, `export_fuselage_parts`, `duplicate_fuselage_former`, `move_fuselage_former`, `reinforce_fuselage_formers`, `set_fuselage_building_tabs`, `set_fuselage_hatch`, `delete_fuselage_hatch`, `set_fuselage_canopy`, `delete_fuselage_canopy`. Exemple : `examples/complete-aircraft.py`. La structure prend quelques secondes à recalculer après un changement.

**Grandeurs du modèle** (menu *Grandeurs du modèle...*, ou le bouton du panneau de l'avion ; par script : `model_quantities`, `set_model_data`, `export_model_quantities`). Le tableau suit chaque modification du modèle ; saisissez la masse et la marge statique en haut (conservées sur l'avion, annulables) et *Exporter en CSV...* l'écrit. Il donne : surface, envergure, allongement, corde moyenne et volume de l'aile, du stabilisateur et de la dérive ; longueur, volume et surface mouillée du fuselage ; coefficients de volume d'empennage ; un foyer estimé ; le centre de gravité pour la marge statique (depuis le bord d'attaque de l'emplanture et depuis le nez) ; avec une masse en grammes, la charge alaire. Le foyer ne compte que l'aile et l'empennage, ni le fuselage ni l'hélice : centrez un peu en avant pour un premier vol.

Pas encore là : un sketch comme section.

## Plans : les trois vues d'un modèle

Pour dessiner une aile, un stabilisateur et une dérive d'après les plans d'un modèle réel, posez ses trois vues derrière la vue 3D en fonds transparents (menu *Air Plane Design > Plans*) :

- **Découper une planche trois vues...** est le moyen rapide quand les trois vues sont UNE seule image : avion sélectionné, choisissez la planche, tracez un rectangle autour de chaque vue (glissez sur la planche vide, la molette zoome ; ou cliquez un rectangle en pointillé proposé), **glissez un bord ou un coin d'un rectangle pour le redimensionner, son intérieur pour le déplacer**, tournez chaque vue jusqu'à avoir le nez à gauche (si une vue est dessinée dans l'autre sens ou à l'envers, cochez d'abord **Miroir gauche-droite** ou **Miroir haut-bas** : le miroir se fait avant la rotation) et regardez son aperçu ; cochez *J'ai vérifié les aperçus* et les trois plans sont ajoutés en une étape d'annulation. La proposition ne trouve que les vues qui ne se touchent pas. **Proposer des rectangles** dessine en pointillé gris les blocs trouvés et les **numérote** : cliquez-en un pour le donner à la vue choisie, ou choisissez *rectangle N* dans la liste d'une vue (sans cliquer) ; celui qui est sous la souris s'éclaire.
- **Modifier la découpe trois vues...** rouvre l'assistant sur la planche dont les plans de l'avion ont été découpés (elle est gardée dans le document), avec ses rectangles et ses angles : corrigez-les et les plans sont recoupés (un plan qui était étalonné doit l'être de nouveau ; l'assistant vous prévient). La **rotation est libre** : les boutons +90 / -90 pour une vue dessinée de côté, puis une fraction de degré pour redresser un scan de travers.
- **Tourner une image de plan...** tourne un plan déjà posé (sélectionné, ou choisi) dans le sens horaire d'un angle quelconque autour de son centre, en une étape d'annulation ; son étalonnage tourne avec lui.
- **Ajouter une image de plan...** demande un **avion sélectionné** dans l'arbre (ou une aile, un tronçon ou une nervure de cet avion) : les plans sont mis dans un groupe *Plans* à l'intérieur de cet avion, chaque avion a les siens. Elle demande la vue (**dessus**, **face** ou **côté**) puis une image (PNG, JPG, BMP ; un PDF doit d'abord être converti). L'image est conservée **dans le document** et montrée dans le groupe *Plans* : le plan de dessus est dans le plan XY (X vers la droite, Y vers le haut), celui de face dans XZ (le profil de l'avion, X vers la droite, Z vers le haut), celui de côté dans YZ (la vue de l'avion **depuis le nez** : l'aile droite de l'avion, Y positif, est à **gauche** du dessin, Z vers le haut). Ajouter le plan d'une vue qui en a déjà un le remplace, en une étape d'annulation.
- **Étalonner une image de plan...** règle l'échelle : cliquez **deux points dont vous connaissez la distance réelle** (l'envergure de l'aile, la longueur du fuselage), puis donnez cette distance en mm. Le plan est mis à l'échelle autour du premier point, en une étape d'annulation (*Ctrl+Z*), et le facteur est gardé sur le plan (`PlanScale`). Pendant le relevé, un clic gauche relève un point (glissez avec un autre bouton pour tourner la vue, Échap annule).
- **Relever sur les plans** (bouton de l'assistant d'aile) : remplit le tableau d'après les plans. Donnez le nombre de tronçons, puis cliquez sur le plan de **dessus** le bord d'attaque, puis le bord de fuite, de chaque station de l'emplanture au saumon (emplanture, chaque jonction, saumon ; la barre d'état dit laquelle est la suivante) ; s'il y a un plan de **côté**, un clic par station vous est ensuite demandé, il donne le dièdre. L'envergure, les cordes et la flèche de chaque tronçon viennent des points cliqués, en millimètres : étalonnez les plans d'abord. Si les stations des deux plans sont éloignées, un message le dit. Échap annule ; la boîte revient avec le tableau rempli et vous pouvez encore changer chaque valeur.
- **Mettre le modèle à l'échelle...** (menu *Air Plane Design*, avion sélectionné) : transforme le modèle en maquette 1:n, par exemple `1:5`. Les envergures, cordes, flèche et dièdre, les places des longerons, peignes, clef et découpes suivent, en une étape d'annulation. Le **matériau, non** : l'épaisseur de nervure, la section des longerons, les fentes et la tige gardent leur valeur (du balsa de 3 mm reste à 3 mm) sauf si vous répondez *Oui* à *Mettre aussi le matériau à l'échelle ?*. Une aile elliptique, ou une taille qui sortirait des limites d'édition (une envergure sous 1 mm), est refusée sans rien changer ; la paroi d'une cavité n'est pas mise à l'échelle : refaites la cavité.
- **Contrôle croisé** : quand vous étalonnez un plan sur une longueur qu'un autre plan étalonné montre aussi (par exemple le fuselage en vue de dessus et en vue de face : tous deux donnent sa longueur selon X), la vue rapport dit de combien les deux vues diffèrent, en mm et en pourcentage.

## Ailes d'exemple

[Cinq documents](exemples/README.md) montrent à quel point les ailes peuvent différer : trapézoïdale, elliptique, une aile volante à profil réflexe, une aile de planeur à polyèdre et une aile construite avec sa structure. Chacun a un avion auquel l'aile est accrochée. D'autres documents d'exemple sont dans [`examples`](../examples/).

## Nacelles

L'atelier comprend aussi un générateur de nacelles.

![Nacelle](https://user-images.githubusercontent.com/34234759/128053909-fecf1893-7a50-4158-89cf-e6ef3cd580ff.png)

## Vides de cavité

- Sans sélection, **Créer un vide de cavité** ouvre un panneau de tâche pour une section NACA, une forme en plan et une épaisseur de paroi. Sélectionnez d'abord une aile ou un tronçon d'aile Airplane Design pour créer la cavité à partir de la liste de ses nervures.
- Dans l'assistant d'aile, laissez la colonne **Paroi de la cavité** vide ou mettez `N/A` pour un tronçon plein ; saisissez une épaisseur de paroi en mm pour un tronçon creux.
- [`cavity-void-example.FCStd`](../examples/cavity-void-example.FCStd) est un document prêt à l'emploi. La coque creuse est visible ; activez ou masquez **OuterSkin** ou **CavityVoid** dans l'arbre pour les examiner.
- [`Tail-example.FCStd`](../examples/Tail-example.FCStd) est une aile principale avec un **empennage en T** : une dérive (une seule surface, son envergure pointe vers le haut) et un stabilisateur (une moitié et son image en miroir), chacun dans son propre repère. Déplacez le *Placement* d'un repère pour déplacer la surface, double-cliquez une nervure pour l'éditer. [`tail-example.py`](../examples/tail-example.py) le construit (à lancer dans l'interface de FreeCAD, pour que les vues soient enregistrées ; `buildTail(doc, t_tail=False)` donne un empennage classique).
- [`cavity-void-example.py`](../examples/cavity-void-example.py) construit une aile NACA 0015 et découpe sa cavité. Lancez `freecadcmd examples/cavity-void-example.py` depuis la racine du dépôt ; les fichiers générés sont écrits dans le dossier courant.

Pour les scripts, `airplanedesign.modules.airPlaneCavity.airPlaneCavity.makeCavityVoid([(coords, chord, placement), ...], wall)` crée un solide de vide de cavité à partir d'une liste de sections de l'emplanture au bout.

## Langues

L'atelier suit la langue de FreeCAD (**Préférences → Général → Langue**). L'**anglais** (la langue du code) et le **français** sont disponibles : l'assistant, les éditeurs, le panneau de structure et les commandes sont traduits ; certains messages d'erreur restent en anglais. L'allemand est prévu. Redémarrez FreeCAD après avoir changé la langue. Les valeurs enregistrées dans un document (noms de propriétés, orientations...) sont toujours en anglais : un document s'ouvre à l'identique dans toutes les langues.

## Documents faits avec une version plus ancienne

- Une aile faite **avant la version à croquis uniques** (un croquis par tronçon) ne peut plus recevoir de tronçons : lancez une fois **Convertir l'aile en croquis uniques** depuis le menu. Les anciennes commandes de création d'aile et leur boîte ont été supprimées ; l'assistant d'aile les remplace.
- **Double-cliquer sur une aile faite avec une version plus ancienne** (tronçons sans liste de nervures, comme dans les anciens documents `Plane-example` et `HawkerTempest`) ne peut pas ouvrir l'éditeur d'aile : un message l'explique et renvoie à la conversion. Une aile convertie s'ouvre normalement. Certaines très anciennes ailes ne peuvent pas être converties ; chacune de leurs nervures reste modifiable par un double-clic. Si l'éditeur échoue pour une autre raison, la boîte de message affiche l'erreur et les détails sont dans la vue Rapport.
- Les anciennes nervures, ailes et éléments de structure continuent de fonctionner. Un longeron ou un peigne fait avant que l'orientation soit au choix s'ouvre en orientation *corde*, comme avant ; un nouveau est *perpendiculaire* à la nervure d'emplanture sauf choix contraire.
- Quand le premier tronçon d'une aile a un dièdre, ce tronçon a sa propre nervure d'emplanture inclinée à côté de la nervure d'emplanture plate de l'aile : les deux figurent dans l'arbre.

## Recharger le code pendant le développement

Après avoir modifié du code Python, utilisez **Air Plane Design → Reload AirPlaneDesign code**, ou lancez ceci dans la console Python de FreeCAD :

```python
import airplanedesign.live as live
live.reload()
```

Les commandes de la barre d'outils et du menu exécutent alors le nouveau code. Rouvrez les documents pour charger les classes d'objets modifiées ; les changements de texte de bouton, d'icône ou de liste de commandes demandent toujours de redémarrer FreeCAD. Définissez `AIRPLANEDESIGN_DEV=1` avant de lancer FreeCAD pour activer le menu et la barre d'outils de développement supplémentaires. Lancez [`tests/freecad/verify_all.py`](../tests/freecad/verify_all.py) dans FreeCAD pour vérifier les exemples, un document de référence et les commandes de création. Les traductions se maintiennent avec `python scripts/i18n/update_translations.py` (voir le [plan de localisation](I18N_PLAN.md)).

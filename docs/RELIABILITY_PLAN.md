# Plan de fiabilisation d’AirPlaneDesign

**Statut :** plan proposé, non implémenté. Traiter les deux correctifs de fiabilité avant de rendre les cavités paramétriques.

## 1. Corriger le périmètre des éditions de nervures

- Dans [ribProfile.py](../freecad/AirPlaneDesign/modules/airPlaneRib/ribProfile.py), identifier les vrais panneaux. Un longeron ou un peigne peut aussi référencer des nervures dans une liste `Ribs`, mais ne doit jamais élargir le périmètre d’édition.
- Conserver le comportement actuel des nervures de jonction : le périmètre « panneau » couvre les deux panneaux qui partagent la nervure, sans traiter celle-ci deux fois.
- **Validation :** vérifier les propriétés effectivement modifiées pour les périmètres « nervure », « panneau » et « aile », avec et sans longerons ou peignes. Vérifier qu’une seule annulation rétablit les valeurs précédentes.

## 2. Fiabiliser le constructeur d’aile

- Dans [wizardBuild.py](../freecad/AirPlaneDesign/modules/airPlaneWing/wizardBuild.py), valider le profil NACA ou `.dat` avant de créer des objets, sans changer le profil par défaut.
- Détecter les objets invalides après recalcul : FreeCAD ne propage pas nécessairement une erreur de recalcul sous forme d’exception Python.
- Garantir une erreur explicite et un document inchangé en cas d’échec, depuis l’interface comme depuis l’API sans interface. Respecter les transactions du code appelant.
- **Validation :** couvrir les profils valides, absents et invalides ainsi qu’un échec après le début de la création. Vérifier qu’aucun objet ni lien n’est laissé après un échec, et que l’annulation d’une création réussie fonctionne.

## 3. Rendre les cavités paramétriques

- Faire évoluer la [création de cavités sur panneau](../freecad/AirPlaneDesign/modules/airPlaneCavity/airPlaneCavityDoc.py) vers des objets liés au panneau source et à l’épaisseur de paroi. Recalculer le vide et la coque lorsque le panneau, ses nervures ou la paroi changent, sans créer de cycle de dépendances.
- Conserver les parcours de création depuis l’assistant ou depuis un panneau ou une aile sélectionnés, ainsi que les visibilités par défaut.
- Si la géométrie devient impossible, signaler explicitement l’échec sans présenter l’ancienne coque comme à jour.
- Conserver les anciennes cavités statiques sans conversion automatique. Documenter leur statut et la procédure pour créer une cavité paramétrique à leur place.
- **Validation :** couvrir les changements de corde, de profil, de vrillage et de paroi, un recalcul impossible, la suppression du panneau source, l’annulation et le rétablissement, ainsi que la sauvegarde et la réouverture.

## 4. Valider et documenter

- Exécuter les tests ciblés, puis la suite complète et les scripts de cavité sous FreeCAD 26.3.
- Vérifier dans l’interface les parcours d’édition, de création et de recalcul concernés.
- Décrire les changements en anglais dans le [CHANGELOG.md](../CHANGELOG.md) et documenter le comportement des anciennes cavités dans le [README.md](../README.md).

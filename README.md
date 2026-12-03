# Anki EDN — Lier les Cartes & Quick Tagger

Interconnectez vos connaissances médicales, prévisualisez vos fiches au survol et ajoutez des étiquettes à la volée sans jamais interrompre votre séance de révision.

![Aperçu en cours de révision](preview.png)

---

## Démarrage rapide en 30 secondes

1. **Créer un lien (Éditeur)** : placez le curseur dans un champ (`Cartes liées` ou autre), cliquez sur **Lier**, appuyez sur `Ctrl + Alt + L` ou tapez simplement `nid:`, puis double-cliquez sur la carte cible.
2. **Explorer en révision** : survolez un lien `<kbd>` (ou appuyez sur `P`) pour afficher sa miniature flottante sans quitter votre carte.
3. **Étiqueter à la volée** : appuyez sur `T` pendant une révision pour consulter, ajouter ou retirer des tags avec suggestions intelligentes.

![Boîte d'insertion rapide de lien](GUI.png)

---

## Toutes les fonctionnalités

### 1. Création & gestion des liens (Éditeur)
- **Recherche filtrée & mode « Uniquement le recto »** : recherchez par mots-clés, filtrez par paquet ou restreignez la recherche au seul champ question.
- **Description contextuelle intelligente** : extrait automatiquement l'intitulé pertinent (champ C2 prioritaire pour les cartes EDN). Rappuyer sur `Ctrl + Alt + L` sur un badge `<kbd>` déjà créé remplace ce titre automatique par le recto complet de la carte cible.
- **Lien miroir & liens transitifs (triangulation `B ↔ C`)** : crée automatiquement le lien réciproque au collage d'un NID ou à l'insertion, et propose de relier entre elles les cartes sœurs lors d'une liaison multiple.
- **Validation rapide `Ctrl + Entrée`** dans les dialogues de liaison et de miroir ; action **Aller au champ Liens** dans l'éditeur.
- **Aperçu & ouverture depuis l'éditeur** : maintenez `Alt + survol` sur un lien pour l'inspecter en miniature (`Alt + Z`, `Alt + Flèche gauche` ou bouton souris 3 pour revenir), ou faites `Ctrl + Clic` pour l'ouvrir dans l'explorateur.

### 2. Volet latéral « Assistant de Liens » (`Ctrl + Alt + B`)
- Affiche en temps réel dans l'éditeur les **liens sortants**, **liens entrants**, **liens réciproques** et des **suggestions automatiques** calculées selon l'item EDN, les sous-spécialités et les mots-clés.
- Actions en un clic : **+ Ajouter lien** sur une suggestion et **↔ Rendre réciproque** sur un lien à sens unique (navigation clavier `Tab` / `Flèches` / `Entrée` / `Échap`).

### 3. Aperçu flottant, navigation clavier & notation en révision
- **Miniature flottante redimensionnable** : taille mémorisée manuellement, support tactile par **appui long**, et masquage à la carte des sections secondaires (*Sources*, *Commentaires*, *Tags*, etc.).
- **Menu contextuel (clic droit sur un lien ou sa miniature)** : *Ouvrir dans l'explorateur*, *Hyperliens*, *Lier cette carte*, *Apprendre maintenant (Learn Now)* et ***Noter*** (*À revoir / Difficile / Bien / Facile* directement sans quitter la carte en cours).
- **Copie de NID (`Ctrl + Alt + C`)** : disponible dans l'explorateur **et** directement en révision.

### 4. Quick Tagger (`T` en révision)
- Dialogue modal rapide avec autocomplétion sur tous vos tags et suggestions prédictives dynamiques (co-occurrence d'item EDN, sous-spécialités, mots-clés).

---

## Raccourcis clavier

| Raccourci | Contexte | Action réalisée |
| :--- | :--- | :--- |
| `Ctrl + Alt + L` | Éditeur de note | Ouvrir le gestionnaire de liens (ou importer le recto complet sur un badge existant) |
| `nid:` | Champ texte | Déclenchement textuel direct de la recherche |
| `Ctrl + Alt + B` | Éditeur / Révision | Afficher ou masquer le volet Assistant de Liens |
| `Alt + survol` | Éditeur de note | Aperçu flottant (`Alt + Z` / `Alt + Flèche gauche` / souris 3 pour revenir) |
| `Ctrl + Clic` | Éditeur de note | Ouvrir la carte liée dans l'explorateur |
| `Ctrl + Alt + C` | Explorateur & Révision | Copier l'identifiant unique (NID) de la note courante |
| `P` | Révision | Parcourir les badges de la carte mère et ouvrir la miniature |
| `N` / `Shift + N` | Révision (aperçu ouvert) | Parcourir les badges à l'intérieur de la miniature |
| `R` / `Shift + R` | Révision (aperçu ouvert) | Ouvrir l'aperçu imbriqué du badge sélectionné ou faire défiler |
| `Z` / `Échap` | Révision (aperçu ouvert) | Remonter d'un niveau dans l'historique / Fermer la miniature |
| `Tab` + `Entrée` | Révision | Ouvrir le lien focalisé dans l'explorateur |
| `T` | Révision | Ouvrir l'ajout d'étiquette à la volée (Quick Tagger) |

---

## Installation & Liens

- **AnkiWeb** : `Outils > Greffons > Acquérir des greffons...` → code **`445658251`**.
- **Documentation Anki EDN** : [c2su.github.io/Anki_EDN](https://c2su.github.io/Anki_EDN/)
- **Discord** : [discord.gg/2A7zHAEBYt](https://discord.gg/2A7zHAEBYt)
- **Code source** : [github.com/C2SU/Anki_EDN_Lier_Les_Cartes](https://github.com/C2SU/Anki_EDN_Lier_Les_Cartes) (CC BY-SA 4.0)
- **Crédits** : Léo Picat (auteur original) & Angelo Marcis ([GitHub](https://github.com/Ficello)).

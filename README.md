# Anki EDN - Lier les Cartes

Interconnectez vos connaissances medicales et naviguez instantanement entre vos cartes.

Cet add-on permet d'inserer des liens bidirectionnels intelligents entre vos cartes Anki et d'afficher un apercu complet au survol de la souris sans jamais interrompre votre session de revision.

![Apercu en cours de revision](preview.png)

---

## Demarrage Rapide en 3 Etapes

| Etape | Intitule | Action a realiser |
| :--- | :--- | :--- |
| **Etape 1** | **Declenchez la recherche** | Dans l'editeur de carte, cliquez sur le bouton **Lier**, appuyez sur `Ctrl+Alt+L`, ou tapez simplement `nid:` dans le texte. |
| **Etape 2** | **Selectionnez la cible** | Tapez vos mots-cles dans la boite de recherche predictive avec filtrage direct par paquet, puis double-cliquez pour inserer le lien. |
| **Etape 3** | **Survolez en revision** | En cours d'etude, survolez l'hyperlien pour inspecter la fiche liee en miniature, ou cliquez pour l'ouvrir dans une fenetre separee. |

![Boite d'insertion rapide de lien](GUI.png)

---

## Fonctionnalites Cles

- **Apercu interactif au survol** : Affiche une miniature flottante de la note cible lors du passage du curseur sur le lien (en revision, ou via `Alt + survol` dans l'editeur), avec navigation en chaine entre cartes liees directement au curseur et retour arriere (`Alt + Fleche gauche`, `Alt + Z` ou bouton precedent de la souris), sans quitter la fenetre courante.
- **Description contextuelle intelligente** : Extrait automatiquement l'intitule de la clause pertinente (champ C2 prioritaire pour les cartes EDN) et formate le texte du lien selon l'orientation clinique (Diagnostic, Signes, Traitement). Appuyer une seconde fois sur `Ctrl+Alt+L` sur un badge `<kbd>` deja cree remplace ce titre automatique par le recto complet de la carte cible.
- **Recherche filtree & multi-fenetres** : Module de recherche rapide integre et ouverture des cartes liees dans des fenetres navigatrices independantes.
- **Hyperlien direct en revision (`Ctrl+Alt+L`)** : Selectionnez un mot ou une expression directement pendant la revision d'une carte — y compris a l'interieur d'un apercu au survol (preview in review) — et appuyez sur `Ctrl+Alt+L` pour ouvrir le gestionnaire en mode hyperlien sans ouvrir l'editeur ; la carte cible choisie transforme immediatement la selection en lien cliquable dans la carte concernee.
- **Action Learn Now integree** : Clic droit sur une miniature de lien pour declencher l'apprentissage immediat de la carte associee sans perturber la file d'attente courante.
- **Personnalisation visuelle EDN** : Reglage des barres verticales de rang (Rang A, Rang B, Rang C) et encadrements discrets par drapeau.
- **Ajout d'étiquette à la volée (`T`)** : Dialogue modal rapide en cours de révision permettant de consulter, ajouter ou retirer des tags instantanément. Comprend l'autocomplétion sur l'ensemble des tags de la collection et des suggestions intelligentes prédictives adaptées au contenu (co-occurrence avec le même item EDN, sous-spécialités et recoupement lexical).

---

## Raccourcis Clavier

| Raccourci | Contexte | Action realisee |
| :--- | :--- | :--- |
| `Ctrl + Alt + L` | Editeur de note | Ouvrir la fenetre de recherche / creer un lien (ou remplacer le titre par le recto complet si applique sur un badge `<kbd>` existant) |
| `Ctrl + Alt + L` | Revision (ou apercu en revision) | Ouvrir la fenetre de recherche en mode hyperlien sur le texte selectionne sur la carte ou dans la miniature d'apercu (sans ouvrir l'editeur) |
| `Alt + survol` | Editeur de note | Afficher l'apercu flottant d'un lien puis naviguer au curseur entre les cartes liees (`Alt + Z` / `Alt + Fleche gauche` pour revenir, clic pour ouvrir) |
| `Ctrl + Alt + C` | Navigateur (Browser) | Copier l'identifiant unique (NID) de la note selectionnee |
| `nid:` | Champ texte | Declenchement textuel direct de la recherche |
| `T` | Révision | Ouvrir la boîte d'ajout d'étiquette à la volée avec suggestions prédictives |

---

## Installation

### Via AnkiWeb (Recommande)
1. Dans Anki, ouvrez le menu `Outils > Modules complementaires > Acquerir des modules complementaires...`
2. Saisissez le code : **445658251**
3. Redemarrez Anki.

### Depuis le fichier .ankiaddon
1. Telechargez le fichier `.ankiaddon` depuis les releases locales ou GitHub.
2. Dans Anki, ouvrez `Outils > Modules complementaires > Installer depuis un fichier...`
3. Selectionnez le package et redemarrez Anki.

---

## Assistance et Documentation

- Code d'installation AnkiWeb : **445658251**
- Documentation officielle EDN : [Portail Anki EDN](https://c2su.github.io/Anki_EDN/Anki_EDN.html)
- Communaute d'entraide : [Serveur Discord EDN](https://discord.gg/2A7zHAEBYt)
- Code source : [Depot GitHub C2SU/Anki_EDN_Lier_Les_Cartes](https://github.com/C2SU/Anki_EDN_Lier_Les_Cartes)
- Licence : Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)

---

## Credits

- **Original Author :** Léo Picat
- **Author & Maintainer :** Angelo Marcis ([GitHub](https://github.com/Ficello))
- **Source Code Repository :** [github.com/C2SU/Anki_EDN_Lier_Les_Cartes](https://github.com/C2SU/Anki_EDN_Lier_Les_Cartes)

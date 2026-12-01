# 🧬 PubMed Data Warehouse

> Un entrepôt de données (Data Warehouse) construit **de bout en bout** à partir de milliers de fichiers XML d'articles scientifiques PubMed : exploration, nettoyage, modélisation en étoile, chargement dans PostgreSQL, validation et tableau de bord Grafana. Le tout se lance avec **Docker**.

---

## 📌 En bref

| | |
|---|---|
| **Type de projet** | Business Intelligence / Data Warehouse / ETL |
| **Source de données** | 4 036 fichiers XML d'articles biomédicaux (PubMed, ~62 Mo) |
| **Résultat** | Base PostgreSQL `pubmed_dw` (schéma `dw`), 14 tables, 12 vues SQL, ~88 000 lignes |
| **Restitution** | Dashboard Grafana (15 panneaux, analyses OLAP) |
| **Technologies** | Python 3.11 · pandas · PostgreSQL 15 · Docker · Jupyter · Grafana |

---

## 🎯 Objectif du projet

**PubMed** est la plus grande base de publications biomédicales au monde. Chaque article y est décrit dans un fichier XML : titre, résumé, revue, auteurs, mots-clés, dates, pays, etc.

Ces fichiers bruts sont difficiles à analyser directement. Ce projet les transforme en un **entrepôt de données structuré** qui permet de répondre facilement à des questions comme :

1. 📈 Comment évolue la production scientifique par année et par trimestre ?
2. 🏆 Quelles revues, quels pays et quels auteurs dominent ?
3. 🔑 Quels mots-clés sont en croissance ?
4. ⏱️ Quel est le délai moyen entre la réception et l'acceptation d'un article ?
5. ✅ Quelle est la qualité de l'information (résumé, DOI, PMC) selon le temps et le statut d'indexation ?

---

## 🏗️ Architecture globale

```mermaid
flowchart LR
    A[("📁 4 036 fichiers XML<br/>data/")] --> B["🐍 Conteneur ETL<br/>(Python + Jupyter)"]
    B -->|"P1 → P5"| C[("🐘 PostgreSQL 15<br/>base pubmed_dw<br/>schéma dw")]
    C -->|"P6 : vues SQL"| D["📊 Grafana<br/>dashboard PubMed"]
    B -.->|"notebook exécuté"| E["📓 resultats_dw_pg/"]
```

Trois services Docker travaillent ensemble :

| Service | Rôle |
|---|---|
| **postgres** | Héberge l'entrepôt de données |
| **etl** | Exécute automatiquement le notebook `DW_PubMed_PostgreSQL.ipynb` (via `etl/run_etl.py`) pour construire l'entrepôt |
| **grafana** | Affiche le dashboard, déjà configuré (source de données + dashboard provisionnés automatiquement) |

---

## 🔄 Les 6 pipelines (P1 → P6)

| Pipeline | Rôle | Entrée → Sortie |
|---|---|---|
| **P1 – Extraction** | Lire les XML, isoler chaque article, tracer les fichiers illisibles | fichiers `.xml` → tableau pandas |
| **P2 – Nettoyage** | Normaliser, dédoublonner, standardiser, signaler les valeurs extrêmes | tableau brut → tableau propre + journal des règles |
| **P3 – Transformation** | Construire dimensions, table de faits et tables de pont avec clés de substitution | tableau propre → 14 tables en mémoire |
| **P4 – Chargement** | Créer le schéma PostgreSQL et charger via `COPY` dans **une seule transaction** (tout ou rien) | tables en mémoire → base PostgreSQL |
| **P5 – Validation** | Prouver que le chargement est complet et cohérent | base → 14+ contrôles automatiques |
| **P6 – Exploitation** | Vues SQL et analyses OLAP directement sur l'entrepôt | base → résultats, graphiques, dashboard |

### Chiffres du dernier traitement

| Étape | Résultat |
|---|---|
| Fichiers XML lus | 4 036 |
| Articles extraits | 3 932 |
| Fichiers en erreur (XML mal formé) | 104 (listés dans `resultats_eda/erreurs_parsing.csv`) |
| Doublons de PMID supprimés | 30 |
| **Articles dans l'entrepôt** | **3 902** |
| Lignes totales chargées | 87 959 (14 tables) |
| Temps de chargement | ≈ 3 secondes |
| Taille de la base | ≈ 18 Mo |

---

## ⭐ Modèle de données : schéma en étoile

![Schéma en étoile](schema_etoile.png)

### Pourquoi un schéma en étoile ?

Trois modèles ont été comparés (étoile, flocon, constellation) par une **analyse multicritère pondérée** (performance, simplicité, ETL, adéquation aux données, redondance, extensibilité). Le **schéma en étoile avec tables de pont** l'emporte parce que :

- il n'y a **un seul processus métier** à analyser : la publication d'un article ;
- les requêtes sont **simples et rapides** (peu de jointures) ;
- les relations plusieurs-à-plusieurs (auteurs, mots-clés, pays…) sont gérées par des **tables de pont pondérées** (technique de Kimball) ;
- le modèle peut **évoluer en constellation** sans refonte (par exemple en ajoutant une analyse des citations).

### Concepts clés

| Concept | Dans ce projet |
|---|---|
| **Grain** | 1 ligne = 1 article (identifié par son PMID) |
| **Table de faits** | `fact_publication` |
| **Dimension à rôles multiples** | `dim_date` utilisée 4 fois : saisie, réception, acceptation, e-publication |
| **Dimensions dégénérées** | `pmid`, `doi`, `pmc_id` gardés dans la table de faits |
| **Membre « inconnu »** | Clé `-1` dans les dimensions : aucune clé NULL dans le fait |
| **Facteur de pondération** | `1 / nombre d'éléments` dans les ponts : la somme des poids d'un article vaut toujours 1, ce qui évite le double comptage |
| **Clés de substitution** | Colonnes `*_key`, indépendantes de la source |

### Les 14 tables

**Table de faits**

| Table | Contenu |
|---|---|
| `fact_publication` | 1 ligne par article : clés vers les dimensions + mesures (nb d'auteurs, de mots-clés, de descripteurs MeSH, de pages, longueur du titre et du résumé, délais réception → acceptation → e-publication) |

**Dimensions**

| Table | Contenu | Lignes |
|---|---|---|
| `dim_date` | Calendrier (jour → mois → trimestre → semestre → année) | 2 558 |
| `dim_year` | Année de publication (roll-up de `dim_date`) | 8 |
| `dim_journal` | Revues (nom, ISSN, pays de la revue) | 1 066 |
| `dim_language` | Langue de l'article | 13 |
| `dim_status` | Statut d'indexation PubMed | 5 |
| `dim_country` | Pays (déduits des affiliations) et continent | 62 |
| `dim_author` | Auteurs | 20 255 |
| `dim_keyword` | Mots-clés | 6 455 |
| `dim_pub_type` | Types de publication | 36 |

**Tables de pont (relations N:N pondérées)**

`bridge_article_author` · `bridge_article_keyword` · `bridge_article_country` · `bridge_article_pub_type`

### Vues SQL d'analyse (12)

`vw_dim_date`, `vw_dim_year`, `vw_dim_status`, `vw_fact_publication`, `vw_publication_detail`, `vw_publications_par_annee`, `vw_top_revues`, `vw_pays_comptage`, `vw_delais_par_annee`, `vw_completude_par_annee`, `vw_mots_cles_par_annee`, `vw_auteurs_prolifiques`.

Le schéma contient aussi 10 index, 16 clés étrangères et 47 commentaires de documentation stockés directement dans la base.

---

## 🧹 Qualité des données

Le nettoyage (P2) suit un principe : **ne jamais perdre une ligne silencieusement**. Chaque règle est journalisée avec le nombre de lignes touchées, l'action effectuée et sa justification.

- **Corrigé** ce qui est certain : espaces multiples, crochets, casse, variantes d'une même revue (même ISSN), codes de langue ISO → libellés.
- **Dédoublonné** : pour un PMID dupliqué, on garde la notice révisée la plus récente, puis la plus complète.
- **Standardisé** les pays à partir des affiliations grâce à un dictionnaire d'alias (« P.R. China », « PR China » → *China*), avec 61 pays reconnus.
- **Mis à NULL** ce qui est impossible (dates dans le futur).
- **Signalé sans supprimer** les valeurs extrêmes (un article à 200 auteurs est réel) via la colonne `dq_flags` : `EXTREME_NB_AUTEURS`, `EXTREME_DELAI_ACCEPT`, `EXTREME_NB_PAGES`, `RESUME_COURT`, `EXTREME_LONG_RESUME`, `RESUME_ABSENT`.

### Validation automatique (P5)

Les contrôles interrogent **PostgreSQL lui-même**, pas les DataFrames :

- volumes de chaque table = données chargées ;
- 16 clés étrangères présentes, validées et **0 ligne orpheline** ;
- unicité du PMID ;
- réconciliation des mesures avec les ponts (ex. `SUM(n_authors)` = nombre de lignes du pont auteurs : 28 804 = 28 804) ;
- somme des poids = 1 par article ;
- absence de délais négatifs, structure des tables conforme, traçabilité par table d'audit.

---

## 🔍 Analyse exploratoire (EDA)

Le notebook `EDA_PubMed.ipynb` précède la construction de l'entrepôt et justifie ses choix. Il couvre :

1. parsing des XML ;
2. aperçu général et valeurs manquantes ;
3. statistiques descriptives et variables catégorielles ;
4. analyse temporelle, mots-clés et pays ;
5. analyse textuelle des résumés ;
6. **détection des valeurs aberrantes** avec 3 méthodes (IQR, z-score, MAD) ;
7. anomalies logiques (dates incohérentes, doublons, champs vides) ;
8. corrélations et conclusions.

Les résultats sont exportés dans `resultats_eda/` (`dataset_clean.csv`, `valeurs_manquantes.csv`, `outliers_numeriques.csv`, `anomalies_logiques.csv`, `erreurs_parsing.csv`, `historique_presence.csv`).

> 💡 **Découverte de l'EDA** : la colonne `n_references` est toujours égale à 0 (les notices PubMed ne contiennent pas la liste des références citées). Elle a donc été **exclue du modèle** : une mesure constante n'apporte aucune information. L'analyse des citations reste une perspective d'évolution.

---

## 📊 Dashboard Grafana

Le dashboard **« PubMed — Data Warehouse »** (`dashboards/pubmed.json`) est chargé automatiquement. Il illustre les opérations OLAP classiques :

| Opération | Exemple dans le dashboard |
|---|---|
| **KPI** | Nombre total d'articles |
| **Roll-up** | Articles par décennie · pays → continent |
| **Drill-down** | Année → trimestre (date de saisie) |
| **Pivot** | Articles par année et groupe de statut d'indexation |
| **Slice** | Top 10 des revues (articles en anglais) |
| **Dice** | Top 8 revues × années |
| **Drill-through** | Articles individuels de la revue la plus productive |
| **Comptage entier vs fractionnaire** | Top 10 pays (grâce aux poids des ponts) |
| **Tendances** | Évolution des 5 mots-clés les plus fréquents · auteurs prolifiques · complétude de l'information par année |

---

## 📁 Structure du dépôt

```
projetMed/
├── data/                         # 4 036 fichiers XML PubMed (source)
├── etl/
│   ├── Dockerfile                # Image Python 3.11 de l'ETL
│   ├── requirements.txt          # Dépendances Python
│   └── run_etl.py                # Orchestrateur : attend PostgreSQL, lance le notebook
├── EDA_PubMed.ipynb              # Phase 1 : analyse exploratoire
├── DW_PubMed_PostgreSQL.ipynb    # Phase 2 : nettoyage, modèle, chargement, validation
├── grafana/provisioning/
│   ├── datasources/postgres.yml  # Connexion automatique à PostgreSQL
│   └── dashboards/dashboards.yml # Chargement automatique du dashboard
├── dashboards/pubmed.json        # Dashboard Grafana
├── resultats_eda/                # Sorties CSV de l'EDA
├── resultats_dw_pg/              # Notebook DW exécuté (preuve d'exécution)
├── schema_etoile.png             # Schéma visuel du modèle
├── docker-compose.yml            # Orchestration des 3 services
└── .env                          # Variables de configuration (voir plus bas)
```

---

## 🚀 Lancer le projet

### Prérequis

- [Docker](https://www.docker.com/) et Docker Compose
- ~1 Go d'espace disque libre

### Étapes

```bash
# 1. Cloner le dépôt
git clone <url-du-depot>
cd projetMed

# 2. Créer le fichier de configuration à partir du modèle
cp .env.example .env     # puis modifier les mots de passe

# 3. Construire et démarrer tous les services
docker compose up --build
```

L'ETL se déroule automatiquement (quelques dizaines de secondes), puis le dashboard est disponible sur **http://localhost:3000** (connexion avec `GF_SECURITY_ADMIN_USER` / `GF_SECURITY_ADMIN_PASSWORD` du `.env`).

### Variables de configuration (`.env`)

| Variable | Rôle |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Création de la base PostgreSQL |
| `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, `PGDATABASE` | Connexion utilisée par l'ETL et Grafana |
| `DATA_DIR` | Dossier des XML dans le conteneur (`/app/data`) |
| `RUN_ETL` | `1` = exécuter le pipeline |
| `FORCE_REBUILD` | `0` = ne rien refaire si l'entrepôt existe déjà · `1` = reconstruction complète |
| `GF_SECURITY_ADMIN_USER`, `GF_SECURITY_ADMIN_PASSWORD` | Compte administrateur Grafana |

### Relancer ou reconstruire l'entrepôt

L'ETL est **idempotent** : une table `public.etl_execution` mémorise la réussite du pipeline. Au redémarrage, si l'entrepôt existe déjà, l'ETL est ignoré. Pour tout reconstruire :

```bash
# dans .env : FORCE_REBUILD=1
docker compose up --build etl
```

### Interroger l'entrepôt directement

```bash
docker compose exec postgres psql -U postgres -d pubmed_dw
```

```sql
-- Production par année
SELECT * FROM dw.vw_publications_par_annee;

-- Top 10 des revues
SELECT * FROM dw.vw_top_revues LIMIT 10;
```

---

## ⚠️ Limites connues

- **104 fichiers XML** sont malformés (balise `<PubmedArticleSet>` fermée trop tôt) et ne sont pas chargés ; ils sont tracés dans `resultats_eda/erreurs_parsing.csv`.
- Les **pays** sont déduits des affiliations : une affiliation sans pays reste « Non identifié » (aucune devinette).
- Deux **auteurs homonymes** (même nom et mêmes initiales) sont fusionnés, faute d'identifiant ORCID dans les notices.
- Les articles couvrent surtout les années **2012 à 2016** (majorité en 2013 et 2015) : c'est un échantillon, pas tout PubMed.
- Pas d'analyse de **citations** (les références ne sont pas dans les données).

## 🔭 Pistes d'évolution

- Ajouter un second processus (citations) pour passer d'une étoile à une **constellation**, en réutilisant les dimensions existantes.
- Corriger automatiquement les XML mal formés pour récupérer les 104 fichiers perdus.
- Charger de nouveaux lots de façon incrémentale plutôt que de tout reconstruire.
- Enrichir les auteurs avec des identifiants ORCID.

---

## 🛠️ Stack technique

`Python 3.11` · `pandas` · `NumPy` · `matplotlib` · `psycopg2` · `Jupyter / nbconvert` · `PostgreSQL 15` · `Grafana` · `Docker Compose`

## 📄 Licence et données

Les données proviennent de [PubMed](https://pubmed.ncbi.nlm.nih.gov/) (National Library of Medicine). Merci de consulter leurs conditions d'utilisation avant toute réutilisation.

---

<p align="center">Projet Business Intelligence · Data Warehouse · ETL</p>

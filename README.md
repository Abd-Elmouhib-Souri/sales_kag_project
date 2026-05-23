# **📈 End-to-End Sales Forecasting Pipeline**

## **📝 Description du Projet**

Ce projet implémente un pipeline de données de bout en bout (**End-to-End Data Pipeline**) à la fois robuste, industrialisé et sécurisé. Il extrait des données historiques de ventes d'un Superstore, applique un traitement **ETL** rigoureux pour alimenter un entrepôt de données relationnel, entraîne un modèle d'intelligence artificielle (**Machine Learning \- Régression Ridge**) pour anticiper le chiffre d'affaires futur, et restitue les indicateurs stratégiques à travers un dashboard interactif **Power BI**.

L'ensemble de l'infrastructure de stockage est conteneurisé à l'aide de **Docker**, garantissant une portabilité totale. De plus, le code respecte scrupuleusement les standards de sécurité modernes grâce à une gestion des configurations entièrement externalisée via variables d'environnement (.env).

## **🏗️ Architecture Technique & Workflow**

┌──────────────┐      ETL Script      ┌──────────────────┐  
│  data/       │─────────────────────►│ Docker Container │  
│  (train.csv) │  (load_data.py)      │ (PostgreSQL DB)  │  
└──────────────┘                      └──────────────────┘  
                                                ▲  
                                                │ Read / Write  
                                                ▼  
┌──────────────┐   Predictive Model   ┌──────────────────┐  
│  Power BI    │◄─────────────────────│  src/            │  
│  Dashboard   │   Direct SQL Connect │(forecast_model)  │  
└──────────────┘                      └──────────────────┘

1. **Extraction & Nettoyage (ETL) :** Collecte du dataset brut, casting des types (dates, text), normalisation des colonnes, traitement des valeurs manquantes et structuration en schéma en étoile (Star Schema).  
2. **Entreposage de Données (Data Warehousing) :** Modélisation et persistance des tables de dimensions (dim_customers, dim_products) et de faits (fact_sales) sur une instance PostgreSQL isolée dans Docker.  
3. **Machine Learning Prédictif :** Feature Engineering avancé, entraînement d'un modèle linéaire régularisé, génération de prévisions à 12 mois et injection transactionnelle sécurisée (TRUNCATE + INSERT) dans la table forecast_sales.  
4. **Business Intelligence (BI) :** Conception d'un rapport décisionnel connecté en temps réel à la base Docker pour une comparaison dynamique entre les performances réelles et les prévisions de l'IA.

## **📊 Schéma SQL (Dictionnaire de Données)**

L'entrepôt de données sous PostgreSQL implémente le schéma relationnel suivant :

### **🚀 Table de Faits : fact\_sales**

| Colonne       | Type      | Description                            | Clé             |
| :-------------| :---------| :--------------------------------------| :---------------|
| row_id        | INT       | Identifiant unique de la transaction   | PK              |
| order_id      | VARCHAR   | Référence de la commande               |                 |
| order_date    | TIMESTAMP | Date d'achat                           | FK (Calendrier) |
| ship_date     | TIMESTAMP | Date d'expédition                      |                 |
| customer_id   | VARCHAR   | Référence du client                    | FK              |
| product_id    | VARCHAR   | Référence du produit                   | FK              |
| total_revenue | DOUBLE    | Chiffre d'affaires généré par la ligne |                 |

### **🔮 Table Prédictive : forecast\_sales**

| Colonne            | Type      | Description                                | Clé |
| :------------------| :---------| :------------------------------------------| :---|
| forecast_date      | TIMESTAMP | Premier jour du mois de prédiction (2019)  | PK  |
| forecasted_revenue | DOUBLE    | Chiffre d'affaires mensuel estimé par l'IA |     |

## **📁 Structure du Dépôt**

L'arborescence réelle du projet sur GitHub est structurée ainsi :

sales_kag_project/  
├── data/  
│   └── train.csv                 # Dataset historique brut (9 800 lignes)  
├── database/  
│   └── schema.sql                # Script de création des tables relationnelles  
├── pbix/  
│   └── dashboard_sales.pbit      # Modèle de rapport Power BI (léger et sans données)  
├── src/  
│   ├── forecast_model.py         # Script d'entraînement Ridge & injection SQL (Docker)  
│   ├── load_data.py              # Script ETL de normalisation & alimentation initiale                       
├── .gitignore                    # Filtres d'exclusion Git (exclut venv, .env, etc.)  
└── requirements.txt              # Liste des dépendances de l'environnement virtuel

## **🛠️ Stack Technique**

* **Langage de programmation :** Python 3.13  
* **Data Engineering :** Pandas, NumPy, SQLAlchemy 2.0, Psycopg2  
* **Machine Learning :** Scikit-Learn (Ridge Regression)  
* **Conteneurisation & DB :** Docker & PostgreSQL  
* **Business Intelligence :** Power BI Desktop, Modélisation DAX (Table Calendrier dynamique)

## **🚀 Guide d'Installation et d'Utilisation**

### **1\. Clonage du Projet**

git clone [https://github.com/Abd-Elmouhib-Souri/sales_kag_project.git](https://github.com/Abd-Elmouhib-Souri/sales_kag_project.git)  
cd sales_kag_project

### **2\. Configuration de l'Environnement Virtuel & Dépendances**

# Activation de l'environnement virtuel sous Windows (PowerShell)  
.\venv\Scripts\activate

# Installation des packages requis  
pip install -r requirements.txt

### **3\. Gestion des Secrets & Configuration SQL**

Créez un fichier nommé .env à la racine de votre projet en vous basant sur la configuration suivante :

DB_USER=postgres  
DB_PASSWORD=votre_mot_de_passe_docker  
DB_HOST=localhost  
DB_PORT=5432  
DB_NAME=postgres

### **4\. Exécution du Pipeline**

* **Étape 1 : Initialisation de la Base & Processus ETL** Nettoie l'entrepôt de données et insère proprement les **793 clients**, **1 861 produits uniques** et les **9 800 lignes de transactions** :  
  python src/load_data.py

* **Étape 2 : Entraînement de l'IA & Prévisions** Extrait l'historique de Docker, entraîne le modèle de Machine Learning, génère les prévisions pour les 12 mois à venir et les injecte de façon sécurisée (anti-doublon avec vidage transactionnel) dans la base :  
  python src/forecast_model.py

## **📊 Restitution Visuelle & Insights (Power BI)**

Le rapport décisionnel fournit une visibilité complète à 360° sur la performance de l'entreprise :

* **Data Modeling de Pointe :** Schéma en étoile interconnecté avec une table Calendrier créée sur mesure en DAX, assurant une parfaite synchronisation temporelle entre les données réelles passées et les prévisions futures.  
* **Analyse Prédictive Clarifiée :** Graphique temporel affichant la courbe du Chiffre d'Affaires Réel s'enchaînant de manière fluide avec la courbe de prévision de l'IA (Année 2019), capturant fidèlement les pics saisonniers.  
* **KPIs Macro :** Suivi dynamique du Chiffre d'Affaires global (atteignant **$827.46K** sur la période globale filtrée), du volume total de commandes (**1 519**), et du portefeuille clients (**793** clients uniques).  
* **Analyse Sectorielle :** Segmentation fine du chiffre d'affaires par catégorie de produits (*Technology, Furniture, Office Supplies*).

## **🧑‍💻 Développeur**

* **Abd ELmouhib Souri**  
  * *Étudiant Ingénieur en 2ème année à l'ESPRIM, spécialisé en Data Science & Intelligence Artificielle*  
 


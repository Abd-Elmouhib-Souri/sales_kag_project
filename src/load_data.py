import os
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv  # Import pour la sécurité

# Chargement des variables d'environnement depuis le fichier .env
load_dotenv()

DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")

# Reconstruction sécurisée de l'URL avec le connecteur psycopg2
DATABASE_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Source unique des transactions : data/train.csv (l'ancien doublon src/train.csv a été supprimé).
# Chemin résolu depuis la racine du dépôt, quel que soit le dossier d'exécution.
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(REPO_ROOT, "data", "train.csv")

def read_transactions(path=DATA_PATH):
    """Lit le CSV et applique le même nettoyage que l'ETL.

    Réutilisée par src/evaluate_forecast.py pour que l'évaluation
    voie exactement les mêmes données que la base PostgreSQL.
    """
    df = pd.read_csv(path)
    # Normalisation des noms de colonnes : 'Order Date' -> 'order_date'
    df.columns = df.columns.str.lower().str.replace(' ', '_').str.replace('-', '_')
    # Dates au format jj/mm/aaaa dans le CSV source
    df['order_date'] = pd.to_datetime(df['order_date'], dayfirst=True, errors='coerce')
    df['ship_date'] = pd.to_datetime(df['ship_date'], dayfirst=True, errors='coerce')
    # On supprime les lignes dont la date de commande est illisible
    df = df.dropna(subset=['order_date'])
    # 'sales' devient 'total_revenue' (nom de la colonne dans fact_sales)
    return df.rename(columns={'sales': 'total_revenue'})

def get_db_engine():
    """Crée et renvoie le moteur de connexion SQLAlchemy."""
    try:
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            print("✓ Connexion à PostgreSQL réussie !")
        return engine
    except Exception as e:
        print(f"❌ Échec de la connexion : {e}")
        return None

if __name__ == "__main__":
    engine = get_db_engine()
    file_path = DATA_PATH

    if engine and os.path.exists(file_path):
        print(f"📖 Lecture de {os.path.relpath(file_path, REPO_ROOT)}...")

        try:
            # --- ÉTAPE 1 : LECTURE + NORMALISATION + DATES (fonction partagée) ---
            print("⚡ Découpage et conversion des données en cours...")
            df = read_transactions(file_path)

            # --- ÉTAPE 2 : EXTRACTION DES DIMENSIONS (Sans doublons) ---
            cols_customers = ['customer_id', 'customer_name', 'segment', 'country', 'city', 'state', 'region']
            dim_customers = df[cols_customers].drop_duplicates(subset=['customer_id'], keep='first')
            
            cols_products = ['product_id', 'category', 'sub_category', 'product_name']
            dim_products = df[cols_products].drop_duplicates(subset=['product_id'], keep='first')
            
            cols_sales = ['row_id', 'order_id', 'order_date', 'ship_date', 'ship_mode', 'customer_id', 'product_id', 'total_revenue']
            fact_sales = df[cols_sales]
            
            # --- ÉTAPE 3 : CHARGEMENT DANS POSTGRESQL ---
            print("🧹 Nettoyage de la base de données...")
            with engine.begin() as conn:
                conn.execute(text("TRUNCATE TABLE fact_sales CASCADE;"))
                conn.execute(text("TRUNCATE TABLE dim_customers CASCADE;"))
                conn.execute(text("TRUNCATE TABLE dim_products CASCADE;"))
                print("✓ Base de données nettoyée (Fresh start).")
            
            print("📥 Insertion dans 'dim_customers'...")
            dim_customers.to_sql(name="dim_customers", con=engine, if_exists='append', index=False)
            print(f"✓ {len(dim_customers)} clients uniques insérés.")
            
            print("📥 Insertion dans 'dim_products'...")
            dim_products.to_sql(name="dim_products", con=engine, if_exists='append', index=False)
            print(f"✓ {len(dim_products)} produits uniques insérés.")
            
            print("📥 Insertion dans 'fact_sales'...")
            fact_sales.to_sql(name="fact_sales", con=engine, if_exists='append', index=False)
            print(f"✓ {len(fact_sales)} lignes de ventes insérées.")
            
            print("\n🚀 Bravo ! Le pipeline ETL a fonctionné à 100%. Ta base de données est prête ! 🚀")
            
        except Exception as e:
            print("\n❌ ERREUR CRITIQUE DE LA BASE DE DONNÉES :")
            if hasattr(e, 'orig'):
                print(e.orig)
            else:
                print(e)
            
    else:
        print(f"⚠️ Impossible de lancer l'ETL. Vérifie la base ou la présence de {file_path}")
import os
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from sklearn.linear_model import Ridge
from dotenv import load_dotenv  # Import pour la sécurité

# Chargement des variables d'environnement depuis le fichier .env
load_dotenv()

def get_engine():
    """Crée le moteur SQLAlchemy à la demande (et non à l'import).

    Ainsi, src/evaluate_forecast.py peut importer preprocess_data() et
    build_features() sans avoir besoin d'une base PostgreSQL active.
    """
    # Identifiants lus depuis .env (jamais écrits en dur dans le code)
    # Driver explicite '+psycopg2' (installé par requirements.txt), comme dans load_data.py :
    # sans lui, SQLAlchemy >= 2.1 choisit par défaut 'psycopg' (v3), non installé.
    db_url = (
        f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
        f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
    )
    return create_engine(db_url)

def load_historical_data(engine):
    print("⏳ Extraction des données historiques depuis PostgreSQL...")
    query = "SELECT order_date, total_revenue FROM public.fact_sales"
    df = pd.read_sql(query, con=engine)
    return df

def preprocess_data(df):
    df['order_date'] = pd.to_datetime(df['order_date'])
    df = df.sort_values('order_date')
    df_monthly = df.set_index('order_date').resample('MS')['total_revenue'].sum().reset_index()
    df_monthly.columns = ['ds', 'y']
    return df_monthly

def build_features(df, is_training=True, total_hist_len=48):
    """Crée les variables de Tendance et de Saisonnalité"""
    df_feat = df.copy()
    
    # Feature 1 : La tendance (index séquentiel 0, 1, 2...)
    if is_training:
        df_feat['trend'] = np.arange(len(df_feat))
    else:
        # Pour le futur, on continue la suite logique après l'historique
        df_feat['trend'] = np.arange(total_hist_len, total_hist_len + len(df_feat))
        
    # Feature 2 : La saisonnalité mensuelle (1 à 12)
    df_feat['month'] = df_feat['ds'].dt.month
    
    # Création des variables pivots pour chaque mois (janvier, février...)
    for m in range(1, 13):
        df_feat[f'month_{m}'] = (df_feat['month'] == m).astype(int)
        
    # On supprime les colonnes brutes inutiles pour l'algorithme
    X = df_feat.drop(columns=['ds', 'y', 'month'], errors='ignore')
    return X

if __name__ == "__main__":
    # A. Connexion (créée ici seulement) puis chargement et nettoyage
    engine = get_engine()
    raw_data = load_historical_data(engine)
    ts_data = preprocess_data(raw_data)
    hist_len = len(ts_data)
    
    # B. Feature Engineering pour l'entraînement
    X_train = build_features(ts_data, is_training=True)
    y_train = ts_data['y']
    
    # C. Entraînement du modèle
    # Ridge (régression linéaire régularisée) sur tendance + indicatrices de mois.
    # Erreur hors échantillon mesurée séparément : voir src/evaluate_forecast.py
    print("🤖 Entraînement du modèle Ridge (tendance + mois)...")
    model = Ridge()
    model.fit(X_train, y_train)
    print("✅ Modèle entraîné avec succès.")
    
    # D. Génération des dates futures (2019)
    future_dates = pd.date_range(start="2019-01-01", end="2019-12-01", freq="MS")
    future_df = pd.DataFrame({'ds': future_dates, 'y': 0})
    
    # E. Prédiction
    X_future = build_features(future_df, is_training=False, total_hist_len=hist_len)
    predictions = model.predict(X_future)
    future_df['y'] = np.maximum(0, predictions)
    
    print("🔮 Prévisions générées pour l'année 2019.")
    
# -------------------------------------------------------------------------
    # F. PHASE 2 : INJECTION DANS DOCKER POSTGRESQL (ALIGNÉ & SÉCURISÉ)
    # -------------------------------------------------------------------------
    print("\n📥 Préparation de l'injection SQL dans Docker...")
    
    # Alignement parfait avec ton schéma de base : ['forecast_date', 'forecasted_revenue']
    db_export = future_df.rename(columns={
        'ds': 'forecast_date', 
        'y': 'forecasted_revenue'
    })
    
    # Importation locale de text pour l'exécution brute SQLAlchemy 2.0
    from sqlalchemy import text

    try:
        # Nettoyage de la table avant injection pour éviter la contrainte de clé unique (UniqueViolation)
        print("🧹 Nettoyage des anciennes prévisions dans 'forecast_sales'...")
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE public.forecast_sales CASCADE;"))
            print("✓ Table 'forecast_sales' nettoyée (Fresh start).")

        # Ré-injection des nouvelles prévisions propres
        db_export.to_sql(
            name='forecast_sales',
            con=engine,
            schema='public',
            if_exists='append',  # Ajoute proprement les nouvelles lignes après le TRUNCATE
            index=False
        )
        print("🚀 [SUCCESS] Les 12 mois de prévisions ont été injectés avec succès dans 'public.forecast_sales' !")
    except Exception as e:
        print(f"❌ Erreur lors de l'insertion SQL : {e}")
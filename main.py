from fastapi import FastAPI, Request, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
import sqlite3
import pandas as pd
import numpy as np

app = FastAPI()
templates = Jinja2Templates(directory="templates")

DB_NAME = "stat_desc_pro.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS collectes 
                     (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                      classe TEXT, libelle TEXT, valeur REAL)''')
    conn.commit()
    conn.close()

init_db()

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, filter_classe: str = None):
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM collectes", conn)
    conn.close()

    # 1. Système de filtre dynamique
    if filter_classe and filter_classe != "Toutes":
        df_filtered = df[df['classe'] == filter_classe]
    else:
        df_filtered = df

    stats = {}
    charts_data = {"labels": [], "values": [], "dist_labels": [], "dist_values": []}
    all_classes = df['classe'].unique().tolist() if not df.empty else []

    if not df_filtered.empty:
        v = df_filtered['valeur']
        # Calculs statistiques avancés
        stats = {
            "count": len(v),
            "moyenne": round(v.mean(), 3),
            "mediane": round(v.median(), 3),
            "ecart_type": round(v.std(), 3) if len(v) > 1 else 0,
            "variance": round(v.var(), 3) if len(v) > 1 else 0,
            "min": round(v.min(), 3),
            "max": round(v.max(), 3),
            "skewness": round(v.skew(), 3) if len(v) > 2 else 0,
            "kurtosis": round(v.kurtosis(), 3) if len(v) > 2 else 0,
            "etendue": round(v.max() - v.min(), 3)
        }
        
        # Données pour les graphiques (on utilise le df global pour comparer toutes les classes)
        if not df.empty:
            class_summary = df.groupby('classe')['valeur'].mean().round(2)
            charts_data["labels"] = class_summary.index.tolist()
            charts_data["values"] = class_summary.values.tolist()

            dist_summary = df['classe'].value_counts()
            charts_data["dist_labels"] = dist_summary.index.tolist()
            charts_data["dist_values"] = dist_summary.values.tolist()

    data_list = df_filtered.to_dict(orient="records")

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            "data_list": data_list,
            "stats": stats,
            "charts": charts_data,
            "all_classes": all_classes,
            "current_filter": filter_classe
        }
    )

# 2. Gestion intelligente : Ajout ou Modification
@app.post("/collecter")
async def collecter(
    classe: str = Form(...), 
    libelle: str = Form(...), 
    valeur: float = Form(...),
    item_id: str = Form("new") # Permet de savoir si on crée ou on modifie
):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    if item_id == "new":
        cursor.execute("INSERT INTO collectes (classe, libelle, valeur) VALUES (?, ?, ?)", 
                       (classe, libelle, valeur))
    else:
        cursor.execute("UPDATE collectes SET classe=?, libelle=?, valeur=? WHERE id=?", 
                       (classe, libelle, valeur, int(item_id)))
        
    conn.commit()
    conn.close()
    return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)

# 3. Exportation des données en CSV
@app.get("/export")
async def export_csv():
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM collectes", conn)
    conn.close()
    
    csv_data = df.to_csv(index=False)
    # Renvoie un fichier téléchargeable
    return Response(
        content=csv_data, 
        media_type="text/csv", 
        headers={"Content-Disposition": "attachment; filename=stat_desc_export.csv"}
    )

@app.get("/supprimer/{item_id}")
async def supprimer(item_id: int):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM collectes WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/reset")
async def reset_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM collectes")
    conn.commit()
    conn.close()
    return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
import streamlit as st
import pandas as pd
import os
import math
import requests
from datetime import datetime, timedelta
from fpdf import FPDF

# --- 1. CONFIGURATION ---
st.set_page_config(
    page_title="Cabo Negro Expert v4.9.6",
    layout="wide",
    page_icon="⛳",
    initial_sidebar_state="collapsed" 
)

# --- 2. STYLE CSS ---
st.markdown("""
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    .stAlert { border-radius: 12px; }
    .metric-box {
        background-color: #ffffff;
        padding: 15px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        text-align: center;
    }
    </style>
    """, unsafe_allow_html=True)

# --- 3. PARAMÈTRES & FICHIERS ---
STOCK_FILE = "stocks_magasin.csv"
LOG_FILE = "historique_sorties_2026.csv"
PLANNING_FILE = "Programme de traitement Phyto 2026.xlsx"
MATERIEL_FILE = "Entretien du parc materiel.xlsx"

CITY_LAT, CITY_LON = 35.78, -5.32
GDD_THRESHOLD = 200.0 
BASE_TEMP = 10.0

# --- 4. FONCTIONS TECHNIQUES ---

def get_weather():
    try:
        url = f"https://api.open-meteo.com/v1/forecast?latitude={CITY_LAT}&longitude={CITY_LON}&current=temperature_2m,relative_humidity_2m&timezone=auto"
        res = requests.get(url).json()
        t, h = res['current']['temperature_2m'], res['current']['relative_humidity_2m']
        x = -9.99 + (0.177 * t) + (0.061 * h)
        risk = round((math.exp(x)/(1+math.exp(x)))*100, 1)
        return t, h, risk
    except: return 22.0, 75.0, 15.0

def generate_phyto_pdf(produit, action, propriete, date_str, endroit):
    try:
        pdf = FPDF()
        pdf.add_page()
        GOLF_DARK = (34, 139, 34)   
        GOLF_LIGHT = (240, 255, 240) 

        pdf.set_fill_color(*GOLF_DARK)
        pdf.rect(0, 0, 210, 40, 'F')
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", 'B', 18)
        pdf.cell(0, 15, "ROYAL GOLF CABONEGRO", ln=True, align='C')
        pdf.set_font("helvetica", 'B', 11)
        pdf.cell(0, 5, "ORDRE D'APPLICATION TRAITEMENT PHYTOSANITAIRE", ln=True, align='C')
        
        pdf.ln(25)
        pdf.set_text_color(0, 0, 0)
        pdf.set_draw_color(*GOLF_DARK)

        items = [
            ("Date de l'application", str(date_str)),
            ("Zone traitee", str(endroit)),
            ("Produit programme", str(produit)),
            ("Nature de l'action", str(action)),
            ("Dosage / Propriete", str(propriete)),
            ("Nom de l'operateur", "........................................")
        ]
        
        for label, val in items:
            pdf.set_fill_color(*GOLF_LIGHT)
            pdf.set_font("helvetica", 'B', 10)
            pdf.cell(60, 10, f" {label}", border=1, fill=True)
            pdf.set_font("helvetica", '', 10)
            pdf.cell(130, 10, f" {val}", border=1, ln=True)

        pdf.ln(15)
        pdf.set_text_color(*GOLF_DARK)
        pdf.set_font("helvetica", 'B', 10)
        pdf.cell(95, 8, "Visa ROYAL GOLF CABONEGRO", border='TLR', align='C')
        pdf.cell(95, 8, "Visa ATELIER VERT", border='TLR', align='C', ln=True)
        pdf.cell(95, 25, "", border='BLR')
        pdf.cell(95, 25, "", border='BLR', ln=True)
        
        return bytes(pdf.output())
    except:
        return b"Erreur PDF"

def verifier_alertes_j3(df):
    alertes = []
    auj = pd.to_datetime(datetime.now().date())
    limite = auj + pd.Timedelta(days=3)
    col_date = next((c for c in df.columns if any(k in c.lower() for k in ["période", "periode", "date"])), None)
    if col_date:
        df[col_date] = pd.to_datetime(df[col_date], errors='coerce')
        proches = df[(df[col_date] >= auj) & (df[col_date] <= limite)]
        for _, row in proches.iterrows():
            if pd.notnull(row[col_date]):
                prod = row.get('Produit', row.get('Action', 'Traitement'))
                date_str = row[col_date].strftime('%d/%m/%Y')
                alertes.append({"p": prod, "a": row.get('Action','-'), "pr": row.get('Propriété','-'), "d": date_str})
    return alertes

# --- 5. LOGIQUE PRINCIPALE ---
st.title("⛳ Cabo Negro Expert v4.9.6")
temp, hum, sk_risk = get_weather()

tabs = st.tabs(["🦠 DOLLAR SPOT", "🌱 GDD", "💊 PLANIFICATION", "🚜 MATÉRIEL"])

# Historique
df_history = pd.DataFrame()
if os.path.exists(LOG_FILE):
    df_history = pd.read_csv(LOG_FILE)
    df_history['Date'] = pd.to_datetime(df_history['Date'], errors='coerce')
    df_history['Jour'] = df_history['Date'].dt.date

# --- TAB 1 : DOLLAR SPOT ---
with tabs[0]:
    st.header("🦠 Dollar Spot Tracker")
    risk_color = "green" if sk_risk < 20 else ("#FFD700" if sk_risk < 30 else "red")
    c1, c2, c3 = st.columns(3)
    c1.metric("Temp.", f"{temp}°C")
    c2.metric("Hum.", f"{hum}%")
    with c3:
        st.markdown(f'<div class="metric-box"><p style="color:grey;font-size:14px;">Indice Risque</p><h2 style="color:{risk_color};">{sk_risk}%</h2></div>', unsafe_allow_html=True)
    
    if sk_risk < 20.0: st.success(f"Risque Faible ({sk_risk}%). RAS")
    elif 20.0 <= sk_risk < 30.0: st.warning(f"Risque Modéré ({sk_risk}%) : Vigilance.")
    else: st.error(f"Risque Élevé ({sk_risk}%) : Seuil déclenchement.")
    
    if not df_history.empty:
        df_sk_daily = df_history[df_history['Produit'] == 'SK_TRACE'].groupby('Jour')['Quantite'].mean()
        st.line_chart(df_sk_daily, color="#0000FF")

# --- TAB 2 : GDD ---
with tabs[1]:
    st.header("🌱 GDD Primo Maxx")
    cumul_sauve = 0.0
    if os.path.exists(STOCK_FILE):
        df_s = pd.read_csv(STOCK_FILE)
        if not df_s.empty and "Produit" in df_s.columns:
            val = df_s.loc[df_s["Produit"] == "GDD_CUMUL", "Stock_Reel"]
            if not val.empty: cumul_sauve = float(val.values[0])
    
    nouveau_cumul = round(cumul_sauve + max(0, temp - BASE_TEMP), 1)
    val_color = "green" if nouveau_cumul < GDD_THRESHOLD else "red"
    st.markdown(f"### Cumul : <span style='color:{val_color};'>{nouveau_cumul}</span> / <span style='color:red;'>{GDD_THRESHOLD}</span>", unsafe_allow_html=True)
    st.progress(min(nouveau_cumul/GDD_THRESHOLD, 1.0))
    
    if st.button("💾 Enregistrer GDD"):
        pd.DataFrame([{"Produit": "GDD_CUMUL", "Stock_Reel": nouveau_cumul}]).to_csv(STOCK_FILE, index=False)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        log_entry = pd.DataFrame([{"Date": now_str, "Produit": "GDD_TRACE", "Quantite": nouveau_cumul, "Type": "SYNC"},
                                  {"Date": now_str, "Produit": "SK_TRACE", "Quantite": sk_risk, "Type": "SYNC"}])
        log_entry.to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        st.success("Synchronisé !")
        st.rerun()

    if not df_history.empty:
        df_g_daily = df_history[df_history['Produit'] == 'GDD_TRACE'].groupby('Jour')['Quantite'].max()
        if not df_g_daily.empty:
            st.subheader("Evolution GDD")
            st.line_chart(df_g_daily, color="#2e7d32")

# --- TAB 3 : PLANIFICATION ---
with tabs[2]:
    st.header("💊 Planification Phyto")
    if os.path.exists(PLANNING_FILE):
        try:
            xls = pd.ExcelFile(PLANNING_FILE)
            # NETTOYAGE RADICAL DU NOM POUR L'AFFICHAGE
            noms_f = []
            for s in xls.sheet_names:
                name = s.upper()
                if "VERT" in name or "LEGUME" in name:
                    noms_f.append("GREENS")
                else:
                    noms_f.append(s)
            
            choix = st.selectbox("Zone :", range(len(noms_f)), format_func=lambda x: noms_f[x])
            df_p = pd.read_excel(PLANNING_FILE, sheet_name=xls.sheet_names[choix], skiprows=3).dropna(how='all', axis=0)
            
            alertes = verifier_alertes_j3(df_p)
            if alertes:
                for a in alertes:
                    st.error(f"🚨 **ALERTE J-3 : {a['p']}** prévu le {a['d']}")
                    pdf_data = generate_phyto_pdf(a['p'], a['a'], a['pr'], a['d'], noms_f[choix])
                    st.download_button(label=f"📥 PDF Ordre : {a['p']}", data=pdf_data, file_name=f"Ordre_{a['p']}.pdf", mime="application/pdf")
            else:
                st.success("✅ Aucun traitement imminent.")
            st.dataframe(df_p, use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"Erreur d'affichage : {e}")

# --- TAB 4 : MATÉRIEL (ALERTES RÉACTIVÉES) ---
with tabs[3]:
    st.header("🚜 Maintenance Matériel")
    if os.path.exists(MATERIEL_FILE):
        try:
            xl_mat = pd.ExcelFile(MATERIEL_FILE)
            m_choisie = st.selectbox("Machine :", xl_mat.sheet_names)
            compteur = st.number_input(f"Heures actuelles ({m_choisie})", min_value=0, step=1)
            
            # Lecture du programme (on suppose que les fréquences sont en colonne A)
            df_m = pd.read_excel(MATERIEL_FILE, sheet_name=m_choisie, skiprows=6)
            col_h = df_m.columns[0] 
            
            found_alert = False
            for _, row in df_m.iterrows():
                try:
                    freq = int(row[col_h])
                    reste = freq - (compteur % freq)
                    
                    # Alerte J-10 (Orange)
                    if 0 < reste <= 10:
                        st.warning(f"⚠️ **VIGILANCE : Intervention {freq}h** prévue dans **{reste}h**")
                        found_alert = True
                    # Retard (Rouge)
                    elif reste == freq or reste > freq - 2: # Seuil pour retard
                        # Si on vient de dépasser de peu la fréquence
                        if (compteur % freq) < 5 and compteur > 0:
                            st.error(f"🚨 **URGENCE : Maintenance {freq}h à réaliser immédiatement !**")
                            found_alert = True
                except: continue
            
            if not found_alert:
                st.success("✅ Aucune maintenance immédiate à prévoir sur cette machine.")
                
            st.dataframe(df_m, use_container_width=True)
        except Exception as e:
            st.error(f"Erreur Fichier Matériel : {e}")
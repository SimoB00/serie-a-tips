import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from scipy.stats import poisson
import os

# Configurazione pagina
st.set_page_config(
    page_title="Serie A Tip & Stats Analyzer",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Stile CSS personalizzato
st.markdown("""
<style>
    .metric-card {
        background-color: #1E2129;
        border-radius: 10px;
        padding: 16px;
        border: 1px solid #2E3340;
        text-align: center;
    }
    .tip-badge {
        background-color: #133929;
        color: #2CEAA3;
        padding: 8px 14px;
        border-radius: 8px;
        font-weight: bold;
        border: 1px solid #2CEAA3;
        display: inline-block;
        margin: 4px;
    }
</style>
""", unsafe_allow_html=True)

DATA_FILE = "serie_a_storico.csv"

COL_MAP = {
    'Div': 'Campionato', 'Date': 'Data', 'Time': 'Ora',
    'HomeTeam': 'Squadra_Casa', 'AwayTeam': 'Squadra_Trasferta',
    'FTHG': 'Gol_Casa', 'FTAG': 'Gol_Trasferta', 'FTR': 'Esito_Finale',
    'HTHG': 'Gol_Casa_1T', 'HTAG': 'Gol_Trasferta_1T', 'HTR': 'Esito_1T',
    'HxG': 'xG_Casa', 'AxG': 'xG_Trasferta',
    'HS': 'Tiri_Totali_Casa', 'AS': 'Tiri_Totali_Trasferta',
    'HST': 'Tiri_In_Porta_Casa', 'AST': 'Tiri_In_Porta_Trasferta',
    'HF': 'Falli_Casa', 'AF': 'Falli_Trasferta',
    'HC': 'Angoli_Casa', 'AC': 'Angoli_Trasferta',
    'HY': 'Ammonizioni_Casa', 'AY': 'Ammonizioni_Trasferta',
    'HR': 'Espulsioni_Casa', 'AR': 'Espulsioni_Trasferta'
}

@st.cache_data
def carica_dati():
    df = pd.read_csv(DATA_FILE, encoding="utf-8-sig")
    df['Data_dt'] = pd.to_datetime(df['Data'], dayfirst=True, errors='coerce')
    df = df.dropna(subset=['Data_dt']).sort_values('Data_dt').reset_index(drop=True)
    return df

def aggiorna_stagione_corrente(codice_stagione="2627", nome_stagione="2026-2027"):
    url = f"https://www.football-data.co.uk/mmz4281/{codice_stagione}/I1.csv"
    df_new = pd.read_csv(url, encoding="utf-8-sig", on_bad_lines="skip")
    df_new = df_new.dropna(subset=['HomeTeam', 'AwayTeam']).copy()
    present_cols = [c for c in COL_MAP.keys() if c in df_new.columns]
    df_new = df_new[present_cols].rename(columns=COL_MAP)
    df_new.insert(0, 'Stagione', nome_stagione)
    df_new['Squadra_Casa'] = df_new['Squadra_Casa'].astype(str).str.strip()
    df_new['Squadra_Trasferta'] = df_new['Squadra_Trasferta'].astype(str).str.strip()

    df_old = pd.read_csv(DATA_FILE, encoding="utf-8-sig")
    df_old = df_old[df_old['Stagione'] != nome_stagione]
    df_merged = pd.concat([df_old, df_new], ignore_index=True)
    df_merged['Data_dt'] = pd.to_datetime(df_merged['Data'], dayfirst=True, errors='coerce')
    df_merged = df_merged.sort_values(['Data_dt', 'Squadra_Casa']).drop(columns=['Data_dt']).reset_index(drop=True)
    df_merged.to_csv(DATA_FILE, index=False, encoding="utf-8-sig")
    st.cache_data.clear()
    return len(df_new)

def media_pesata(valori, pesi):
    mask = ~np.isnan(valori) & ~np.isnan(pesi)
    if np.sum(pesi[mask]) == 0:
        return 0.0
    return float(np.sum(valori[mask] * pesi[mask]) / np.sum(pesi[mask]))

# Sidebar: Controlli e Aggiornamento
with st.sidebar:
    st.title("⚙️ Controlli Motore")
    st.write("Aggiorna l'archivio scaricando le ultime partite giocate in Serie A:")
    if st.button("🔄 Aggiorna Dati Serie A", use_container_width=True):
        with st.spinner("Scaricamento dati aggiornati in corso..."):
            try:
                n_partite = aggiorna_stagione_corrente()
                st.success(f"Aggiornato! ({n_partite} partite nella stagione 2026-2027)")
            except Exception as e:
                st.error(f"Errore durante l'aggiornamento: {e}")

    st.divider()
    anni_storico = st.slider(
        "Finestra storica (anni)",
        min_value=1,
        max_value=20,
        value=10,
        help="Quanti anni passati includere nel calcolo (le partite recenti pesano sempre di più)."
    )
    decadimento = st.select_slider(
        "Peso forma recente vs storico",
        options=["Bilanciato", "Forma Recente ( consigliato )", "Solo Ultimi Mesi"],
        value="Forma Recente ( consigliato )"
    )
    decay_map = {
        "Bilanciato": 0.0020,
        "Forma Recente ( consigliato )": 0.0040,
        "Solo Ultimi Mesi": 0.0080
    }
    lambda_decay = decay_map[decadimento]

# Caricamento dati
df_all = carica_dati()
data_max = df_all['Data_dt'].max()
data_min = data_max - pd.DateOffset(years=anni_storico)
df = df_all[df_all['Data_dt'] >= data_min].copy()

giorni_passati = (data_max - df['Data_dt']).dt.days.values
df['Peso'] = np.exp(-lambda_decay * giorni_passati)

# Intestazione principale
st.title("⚽ Analizzatore Match & Tip Serie A")
st.caption(f"Database attivo: {len(df_all)} partite totali | Ultimo match registrato: {data_max.strftime('%d/%m/%Y')}")

# Squadre recenti in cima per comodità
squadre_recenti = sorted(df_all[df_all['Stagione'].isin(['2025-2026', '2026-2027'])]['Squadra_Casa'].unique().tolist())
tutte_squadre = sorted(df_all['Squadra_Casa'].unique().tolist())
lista_scelta = squadre_recenti + [s for s in tutte_squadre if s not in squadre_recenti]

col_s1, col_s2 = st.columns(2)
with col_s1:
    idx_casa = lista_scelta.index("Inter") if "Inter" in lista_scelta else 0
    sq_casa = st.selectbox("🏠 Squadra di Casa", lista_scelta, index=idx_casa)
with col_s2:
    idx_trasf = lista_scelta.index("Juventus") if "Juventus" in lista_scelta else 1
    sq_trasf = st.selectbox("✈️ Squadra in Trasferta", lista_scelta, index=idx_trasf)

if sq_casa == sq_trasf:
    st.warning("Seleziona due squadre diverse per avviare il confronto.")
    st.stop()

# Calcoli statistici
df_tiri = df.dropna(subset=['Tiri_Totali_Casa', 'Tiri_Totali_Trasferta']).copy()

def calcola_atteso(col_casa, col_trasf):
    m_c = media_pesata(df_tiri[col_casa].values, df_tiri['Peso'].values)
    m_t = media_pesata(df_tiri[col_trasf].values, df_tiri['Peso'].values)
    c_rows = df_tiri[df_tiri['Squadra_Casa'] == sq_casa]
    t_rows = df_tiri[df_tiri['Squadra_Trasferta'] == sq_trasf]
    if len(c_rows) == 0 or len(t_rows) == 0 or m_c == 0 or m_t == 0:
        return m_c, m_t
    att_c = media_pesata(c_rows[col_casa].values, c_rows['Peso'].values) / m_c
    dif_t = media_pesata(t_rows[col_casa].values, t_rows['Peso'].values) / m_c
    att_t = media_pesata(t_rows[col_trasf].values, t_rows['Peso'].values) / m_t
    dif_c = media_pesata(c_rows[col_trasf].values, c_rows['Peso'].values) / m_t
    return att_c * dif_t * m_c, att_t * dif_c * m_t

gol_c, gol_t = calcola_atteso('Gol_Casa', 'Gol_Trasferta')
tiri_c, tiri_t = calcola_atteso('Tiri_Totali_Casa', 'Tiri_Totali_Trasferta')
porta_c, porta_t = calcola_atteso('Tiri_In_Porta_Casa', 'Tiri_In_Porta_Trasferta')
angoli_c, angoli_t = calcola_atteso('Angoli_Casa', 'Angoli_Trasferta')

# Matrice di Poisson
p1, px, p2, p_over25, p_gg = 0.0, 0.0, 0.0, 0.0, 0.0
risultati_esatti = []
for gc in range(9):
    for gt in range(9):
        p = poisson.pmf(gc, gol_c) * poisson.pmf(gt, gol_t)
        risultati_esatti.append((f"{gc}-{gt}", p))
        if gc > gt: p1 += p
        elif gc == gt: px += p
        else: p2 += p
        if (gc + gt) > 2.5: p_over25 += p
        if gc > 0 and gt > 0: p_gg += p

tot_p = p1 + px + p2
p1, px, p2 = (p1 / tot_p) * 100, (px / tot_p) * 100, (p2 / tot_p) * 100
p_over25, p_gg = p_over25 * 100, p_gg * 100
risultati_esatti.sort(key=lambda x: x[1], reverse=True)

st.divider()
st.subheader(f"📊 Probabilità Esito Finale: {sq_casa} vs {sq_trasf}")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric(f"1 ({sq_casa})", f"{p1:.1f}%")
c2.metric("X (Pareggio)", f"{px:.1f}%")
c3.metric(f"2 ({sq_trasf})", f"{p2:.1f}%")
c4.metric("Over 2.5 Gol", f"{p_over25:.1f}%")
c5.metric("Gol / Gol (GG)", f"{p_gg:.1f}%")

# Barra grafica probabilità 1X2
fig_1x2 = go.Figure()
fig_1x2.add_trace(go.Bar(y=['Esito'], x=[p1], name=f'1 - {sq_casa} ({p1:.1f}%)', orientation='h', marker_color='#2CEAA3', text=f"1: {p1:.1f}%", textposition='inside'))
fig_1x2.add_trace(go.Bar(y=['Esito'], x=[px], name=f'X - Pareggio ({px:.1f}%)', orientation='h', marker_color='#8D99AE', text=f"X: {px:.1f}%", textposition='inside'))
fig_1x2.add_trace(go.Bar(y=['Esito'], x=[p2], name=f'2 - {sq_trasf} ({p2:.1f}%)', orientation='h', marker_color='#EF476F', text=f"2: {p2:.1f}%", textposition='inside'))
fig_1x2.update_layout(barmode='stack', height=110, margin=dict(l=0, r=0, t=10, b=10), xaxis=dict(showticklabels=False, range=[0, 100]), yaxis=dict(showticklabels=False), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5))
st.plotly_chart(fig_1x2, use_container_width=True)

# Tip Automatici
st.subheader("🎯 Tip Suggeriti dal Modello")
tips = []
if p1 >= 55: tips.append(f"Vittoria {sq_casa} (1) — {p1:.1f}%")
elif p2 >= 55: tips.append(f"Vittoria {sq_trasf} (2) — {p2:.1f}%")
elif (p1 + px) >= 75: tips.append(f"Doppia Chance 1X — {p1+px:.1f}%")
elif (p2 + px) >= 75: tips.append(f"Doppia Chance X2 — {p2+px:.1f}%")

if p_over25 >= 58: tips.append(f"Over 2.5 Gol — {p_over25:.1f}%")
elif p_over25 <= 42: tips.append(f"Under 2.5 Gol — {100-p_over25:.1f}%")

if p_gg >= 58: tips.append(f"Entrambe Segnano (GG) — {p_gg:.1f}%")
if tiri_c >= 14.5: tips.append(f"{sq_casa} Over {np.floor(tiri_c - 1.5):.1f} Tiri Totali (Attesi: {tiri_c:.1f})")
if tiri_t >= 13.5: tips.append(f"{sq_trasf} Over {np.floor(tiri_t - 1.5):.1f} Tiri Totali (Attesi: {tiri_t:.1f})")
if porta_c >= 5.0: tips.append(f"{sq_casa} Over {np.floor(porta_c - 1.0):.1f} Tiri in Porta (Attesi: {porta_c:.1f})")
if porta_t >= 4.5: tips.append(f"{sq_trasf} Over {np.floor(porta_t - 1.0):.1f} Tiri in Porta (Attesi: {porta_t:.1f})")

if not tips:
    tips.append(f"Match equilibrato — Risultato esatto più probabile: {risultati_esatti[0][0]} ({risultati_esatti[0][1]*100:.1f}%)")

html_tips = "".join([f'<span class="tip-badge">✅ {t}</span>' for t in tips])
st.markdown(html_tips, unsafe_allow_html=True)

st.divider()

# Confronto Grafico Statistiche Attese
col_g1, col_g2 = st.columns([3, 2])

with col_g1:
    st.subheader("📈 Confronto Statistiche Attese")
    categorie = ['Calci d\'Angolo', 'Tiri in Porta', 'Tiri Totali', 'Gol Attesi (xG)']
    val_casa = [round(angoli_c, 1), round(porta_c, 1), round(tiri_c, 1), round(gol_c, 2)]
    val_trasf = [round(angoli_t, 1), round(porta_t, 1), round(tiri_t, 1), round(gol_t, 2)]

    fig_comp = go.Figure()
    fig_comp.add_trace(go.Bar(
        y=categorie, x=[-v for v in val_casa], name=sq_casa, orientation='h',
        marker_color='#2CEAA3', text=val_casa, textposition='outside'
    ))
    fig_comp.add_trace(go.Bar(
        y=categorie, x=val_trasf, name=sq_trasf, orientation='h',
        marker_color='#EF476F', text=val_trasf, textposition='outside'
    ))
    max_val = max(max(val_casa), max(val_trasf)) * 1.25
    fig_comp.update_layout(
        barmode='relative',
        xaxis=dict(range=[-max_val, max_val], showticklabels=False, zeroline=True, zerolinecolor='#555'),
        height=320,
        margin=dict(l=10, r=10, t=30, b=10),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5)
    )
    st.plotly_chart(fig_comp, use_container_width=True)

with col_g2:
    st.subheader("📋 Riepilogo Numerico")
    df_riepilogo = pd.DataFrame({
        "Statistica": ["Gol Attesi", "Tiri Totali", "Tiri in Porta", "Calci d'Angolo", "Totale Match (Casa+Trasf)"],
        sq_casa: [f"{gol_c:.2f}", f"{tiri_c:.1f}", f"{porta_c:.1f}", f"{angoli_c:.1f}", "-"],
        sq_trasf: [f"{gol_t:.2f}", f"{tiri_t:.1f}", f"{porta_t:.1f}", f"{angoli_t:.1f}", "-"],
        "Somma": [f"{gol_c+gol_t:.2f}", f"{tiri_c+tiri_t:.1f}", f"{porta_c+porta_t:.1f}", f"{angoli_c+angoli_t:.1f}", "-"]
    })
    st.dataframe(df_riepilogo.iloc[:4], hide_index=True, use_container_width=True)
    st.info(f"**Top 3 Risultati Esatti:** {risultati_esatti[0][0]} ({risultati_esatti[0][1]*100:.1f}%), {risultati_esatti[1][0]} ({risultati_esatti[1][1]*100:.1f}%), {risultati_esatti[2][0]} ({risultati_esatti[2][1]*100:.1f}%)")

st.divider()

# Ultime sfide dirette e forma recente
tab1, tab2, tab3 = st.tabs(["⚔️ Ultimi Scontri Diretti", f"🏠 Ultime 5 in Casa ({sq_casa})", f"✈️ Ultime 5 in Trasferta ({sq_trasf})"])

cols_view = ['Stagione', 'Data', 'Squadra_Casa', 'Gol_Casa', 'Gol_Trasferta', 'Squadra_Trasferta', 'Tiri_Totali_Casa', 'Tiri_Totali_Trasferta', 'Tiri_In_Porta_Casa', 'Tiri_In_Porta_Trasferta']

with tab1:
    h2h = df_all[((df_all['Squadra_Casa'] == sq_casa) & (df_all['Squadra_Trasferta'] == sq_trasf)) |
                 ((df_all['Squadra_Casa'] == sq_trasf) & (df_all['Squadra_Trasferta'] == sq_casa))].tail(10).iloc[::-1]
    st.dataframe(h2h[cols_view], hide_index=True, use_container_width=True)

with tab2:
    last_c = df_all[df_all['Squadra_Casa'] == sq_casa].tail(5).iloc[::-1]
    st.dataframe(last_c[cols_view], hide_index=True, use_container_width=True)

with tab3:
    last_t = df_all[df_all['Squadra_Trasferta'] == sq_trasf].tail(5).iloc[::-1]
    st.dataframe(last_t[cols_view], hide_index=True, use_container_width=True)

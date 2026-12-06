import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from scipy.stats import poisson
import urllib.request
import json
from datetime import datetime, timedelta, timezone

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

TEAM_NAME_MAP = {
    "Internazionale": "Inter",
    "Inter Milan": "Inter",
    "AC Milan": "Milan",
    "AS Roma": "Roma",
    "SS Lazio": "Lazio",
    "Hellas Verona": "Verona",
    "Atalanta BC": "Atalanta",
    "Bologna FC": "Bologna",
    "Bologna FC 1909": "Bologna",
    "Cagliari Calcio": "Cagliari",
    "Como 1907": "Como",
    "US Cremonese": "Cremonese",
    "Empoli FC": "Empoli",
    "ACF Fiorentina": "Fiorentina",
    "Frosinone Calcio": "Frosinone",
    "Genoa CFC": "Genoa",
    "Juventus FC": "Juventus",
    "US Lecce": "Lecce",
    "AC Monza": "Monza",
    "SSC Napoli": "Napoli",
    "Parma Calcio 1913": "Parma",
    "Parma Calcio": "Parma",
    "Pisa SC": "Pisa",
    "AC Pisa 1909": "Pisa",
    "US Sassuolo": "Sassuolo",
    "US Sassuolo Calcio": "Sassuolo",
    "Torino FC": "Torino",
    "Udinese Calcio": "Udinese",
    "Venezia FC": "Venezia",
    "Spezia Calcio": "Spezia",
    "US Salernitana 1919": "Salernitana",
    "Salernitana": "Salernitana",
    "UC Sampdoria": "Sampdoria",
    "Benevento Calcio": "Benevento",
    "FC Crotone": "Crotone",
    "SPAL": "Spal",
    "Brescia Calcio": "Brescia",
    "Palermo FC": "Palermo",
    "ChievoVerona": "Chievo"
}

def normalizza_squadra(nome):
    nome = str(nome).strip()
    if nome in TEAM_NAME_MAP:
        return TEAM_NAME_MAP[nome]
    for k, v in TEAM_NAME_MAP.items():
        if k.lower() == nome.lower():
            return v
    return nome

def calcola_codice_stagione_corrente():
    oggi = datetime.now()
    anno_inizio = oggi.year if oggi.month >= 7 else oggi.year - 1
    anno_fine = anno_inizio + 1
    codice = f"{str(anno_inizio)[-2:]}{str(anno_fine)[-2:]}"
    nome = f"{anno_inizio}-{anno_fine}"
    return codice, nome

@st.cache_data(ttl=3600)
def carica_dati():
    df = pd.read_csv(DATA_FILE, encoding="utf-8-sig")
    df['Data_dt'] = pd.to_datetime(df['Data'], dayfirst=True, errors='coerce')
    df = df.dropna(subset=['Data_dt']).sort_values('Data_dt').reset_index(drop=True)
    return df

def aggiorna_stagione_corrente():
    codice_stagione, nome_stagione = calcola_codice_stagione_corrente()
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
    return len(df_new), nome_stagione

def _estrai_eventi_espn(data_json, includi_giocate=True):
    partite = []
    for ev in data_json.get('events', []):
        status_state = ev.get('status', {}).get('type', {}).get('state', '')
        # Includi partite programmate ('pre'), in corso ('in') e, se richiesto, già concluse ('post') della giornata corrente
        if status_state in ['pre', 'in'] or (includi_giocate and status_state == 'post'):
            dt_str = ev.get('date', '')
            try:
                dt_utc = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
                dt_it = dt_utc + timedelta(hours=1)
                data_fmt = dt_it.strftime('%d/%m/%Y')
                ora_fmt = dt_it.strftime('%H:%M')
            except Exception:
                dt_utc = datetime.now(timezone.utc)
                data_fmt, ora_fmt = dt_str[:10], ""
            comps = ev.get('competitions', [{}])[0].get('competitors', [])
            home_raw, away_raw = "", ""
            home_score, away_score = "", ""
            for c in comps:
                if c.get('homeAway') == 'home':
                    home_raw = c.get('team', {}).get('displayName', '')
                    if status_state in ['post', 'in']:
                        home_score = str(c.get('score', ''))
                elif c.get('homeAway') == 'away':
                    away_raw = c.get('team', {}).get('displayName', '')
                    if status_state in ['post', 'in']:
                        away_score = str(c.get('score', ''))
            stato_label = "⏳ In programma"
            if status_state == 'in':
                stato_label = f"🔴 Live ({home_score}-{away_score})"
            elif status_state == 'post':
                stato_label = f"✅ Giocata ({home_score}-{away_score})"
            if home_raw and away_raw:
                partite.append({
                    'Data_dt': dt_utc,
                    'Data': data_fmt,
                    'Ora': ora_fmt,
                    'Casa': normalizza_squadra(home_raw),
                    'Trasferta': normalizza_squadra(away_raw),
                    'Stato': stato_label
                })
    return partite

@st.cache_data(ttl=1800)
def scarica_prossime_partite(giorni_indietro=3, giorni_avanti=25):
    """Scarica tutte le partite della giornata corrente (incluse quelle già giocate negli ultimi giorni) e quelle future."""
    oggi = datetime.now(timezone.utc)
    inizio = oggi - timedelta(days=giorni_indietro)
    fine = oggi + timedelta(days=giorni_avanti)
    date_range = f"{inizio.strftime('%Y%m%d')}-{fine.strftime('%Y%m%d')}"
    urls = [
        f"https://site.api.espn.com/apis/site/v2/sports/soccer/ita.1/scoreboard?dates={date_range}",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/ita.1/scoreboard"
    ]
    partite_map = {}
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            for p in _estrai_eventi_espn(data, includi_giocate=True):
                key = (p['Data'], p['Casa'], p['Trasferta'])
                partite_map[key] = p
        except Exception:
            continue

    partite = list(partite_map.values())
    partite.sort(key=lambda x: x['Data_dt'])
    return partite

def media_pesata(valori, pesi):
    mask = ~np.isnan(valori) & ~np.isnan(pesi)
    if np.sum(pesi[mask]) == 0:
        return 0.0
    return float(np.sum(valori[mask] * pesi[mask]) / np.sum(pesi[mask]))

def analizza_match(df_tiri, sq_casa, sq_trasf):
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
    if tot_p > 0:
        p1, px, p2 = (p1 / tot_p) * 100, (px / tot_p) * 100, (p2 / tot_p) * 100
    p_over25, p_gg = p_over25 * 100, p_gg * 100
    risultati_esatti.sort(key=lambda x: x[1], reverse=True)

    tips = []
    if p1 >= 55: tips.append(f"1 ({p1:.0f}%)")
    elif p2 >= 55: tips.append(f"2 ({p2:.0f}%)")
    elif (p1 + px) >= 75: tips.append(f"1X ({p1+px:.0f}%)")
    elif (p2 + px) >= 75: tips.append(f"X2 ({p2+px:.0f}%)")

    if p_over25 >= 58: tips.append(f"Over 2.5 ({p_over25:.0f}%)")
    elif p_over25 <= 42: tips.append(f"Under 2.5 ({100-p_over25:.0f}%)")

    if p_gg >= 58: tips.append(f"GG ({p_gg:.0f}%)")
    if tiri_c >= 14.5: tips.append(f"{sq_casa} Ov {np.floor(tiri_c - 1.5):.1f} Tiri")
    if tiri_t >= 13.5: tips.append(f"{sq_trasf} Ov {np.floor(tiri_t - 1.5):.1f} Tiri")
    if porta_c >= 5.0: tips.append(f"{sq_casa} Ov {np.floor(porta_c - 1.0):.1f} Tiri Porta")
    if porta_t >= 4.5: tips.append(f"{sq_trasf} Ov {np.floor(porta_t - 1.0):.1f} Tiri Porta")

    if not tips:
        tips.append(f"Equilibrata (RE: {risultati_esatti[0][0]})")

    return {
        'gol_c': gol_c, 'gol_t': gol_t,
        'tiri_c': tiri_c, 'tiri_t': tiri_t,
        'porta_c': porta_c, 'porta_t': porta_t,
        'angoli_c': angoli_c, 'angoli_t': angoli_t,
        'p1': p1, 'px': px, 'p2': p2,
        'p_over25': p_over25, 'p_gg': p_gg,
        'risultati_esatti': risultati_esatti,
        'tips': tips
    }

# Sidebar: Controlli e Aggiornamento
with st.sidebar:
    st.title("⚙️ Controlli Motore")
    st.write("Aggiorna i risultati conclusi e il calendario futuro:")
    if st.button("🔄 Aggiorna Dati & Calendario", use_container_width=True):
        with st.spinner("Scaricamento risultati e calendario in corso..."):
            try:
                n_partite, nome_st = aggiorna_stagione_corrente()
                st.cache_data.clear()
                st.success(f"Aggiornato! ({n_partite} partite giocate nella stagione {nome_st})")
            except Exception as e:
                st.warning(f"Storico non modificato ({e}), calendario aggiornato!")
                st.cache_data.clear()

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
df_tiri = df.dropna(subset=['Tiri_Totali_Casa', 'Tiri_Totali_Trasferta']).copy()

# Intestazione principale
st.title("⚽ Analizzatore Match & Tip Serie A")
st.caption(f"Database storico: {len(df_all)} partite | Ultimo risultato registrato: {data_max.strftime('%d/%m/%Y')}")

sezione_prossime, sezione_singola = st.tabs(["📅 Prossime Partite Serie A (Automatico)", "🔍 Confronto Dettagliato 2 Squadre"])

if "giornata_personalizzata" not in st.session_state:
    st.session_state.giornata_personalizzata = []

prossime_auto = scarica_prossime_partite(giorni_indietro=7, giorni_avanti=30)

# Unisci partite personalizzate aggiunte dall'utente + partite automatiche evitando duplicati
partite_combinate = []
chiavi_viste = set()
for p in st.session_state.giornata_personalizzata:
    k = (p['Data'], p['Casa'], p['Trasferta'])
    if k not in chiavi_viste:
        chiavi_viste.add(k)
        partite_combinate.append(p)
for p in prossime_auto:
    k = (p['Data'], p['Casa'], p['Trasferta'])
    if k not in chiavi_viste:
        chiavi_viste.add(k)
        partite_combinate.append(p)

squadre_recenti = sorted(df_all[df_all['Stagione'].isin(['2024-2025', '2025-2026', '2026-2027'])]['Squadra_Casa'].unique().tolist())
tutte_squadre = sorted(df_all['Squadra_Casa'].unique().tolist())
lista_scelta = squadre_recenti + [s for s in tutte_squadre if s not in squadre_recenti]

with sezione_prossime:
    st.subheader("🗓️ Partite della Giornata & Prossimi Turni")
    with st.expander("➕ Aggiungi manualmente una partita o tutta la giornata (es. Giornata 14, 15...)", expanded=False):
        st.markdown("**Caricamento rapido a blocchi o singola partita:**")
        col_a1, col_a2, col_a3, col_a4 = st.columns([2, 2, 1.5, 1.5])
        with col_a1:
            add_casa = st.selectbox("Casa", lista_scelta, key="add_casa_box")
        with col_a2:
            add_trasf = st.selectbox("Trasferta", lista_scelta, index=1 if len(lista_scelta) > 1 else 0, key="add_trasf_box")
        with col_a3:
            add_data = st.text_input("Data (gg/mm/aaaa)", value=datetime.now().strftime("%d/%m/%Y"))
        with col_a4:
            add_ora = st.text_input("Ora", value="20:45")
        c_btn1, c_btn2 = st.columns([1, 1])
        with c_btn1:
            if st.button("➕ Aggiungi partita alla lista", use_container_width=True):
                if add_casa != add_trasf:
                    st.session_state.giornata_personalizzata.append({
                        "Data": add_data,
                        "Ora": add_ora,
                        "Casa": add_casa,
                        "Trasferta": add_trasf,
                        "Stato": "📌 Aggiunta"
                    })
                    st.rerun()
                else:
                    st.warning("Scegli due squadre diverse.")
        with c_btn2:
            if st.session_state.giornata_personalizzata and st.button("🗑️ Svuota aggiunte manuali", use_container_width=True):
                st.session_state.giornata_personalizzata = []
                st.rerun()

        st.divider()
        st.markdown("**Oppure incolla più partite insieme (una per riga, es. `Inter - Milan`):**")
        testo_giornata = st.text_area(
            "Elenco partite giornata",
            placeholder="Inter - Milan\nNapoli - Roma\nJuventus - Atalanta",
            height=110,
            label_visibility="collapsed"
        )
        if st.button("📥 Importa tutte le righe incollate", use_container_width=True):
            aggiunte = 0
            for riga in testo_giornata.splitlines():
                riga_pulita = riga.strip()
                if not riga_pulita:
                    continue
                sep = None
                for candidato in [" vs ", " - ", " – ", " — ", ";", ","]:
                    if candidato in riga_pulita:
                        sep = candidato
                        break
                if sep:
                    parti = riga_pulita.split(sep, 1)
                    c_norm = normalizza_squadra(parti[0])
                    t_norm = normalizza_squadra(parti[1])
                    if c_norm and t_norm and c_norm != t_norm:
                        st.session_state.giornata_personalizzata.append({
                            "Data": add_data,
                            "Ora": add_ora,
                            "Casa": c_norm,
                            "Trasferta": t_norm,
                            "Stato": "📌 Giornata"
                        })
                        aggiunte += 1
            if aggiunte > 0:
                st.success(f"Aggiunte {aggiunte} partite!")
                st.rerun()
            else:
                st.warning("Nessuna riga valida trovata. Usa il formato `Casa - Trasferta` (una partita per riga).")

    if partite_combinate:
        righe_tab = []
        for m in partite_combinate:
            res = analizza_match(df_tiri, m['Casa'], m['Trasferta'])
            righe_tab.append({
                "Stato": m.get('Stato', '⏳ In programma'),
                "Data": m['Data'],
                "Ora": m['Ora'],
                "Casa": m['Casa'],
                "Trasferta": m['Trasferta'],
                "1 (%)": f"{res['p1']:.1f}%",
                "X (%)": f"{res['px']:.1f}%",
                "2 (%)": f"{res['p2']:.1f}%",
                "Over 2.5": f"{res['p_over25']:.1f}%",
                "Gol/Gol": f"{res['p_gg']:.1f}%",
                "Tiri Attesi": f"{res['tiri_c']:.1f} - {res['tiri_t']:.1f}",
                "Tiri Porta": f"{res['porta_c']:.1f} - {res['porta_t']:.1f}",
                "Tip Consigliati": " | ".join(res['tips'])
            })
        df_prossime = pd.DataFrame(righe_tab)
        st.dataframe(df_prossime, hide_index=True, use_container_width=True)
        st.caption("💡 Include le partite già disputate negli ultimi giorni della giornata e quelle future. Puoi selezionare qualsiasi match nella seconda scheda ('Confronto Dettagliato 2 Squadre') per vedere grafici e statistiche.")
    else:
        st.info("Nessuna partita trovata al momento nel feed automatico. Puoi aggiungerle da '➕ Aggiungi manualmente una partita' oppure usare la seconda scheda.")

with sezione_singola:
    default_casa = "Inter" if "Inter" in lista_scelta else lista_scelta[0]
    default_trasf = "Juventus" if "Juventus" in lista_scelta else lista_scelta[1]

    if partite_combinate:
        scelta_calendario = st.selectbox(
            "⚡ Selezione rapida dalle partite della giornata / prossime partite (oppure scegli manualmente sotto):",
            ["-- Selezione manuale --"] + [f"{m['Data']} ({m['Ora']}) - {m['Casa']} vs {m['Trasferta']} [{m.get('Stato', '')}]" for m in partite_combinate]
        )
        if scelta_calendario != "-- Selezione manuale --":
            idx_p = [f"{m['Data']} ({m['Ora']}) - {m['Casa']} vs {m['Trasferta']} [{m.get('Stato', '')}]" for m in partite_combinate].index(scelta_calendario)
            if partite_combinate[idx_p]['Casa'] in lista_scelta:
                default_casa = partite_combinate[idx_p]['Casa']
            if partite_combinate[idx_p]['Trasferta'] in lista_scelta:
                default_trasf = partite_combinate[idx_p]['Trasferta']

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        sq_casa = st.selectbox("🏠 Squadra di Casa", lista_scelta, index=lista_scelta.index(default_casa))
    with col_s2:
        sq_trasf = st.selectbox("✈️ Squadra in Trasferta", lista_scelta, index=lista_scelta.index(default_trasf))

    if sq_casa == sq_trasf:
        st.warning("Seleziona due squadre diverse per avviare il confronto.")
        st.stop()

    res = analizza_match(df_tiri, sq_casa, sq_trasf)
    p1, px, p2 = res['p1'], res['px'], res['p2']
    p_over25, p_gg = res['p_over25'], res['p_gg']
    gol_c, gol_t = res['gol_c'], res['gol_t']
    tiri_c, tiri_t = res['tiri_c'], res['tiri_t']
    porta_c, porta_t = res['porta_c'], res['porta_t']
    angoli_c, angoli_t = res['angoli_c'], res['angoli_t']
    risultati_esatti = res['risultati_esatti']

    st.divider()
    st.subheader(f"📊 Probabilità Esito Finale: {sq_casa} vs {sq_trasf}")

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(f"1 ({sq_casa})", f"{p1:.1f}%")
    c2.metric("X (Pareggio)", f"{px:.1f}%")
    c3.metric(f"2 ({sq_trasf})", f"{p2:.1f}%")
    c4.metric("Over 2.5 Gol", f"{p_over25:.1f}%")
    c5.metric("Gol / Gol (GG)", f"{p_gg:.1f}%")

    fig_1x2 = go.Figure()
    fig_1x2.add_trace(go.Bar(y=['Esito'], x=[p1], name=f'1 - {sq_casa} ({p1:.1f}%)', orientation='h', marker_color='#2CEAA3', text=f"1: {p1:.1f}%", textposition='inside'))
    fig_1x2.add_trace(go.Bar(y=['Esito'], x=[px], name=f'X - Pareggio ({px:.1f}%)', orientation='h', marker_color='#8D99AE', text=f"X: {px:.1f}%", textposition='inside'))
    fig_1x2.add_trace(go.Bar(y=['Esito'], x=[p2], name=f'2 - {sq_trasf} ({p2:.1f}%)', orientation='h', marker_color='#EF476F', text=f"2: {p2:.1f}%", textposition='inside'))
    fig_1x2.update_layout(barmode='stack', height=110, margin=dict(l=0, r=0, t=10, b=10), xaxis=dict(showticklabels=False, range=[0, 100]), yaxis=dict(showticklabels=False), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5))
    st.plotly_chart(fig_1x2, use_container_width=True)

    st.subheader("🎯 Tip Suggeriti dal Modello")
    tips_dettaglio = []
    if p1 >= 55: tips_dettaglio.append(f"Vittoria {sq_casa} (1) — {p1:.1f}%")
    elif p2 >= 55: tips_dettaglio.append(f"Vittoria {sq_trasf} (2) — {p2:.1f}%")
    elif (p1 + px) >= 75: tips_dettaglio.append(f"Doppia Chance 1X — {p1+px:.1f}%")
    elif (p2 + px) >= 75: tips_dettaglio.append(f"Doppia Chance X2 — {p2+px:.1f}%")

    if p_over25 >= 58: tips_dettaglio.append(f"Over 2.5 Gol — {p_over25:.1f}%")
    elif p_over25 <= 42: tips_dettaglio.append(f"Under 2.5 Gol — {100-p_over25:.1f}%")

    if p_gg >= 58: tips_dettaglio.append(f"Entrambe Segnano (GG) — {p_gg:.1f}%")
    if tiri_c >= 14.5: tips_dettaglio.append(f"{sq_casa} Over {np.floor(tiri_c - 1.5):.1f} Tiri Totali (Attesi: {tiri_c:.1f})")
    if tiri_t >= 13.5: tips_dettaglio.append(f"{sq_trasf} Over {np.floor(tiri_t - 1.5):.1f} Tiri Totali (Attesi: {tiri_t:.1f})")
    if porta_c >= 5.0: tips_dettaglio.append(f"{sq_casa} Over {np.floor(porta_c - 1.0):.1f} Tiri in Porta (Attesi: {porta_c:.1f})")
    if porta_t >= 4.5: tips_dettaglio.append(f"{sq_trasf} Over {np.floor(porta_t - 1.0):.1f} Tiri in Porta (Attesi: {porta_t:.1f})")

    if not tips_dettaglio:
        tips_dettaglio.append(f"Match equilibrato — Risultato esatto più probabile: {risultati_esatti[0][0]} ({risultati_esatti[0][1]*100:.1f}%)")

    html_tips = "".join([f'<span class="tip-badge">✅ {t}</span>' for t in tips_dettaglio])
    st.markdown(html_tips, unsafe_allow_html=True)

    st.divider()

    col_g1, col_g2 = st.columns([3, 2])

    with col_g1:
        st.subheader("📈 Confronto Statistiche Attese")
        categorie = ["Calci d'Angolo", 'Tiri in Porta', 'Tiri Totali', 'Gol Attesi (xG)']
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
            "Statistica": ["Gol Attesi", "Tiri Totali", "Tiri in Porta", "Calci d'Angolo"],
            sq_casa: [f"{gol_c:.2f}", f"{tiri_c:.1f}", f"{porta_c:.1f}", f"{angoli_c:.1f}"],
            sq_trasf: [f"{gol_t:.2f}", f"{tiri_t:.1f}", f"{porta_t:.1f}", f"{angoli_t:.1f}"],
            "Somma": [f"{gol_c+gol_t:.2f}", f"{tiri_c+tiri_t:.1f}", f"{porta_c+porta_t:.1f}", f"{angoli_c+angoli_t:.1f}"]
        })
        st.dataframe(df_riepilogo, hide_index=True, use_container_width=True)
        st.info(f"**Top 3 Risultati Esatti:** {risultati_esatti[0][0]} ({risultati_esatti[0][1]*100:.1f}%), {risultati_esatti[1][0]} ({risultati_esatti[1][1]*100:.1f}%), {risultati_esatti[2][0]} ({risultati_esatti[2][1]*100:.1f}%)")

    st.divider()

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

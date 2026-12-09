import io
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from scipy.stats import poisson
import urllib.request
import json
import re
from datetime import datetime, timedelta, timezone

# Configurazione pagina
st.set_page_config(
    page_title="Serie A Tip & Stats Analyzer",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Stile CSS personalizzato
st.markdown('''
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
    .bet-builder-box {
        background: linear-gradient(135deg, #182232 0%, #1E293B 100%);
        border: 1px solid #38BDF8;
        border-radius: 12px;
        padding: 16px 20px;
        margin-top: 8px;
        margin-bottom: 12px;
    }
    .bb-leg {
        background-color: #0F172A;
        color: #7DD3FC;
        padding: 7px 13px;
        border-radius: 8px;
        font-weight: 600;
        border: 1px solid #0284C7;
        display: inline-block;
        margin: 4px 6px 4px 0;
    }
</style>
''', unsafe_allow_html=True)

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
    df['Squadra_Casa'] = df['Squadra_Casa'].astype(str).str.strip().apply(normalizza_squadra)
    df['Squadra_Trasferta'] = df['Squadra_Trasferta'].astype(str).str.strip().apply(normalizza_squadra)
    df = df.dropna(subset=['Data_dt']).sort_values('Data_dt').reset_index(drop=True)
    return df

def aggiorna_stagione_corrente(scrivi_file=True):
    codice_stagione, nome_stagione = calcola_codice_stagione_corrente()
    url = f"https://www.football-data.co.uk/mmz4281/{codice_stagione}/I1.csv"
    df_new = pd.read_csv(url, encoding="utf-8-sig", on_bad_lines="skip")
    df_new = df_new.dropna(subset=['HomeTeam', 'AwayTeam']).copy()
    present_cols = [c for c in COL_MAP.keys() if c in df_new.columns]
    df_new = df_new[present_cols].rename(columns=COL_MAP)
    df_new.insert(0, 'Stagione', nome_stagione)
    df_new['Squadra_Casa'] = df_new['Squadra_Casa'].astype(str).str.strip().apply(normalizza_squadra)
    df_new['Squadra_Trasferta'] = df_new['Squadra_Trasferta'].astype(str).str.strip().apply(normalizza_squadra)

    df_old = pd.read_csv(DATA_FILE, encoding="utf-8-sig")
    df_old = df_old[df_old['Stagione'] != nome_stagione]
    df_merged = pd.concat([df_old, df_new], ignore_index=True)
    df_merged['Data_dt'] = pd.to_datetime(df_merged['Data'], dayfirst=True, errors='coerce')
    df_merged = df_merged.sort_values(['Data_dt', 'Squadra_Casa']).drop(columns=['Data_dt']).reset_index(drop=True)
    if scrivi_file:
        try:
            df_merged.to_csv(DATA_FILE, index=False, encoding="utf-8-sig")
        except Exception:
            pass
    st.cache_data.clear()
    return len(df_new), nome_stagione

@st.cache_data(ttl=900)
def sincronizza_automatica_stagione():
    # Sincronizza automaticamente i risultati più recenti di Football-Data senza bloccare l'avvio se la rete è lenta.
    try:
        return aggiorna_stagione_corrente(scrivi_file=True)
    except Exception:
        return None, None

def _estrai_statistiche_boxscore_espn(summary_json, casa_norm, trasf_norm):
    # Estrae statistiche di gara (Tiri Totali, Tiri in Porta, Angoli, Ammonizioni, Falli) dal boxscore ESPN.
    stats = {
        'Tiri_Totali_Casa': np.nan, 'Tiri_Totali_Trasferta': np.nan,
        'Tiri_In_Porta_Casa': np.nan, 'Tiri_In_Porta_Trasferta': np.nan,
        'Angoli_Casa': np.nan, 'Angoli_Trasferta': np.nan,
        'Ammonizioni_Casa': np.nan, 'Ammonizioni_Trasferta': np.nan,
        'Falli_Casa': np.nan, 'Falli_Trasferta': np.nan,
    }
    boxscore = summary_json.get('boxscore', {})
    teams_block = boxscore.get('teams', [])
    if not isinstance(teams_block, list) or len(teams_block) < 2:
        return stats

    def _to_float(val):
        if val is None:
            return np.nan
        s = str(val).strip()
        if not s or s.lower() in ['nan', 'none', '-', 'n/a']:
            return np.nan
        m = re.search(r"[-+]?[0-9]+(?:\.[0-9]+)?", s)
        return float(m.group(0)) if m else np.nan

    for idx_t, t_entry in enumerate(teams_block):
        team_info = t_entry.get('team', {})
        display_name = normalizza_squadra(team_info.get('displayName', '')).lower()
        home_away = str(t_entry.get('homeAway', '')).lower()

        if home_away == 'home' or display_name == casa_norm.lower():
            lato = 'Casa'
        elif home_away == 'away' or display_name == trasf_norm.lower():
            lato = 'Trasferta'
        else:
            lato = 'Casa' if idx_t == 0 else 'Trasferta'

        for st_item in t_entry.get('statistics', []):
            nome_stat = " ".join(str(
                st_item.get('name') or st_item.get('label') or st_item.get('displayName') or ''
            ).lower().split())
            val_num = _to_float(st_item.get('displayValue') if st_item.get('displayValue') is not None else st_item.get('value'))
            if np.isnan(val_num):
                continue

            if any(k in nome_stat for k in ['total shots', 'shots total', 'tiri totali']) or nome_stat == 'shots':
                stats[f'Tiri_Totali_{lato}'] = val_num
            elif any(k in nome_stat for k in ['shots on target', 'shots on goal', 'tiri in porta', 'on target']):
                stats[f'Tiri_In_Porta_{lato}'] = val_num
            elif any(k in nome_stat for k in ['corner kicks', 'corners', "calci d'angolo", 'angoli']):
                stats[f'Angoli_{lato}'] = val_num
            elif any(k in nome_stat for k in ['yellow cards', 'ammonizioni', 'cartellini gialli']):
                stats[f'Ammonizioni_{lato}'] = val_num
            elif any(k in nome_stat for k in ['fouls committed', 'fouls', 'falli']):
                stats[f'Falli_{lato}'] = val_num

    return stats

def _recupera_statistiche_evento_espn(event_id, casa_norm, trasf_norm):
    # Scarica il dettaglio del singolo match ESPN e restituisce le statistiche disponibili.
    vuote = {
        'Tiri_Totali_Casa': np.nan, 'Tiri_Totali_Trasferta': np.nan,
        'Tiri_In_Porta_Casa': np.nan, 'Tiri_In_Porta_Trasferta': np.nan,
        'Angoli_Casa': np.nan, 'Angoli_Trasferta': np.nan,
        'Ammonizioni_Casa': np.nan, 'Ammonizioni_Trasferta': np.nan,
        'Falli_Casa': np.nan, 'Falli_Trasferta': np.nan,
    }
    if not event_id:
        return vuote
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/ita.1/summary?event={event_id}"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=6) as resp:
            summary_data = json.loads(resp.read().decode('utf-8'))
        return _estrai_statistiche_boxscore_espn(summary_data, casa_norm, trasf_norm)
    except Exception:
        return vuote

def _estrai_eventi_espn(data_json, includi_giocate=True, arricchisci_statistiche=True):
    partite = []
    for ev in data_json.get('events', []):
        event_id = str(ev.get('id', '')).strip()
        status_state = ev.get('status', {}).get('type', {}).get('state', '')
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
            home_score, away_score = None, None
            for c in comps:
                if c.get('homeAway') == 'home':
                    home_raw = c.get('team', {}).get('displayName', '')
                    if status_state in ['post', 'in']:
                        try:
                            home_score = int(str(c.get('score', '')).strip())
                        except Exception:
                            home_score = None
                elif c.get('homeAway') == 'away':
                    away_raw = c.get('team', {}).get('displayName', '')
                    if status_state in ['post', 'in']:
                        try:
                            away_score = int(str(c.get('score', '')).strip())
                        except Exception:
                            away_score = None
            stato_label = "⏳ In programma"
            if status_state == 'in':
                hc = home_score if home_score is not None else 0
                ac = away_score if away_score is not None else 0
                stato_label = f"🔴 Live ({hc}-{ac})"
            elif status_state == 'post':
                hc = home_score if home_score is not None else 0
                ac = away_score if away_score is not None else 0
                stato_label = f"✅ Giocata ({hc}-{ac})"
            if home_raw and away_raw:
                casa_norm = normalizza_squadra(home_raw)
                trasf_norm = normalizza_squadra(away_raw)
                stats_match = {
                    'Tiri_Totali_Casa': np.nan, 'Tiri_Totali_Trasferta': np.nan,
                    'Tiri_In_Porta_Casa': np.nan, 'Tiri_In_Porta_Trasferta': np.nan,
                    'Angoli_Casa': np.nan, 'Angoli_Trasferta': np.nan,
                    'Ammonizioni_Casa': np.nan, 'Ammonizioni_Trasferta': np.nan,
                    'Falli_Casa': np.nan, 'Falli_Trasferta': np.nan,
                }
                if arricchisci_statistiche and status_state == 'post' and event_id:
                    stats_match = _recupera_statistiche_evento_espn(event_id, casa_norm, trasf_norm)
                riga_p = {
                    'event_id': event_id,
                    'Data_dt': dt_utc,
                    'Data': data_fmt,
                    'Ora': ora_fmt,
                    'Casa': casa_norm,
                    'Trasferta': trasf_norm,
                    'Stato': stato_label,
                    'Stato_raw': status_state,
                    'Gol_Casa_live': home_score,
                    'Gol_Trasferta_live': away_score
                }
                riga_p.update(stats_match)
                partite.append(riga_p)
    return partite

@st.cache_data(ttl=1800)
def scarica_prossime_partite(giorni_indietro=7, giorni_avanti=14):
    # Scarica automaticamente tutte le partite della giornata corrente e dei prossimi turni.
    oggi = datetime.now(timezone.utc)
    partite_map = {}

    try:
        req = urllib.request.Request(
            "https://site.api.espn.com/apis/site/v2/sports/soccer/ita.1/scoreboard",
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        for p in _estrai_eventi_espn(data, includi_giocate=True):
            partite_map[(p['Data'], p['Casa'], p['Trasferta'])] = p
    except Exception:
        pass

    for offset in range(-giorni_indietro, giorni_avanti + 1):
        giorno_str = (oggi + timedelta(days=offset)).strftime('%Y%m%d')
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/ita.1/scoreboard?dates={giorno_str}"
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            for p in _estrai_eventi_espn(data, includi_giocate=True):
                partite_map[(p['Data'], p['Casa'], p['Trasferta'])] = p
        except Exception:
            continue

    partite = list(partite_map.values())
    partite.sort(key=lambda x: x['Data_dt'])
    return partite

def valuta_tip_su_match(tip_str, gc, gt, hs, ast_shots, hst, ast_ot, hc_ang, ac_ang, hc_amm, ac_amm, hc_falli, ac_falli, sq_casa, sq_trasf):
    # Verifica se un singolo tip testuale è andato a segno dato il risultato e le statistiche reali.
    tip_clean = str(tip_str).strip()
    casa_norm = normalizza_squadra(sq_casa).lower()
    trasf_norm = normalizza_squadra(sq_trasf).lower()

    def _ruolo_squadra(testo):
        t_low = normalizza_squadra(testo).lower()
        if t_low.startswith(casa_norm + " "):
            return "casa"
        if t_low.startswith(trasf_norm + " "):
            return "trasferta"
        return None

    def _val_valido(v):
        return v is not None and not (isinstance(v, float) and np.isnan(v))

    tot_gol = gc + gt
    tot_ang = (hc_ang + ac_ang) if (_val_valido(hc_ang) and _val_valido(ac_ang)) else np.nan
    tot_amm = (hc_amm + ac_amm) if (_val_valido(hc_amm) and _val_valido(ac_amm)) else np.nan
    tot_falli = (hc_falli + ac_falli) if (_val_valido(hc_falli) and _val_valido(ac_falli)) else np.nan

    if re.match(r"^1\b", tip_clean):
        return bool(gc > gt)
    if re.match(r"^2\b", tip_clean):
        return bool(gt > gc)
    if re.match(r"^1X\b", tip_clean):
        return bool(gc >= gt)
    if re.match(r"^X2\b", tip_clean):
        return bool(gt >= gc)
    if re.match(r"^Over\s+2\.5\b", tip_clean):
        return bool(tot_gol > 2.5)
    if re.match(r"^Under\s+2\.5\b", tip_clean):
        return bool(tot_gol < 2.5)
    if re.match(r"^GG\b", tip_clean):
        return bool((gc > 0) and (gt > 0))

    m_falli_sq = re.search(r"\b(Ov|Un)\s+([0-9]+(?:\.[0-9]+)?)\s+Falli\b", tip_clean)
    if m_falli_sq:
        lato = m_falli_sq.group(1)
        soglia = float(m_falli_sq.group(2))
        ruolo = _ruolo_squadra(tip_clean)
        if ruolo == "casa":
            return None if not _val_valido(hc_falli) else bool(hc_falli > soglia if lato == "Ov" else hc_falli < soglia)
        if ruolo == "trasferta":
            return None if not _val_valido(ac_falli) else bool(ac_falli > soglia if lato == "Ov" else ac_falli < soglia)

    m_falli_tot = re.search(r"\b(Over|Under)\s+([0-9]+(?:\.[0-9]+)?)\s+Falli\b", tip_clean)
    if m_falli_tot:
        lato = m_falli_tot.group(1)
        soglia = float(m_falli_tot.group(2))
        if not _val_valido(tot_falli):
            return None
        return bool(tot_falli > soglia if lato == "Over" else tot_falli < soglia)

    m_amm_tot = re.search(r"\b(Over|Under)\s+([0-9]+(?:\.[0-9]+)?)\s+Ammonizioni\b", tip_clean)
    if m_amm_tot:
        lato = m_amm_tot.group(1)
        soglia = float(m_amm_tot.group(2))
        if not _val_valido(tot_amm):
            return None
        return bool(tot_amm > soglia if lato == "Over" else tot_amm < soglia)

    m_ang_sq = re.search(r"\b(Ov|Un)\s+([0-9]+(?:\.[0-9]+)?)\s+Angoli\b", tip_clean)
    if m_ang_sq:
        lato = m_ang_sq.group(1)
        soglia = float(m_ang_sq.group(2))
        ruolo = _ruolo_squadra(tip_clean)
        if ruolo == "casa":
            return None if not _val_valido(hc_ang) else bool(hc_ang > soglia if lato == "Ov" else hc_ang < soglia)
        if ruolo == "trasferta":
            return None if not _val_valido(ac_ang) else bool(ac_ang > soglia if lato == "Ov" else ac_ang < soglia)

    m_ang_tot = re.search(r"\b(Over|Under)\s+([0-9]+(?:\.[0-9]+)?)\s+Angoli\b", tip_clean)
    if m_ang_tot:
        lato = m_ang_tot.group(1)
        soglia = float(m_ang_tot.group(2))
        if not _val_valido(tot_ang):
            return None
        return bool(tot_ang > soglia if lato == "Over" else tot_ang < soglia)

    m_tp_sq = re.search(r"\b(Ov|Un)\s+([0-9]+(?:\.[0-9]+)?)\s+Tiri Porta\b", tip_clean)
    if m_tp_sq:
        lato = m_tp_sq.group(1)
        soglia = float(m_tp_sq.group(2))
        ruolo = _ruolo_squadra(tip_clean)
        if ruolo == "casa":
            return None if not _val_valido(hst) else bool(hst > soglia if lato == "Ov" else hst < soglia)
        if ruolo == "trasferta":
            return None if not _val_valido(ast_ot) else bool(ast_ot > soglia if lato == "Ov" else ast_ot < soglia)

    m_tiri_sq = re.search(r"\b(Ov|Un)\s+([0-9]+(?:\.[0-9]+)?)\s+Tiri\b", tip_clean)
    if m_tiri_sq:
        lato = m_tiri_sq.group(1)
        soglia = float(m_tiri_sq.group(2))
        ruolo = _ruolo_squadra(tip_clean)
        if ruolo == "casa":
            return None if not _val_valido(hs) else bool(hs > soglia if lato == "Ov" else hs < soglia)
        if ruolo == "trasferta":
            return None if not _val_valido(ast_shots) else bool(ast_shots > soglia if lato == "Ov" else ast_shots < soglia)

    if tip_clean.startswith("Combo MG: "):
        m_combo = re.search(r"Combo MG:\s*(.+?)\s+(MG\s+[0-9]-[0-9])\s*\+\s*(.+?)\s+(MG\s+[0-9]-[0-9])", tip_clean)
        if m_combo:
            sq_c_txt, mg_c_code, sq_t_txt, mg_t_code = m_combo.groups()
            r_c = _ruolo_squadra(sq_c_txt + " x")
            r_t = _ruolo_squadra(sq_t_txt + " x")
            val_c = gc if r_c == "casa" else (gt if r_c == "trasferta" else None)
            val_t = gt if r_t == "trasferta" else (gc if r_t == "casa" else None)
            if val_c is None or val_t is None:
                return None
            intervalli = {"MG 1-2": (1, 2), "MG 1-3": (1, 3), "MG 2-3": (2, 3), "MG 2-4": (2, 4)}
            if mg_c_code in intervalli and mg_t_code in intervalli:
                lc, hc = intervalli[mg_c_code]
                lt, ht = intervalli[mg_t_code]
                return bool((lc <= int(val_c) <= hc) and (lt <= int(val_t) <= ht))
        return None

    m_mg_tot = re.search(r"^Match\s+(MG\s+[0-9]-[0-9])\b", tip_clean)
    if m_mg_tot:
        mg_code = m_mg_tot.group(1)
        intervalli_tot = {"MG 1-3": (1, 3), "MG 2-4": (2, 4), "MG 2-5": (2, 5)}
        if mg_code in intervalli_tot:
            lo, hi = intervalli_tot[mg_code]
            return bool(lo <= int(tot_gol) <= hi)

    m_mg_sq = re.search(r"\b(MG\s+[0-9]-[0-9])\b", tip_clean)
    if m_mg_sq:
        mg_code = m_mg_sq.group(1)
        intervalli = {"MG 1-2": (1, 2), "MG 1-3": (1, 3), "MG 2-3": (2, 3), "MG 2-4": (2, 4)}
        if mg_code in intervalli:
            lo, hi = intervalli[mg_code]
            ruolo = _ruolo_squadra(tip_clean)
            if ruolo == "casa":
                return bool(lo <= int(gc) <= hi)
            if ruolo == "trasferta":
                return bool(lo <= int(gt) <= hi)

    return None

@st.cache_data(show_spinner=False)
def calcola_backtest_stagione(df_storico_json, stagione_target, lambda_val, max_match=120, partite_giocate_recenti_json=None):
    # Calcola l'esito dei Tip sulle partite già concluse della stagione selezionata usando solo i dati precedenti a ciascun match.
    df_s = pd.read_json(io.StringIO(df_storico_json))
    df_s['Data_dt'] = pd.to_datetime(df_s['Data_dt'], errors='coerce')
    df_s = df_s.dropna(subset=['Data_dt']).sort_values('Data_dt').reset_index(drop=True)

    valid_full = df_s.dropna(subset=['Gol_Casa', 'Gol_Trasferta']).reset_index(drop=True)

    if partite_giocate_recenti_json:
        try:
            df_rec = pd.read_json(io.StringIO(partite_giocate_recenti_json))
            if not df_rec.empty:
                df_rec['Data_dt'] = pd.to_datetime(df_rec['Data_dt'], errors='coerce')
                esistenti = set(zip(
                    valid_full['Data'].astype(str),
                    valid_full['Squadra_Casa'].astype(str).apply(normalizza_squadra),
                    valid_full['Squadra_Trasferta'].astype(str).apply(normalizza_squadra)
                ))
                nuove_righe = []
                for _, r_rec in df_rec.iterrows():
                    chiave = (
                        str(r_rec.get('Data', '')),
                        normalizza_squadra(r_rec.get('Casa', '')),
                        normalizza_squadra(r_rec.get('Trasferta', ''))
                    )
                    if chiave not in esistenti and pd.notna(r_rec.get('Gol_Casa_live')) and pd.notna(r_rec.get('Gol_Trasferta_live')):
                        def _num_or_nan(col):
                            v = r_rec.get(col, np.nan)
                            return float(v) if pd.notna(v) else np.nan

                        nuove_righe.append({
                            'Stagione': stagione_target,
                            'Data': str(r_rec.get('Data', '')),
                            'Data_dt': r_rec['Data_dt'],
                            'Squadra_Casa': chiave[1],
                            'Squadra_Trasferta': chiave[2],
                            'Gol_Casa': float(r_rec['Gol_Casa_live']),
                            'Gol_Trasferta': float(r_rec['Gol_Trasferta_live']),
                            'Tiri_Totali_Casa': _num_or_nan('Tiri_Totali_Casa'),
                            'Tiri_Totali_Trasferta': _num_or_nan('Tiri_Totali_Trasferta'),
                            'Tiri_In_Porta_Casa': _num_or_nan('Tiri_In_Porta_Casa'),
                            'Tiri_In_Porta_Trasferta': _num_or_nan('Tiri_In_Porta_Trasferta'),
                            'Angoli_Casa': _num_or_nan('Angoli_Casa'),
                            'Angoli_Trasferta': _num_or_nan('Angoli_Trasferta'),
                            'Ammonizioni_Casa': _num_or_nan('Ammonizioni_Casa'),
                            'Ammonizioni_Trasferta': _num_or_nan('Ammonizioni_Trasferta'),
                            'Falli_Casa': _num_or_nan('Falli_Casa'),
                            'Falli_Trasferta': _num_or_nan('Falli_Trasferta')
                        })
                mappa_stat_rec = {}
                for _, r_rec in df_rec.iterrows():
                    if pd.notna(r_rec.get('Gol_Casa_live')) and pd.notna(r_rec.get('Gol_Trasferta_live')):
                        chiave = (
                            str(r_rec.get('Data', '')),
                            normalizza_squadra(r_rec.get('Casa', '')),
                            normalizza_squadra(r_rec.get('Trasferta', ''))
                        )
                        mappa_stat_rec[chiave] = r_rec

                stat_cols = [
                    'Tiri_Totali_Casa', 'Tiri_Totali_Trasferta',
                    'Tiri_In_Porta_Casa', 'Tiri_In_Porta_Trasferta',
                    'Angoli_Casa', 'Angoli_Trasferta',
                    'Ammonizioni_Casa', 'Ammonizioni_Trasferta',
                    'Falli_Casa', 'Falli_Trasferta'
                ]
                for idx_v, r_v in valid_full.iterrows():
                    chiave_v = (
                        str(r_v.get('Data', '')),
                        normalizza_squadra(r_v.get('Squadra_Casa', '')),
                        normalizza_squadra(r_v.get('Squadra_Trasferta', ''))
                    )
                    rec_match = mappa_stat_rec.get(chiave_v)
                    if rec_match is not None:
                        for sc in stat_cols:
                            if sc not in valid_full.columns or pd.isna(valid_full.at[idx_v, sc]):
                                v_rec = rec_match.get(sc, np.nan)
                                if pd.notna(v_rec):
                                    valid_full.at[idx_v, sc] = float(v_rec)

                if nuove_righe:
                    valid_full = pd.concat([valid_full, pd.DataFrame(nuove_righe)], ignore_index=True)
                    valid_full = valid_full.sort_values('Data_dt').reset_index(drop=True)
        except Exception:
            pass

    target_rows = valid_full[valid_full['Stagione'] == stagione_target].tail(max_match)
    if target_rows.empty:
        target_rows = valid_full.tail(min(50, len(valid_full)))

    righe_esito = []
    tot_tip = 0
    tip_presi = 0
    brier_terms = []
    mercati_stats = {}

    def _reg_mercato(nome_m, ok_bool):
        if ok_bool is None:
            return
        if nome_m not in mercati_stats:
            mercati_stats[nome_m] = [0, 0]
        mercati_stats[nome_m][1] += 1
        if ok_bool:
            mercati_stats[nome_m][0] += 1

    for idx_match in target_rows.index:
        row = valid_full.loc[idx_match]
        hist_prima = valid_full.iloc[:idx_match]
        if len(hist_prima) < 60:
            continue
        rif_data = row['Data_dt']
        gg_diff = (rif_data - hist_prima['Data_dt']).dt.days.values
        pesi = np.exp(-lambda_val * np.maximum(gg_diff, 0))
        df_sub = hist_prima.copy()
        df_sub['Peso'] = pesi

        sq_c = row['Squadra_Casa']
        sq_t = row['Squadra_Trasferta']
        res_m = analizza_match(df_sub, sq_c, sq_t)

        gc = float(row['Gol_Casa'])
        gt = float(row['Gol_Trasferta'])
        if gc > gt:
            y1, yx, y2 = 1.0, 0.0, 0.0
        elif gc == gt:
            y1, yx, y2 = 0.0, 1.0, 0.0
        else:
            y1, yx, y2 = 0.0, 0.0, 1.0
        brier_m = (((res_m['p1'] / 100.0) - y1) ** 2 + ((res_m['px'] / 100.0) - yx) ** 2 + ((res_m['p2'] / 100.0) - y2) ** 2) / 3.0
        brier_terms.append(brier_m)
        hs = float(row['Tiri_Totali_Casa']) if pd.notna(row.get('Tiri_Totali_Casa')) else np.nan
        as_shots = float(row['Tiri_Totali_Trasferta']) if pd.notna(row.get('Tiri_Totali_Trasferta')) else np.nan
        hst = float(row['Tiri_In_Porta_Casa']) if pd.notna(row.get('Tiri_In_Porta_Casa')) else np.nan
        ast_ot = float(row['Tiri_In_Porta_Trasferta']) if pd.notna(row.get('Tiri_In_Porta_Trasferta')) else np.nan
        hc_ang = float(row['Angoli_Casa']) if pd.notna(row.get('Angoli_Casa')) else np.nan
        ac_ang = float(row['Angoli_Trasferta']) if pd.notna(row.get('Angoli_Trasferta')) else np.nan
        hc_amm = float(row['Ammonizioni_Casa']) if pd.notna(row.get('Ammonizioni_Casa')) else np.nan
        ac_amm = float(row['Ammonizioni_Trasferta']) if pd.notna(row.get('Ammonizioni_Trasferta')) else np.nan
        hc_falli = float(row['Falli_Casa']) if pd.notna(row.get('Falli_Casa')) else np.nan
        ac_falli = float(row['Falli_Trasferta']) if pd.notna(row.get('Falli_Trasferta')) else np.nan

        valutazioni = []
        for t in res_m['tips']:
            esito_t = valuta_tip_su_match(t, gc, gt, hs, as_shots, hst, ast_ot, hc_ang, ac_ang, hc_amm, ac_amm, hc_falli, ac_falli, sq_c, sq_t)
            if re.match(r"^(1|2|1X|X2)\b", t.strip()):
                cat_m = "Esito / Doppia Chance"
            elif re.match(r"^(Over|Under)\s+2\.5\b|^GG\b", t.strip()):
                cat_m = "Gol / Over-Under / GG"
            elif "MG " in t:
                cat_m = "Multigol"
            elif "Angoli" in t:
                cat_m = "Angoli"
            elif "Ammonizioni" in t:
                cat_m = "Ammonizioni"
            elif "Falli" in t:
                cat_m = "Falli"
            elif "Tiri" in t:
                cat_m = "Tiri"
            else:
                cat_m = "Altro"
            _reg_mercato(cat_m, esito_t)
            if esito_t is True:
                tot_tip += 1
                tip_presi += 1
                valutazioni.append(f"✅ {t}")
            elif esito_t is False:
                tot_tip += 1
                valutazioni.append(f"❌ {t}")
            else:
                valutazioni.append(f"➖ {t}")

        righe_esito.append({
            "Stagione": row['Stagione'],
            "Data": row['Data'],
            "Casa": sq_c,
            "Trasferta": sq_t,
            "Risultato": f"{int(gc)}-{int(gt)}",
            "1 / X / 2 (%)": f"{res_m['p1']:.0f}% / {res_m['px']:.0f}% / {res_m['p2']:.0f}%",
            "Verifica Tip": " | ".join(valutazioni)
        })

    righe_esito.reverse()
    win_rate = (tip_presi / tot_tip * 100) if tot_tip > 0 else 0.0
    brier_score = float(np.mean(brier_terms)) if brier_terms else np.nan
    righe_mercati = []
    for m_nome, (ok_cnt, tot_cnt) in sorted(mercati_stats.items(), key=lambda item: item[1][1], reverse=True):
        righe_mercati.append({
            "Mercato": m_nome,
            "Presi": ok_cnt,
            "Valutati": tot_cnt,
            "% Successo": f"{(ok_cnt / tot_cnt * 100.0):.1f}%" if tot_cnt > 0 else "-"
        })
    return pd.DataFrame(righe_esito), tot_tip, tip_presi, win_rate, brier_score, pd.DataFrame(righe_mercati)

def _nbinom_pmf(k, mu, r):
    if mu <= 0:
        return 1.0 if k == 0 else 0.0
    if r <= 0 or np.isinf(r):
        return float(poisson.pmf(k, mu))
    p = r / (r + mu)
    q = max(0.0, 1.0 - p)
    from math import lgamma, exp, log
    log_pmf = lgamma(k + r) - lgamma(r) - lgamma(k + 1) + r * log(p) + (k * log(q) if k > 0 else 0.0)
    return float(min(1.0, max(0.0, exp(log_pmf))))

def _nbinom_cdf(k, mu, r):
    if k < 0:
        return 0.0
    if mu <= 0:
        return 1.0
    if r <= 0 or np.isinf(r):
        return float(poisson.cdf(k, mu))
    return float(min(1.0, sum(_nbinom_pmf(i, mu, r) for i in range(int(k) + 1))))

def _prob_over_stat(mu, soglia, disp_ratio=1.0):
    if mu is None or np.isnan(mu) or mu <= 0:
        return 0.0
    k_int = int(np.floor(soglia))
    if disp_ratio <= 1.05:
        return float((1.0 - poisson.cdf(k_int, mu)) * 100.0)
    r = max(0.8, mu / max(0.15, disp_ratio - 1.0))
    return float((1.0 - _nbinom_cdf(k_int, mu, r)) * 100.0)

def _prob_under_stat(mu, soglia, disp_ratio=1.0):
    if mu is None or np.isnan(mu) or mu <= 0:
        return 0.0
    k_int = int(np.floor(soglia - 1e-9))
    if disp_ratio <= 1.05:
        return float(poisson.cdf(k_int, mu) * 100.0)
    r = max(0.8, mu / max(0.15, disp_ratio - 1.0))
    return float(_nbinom_cdf(k_int, mu, r) * 100.0)

def _forma_ruolo_pct(df_sub, squadra, ruolo, ultimi_n=6):
    if ruolo == "casa":
        sub = df_sub[df_sub['Squadra_Casa'] == squadra].tail(ultimi_n)
        if sub.empty:
            return 50.0, 0
        pts = np.where(sub['Gol_Casa'] > sub['Gol_Trasferta'], 1.0,
              np.where(sub['Gol_Casa'] == sub['Gol_Trasferta'], 0.35, 0.0))
    else:
        sub = df_sub[df_sub['Squadra_Trasferta'] == squadra].tail(ultimi_n)
        if sub.empty:
            return 50.0, 0
        pts = np.where(sub['Gol_Trasferta'] > sub['Gol_Casa'], 1.0,
              np.where(sub['Gol_Trasferta'] == sub['Gol_Casa'], 0.35, 0.0))
    w = np.linspace(0.6, 1.0, len(pts))
    return float(np.sum(pts * w) / np.sum(w) * 100.0), int(len(pts))

def media_pesata(valori, pesi):
    mask = ~np.isnan(valori) & ~np.isnan(pesi)
    if np.sum(pesi[mask]) == 0:
        return 0.0
    return float(np.sum(valori[mask] * pesi[mask]) / np.sum(pesi[mask]))

def _costruisci_bet_builder(sq_casa, sq_trasf, gol_c, gol_t, p1, px, p2, p_over25, p_gg,
                            p_mg_tot_2_4, p_mg_tot_2_5, p_mg_tot_1_3,
                            p_mg_c_1_2, p_mg_c_1_3, p_mg_c_2_3, p_mg_c_2_4,
                            p_mg_t_1_2, p_mg_t_1_3, p_mg_t_2_3, p_mg_t_2_4,
                            angoli_c, angoli_t, angoli_tot,
                            p_over95_ang, p_over105_ang, p_under85_ang, p_under95_ang,
                            amm_tot, p_over35_amm, p_over45_amm, p_under35_amm, p_under45_amm,
                            falli_c, falli_t, falli_tot,
                            p_over225_falli, p_over245_falli, p_under225_falli, p_under245_falli,
                            tiri_c, tiri_t, porta_c, porta_t, min_prob_leg=70.0):
    # Seleziona le 2 giocate più probabili e compatibili per il Bet Builder.
    candidati = []

    esiti = [
        ("esito", f"1 ({sq_casa})", p1, "1"),
        ("esito", f"2 ({sq_trasf})", p2, "2"),
        ("esito", f"1X ({sq_casa} o Pareggio)", p1 + px, "1X"),
        ("esito", f"X2 ({sq_trasf} o Pareggio)", p2 + px, "X2"),
        ("esito", "12 (Casa o Trasferta)", p1 + p2, "12"),
    ]
    candidati.append(max(esiti, key=lambda x: x[2]))

    p_under25 = 100.0 - p_over25
    gol_opzioni = [
        ("gol", "Over 2.5 Gol", p_over25, "over25"),
        ("gol", "Under 2.5 Gol", p_under25, "under25"),
        ("gol", "Gol/Gol (GG)", p_gg, "gg"),
        ("gol", "Match Multigol 2-4", p_mg_tot_2_4, "mg24"),
        ("gol", "Match Multigol 2-5", p_mg_tot_2_5, "mg25"),
        ("gol", "Match Multigol 1-3", p_mg_tot_1_3, "mg13"),
        ("gol", f"{sq_casa} Multigol 1-3", p_mg_c_1_3, "mg_c13"),
        ("gol", f"{sq_trasf} Multigol 1-3", p_mg_t_1_3, "mg_t13"),
    ]
    candidati.append(max(gol_opzioni, key=lambda x: x[2]))

    if angoli_tot > 0:
        ang_opzioni = [
            ("angoli", f"Over 9.5 Angoli (attesi {angoli_tot:.1f})", p_over95_ang, "ov95_ang"),
            ("angoli", f"Over 10.5 Angoli (attesi {angoli_tot:.1f})", p_over105_ang, "ov105_ang"),
            ("angoli", f"Under 9.5 Angoli (attesi {angoli_tot:.1f})", p_under95_ang, "un95_ang"),
            ("angoli", f"Under 8.5 Angoli (attesi {angoli_tot:.1f})", p_under85_ang, "un85_ang"),
        ]
        if angoli_c > 0:
            ang_opzioni.append(("angoli", f"{sq_casa} Over 4.5 Angoli", _prob_over_stat(angoli_c, 4.5, disp_ratio=1.18), "c_ov45_ang"))
        if angoli_t > 0:
            ang_opzioni.append(("angoli", f"{sq_trasf} Over 3.5 Angoli", _prob_over_stat(angoli_t, 3.5, disp_ratio=1.18), "t_ov35_ang"))
        candidati.append(max(ang_opzioni, key=lambda x: x[2]))

    if amm_tot > 0:
        amm_opzioni = [
            ("ammonizioni", f"Over 3.5 Ammonizioni (attese {amm_tot:.1f})", p_over35_amm, "ov35_amm"),
            ("ammonizioni", f"Over 4.5 Ammonizioni (attese {amm_tot:.1f})", p_over45_amm, "ov45_amm"),
            ("ammonizioni", f"Under 4.5 Ammonizioni (attese {amm_tot:.1f})", p_under45_amm, "un45_amm"),
            ("ammonizioni", f"Under 3.5 Ammonizioni (attese {amm_tot:.1f})", p_under35_amm, "un35_amm"),
        ]
        candidati.append(max(amm_opzioni, key=lambda x: x[2]))

    if falli_tot > 0:
        falli_opzioni = [
            ("falli", f"Over 22.5 Falli (attesi {falli_tot:.1f})", p_over225_falli, "ov225_f"),
            ("falli", f"Over 24.5 Falli (attesi {falli_tot:.1f})", p_over245_falli, "ov245_f"),
            ("falli", f"Under 24.5 Falli (attesi {falli_tot:.1f})", p_under245_falli, "un245_f"),
            ("falli", f"Under 22.5 Falli (attesi {falli_tot:.1f})", p_under225_falli, "un225_f"),
        ]
        candidati.append(max(falli_opzioni, key=lambda x: x[2]))

    tiri_opzioni = []
    if tiri_c > 0:
        soglia_tc = max(8.5, np.floor(tiri_c - 2.0) + 0.5)
        tiri_opzioni.append(("tiri", f"{sq_casa} Over {soglia_tc:.1f} Tiri (attesi {tiri_c:.1f})", _prob_over_stat(tiri_c, soglia_tc, disp_ratio=1.50), "c_ov_tiri"))
    if tiri_t > 0:
        soglia_tt = max(7.5, np.floor(tiri_t - 2.0) + 0.5)
        tiri_opzioni.append(("tiri", f"{sq_trasf} Over {soglia_tt:.1f} Tiri (attesi {tiri_t:.1f})", _prob_over_stat(tiri_t, soglia_tt, disp_ratio=1.50), "t_ov_tiri"))
    if porta_c > 0:
        soglia_pc = max(2.5, np.floor(porta_c - 1.5) + 0.5)
        tiri_opzioni.append(("tiri", f"{sq_casa} Over {soglia_pc:.1f} Tiri in Porta (attesi {porta_c:.1f})", _prob_over_stat(porta_c, soglia_pc, disp_ratio=1.18), "c_ov_tp"))
    if porta_t > 0:
        soglia_pt = max(2.5, np.floor(porta_t - 1.5) + 0.5)
        tiri_opzioni.append(("tiri", f"{sq_trasf} Over {soglia_pt:.1f} Tiri in Porta (attesi {porta_t:.1f})", _prob_over_stat(porta_t, soglia_pt, disp_ratio=1.18), "t_ov_tp"))
    if tiri_opzioni:
        candidati.append(max(tiri_opzioni, key=lambda x: x[2]))

    candidati = [c for c in candidati if c[2] >= float(min_prob_leg)]
    candidati.sort(key=lambda x: x[2], reverse=True)

    scelte = []
    for cand in candidati:
        if len(scelte) == 0:
            scelte.append(cand)
            continue
        prima = scelte[0]
        if cand[0] == prima[0]:
            continue
        coppia_codes = {prima[3], cand[3]}
        if {"gg", "under25"}.issubset(coppia_codes):
            continue
        scelte.append(cand)
        if len(scelte) == 2:
            break

    if len(scelte) < 2 and len(candidati) >= 2:
        for cand in candidati:
            if cand not in scelte:
                scelte.append(cand)
                if len(scelte) == 2:
                    break

    if len(scelte) == 2:
        p_comb = (scelte[0][2] / 100.0) * (scelte[1][2] / 100.0) * 100.0
    elif len(scelte) == 1:
        p_comb = scelte[0][2]
    else:
        p_comb = 0.0

    return {
        "legs": [{"mercato": s[0], "label": s[1], "prob": s[2]} for s in scelte],
        "prob_combinata": p_comb
    }

def analizza_match(df_tiri, sq_casa, sq_trasf, min_prob_bb=70.0):
    forma_c_pct, n_fc = _forma_ruolo_pct(df_tiri, sq_casa, "casa", ultimi_n=6)
    forma_t_pct, n_ft = _forma_ruolo_pct(df_tiri, sq_trasf, "trasferta", ultimi_n=6)
    fatt_forma_c = 1.0 + (((forma_c_pct - 50.0) / 100.0) * 0.10) if n_fc >= 3 else 1.0
    fatt_forma_t = 1.0 + (((forma_t_pct - 50.0) / 100.0) * 0.10) if n_ft >= 3 else 1.0

    def calcola_atteso(col_casa, col_trasf, prior_peso=4.0, mult_c=1.0, mult_t=1.0):
        if col_casa not in df_tiri.columns or col_trasf not in df_tiri.columns:
            return 0.0, 0.0
        sub = df_tiri.dropna(subset=[col_casa, col_trasf])
        if sub.empty:
            return 0.0, 0.0
        m_c = media_pesata(sub[col_casa].values, sub['Peso'].values)
        m_t = media_pesata(sub[col_trasf].values, sub['Peso'].values)
        c_rows = sub[sub['Squadra_Casa'] == sq_casa]
        t_rows = sub[sub['Squadra_Trasferta'] == sq_trasf]
        if len(c_rows) == 0 or len(t_rows) == 0 or m_c == 0 or m_t == 0:
            return max(0.05, m_c * mult_c), max(0.05, m_t * mult_t)

        w_ac = float(np.sum(c_rows['Peso'].values))
        w_dt = float(np.sum(t_rows['Peso'].values))
        w_at = float(np.sum(t_rows['Peso'].values))
        w_dc = float(np.sum(c_rows['Peso'].values))

        raw_att_c = media_pesata(c_rows[col_casa].values, c_rows['Peso'].values) / m_c
        raw_dif_t = media_pesata(t_rows[col_casa].values, t_rows['Peso'].values) / m_c
        raw_att_t = media_pesata(t_rows[col_trasf].values, t_rows['Peso'].values) / m_t
        raw_dif_c = media_pesata(c_rows[col_trasf].values, c_rows['Peso'].values) / m_t

        att_c = (w_ac * raw_att_c + prior_peso * 1.0) / (w_ac + prior_peso)
        dif_t = (w_dt * raw_dif_t + prior_peso * 1.0) / (w_dt + prior_peso)
        att_t = (w_at * raw_att_t + prior_peso * 1.0) / (w_at + prior_peso)
        dif_c = (w_dc * raw_dif_c + prior_peso * 1.0) / (w_dc + prior_peso)

        val_c = max(0.05, att_c * dif_t * m_c * mult_c)
        val_t = max(0.05, att_t * dif_c * m_t * mult_t)
        return val_c, val_t

    gol_c, gol_t = calcola_atteso('Gol_Casa', 'Gol_Trasferta', prior_peso=4.5, mult_c=fatt_forma_c, mult_t=fatt_forma_t)
    tiri_c, tiri_t = calcola_atteso('Tiri_Totali_Casa', 'Tiri_Totali_Trasferta', prior_peso=4.0)
    porta_c, porta_t = calcola_atteso('Tiri_In_Porta_Casa', 'Tiri_In_Porta_Trasferta', prior_peso=4.0)
    angoli_c, angoli_t = calcola_atteso('Angoli_Casa', 'Angoli_Trasferta', prior_peso=4.0)
    amm_c, amm_t = calcola_atteso('Ammonizioni_Casa', 'Ammonizioni_Trasferta', prior_peso=5.0)
    falli_c, falli_t = calcola_atteso('Falli_Casa', 'Falli_Trasferta', prior_peso=4.0)

    p1, px, p2, p_over25, p_gg = 0.0, 0.0, 0.0, 0.0, 0.0
    p_mg_tot_2_4 = 0.0
    p_mg_tot_2_5 = 0.0
    p_mg_tot_1_3 = 0.0
    risultati_esatti = []
    for gc in range(9):
        for gt in range(9):
            p = poisson.pmf(gc, gol_c) * poisson.pmf(gt, gol_t)
            risultati_esatti.append((f"{gc}-{gt}", p))
            if gc > gt: p1 += p
            elif gc == gt: px += p
            else: p2 += p
            tot_g = gc + gt
            if tot_g > 2.5: p_over25 += p
            if gc > 0 and gt > 0: p_gg += p
            if 2 <= tot_g <= 4: p_mg_tot_2_4 += p
            if 2 <= tot_g <= 5: p_mg_tot_2_5 += p
            if 1 <= tot_g <= 3: p_mg_tot_1_3 += p

    p_mg_c_1_2 = sum(poisson.pmf(k, gol_c) for k in [1, 2]) * 100.0 if gol_c > 0 else 0.0
    p_mg_c_1_3 = sum(poisson.pmf(k, gol_c) for k in [1, 2, 3]) * 100.0 if gol_c > 0 else 0.0
    p_mg_c_2_3 = sum(poisson.pmf(k, gol_c) for k in [2, 3]) * 100.0 if gol_c > 0 else 0.0
    p_mg_c_2_4 = sum(poisson.pmf(k, gol_c) for k in [2, 3, 4]) * 100.0 if gol_c > 0 else 0.0

    p_mg_t_1_2 = sum(poisson.pmf(k, gol_t) for k in [1, 2]) * 100.0 if gol_t > 0 else 0.0
    p_mg_t_1_3 = sum(poisson.pmf(k, gol_t) for k in [1, 2, 3]) * 100.0 if gol_t > 0 else 0.0
    p_mg_t_2_3 = sum(poisson.pmf(k, gol_t) for k in [2, 3]) * 100.0 if gol_t > 0 else 0.0
    p_mg_t_2_4 = sum(poisson.pmf(k, gol_t) for k in [2, 3, 4]) * 100.0 if gol_t > 0 else 0.0

    tot_p = p1 + px + p2
    if tot_p > 0:
        p1, px, p2 = (p1 / tot_p) * 100, (px / tot_p) * 100, (p2 / tot_p) * 100
    p_over25, p_gg = p_over25 * 100, p_gg * 100
    p_mg_tot_2_4, p_mg_tot_2_5, p_mg_tot_1_3 = p_mg_tot_2_4 * 100, p_mg_tot_2_5 * 100, p_mg_tot_1_3 * 100
    risultati_esatti.sort(key=lambda x: x[1], reverse=True)

    angoli_tot = angoli_c + angoli_t
    p_over95_ang = _prob_over_stat(angoli_tot, 9.5, disp_ratio=1.18)
    p_over105_ang = _prob_over_stat(angoli_tot, 10.5, disp_ratio=1.18)
    p_under85_ang = _prob_under_stat(angoli_tot, 8.5, disp_ratio=1.18)
    p_under95_ang = _prob_under_stat(angoli_tot, 9.5, disp_ratio=1.18)

    amm_tot = amm_c + amm_t
    p_over35_amm = _prob_over_stat(amm_tot, 3.5, disp_ratio=1.0)
    p_over45_amm = _prob_over_stat(amm_tot, 4.5, disp_ratio=1.0)
    p_over55_amm = _prob_over_stat(amm_tot, 5.5, disp_ratio=1.0)
    p_under35_amm = _prob_under_stat(amm_tot, 3.5, disp_ratio=1.0)
    p_under45_amm = _prob_under_stat(amm_tot, 4.5, disp_ratio=1.0)

    falli_tot = falli_c + falli_t
    p_over225_falli = _prob_over_stat(falli_tot, 22.5, disp_ratio=2.25)
    p_over245_falli = _prob_over_stat(falli_tot, 24.5, disp_ratio=2.25)
    p_over265_falli = _prob_over_stat(falli_tot, 26.5, disp_ratio=2.25)
    p_under225_falli = _prob_under_stat(falli_tot, 22.5, disp_ratio=2.25)
    p_under245_falli = _prob_under_stat(falli_tot, 24.5, disp_ratio=2.25)
    p_under265_falli = _prob_under_stat(falli_tot, 26.5, disp_ratio=2.25)

    tips = []
    if p1 >= 55: tips.append(f"1 ({p1:.0f}%)")
    elif p2 >= 55: tips.append(f"2 ({p2:.0f}%)")
    elif (p1 + px) >= 75: tips.append(f"1X ({p1+px:.0f}%)")
    elif (p2 + px) >= 75: tips.append(f"X2 ({p2+px:.0f}%)")

    gol_tot_att = gol_c + gol_t
    if p_over25 >= 58 and gol_tot_att >= 2.55:
        tips.append(f"Over 2.5 ({p_over25:.0f}%, xG {gol_tot_att:.2f})")
    elif p_over25 <= 42 and gol_tot_att <= 2.65:
        tips.append(f"Under 2.5 ({100-p_over25:.0f}%, xG {gol_tot_att:.2f})")

    if p_gg >= 58: tips.append(f"GG ({p_gg:.0f}%)")

    mg_tot_candidati = [
        ("MG 2-4", p_mg_tot_2_4, 58.0),
        ("MG 2-5", p_mg_tot_2_5, 66.0),
        ("MG 1-3", p_mg_tot_1_3, 56.0),
    ]
    mg_tot_scelti = [(lbl, prob) for lbl, prob, soglia in mg_tot_candidati if prob >= soglia]
    if mg_tot_scelti:
        miglior_tot = max(mg_tot_scelti, key=lambda x: x[1])
        tips.append(f"Match {miglior_tot[0]} ({miglior_tot[1]:.0f}%)")

    if angoli_tot > 0:
        if p_over105_ang >= 54:
            tips.append(f"Over 10.5 Angoli ({p_over105_ang:.0f}%, attesi {angoli_tot:.1f})")
        elif p_over95_ang >= 60:
            tips.append(f"Over 9.5 Angoli ({p_over95_ang:.0f}%, attesi {angoli_tot:.1f})")
        elif p_under85_ang >= 58:
            tips.append(f"Under 8.5 Angoli ({p_under85_ang:.0f}%, attesi {angoli_tot:.1f})")
        elif p_under95_ang >= 62:
            tips.append(f"Under 9.5 Angoli ({p_under95_ang:.0f}%, attesi {angoli_tot:.1f})")

    if angoli_c >= 6.0:
        p_c_ov55 = _prob_over_stat(angoli_c, 5.5, disp_ratio=1.18)
        if p_c_ov55 >= 58:
            tips.append(f"{sq_casa} Ov 5.5 Angoli ({p_c_ov55:.0f}%)")
    if angoli_t >= 5.2:
        p_t_ov45 = _prob_over_stat(angoli_t, 4.5, disp_ratio=1.18)
        if p_t_ov45 >= 58:
            tips.append(f"{sq_trasf} Ov 4.5 Angoli ({p_t_ov45:.0f}%)")

    if amm_tot > 0:
        if p_over55_amm >= 58:
            tips.append(f"Over 5.5 Ammonizioni ({p_over55_amm:.0f}%, attese {amm_tot:.1f})")
        elif p_over45_amm >= 66:
            tips.append(f"Over 4.5 Ammonizioni ({p_over45_amm:.0f}%, attese {amm_tot:.1f})")
        elif p_under35_amm >= 58:
            tips.append(f"Under 3.5 Ammonizioni ({p_under35_amm:.0f}%, attese {amm_tot:.1f})")
        elif p_under45_amm >= 68:
            tips.append(f"Under 4.5 Ammonizioni ({p_under45_amm:.0f}%, attese {amm_tot:.1f})")

    if falli_tot > 0:
        if p_over265_falli >= 56:
            tips.append(f"Over 26.5 Falli ({p_over265_falli:.0f}%, attesi {falli_tot:.1f})")
        elif p_over245_falli >= 62:
            tips.append(f"Over 24.5 Falli ({p_over245_falli:.0f}%, attesi {falli_tot:.1f})")
        elif p_under225_falli >= 58:
            tips.append(f"Under 22.5 Falli ({p_under225_falli:.0f}%, attesi {falli_tot:.1f})")
        elif p_under245_falli >= 66:
            tips.append(f"Under 24.5 Falli ({p_under245_falli:.0f}%, attesi {falli_tot:.1f})")

    if falli_c > 0:
        p_c_ov135_f = _prob_over_stat(falli_c, 13.5, disp_ratio=2.25)
        p_c_ov125_f = _prob_over_stat(falli_c, 12.5, disp_ratio=2.25)
        p_c_un115_f = _prob_under_stat(falli_c, 11.5, disp_ratio=2.25)
        if falli_c >= 13.5 and p_c_ov135_f >= 56:
            tips.append(f"{sq_casa} Ov 13.5 Falli ({p_c_ov135_f:.0f}%, attesi {falli_c:.1f})")
        elif falli_c >= 12.8 and p_c_ov125_f >= 58:
            tips.append(f"{sq_casa} Ov 12.5 Falli ({p_c_ov125_f:.0f}%, attesi {falli_c:.1f})")
        elif falli_c <= 11.2 and p_c_un115_f >= 60:
            tips.append(f"{sq_casa} Un 11.5 Falli ({p_c_un115_f:.0f}%, attesi {falli_c:.1f})")

    if falli_t > 0:
        p_t_ov135_f = _prob_over_stat(falli_t, 13.5, disp_ratio=2.25)
        p_t_ov125_f = _prob_over_stat(falli_t, 12.5, disp_ratio=2.25)
        p_t_un115_f = _prob_under_stat(falli_t, 11.5, disp_ratio=2.25)
        if falli_t >= 13.5 and p_t_ov135_f >= 56:
            tips.append(f"{sq_trasf} Ov 13.5 Falli ({p_t_ov135_f:.0f}%, attesi {falli_t:.1f})")
        elif falli_t >= 12.8 and p_t_ov125_f >= 58:
            tips.append(f"{sq_trasf} Ov 12.5 Falli ({p_t_ov125_f:.0f}%, attesi {falli_t:.1f})")
        elif falli_t <= 11.2 and p_t_un115_f >= 60:
            tips.append(f"{sq_trasf} Un 11.5 Falli ({p_t_un115_f:.0f}%, attesi {falli_t:.1f})")

    if tiri_c >= 14.5: tips.append(f"{sq_casa} Ov {np.floor(tiri_c - 1.5):.1f} Tiri")
    if tiri_t >= 13.5: tips.append(f"{sq_trasf} Ov {np.floor(tiri_t - 1.5):.1f} Tiri")
    if porta_c >= 5.0: tips.append(f"{sq_casa} Ov {np.floor(porta_c - 1.0):.1f} Tiri Porta")
    if porta_t >= 4.5: tips.append(f"{sq_trasf} Ov {np.floor(porta_t - 1.0):.1f} Tiri Porta")

    mg_c_candidati = [
        ("MG 2-3", p_mg_c_2_3, 52.0),
        ("MG 2-4", p_mg_c_2_4, 62.0),
        ("MG 1-3", p_mg_c_1_3, 66.0),
        ("MG 1-2", p_mg_c_1_2, 60.0),
    ]
    mg_c_scelti = [(lbl, prob) for lbl, prob, soglia in mg_c_candidati if prob >= soglia]
    if mg_c_scelti:
        miglior_c = max(mg_c_scelti, key=lambda x: x[1])
        tips.append(f"{sq_casa} {miglior_c[0]} ({miglior_c[1]:.0f}%)")

    mg_t_candidati = [
        ("MG 2-3", p_mg_t_2_3, 52.0),
        ("MG 2-4", p_mg_t_2_4, 62.0),
        ("MG 1-3", p_mg_t_1_3, 66.0),
        ("MG 1-2", p_mg_t_1_2, 60.0),
    ]
    mg_t_scelti = [(lbl, prob) for lbl, prob, soglia in mg_t_candidati if prob >= soglia]
    if mg_t_scelti:
        miglior_t = max(mg_t_scelti, key=lambda x: x[1])
        tips.append(f"{sq_trasf} {miglior_t[0]} ({miglior_t[1]:.0f}%)")

    if mg_c_scelti and mg_t_scelti:
        miglior_c = max(mg_c_scelti, key=lambda x: x[1])
        miglior_t = max(mg_t_scelti, key=lambda x: x[1])
        p_combo_mg = (miglior_c[1] / 100.0) * (miglior_t[1] / 100.0) * 100.0
        if p_combo_mg >= 34.0:
            tips.append(f"Combo MG: {sq_casa} {miglior_c[0]} + {sq_trasf} {miglior_t[0]} ({p_combo_mg:.0f}%)")

    if not tips:
        tips.append(f"Equilibrata (RE: {risultati_esatti[0][0]})")

    bet_builder = _costruisci_bet_builder(
        sq_casa, sq_trasf, gol_c, gol_t, p1, px, p2, p_over25, p_gg,
        p_mg_tot_2_4, p_mg_tot_2_5, p_mg_tot_1_3,
        p_mg_c_1_2, p_mg_c_1_3, p_mg_c_2_3, p_mg_c_2_4,
        p_mg_t_1_2, p_mg_t_1_3, p_mg_t_2_3, p_mg_t_2_4,
        angoli_c, angoli_t, angoli_tot,
        p_over95_ang, p_over105_ang, p_under85_ang, p_under95_ang,
        amm_tot, p_over35_amm, p_over45_amm, p_under35_amm, p_under45_amm,
        falli_c, falli_t, falli_tot,
        p_over225_falli, p_over245_falli, p_under225_falli, p_under245_falli,
        tiri_c, tiri_t, porta_c, porta_t,
        min_prob_leg=min_prob_bb
    )

    opzioni_giocate = [
        {"mercato": "Esito", "label": f"1 ({sq_casa})", "prob": p1},
        {"mercato": "Esito", "label": "X (Pareggio)", "prob": px},
        {"mercato": "Esito", "label": f"2 ({sq_trasf})", "prob": p2},
        {"mercato": "Esito", "label": f"1X ({sq_casa} o X)", "prob": p1 + px},
        {"mercato": "Esito", "label": f"X2 ({sq_trasf} o X)", "prob": p2 + px},
        {"mercato": "Gol", "label": "Over 2.5 Gol", "prob": p_over25},
        {"mercato": "Gol", "label": "Under 2.5 Gol", "prob": 100.0 - p_over25},
        {"mercato": "Gol", "label": "Gol/Gol (GG)", "prob": p_gg},
        {"mercato": "Multigol", "label": "Match MG 2-4", "prob": p_mg_tot_2_4},
        {"mercato": "Multigol", "label": "Match MG 2-5", "prob": p_mg_tot_2_5},
        {"mercato": "Multigol", "label": "Match MG 1-3", "prob": p_mg_tot_1_3},
    ]
    if angoli_tot > 0:
        opzioni_giocate.extend([
            {"mercato": "Angoli", "label": f"Over 9.5 Angoli (att. {angoli_tot:.1f})", "prob": p_over95_ang},
            {"mercato": "Angoli", "label": f"Under 9.5 Angoli (att. {angoli_tot:.1f})", "prob": p_under95_ang},
        ])
    if amm_tot > 0:
        opzioni_giocate.extend([
            {"mercato": "Ammonizioni", "label": f"Over 3.5 Ammonizioni (att. {amm_tot:.1f})", "prob": p_over35_amm},
            {"mercato": "Ammonizioni", "label": f"Under 4.5 Ammonizioni (att. {amm_tot:.1f})", "prob": p_under45_amm},
        ])
    if falli_tot > 0:
        opzioni_giocate.extend([
            {"mercato": "Falli", "label": f"Over 22.5 Falli (att. {falli_tot:.1f})", "prob": p_over225_falli},
            {"mercato": "Falli", "label": f"Under 24.5 Falli (att. {falli_tot:.1f})", "prob": p_under245_falli},
        ])
    opzioni_giocate.sort(key=lambda x: x["prob"], reverse=True)

    return {
        'bet_builder': bet_builder,
        'opzioni_giocate': opzioni_giocate,
        'gol_c': gol_c, 'gol_t': gol_t,
        'forma_c_pct': forma_c_pct, 'forma_t_pct': forma_t_pct,
        'p_mg_tot_2_4': p_mg_tot_2_4, 'p_mg_tot_2_5': p_mg_tot_2_5, 'p_mg_tot_1_3': p_mg_tot_1_3,
        'tiri_c': tiri_c, 'tiri_t': tiri_t,
        'porta_c': porta_c, 'porta_t': porta_t,
        'angoli_c': angoli_c, 'angoli_t': angoli_t,
        'angoli_tot': angoli_tot,
        'p_over95_ang': p_over95_ang,
        'p_over105_ang': p_over105_ang,
        'p_under85_ang': p_under85_ang,
        'p_under95_ang': p_under95_ang,
        'amm_c': amm_c, 'amm_t': amm_t,
        'amm_tot': amm_tot,
        'p_over35_amm': p_over35_amm,
        'p_over45_amm': p_over45_amm,
        'p_over55_amm': p_over55_amm,
        'p_under35_amm': p_under35_amm,
        'p_under45_amm': p_under45_amm,
        'falli_c': falli_c, 'falli_t': falli_t,
        'falli_tot': falli_tot,
        'p_over225_falli': p_over225_falli,
        'p_over245_falli': p_over245_falli,
        'p_over265_falli': p_over265_falli,
        'p_under225_falli': p_under225_falli,
        'p_under245_falli': p_under245_falli,
        'p_under265_falli': p_under265_falli,
        'p1': p1, 'px': px, 'p2': p2,
        'p_over25': p_over25, 'p_gg': p_gg,
        'risultati_esatti': risultati_esatti,
        'tips': tips
    }

if "schedina_selezioni" not in st.session_state:
    st.session_state.schedina_selezioni = []
if "match_manuali_extra" not in st.session_state:
    st.session_state.match_manuali_extra = []

# Sincronizzazione automatica all'avvio
sincronizza_automatica_stagione()

# Sidebar: Controlli e Aggiornamento
with st.sidebar:
    st.title("⚙️ Controlli Motore")
    st.write("Aggiorna i risultati conclusi e il calendario futuro:")
    if st.button("🔄 Aggiorna Dati & Calendario", use_container_width=True):
        with st.spinner("Scaricamento risultati e calendario in corso..."):
            try:
                n_partite, nome_st = aggiorna_stagione_corrente(scrivi_file=True)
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

    st.divider()
    min_prob_bb = st.slider(
        "🧩 Soglia min. singola Bet Builder (%)",
        min_value=55,
        max_value=85,
        value=70,
        step=5,
        help="Probabilità minima richiesta per ciascuna delle 2 giocate del Bet Builder."
    )

    st.divider()
    st.subheader("🎟️ Schedina Rapida")
    if st.session_state.schedina_selezioni:
        prob_comb_sc = 1.0
        for item in st.session_state.schedina_selezioni:
            prob_comb_sc *= (float(item["prob"]) / 100.0)
            st.markdown(f"**{item['match']}** — {item['giocata']} (`{item['prob']:.0f}%`)")
        st.caption(f"Probabilità combinata: **{prob_comb_sc * 100:.1f}%**")
        if st.button("🗑️ Svuota Schedina", use_container_width=True):
            st.session_state.schedina_selezioni = []
            st.rerun()
    else:
        st.caption("Nessuna giocata aggiunta.")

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

sezione_prossime, sezione_singola, sezione_verifica = st.tabs(["📅 Prossime Partite Serie A (Automatico)", "🔍 Confronto Dettagliato 2 Squadre", "📈 Verifica Tip Passati"])

prossime_auto = scarica_prossime_partite(giorni_indietro=7, giorni_avanti=14)
partite_combinate = list(prossime_auto) + list(st.session_state.match_manuali_extra)
partite_giocate_recenti = [p for p in prossime_auto if p.get('Stato_raw') == 'post']

squadre_recenti = sorted(df_all[df_all['Stagione'].isin(['2024-2025', '2025-2026', '2026-2027'])]['Squadra_Casa'].unique().tolist())
tutte_squadre = sorted(df_all['Squadra_Casa'].unique().tolist())
lista_scelta = squadre_recenti + [s for s in tutte_squadre if s not in squadre_recenti]

with sezione_prossime:
    st.subheader("🗓️ Partite della Giornata & Prossimi Turni")
    if partite_combinate:
        stati_disp = ["Tutti gli stati"] + sorted({m.get("Stato", "⏳ In programma") for m in partite_combinate})
        squadre_disp = ["Tutte le squadre"] + sorted({m["Casa"] for m in partite_combinate} | {m["Trasferta"] for m in partite_combinate})

        tendina_vista = st.selectbox(
            "📋 Tendina vista / filtro rapido",
            [
                "Tutte le colonne (Completa)",
                "Solo Esito 1X2 & Gol",
                "Solo Statistiche (Tiri, Angoli, Amm., Falli)",
                "Solo Bet Builder & Tip"
            ]
        )
        col_pf1, col_pf2 = st.columns(2)
        with col_pf1:
            filtro_stato = st.selectbox("📌 Filtra per stato", stati_disp)
        with col_pf2:
            filtro_sq = st.selectbox("🏟️ Filtra per squadra", squadre_disp)

        partite_filtrate = [
            m for m in partite_combinate
            if (filtro_stato == "Tutti gli stati" or m.get("Stato", "⏳ In programma") == filtro_stato)
            and (filtro_sq == "Tutte le squadre" or m["Casa"] == filtro_sq or m["Trasferta"] == filtro_sq)
        ]

        righe_tab = []
        for m in partite_filtrate:
            res = analizza_match(df_tiri, m['Casa'], m['Trasferta'], min_prob_bb=min_prob_bb)
            riga = {
                "Stato": m.get('Stato', '⏳ In programma'),
                "Data": m['Data'],
                "Ora": m['Ora'],
                "Casa": m['Casa'],
                "Trasferta": m['Trasferta'],
            }
            if tendina_vista == "Solo Esito 1X2 & Gol":
                riga.update({
                    "1 (%)": f"{res['p1']:.1f}%",
                    "X (%)": f"{res['px']:.1f}%",
                    "2 (%)": f"{res['p2']:.1f}%",
                    "Over 2.5": f"{res['p_over25']:.1f}%",
                    "Gol/Gol": f"{res['p_gg']:.1f}%",
                })
            elif tendina_vista == "Solo Statistiche (Tiri, Angoli, Amm., Falli)":
                riga.update({
                    "Tiri Attesi": f"{res['tiri_c']:.1f} - {res['tiri_t']:.1f}",
                    "Tiri Porta": f"{res['porta_c']:.1f} - {res['porta_t']:.1f}",
                    "Angoli Attesi": f"{res['angoli_c']:.1f} - {res['angoli_t']:.1f}",
                    "Amm. Attese": f"{res['amm_c']:.1f} - {res['amm_t']:.1f}",
                    "Falli Attesi": f"{res['falli_c']:.1f} - {res['falli_t']:.1f}",
                })
            elif tendina_vista == "Solo Bet Builder & Tip":
                riga.update({
                    "Bet Builder (2 Giocate)": (" + ".join([f"{l['label']} ({l['prob']:.0f}%)" for l in res['bet_builder']['legs']]) + f" [Comb: {res['bet_builder']['prob_combinata']:.0f}%]") if len(res['bet_builder']['legs']) >= 2 else f"Nessuna doppia >= {min_prob_bb}%",
                    "Tip Consigliati": " | ".join(res['tips'])
                })
            else:
                riga.update({
                    "1 (%)": f"{res['p1']:.1f}%",
                    "X (%)": f"{res['px']:.1f}%",
                    "2 (%)": f"{res['p2']:.1f}%",
                    "Over 2.5": f"{res['p_over25']:.1f}%",
                    "Gol/Gol": f"{res['p_gg']:.1f}%",
                    "Tiri Attesi": f"{res['tiri_c']:.1f} - {res['tiri_t']:.1f}",
                    "Tiri Porta": f"{res['porta_c']:.1f} - {res['porta_t']:.1f}",
                    "Amm. Attese": f"{res['amm_c']:.1f} - {res['amm_t']:.1f}",
                    "Falli Attesi": f"{res['falli_c']:.1f} - {res['falli_t']:.1f}",
                    "Bet Builder (2 Giocate)": (" + ".join([f"{l['label']} ({l['prob']:.0f}%)" for l in res['bet_builder']['legs']]) + f" [Comb: {res['bet_builder']['prob_combinata']:.0f}%]") if len(res['bet_builder']['legs']) >= 2 else f"Nessuna doppia >= {min_prob_bb}%",
                    "Tip Consigliati": " | ".join(res['tips'])
                })
            righe_tab.append(riga)

        df_prossime = pd.DataFrame(righe_tab)
        st.dataframe(df_prossime, hide_index=True, use_container_width=True)
        st.caption("💡 Include le partite già disputate negli ultimi giorni della giornata e quelle future. Puoi selezionare qualsiasi match nella seconda scheda ('Confronto Dettagliato 2 Squadre') per vedere grafici e statistiche.")
    else:
        st.info("Nessuna partita trovata al momento nel feed automatico. Usa la seconda scheda per confrontare due squadre.")

    with st.expander("➕ Aggiungi manualmente un incontro al calendario", expanded=False):
        col_m1, col_m2, col_m3 = st.columns(3)
        with col_m1:
            m_casa = st.selectbox("Casa", lista_scelta, key="man_casa")
        with col_m2:
            m_trasf = st.selectbox("Trasferta", lista_scelta, index=min(1, len(lista_scelta)-1), key="man_trasf")
        with col_m3:
            m_data = st.text_input("Data (gg/mm/aaaa)", value=datetime.now().strftime("%d/%m/%Y"), key="man_data")
        if st.button("Aggiungi Match alla Lista", key="btn_add_man"):
            if m_casa != m_trasf:
                st.session_state.match_manuali_extra.append({
                    "event_id": f"man_{len(st.session_state.match_manuali_extra)+1}",
                    "Data_dt": datetime.now(timezone.utc),
                    "Data": m_data,
                    "Ora": "20:45",
                    "Casa": m_casa,
                    "Trasferta": m_trasf,
                    "Stato": "📌 Manuale",
                    "Stato_raw": "pre",
                    "Gol_Casa_live": None,
                    "Gol_Trasferta_live": None
                })
                st.rerun()
            else:
                st.warning("Seleziona due squadre diverse.")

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

    res = analizza_match(df_tiri, sq_casa, sq_trasf, min_prob_bb=min_prob_bb)
    p1, px, p2 = res['p1'], res['px'], res['p2']
    p_over25, p_gg = res['p_over25'], res['p_gg']
    gol_c, gol_t = res['gol_c'], res['gol_t']
    tiri_c, tiri_t = res['tiri_c'], res['tiri_t']
    porta_c, porta_t = res['porta_c'], res['porta_t']
    angoli_c, angoli_t = res['angoli_c'], res['angoli_t']
    amm_c, amm_t = res['amm_c'], res['amm_t']
    falli_c, falli_t = res['falli_c'], res['falli_t']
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
    tips_dettaglio = list(res['tips'])
    if tips_dettaglio == [f"Equilibrata (RE: {risultati_esatti[0][0]})"]:
        tips_dettaglio = [f"Match equilibrato — Risultato esatto più probabile: {risultati_esatti[0][0]} ({risultati_esatti[0][1]*100:.1f}%)"]

    html_tips = "".join([f'<span class="tip-badge">✅ {t}</span>' for t in tips_dettaglio])
    st.markdown(html_tips, unsafe_allow_html=True)

    st.subheader("🧩 Bet Builder (2 Giocate ad Alta Probabilità)")
    bb_data = res.get('bet_builder', {})
    bb_legs = bb_data.get('legs', [])
    bb_comb = bb_data.get('prob_combinata', 0.0)
    if len(bb_legs) >= 2:
        legs_html = "".join([
            f'<span class="bb-leg">🎯 {idx+1}. {leg["label"]} — <b>{leg["prob"]:.1f}%</b></span>'
            for idx, leg in enumerate(bb_legs)
        ])
        st.markdown(
            f'<div class="bet-builder-box">'
            f'<div style="color:#E2E8F0;font-size:0.95rem;margin-bottom:8px;">Combinazione consigliata su due mercati distinti (probabilità stimata combinata: <b style="color:#38BDF8;">{bb_comb:.1f}%</b>)</div>'
            f'{legs_html}'
            f'</div>',
            unsafe_allow_html=True
        )
    elif len(bb_legs) == 1:
        st.info(f"Solo 1 giocata supera la soglia del **{min_prob_bb}%**: **{bb_legs[0]['label']}** ({bb_legs[0]['prob']:.1f}%). Abbassa leggermente il filtro nella barra laterale per sbloccare la seconda.")
    else:
        st.warning(f"Nessuna giocata supera la soglia minima del **{min_prob_bb}%** per questo match. Prova ad abbassare il filtro nella barra laterale.")

    opzioni_match = res.get("opzioni_giocate", [])
    if opzioni_match:
        col_sc1, col_sc2 = st.columns([3, 1])
        with col_sc1:
            etichette_opz = [f"[{o['mercato']}] {o['label']} — {o['prob']:.1f}%" for o in opzioni_match]
            scelta_idx = st.selectbox("🎟️ Tendina giocate disponibili per la schedina", range(len(etichette_opz)), format_func=lambda i: etichette_opz[i])
        with col_sc2:
            st.write("")
            st.write("")
            if st.button("➕ In Schedina", use_container_width=True):
                sel = opzioni_match[scelta_idx]
                st.session_state.schedina_selezioni.append({
                    "match": f"{sq_casa} vs {sq_trasf}",
                    "giocata": sel["label"],
                    "prob": sel["prob"]
                })
                st.rerun()

    st.divider()

    col_g1, col_g2 = st.columns([3, 2])

    with col_g1:
        st.subheader("📈 Confronto Statistiche Attese")
        categorie = ["Falli", "Ammonizioni", "Calci d'Angolo", 'Tiri in Porta', 'Tiri Totali', 'Gol Attesi (xG)']
        val_casa = [round(falli_c, 1), round(amm_c, 1), round(angoli_c, 1), round(porta_c, 1), round(tiri_c, 1), round(gol_c, 2)]
        val_trasf = [round(falli_t, 1), round(amm_t, 1), round(angoli_t, 1), round(porta_t, 1), round(tiri_t, 1), round(gol_t, 2)]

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
            height=360,
            margin=dict(l=10, r=10, t=30, b=10),
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5)
        )
        st.plotly_chart(fig_comp, use_container_width=True)

    with col_g2:
        st.subheader("📋 Riepilogo Numerico")
        df_riepilogo = pd.DataFrame({
            "Statistica": ["Gol Attesi", "Forma Ruolo (Ult. 6)", "Tiri Totali", "Tiri in Porta", "Calci d'Angolo", "Ammonizioni", "Falli"],
            sq_casa: [f"{gol_c:.2f}", f"{res['forma_c_pct']:.0f}%", f"{tiri_c:.1f}", f"{porta_c:.1f}", f"{angoli_c:.1f}", f"{amm_c:.1f}", f"{falli_c:.1f}"],
            sq_trasf: [f"{gol_t:.2f}", f"{res['forma_t_pct']:.0f}%", f"{tiri_t:.1f}", f"{porta_t:.1f}", f"{angoli_t:.1f}", f"{amm_t:.1f}", f"{falli_t:.1f}"],
            "Somma": [f"{gol_c+gol_t:.2f}", f"MG 2-4: {res['p_mg_tot_2_4']:.0f}%", f"{tiri_c+tiri_t:.1f}", f"{porta_c+porta_t:.1f}", f"{angoli_c+angoli_t:.1f}", f"{amm_c+amm_t:.1f}", f"{falli_c+falli_t:.1f}"]
        })
        st.dataframe(df_riepilogo, hide_index=True, use_container_width=True)
        st.info(f"**Top 3 Risultati Esatti:** {risultati_esatti[0][0]} ({risultati_esatti[0][1]*100:.1f}%), {risultati_esatti[1][0]} ({risultati_esatti[1][1]*100:.1f}%), {risultati_esatti[2][0]} ({risultati_esatti[2][1]*100:.1f}%)")

    st.divider()

    tab1, tab2, tab3 = st.tabs(["⚔️ Ultimi Scontri Diretti", f"🏠 Ultime 5 in Casa ({sq_casa})", f"✈️ Ultime 5 in Trasferta ({sq_trasf})"])
    cols_view = ['Stagione', 'Data', 'Squadra_Casa', 'Gol_Casa', 'Gol_Trasferta', 'Squadra_Trasferta', 'Tiri_Totali_Casa', 'Tiri_Totali_Trasferta', 'Tiri_In_Porta_Casa', 'Tiri_In_Porta_Trasferta', 'Ammonizioni_Casa', 'Ammonizioni_Trasferta', 'Falli_Casa', 'Falli_Trasferta']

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

with sezione_verifica:
    st.subheader("📈 Verifica Storica dei Tip Suggeriti")
    st.caption("Calcolo point-in-time: per ogni partita già conclusa il modello usa solo i dati disponibili fino a quel momento, includendo anche i risultati appena conclusi del turno.")

    stagioni_disp = sorted(df_all['Stagione'].unique().tolist(), reverse=True)
    _, nome_st_corrente = calcola_codice_stagione_corrente()
    default_st_idx = stagioni_disp.index(nome_st_corrente) if nome_st_corrente in stagioni_disp else 0

    col_v1, col_v2 = st.columns([2, 1])
    with col_v1:
        st_scelta = st.selectbox("Seleziona stagione da verificare", stagioni_disp, index=default_st_idx)
    with col_v2:
        n_match_ver = st.slider("Ultime partite analizzate", min_value=20, max_value=150, value=80, step=10)

    cols_backtest = ['Stagione', 'Data', 'Data_dt', 'Squadra_Casa', 'Squadra_Trasferta',
                     'Gol_Casa', 'Gol_Trasferta', 'Tiri_Totali_Casa', 'Tiri_Totali_Trasferta',
                     'Tiri_In_Porta_Casa', 'Tiri_In_Porta_Trasferta', 'Angoli_Casa', 'Angoli_Trasferta',
                     'Ammonizioni_Casa', 'Ammonizioni_Trasferta', 'Falli_Casa', 'Falli_Trasferta']
    cols_presenti = [c for c in cols_backtest if c in df_all.columns]
    df_json_cache = df_all[cols_presenti].to_json()

    giocate_rec_json = pd.DataFrame(partite_giocate_recenti).to_json() if partite_giocate_recenti else None

    with st.spinner("Calcolo verifica storica in corso..."):
        df_ver, tot_t, presi_t, perc_t, brier_t, df_mercati = calcola_backtest_stagione(
            df_json_cache,
            st_scelta,
            lambda_decay,
            max_match=n_match_ver,
            partite_giocate_recenti_json=giocate_rec_json
        )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tip Valutati", tot_t)
    m2.metric("Tip Andati a Segno", presi_t)
    m3.metric("Percentuale Successo", f"{perc_t:.1f}%")
    m4.metric("Brier Score (più basso = meglio)", f"{brier_t:.3f}" if pd.notna(brier_t) else "-")

    if not df_mercati.empty:
        with st.expander("📊 Dettaglio Successo per Mercato", expanded=False):
            st.dataframe(df_mercati, hide_index=True, use_container_width=True)

    if not df_ver.empty:
        filtro_esito_ver = st.selectbox(
            "🔎 Filtra righe verifica tip",
            ["Tutte le partite", "Solo con almeno un Tip preso (✅)", "Solo senza Tip presi (❌)"]
        )
        df_ver_vis = df_ver.copy()
        if filtro_esito_ver == "Solo con almeno un Tip preso (✅)":
            df_ver_vis = df_ver_vis[df_ver_vis["Verifica Tip"].str.contains("✅", na=False)]
        elif filtro_esito_ver == "Solo senza Tip presi (❌)":
            df_ver_vis = df_ver_vis[~df_ver_vis["Verifica Tip"].str.contains("✅", na=False)]
        st.dataframe(df_ver_vis, hide_index=True, use_container_width=True)
    else:
        st.info("Nessun match valido trovato per la stagione selezionata.")

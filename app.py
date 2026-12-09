import pandas as pd
import streamlit as st


def genera_schedina_del_giorno(
    df_pronostici: pd.DataFrame,
    data_target,
    stake: float = 10.0,
    min_prob: float = 0.55,
    min_quota: float = 1.30,
    max_selezioni: int = 5,
) -> tuple[pd.DataFrame, dict]:
    """Seleziona i migliori pronostici per la data indicata e calcola il riepilogo schedina."""
    df = df_pronostici.copy()

    giorno = df[df["data"] == data_target].copy()

    if giorno.empty:
        return pd.DataFrame(), {
            "num_eventi": 0,
            "quota_totale": 1.0,
            "stake": stake,
            "potenziale_ritorno": 0.0,
        }

    filtrati = giorno[
        (giorno["prob_stimata"] >= min_prob) & (giorno["quota"] >= min_quota)
    ].copy()

    filtrati = filtrati.sort_values(by="prob_stimata", ascending=False)
    schedina = filtrati.drop_duplicates(subset=["evento"], keep="first").head(
        max_selezioni
    )

    if schedina.empty:
        return pd.DataFrame(), {
            "num_eventi": 0,
            "quota_totale": 1.0,
            "stake": stake,
            "potenziale_ritorno": 0.0,
        }

    quota_totale = float(schedina["quota"].prod())
    potenziale_ritorno = round(stake * quota_totale, 2)

    riepilogo = {
        "num_eventi": len(schedina),
        "quota_totale": round(quota_totale, 2),
        "stake": round(stake, 2),
        "potenziale_ritorno": potenziale_ritorno,
    }

    colonne_utili = [
        c
        for c in ["evento", "mercato", "pronostico", "quota", "prob_stimata"]
        if c in schedina.columns
    ]
    return schedina[colonne_utili].reset_index(drop=True), riepilogo


def render_schedina_e_tip_passati(
    df_pronostici: pd.DataFrame,
    df_tip_passati: pd.DataFrame,
    data_target,
) -> None:
    """Mostra la schedina del giorno affiancata allo storico dei tip passati."""
    col_schedina, col_passati = st.columns([1.2, 1])

    with col_schedina:
        st.subheader("Schedina del giorno")
        stake_input = st.number_input(
            "Stake (€)", min_value=1.0, value=10.0, step=1.0, key="stake_schedina_giorno"
        )
        schedina_df, info = genera_schedina_del_giorno(
            df_pronostici, data_target, stake=stake_input
        )

        if not schedina_df.empty:
            st.dataframe(schedina_df, use_container_width=True)
            c1, c2, c3 = st.columns(3)
            c1.metric("Selezioni", info["num_eventi"])
            c2.metric("Quota tot.", f"{info['quota_totale']:.2f}")
            c3.metric("Vincita pot.", f"{info['potenziale_ritorno']:.2f} €")
        else:
            st.info("Nessun pronostico soddisfa i criteri per oggi.")

    with col_passati:
        st.subheader("Tip passati")
        if df_tip_passati is not None and not df_tip_passati.empty:
            st.dataframe(df_tip_passati, use_container_width=True)
        else:
            st.info("Nessun tip passato disponibile.")

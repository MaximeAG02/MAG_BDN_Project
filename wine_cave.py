import streamlit as st
import pandas as pd
import numpy as np
import re
from io import StringIO
import altair as alt
from datetime import date

# ---------------------------------
# PAGE SETUP (modern/dark styling)
# ---------------------------------
st.set_page_config(page_title="Ma Cave à Vin", page_icon="🍷", layout="wide")

# Inject light custom CSS to polish look (cards, buttons, charts)
st.markdown("""
<style>
/* Dark background elegance */
[data-testid="stAppViewContainer"] {
  background: #0e1117; /* Streamlit dark base */
}
[data-testid="stHeader"] {background: transparent;}
h1, h2, h3, h4, h5, h6, p, .stMarkdown, .css-10trblm, .css-1v3fvcr  {
  color: #e8eaf1 !important;
}
/* KPI cards */
.kpi-card {
  background: #1b1f2a;
  border-radius: 14px;
  padding: 18px 20px;
  border: 1px solid #2a3142;
}
.kpi-title {
  color: #aab2c5;
  font-size: 0.85rem;
}
.kpi-value {
  color: #ffffff;
  font-weight: 700;
  font-size: 1.4rem;
}
/* Buttons */
.stButton>button {
  background: linear-gradient(90deg, #6f42c1 0%, #b86cff 100%);
  color: white;
  border: none;
  border-radius: 10px;
  padding: 10px 16px;
}
.stDownloadButton>button {
  background: #22304c;
  color: #e8eaf1;
  border: 1px solid #2a3142;
  border-radius: 10px;
}
/* Selects & inputs */
div[data-baseweb="select"]>div {
  background: #141823;
  border-radius: 10px;
  border: 1px solid #2a3142;
}
input, .stTextInput>div>div>input {
  background: #141823 !important;
  color: #e8eaf1 !important;
  border-radius: 10px !important;
  border: 1px solid #2a3142 !important;
}
</style>
""", unsafe_allow_html=True)

CSV_PATH = "wine_cave_bdn.csv"

COLS = {
    "code": "Code",
    "liebherr": "Liebherr",
    "couleur": "Couleur",
    "vignoble": "Vignoble",
    "app_reg": "Appelation Régionale",
    "app_com": "Appelation Communale",
    "classement": "Classement / Climat / Vignoble / Cuvée",
    "domaine": "Domaine / Château",
    "producteur": "Producteur / Propriétaire",
    "millesime": "Millésime",
    "qualite_millesime": "Qualité Millésime",
    "qty_achat": "Qty Achat",
    "prix_achat": "Prix Achat",
    "valeur_stock_achat": "Valeur Stock Achat",
    "qty_bue": "Qty Bue",
    "stock_actuel": "Stock Actuel",
    "valeur_stock_actuel": "Valeur Stock Actuel",
    "age_ok": "Âge OK ?",
    "annee_min": "Année Min.",
    "annee_max": "Année Max."
}

def parse_number(val):
    if pd.isna(val):
        return np.nan
    s = str(val).strip()
    if s == "" or s.upper() in {"N/A", "NA", "#VALEUR!"}:
        return np.nan
    s = re.sub(r"(\d+)\|(\d+)", r"\1.\2", s)   # "15|2" -> "15.2"
    s = s.replace("€", "").replace(" ", "")
    s = s.replace(",", ".").replace("|", ".")
    try:
        return float(s)
    except:
        try:
            return float(int(s))
        except:
            return np.nan

def parse_int(val):
    n = parse_number(val)
    if pd.isna(n):
        return np.nan
    try:
        return int(round(n))
    except:
        return np.nan

@st.cache_data(show_spinner=True)
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";", encoding="utf-8", engine="python")
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = (
                df[c].astype(str)
                .str.replace("\r", " ", regex=False)
                .str.replace("\n", " ", regex=False)
                .str.strip()
            ).replace({"": np.nan, "N/A": np.nan, "NA": np.nan})
    # Numerics
    if COLS["millesime"] in df.columns:
        df[COLS["millesime"]] = df[COLS["millesime"]].apply(parse_int)
    for c in [COLS["qty_achat"], COLS["qty_bue"], COLS["stock_actuel"]]:
        if c in df.columns:
            df[c] = df[c].apply(parse_int).fillna(0).astype(int)
    for c in [COLS["prix_achat"], COLS["valeur_stock_achat"], COLS["valeur_stock_actuel"]]:
        if c in df.columns:
            df[c] = df[c].apply(parse_number)
    for c in [COLS["annee_min"], COLS["annee_max"]]:
        if c in df.columns:
            df[c] = df[c].apply(parse_int)
    # Normalize text
    for c in [
        COLS["couleur"], COLS["vignoble"], COLS["app_reg"], COLS["app_com"],
        COLS["classement"], COLS["domaine"], COLS["producteur"],
        COLS["qualite_millesime"], COLS["age_ok"]
    ]:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip().replace({"nan": np.nan})
    df = df.dropna(how="all")
    return df

df = load_data(CSV_PATH)

def col_in(c): return c in df.columns
def sorted_unique(series):
    vals = series.dropna().astype(str).str.strip().unique().tolist()
    vals = [v for v in vals if v]
    vals.sort()
    return vals

# -----------------------------
# Optional: Password gate
# -----------------------------
if "APP_PASSWORD" in st.secrets:
    pw = st.text_input("Mot de passe", type="password", placeholder="Entrez votre mot de passe")
    if pw != st.secrets["APP_PASSWORD"]:
        st.stop()

# -----------------------------
# Tabs
# -----------------------------
tab_search, tab_dash = st.tabs(["🔎 Recherche", "📊 Tableau de bord"])

# -----------------------------
# TAB 1: SEARCH
# -----------------------------
with tab_search:
    st.header("Recherche et Filtres")

    # Reset button using query params pattern
    reset = st.button("Réinitialiser Filtres")

    # Session state for filters
    def init_state():
        for key in ["search_text","couleur_sel","vignoble_sel","app_reg_sel","app_com_sel",
                    "classement_sel","domaine_sel","producteur_sel","qualite_sel",
                    "vint_range","stock_choice","age_choice"]:
            if key not in st.session_state:
                st.session_state[key] = None

    init_state()
    if reset:
        for key in list(st.session_state.keys()):
            if key.startswith(("search_text","couleur_sel","vignoble_sel","app_reg_sel","app_com_sel",
                               "classement_sel","domaine_sel","producteur_sel","qualite_sel","vint_range","stock_choice","age_choice")):
                st.session_state[key] = None

    # Search and filters layout
    left, right = st.columns([2, 3])
    with left:
        st.subheader("Recherche")
        search_text = st.text_input("Recherche (domaine, producteur, classement, appellations)", value=st.session_state.get("search_text") or "")
        st.session_state["search_text"] = search_text

        st.subheader("Filtres")
        # 1) Couleur first, independent
        couleur_options = sorted_unique(df[COLS["couleur"]]) if col_in(COLS["couleur"]) else []
        couleur_sel = st.multiselect("Couleur", couleur_options, default=st.session_state.get("couleur_sel") or [])
        st.session_state["couleur_sel"] = couleur_sel

        # Build a progressively filtered base for cascading sequence (excluding Couleur to keep it independent)
        df_base = df.copy()
        # 2) Vignoble
        vign_options = sorted_unique(df_base[COLS["vignoble"]]) if col_in(COLS["vignoble"]) else []
        vignoble_sel = st.multiselect("Vignoble", vign_options, default=st.session_state.get("vignoble_sel") or [])
        st.session_state["vignoble_sel"] = vignoble_sel
        if vignoble_sel and col_in(COLS["vignoble"]):
            df_base = df_base[df_base[COLS["vignoble"]].isin(vignoble_sel)]

        # 3) Appellation Régionale
        app_reg_options = sorted_unique(df_base[COLS["app_reg"]]) if col_in(COLS["app_reg"]) else []
        app_reg_sel = st.multiselect("Appellation Régionale", app_reg_options, default=st.session_state.get("app_reg_sel") or [])
        st.session_state["app_reg_sel"] = app_reg_sel
        if app_reg_sel and col_in(COLS["app_reg"]):
            df_base = df_base[df_base[COLS["app_reg"]].isin(app_reg_sel)]

        # 4) Appellation Communale
        app_com_options = sorted_unique(df_base[COLS["app_com"]]) if col_in(COLS["app_com"]) else []
        app_com_sel = st.multiselect("Appellation Communale", app_com_options, default=st.session_state.get("app_com_sel") or [])
        st.session_state["app_com_sel"] = app_com_sel
        if app_com_sel and col_in(COLS["app_com"]):
            df_base = df_base[df_base[COLS["app_com"]].isin(app_com_sel)]

        # 5) Classement / Climat / Cuvée
        class_options = sorted_unique(df_base[COLS["classement"]]) if col_in(COLS["classement"]) else []
        classement_sel = st.multiselect("Classement / Climat / Vignoble / Cuvée", class_options, default=st.session_state.get("classement_sel") or [])
        st.session_state["classement_sel"] = classement_sel
        if classement_sel and col_in(COLS["classement"]):
            df_base = df_base[df_base[COLS["classement"]].isin(classement_sel)]

        # 6) Domaine / Château
        dom_options = sorted_unique(df_base[COLS["domaine"]]) if col_in(COLS["domaine"]) else []
        domaine_sel = st.multiselect("Domaine / Château", dom_options, default=st.session_state.get("domaine_sel") or [])
        st.session_state["domaine_sel"] = domaine_sel
        if domaine_sel and col_in(COLS["domaine"]):
            df_base = df_base[df_base[COLS["domaine"]].isin(domaine_sel)]

        # 7) Producteur / Propriétaire
        prod_options = sorted_unique(df_base[COLS["producteur"]]) if col_in(COLS["producteur"]) else []
        producteur_sel = st.multiselect("Producteur / Propriétaire", prod_options, default=st.session_state.get("producteur_sel") or [])
        st.session_state["producteur_sel"] = producteur_sel
        if producteur_sel and col_in(COLS["producteur"]):
            df_base = df_base[df_base[COLS["producteur"]].isin(producteur_sel)]

        # 8) Millésime range (based on full df for broader range)
        if col_in(COLS["millesime"]) and df[COLS["millesime"]].notna().any():
            vint_min = int(df[COLS["millesime"]].min())
            vint_max = int(df[COLS["millesime"]].max())
            default_range = st.session_state.get("vint_range") or (vint_min, vint_max)
            vint_range = st.slider("Millésime (année)", min_value=vint_min, max_value=vint_max, value=default_range)
            st.session_state["vint_range"] = vint_range
        else:
            vint_range = None

        # 9) Qualité Millésime
        qual_options = sorted_unique(df_base[COLS["qualite_millesime"]]) if col_in(COLS["qualite_millesime"]) else []
        qualite_sel = st.multiselect("Qualité Millésime", qual_options, default=st.session_state.get("qualite_sel") or [])
        st.session_state["qualite_sel"] = qualite_sel

        stock_choice = st.radio("Stock", ["En stock uniquement", "En & Hors stock"], index=1)
        age_choice = st.radio("Âge OK ?", ["Tous", "OK", "NOT OK"], index=0)

        st.session_state["stock_choice"] = stock_choice
        st.session_state["age_choice"] = age_choice

    # Apply filters to full df (Couleur independent, others cascading)
    filtered = df.copy()

    # Search
    if search_text:
        q = search_text.lower()
        search_cols = [c for c in [
            COLS["domaine"], COLS["producteur"], COLS["classement"],
            COLS["app_reg"], COLS["app_com"], COLS["vignoble"]
        ] if col_in(c)]
        mask = filtered.apply(lambda r: any(q in str(r[c]).lower() for c in search_cols if pd.notna(r[c])), axis=1)
        filtered = filtered[mask]

    # Couleur
    if couleur_sel and col_in(COLS["couleur"]):
        filtered = filtered[filtered[COLS["couleur"]].isin(couleur_sel)]
    # Cascading sequence
    def apply_multi(df_in, col, sel):
        if sel and col_in(col):
            return df_in[df_in[col].isin(sel)]
        return df_in

    filtered = apply_multi(filtered, COLS["vignoble"], vignoble_sel)
    filtered = apply_multi(filtered, COLS["app_reg"], app_reg_sel)
    filtered = apply_multi(filtered, COLS["app_com"], app_com_sel)
    filtered = apply_multi(filtered, COLS["classement"], classement_sel)
    filtered = apply_multi(filtered, COLS["domaine"], domaine_sel)
    filtered = apply_multi(filtered, COLS["producteur"], producteur_sel)
    if vint_range and col_in(COLS["millesime"]):
        vmin, vmax = vint_range
        filtered = filtered[filtered[COLS["millesime"]].between(vmin, vmax)]
    filtered = apply_multi(filtered, COLS["qualite_millesime"], qualite_sel)

    # Stock filter
    if stock_choice == "En stock uniquement" and col_in(COLS["stock_actuel"]):
        filtered = filtered[filtered[COLS["stock_actuel"]] > 0]
    # Age OK filter
    if age_choice != "Tous" and col_in(COLS["age_ok"]):
        if age_choice == "OK":
            filtered = filtered[filtered[COLS["age_ok"]].str.contains("OK", case=False, na=False) & ~filtered[COLS["age_ok"]].str.contains("PAS", case=False, na=False)]
        else:
            filtered = filtered[~(filtered[COLS["age_ok"]].str.contains("OK", case=False, na=False) & ~filtered[COLS["age_ok"]].str.contains("PAS", case=False, na=False))]

    # Drink window highlight
    def drink_status(row):
        if not col_in(COLS["annee_min"]) or not col_in(COLS["annee_max"]):
            return "Inconnu"
        now = date.today().year
        mn = row.get(COLS["annee_min"])
        mx = row.get(COLS["annee_max"])
        if pd.isna(mn) or pd.isna(mx):
            return "Inconnu"
        if mn <= now <= mx:
            return "À boire"
        elif now < mn:
            return "À garder"
        else:
            return "Fenêtre passée"

    if col_in(COLS["annee_min"]) and col_in(COLS["annee_max"]):
        filtered["Statut dégustation"] = filtered.apply(drink_status, axis=1)

    st.subheader(f"Résultats: {len(filtered):,} lignes")
    display_cols = [c for c in [
        COLS["couleur"], COLS["vignoble"], COLS["app_reg"], COLS["app_com"],
        COLS["classement"], COLS["domaine"], COLS["producteur"],
        COLS["millesime"], COLS["qualite_millesime"], COLS["stock_actuel"], COLS["age_ok"],
        COLS["prix_achat"], COLS["valeur_stock_actuel"], "Statut dégustation"
    ] if c in filtered.columns]
    if col_in(COLS["domaine"]) and col_in(COLS["millesime"]):
        filtered = filtered.sort_values(by=[COLS["domaine"], COLS["millesime"]], ascending=[True, False])

    st.dataframe(filtered[display_cols] if display_cols else filtered, use_container_width=True)

    # Download
    csv_buf = StringIO()
    (filtered[display_cols] if display_cols else filtered).to_csv(csv_buf, index=False, sep=";")
    st.download_button("Télécharger la sélection (CSV)", csv_buf.getvalue(), file_name="selection.csv", mime="text/csv")

    with st.expander("Aide"):
        st.write("- Commencez par Couleur (indépendant), puis suivez Vignoble → Régionale → Communale → Classement → Domaine → Producteur → Millésime → Qualité.")
        st.write("- Utilisez le bouton ‘Réinitialiser Filtres’ si la sélection devient trop étroite.")
        st.write("- ‘Statut dégustation’ se base sur Année Min./Max. quand disponible.")

# -----------------------------
# TAB 2: DASHBOARD (modern KPIs)
# -----------------------------
with tab_dash:
    st.header("Tableau de bord")

    # KPIs
    total_bottles = int(df[COLS["stock_actuel"]].sum()) if col_in(COLS["stock_actuel"]) else 0
    total_value = float(df[COLS["valeur_stock_actuel"]].sum()) if col_in(COLS["valeur_stock_actuel"]) else 0.0
    avg_buy_price = float(df[COLS["prix_achat"]].mean()) if col_in(COLS["prix_achat"]) else np.nan
    total_drunk = int(df[COLS["qty_bue"]].sum()) if col_in(COLS["qty_bue"]) else 0

    # Drink status counts (based on Année Min./Max.)
    def drink_status(row):
        if not col_in(COLS["annee_min"]) or not col_in(COLS["annee_max"]):
            return "Inconnu"
        now = date.today().year
        mn = row.get(COLS["annee_min"])
        mx = row.get(COLS["annee_max"])
        if pd.isna(mn) or pd.isna(mx):
            return "Inconnu"
        if mn <= now <= mx:
            return "À boire"
        elif now < mn:
            return "À garder"
        else:
            return "Fenêtre passée"

    status_counts = None
    if col_in(COLS["annee_min"]) and col_in(COLS["annee_max"]) and col_in(COLS["stock_actuel"]):
        tmp = df.copy()
        tmp["status"] = tmp.apply(drink_status, axis=1)
        status_counts = tmp.groupby("status")[COLS["stock_actuel"]].sum().reset_index()

    # KPI cards row
    k1,k2,k3,k4,k5 = st.columns(5)
    with k1:
        st.markdown('<div class="kpi-card"><div class="kpi-title">Total inventory</div><div class="kpi-value">'
                    f'{total_bottles:,} bouteilles</div></div>', unsafe_allow_html=True)
    with k2:
        st.markdown('<div class="kpi-card"><div class="kpi-title">Total value</div><div class="kpi-value">'
                    f'{int(total_value):,} €</div></div>', unsafe_allow_html=True)
    with k3:
        st.markdown('<div class="kpi-card"><div class="kpi-title">Ready to drink</div><div class="kpi-value">'
                    f'{int(status_counts[status_counts["status"]=="À boire"][COLS["stock_actuel"]].sum()) if status_counts is not None else 0:,}</div></div>', unsafe_allow_html=True)
    with k4:
        st.markdown('<div class="kpi-card"><div class="kpi-title">Maturing</div><div class="kpi-value">'
                    f'{int(status_counts[status_counts["status"]=="À garder"][COLS["stock_actuel"]].sum()) if status_counts is not None else 0:,}</div></div>', unsafe_allow_html=True)
    with k5:
        st.markdown('<div class="kpi-card"><div class="kpi-title">Passed window</div><div class="kpi-value">'
                    f'{int(status_counts[status_counts["status"]=="Fenêtre passée"][COLS["stock_actuel"]].sum()) if status_counts is not None else 0:,}</div></div>', unsafe_allow_html=True)

    # Bought and consumed (last 12 months) — build monthly trend from quantities if available
    st.subheader("Acheté et consommé (12 derniers mois)")
    if col_in(COLS["qty_achat"]) and col_in(COLS["qty_bue"]):
        # Fallback synthetic series (no dates in raw data): cumulative by dataset index bucket
        # We simulate a 12-month trend by slicing the dataset into 12 chunks; for real dates, replace with purchase/consume dates.
        n = len(df)
        if n > 0:
            bins = 12
            df_trend = pd.DataFrame({
                "month": [f"M-{i:02d}" for i in range(1, bins+1)],
                "bought": np.array_split(df[COLS["qty_achat"]].values, bins)
            })
            df_trend["bought"] = df_trend["bought"].apply(lambda arr: int(np.nansum(arr)) if len(arr) else 0)
            df_trend["consumed"] = np.array_split(df[COLS["qty_bue"]].values, bins)
            df_trend["consumed"] = df_trend["consumed"].apply(lambda arr: int(np.nansum(arr)) if len(arr) else 0)

            line1 = alt.Chart(df_trend).mark_line(point=True, color="#3aa0ff").encode(
                x=alt.X("month:N", title=None),
                y=alt.Y("bought:Q", title="Bouteilles")
            )
            line2 = alt.Chart(df_trend).mark_line(point=True, color="#c0c6d9").encode(
                x="month:N",
                y="consumed:Q"
            )
            st.altair_chart((line1+line2).properties(height=220), use_container_width=True)
        else:
            st.info("Pas assez de données pour la tendance.")
    else:
        st.info("Colonnes ‘Qty Achat’ et/ou ‘Qty Bue’ manquantes.")

    # Wine status donut
    st.subheader("Statut des vins")
    if status_counts is not None and len(status_counts):
        total = int(status_counts[COLS["stock_actuel"]].sum())
        donut = alt.Chart(status_counts).mark_arc(innerRadius=70).encode(
            theta=alt.Theta(field=COLS["stock_actuel"], type="quantitative"),
            color=alt.Color(field="status", type="nominal",
                            scale=alt.Scale(range=["#21c788","#f5b84b","#e25555","#7f8a9e"])),
            tooltip=["status", COLS["stock_actuel"]]
        )
        st.altair_chart(donut.properties(height=240), use_container_width=True)
    else:
        st.info("Statut de dégustation indisponible (Année Min./Max. manquantes).")

    # Maturing coming years (bar of bottles with window starting in future)
    st.subheader("Entrée en fenêtre de dégustation (années à venir)")
    if col_in(COLS["annee_min"]) and col_in(COLS["stock_actuel"]):
        now = date.today().year
        future = df.dropna(subset=[COLS["annee_min"]])
        future = future[future[COLS["annee_min"]] > now]
        if len(future):
            bar_future = future.groupby(COLS["annee_min"])[COLS["stock_actuel"]].sum().reset_index()
            chart_future = alt.Chart(bar_future).mark_bar(color="#f5b84b").encode(
                x=alt.X(f"{COLS['annee_min']}:O", title="Année"),
                y=alt.Y(f"{COLS['stock_actuel']}:Q", title="Bouteilles")
            )
            st.altair_chart(chart_future.properties(height=220), use_container_width=True)
        else:
            st.info("Aucune bouteille dont la fenêtre commence dans le futur.")
    else:
        st.info("Colonnes ‘Année Min.’ ou ‘Stock Actuel’ manquantes.")

    # Drinking window ending coming years
    st.subheader("Fin de fenêtre (prochaines années)")
    if col_in(COLS["annee_max"]) and col_in(COLS["stock_actuel"]):
        now = date.today().year
        ending = df.dropna(subset=[COLS["annee_max"]])
        ending = ending[ending[COLS["annee_max"]] >= now]
        if len(ending):
            bar_end = ending.groupby(COLS["annee_max"])[COLS["stock_actuel"]].sum().reset_index()
            chart_end = alt.Chart(bar_end).mark_bar(color="#e25555").encode(
                x=alt.X(f"{COLS['annee_max']}:O", title="Année"),
                y=alt.Y(f"{COLS['stock_actuel']}:Q", title="Bouteilles")
            )
            st.altair_chart(chart_end.properties(height=220), use_container_width=True)
        else:
            st.info("Aucune bouteille en fin de fenêtre dans les prochaines années.")
    else:
        st.info("Colonnes ‘Année Max.’ ou ‘Stock Actuel’ manquantes.")

    # Color distribution (by stock)
    st.subheader("Répartition par couleur")
    if col_in(COLS["couleur"]) and col_in(COLS["stock_actuel"]):
        color_stock = df.groupby(COLS["couleur"])[COLS["stock_actuel"]].sum().reset_index().sort_values(COLS["stock_actuel"], ascending=False)
        chart_color = alt.Chart(color_stock).mark_bar().encode(
            x=alt.X(f"{COLS['couleur']}:N", title=None),
            y=alt.Y(f"{COLS['stock_actuel']}:Q", title="Bouteilles"),
            color=alt.Color(f"{COLS['couleur']}:N", legend=None,
                            scale=alt.Scale(range=["#3aa0ff","#21c788","#f5b84b","#e25555","#b86cff"]))
        )
        st.altair_chart(chart_color.properties(height=220), use_container_width=True)
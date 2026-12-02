import streamlit as st
import pandas as pd
import networkx as nx
import plotly.express as px
from pyvis.network import Network
import streamlit.components.v1 as components

# 1. Konfigurasi Halaman
st.set_page_config(page_title="Oceanus Compliance Dashboard", page_icon="🛡️", layout="wide")

# 2. Load File CSS Eksternal
def load_css(file_name):
    with open(file_name, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

load_css("style.css")

# Header Banner
st.markdown("""
<div class="dashboard-header">
    <h1>🛡️ Oceanus Compliance & Market Risk Dashboard</h1>
    <p>Analisis Dampak Jaringan Bisnis & Rantai Pasok Pasca-Kasus IUU Fishing (VAST Challenge 2024 MC3)</p>
</div>
""", unsafe_allow_html=True)

# 3. Load Data Matang Hasil Colab (Menggantikan vast_mc3_nodes.csv)
@st.cache_data
def load_and_process_data():
    entities = pd.read_csv('dashboard_mc3_entities.csv')
    edges = pd.read_csv('vast_mc3_edges.csv')
    edges['start_year'] = pd.to_datetime(edges['start_date'], errors='coerce').dt.year
    return entities, edges

df_entities, df_links = load_and_process_data()

# --- SIDEBAR FILTER ---
st.sidebar.header("🔍 Filter Analisis Compliance Officer")
selected_risk = st.sidebar.multiselect(
    "Filter Tingkat Risiko:",
    options=['High Risk', 'Medium Risk', 'Low Risk'],
    default=['High Risk', 'Medium Risk', 'Low Risk']
)

search_query = st.sidebar.text_input("Cari Nama Perusahaan / ID Entitas:", placeholder="Contoh: Downs Group")

periode_filter = st.sidebar.radio(
    "Timeline Investigasi:",
    options=["Semua Periode (1952 - 2035)", "Struktur Lama (< 2035)", "Pembaruan Pasca-Penindakan (2035)"]
)

# Terapkan Filter
filtered_df = df_entities[df_entities['risk_category'].isin(selected_risk)]
if search_query:
    filtered_df = filtered_df[filtered_df['id'].astype(str).str.contains(search_query, case=False, na=False)]

filtered_edges = df_links.copy()
if periode_filter == "Struktur Lama (< 2035)":
    filtered_edges = filtered_edges[filtered_edges['start_year'] < 2035]
elif periode_filter == "Pembaruan Pasca-Penindakan (2035)":
    filtered_edges = filtered_edges[filtered_edges['start_year'] == 2035]

# --- BARIS 1: CUSTOM KPI SUMMARY CARDS ---
total_entitas = len(filtered_df)
high_risk_count = len(filtered_df[filtered_df['risk_category'] == 'High Risk'])
total_relasi = len(filtered_edges)
max_mitra = int(df_entities['total_koneksi'].max())

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.markdown(f"""
    <div class="kpi-card info">
        <div class="kpi-label">Total Entitas Terpantau</div>
        <div class="kpi-value">{total_entitas:,}</div>
        <div class="kpi-sub">Individu & Organisasi Terfilter</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="kpi-card danger">
        <div class="kpi-label">Entitas High Risk (≥70%)</div>
        <div class="kpi-value">{high_risk_count:,}</div>
        <div class="kpi-sub">Prioritas Utama Investigasi</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="kpi-card warning">
        <div class="kpi-label">Total Relasi Transaksi</div>
        <div class="kpi-value">{total_relasi:,}</div>
        <div class="kpi-sub">Koneksi Saham, Kerja & Keluarga</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown(f"""
    <div class="kpi-card success">
        <div class="kpi-label">Koneksi Mitra Terbanyak</div>
        <div class="kpi-value">{max_mitra} Mitra</div>
        <div class="kpi-sub">Puncak Paparan (Downs Group)</div>
    </div>
    """, unsafe_allow_html=True)

st.write("")

# --- BARIS 2: TOMBOL NAVIGASI TAB (TAMPIL SATU PER SATU) ---
tab_top10, tab_network, tab_audit = st.tabs([
    "🏢 Top 10 Paparan Risiko & Sektor",
    "🕸️ Peta Jaringan Bisnis Interaktif",
    "📋 Tabel Prioritas Audit Compliance"
])

# === TAB 1: TOP 10 PERUSAHAAN ===
with tab_top10:
    st.subheader("🏢 Top 10 Perusahaan dengan Paparan Risiko Tertinggi")
    st.caption("Berdasarkan Risk Score dan total koneksi transaksi (Degree Centrality)")
    
    top_10 = filtered_df.sort_values(by='risk_score', ascending=False).head(10)
    fig_bar = px.bar(
        top_10,
        x='risk_score',
        y='id',
        orientation='h',
        text='risk_score',
        color='risk_score',
        color_continuous_scale=["#f59e0b", "#ef4444", "#991b1b"],
        labels={'risk_score': 'Risk Score (%)', 'id': 'Entitas'},
        hover_data=['type', 'country', 'total_koneksi']
    )
    fig_bar.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
    fig_bar.update_layout(
        yaxis={'categoryorder': 'total ascending'},
        xaxis=dict(range=[0, 112], showgrid=True, gridcolor="rgba(148,163,184,0.1)"),
        height=460,
        margin=dict(l=0, r=40, t=20, b=0),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#f8fafc"),
        coloraxis_showscale=False
    )
    st.plotly_chart(fig_bar, width="stretch")

# === TAB 2: PETA JARINGAN BISNIS (2 MODE: MAKRO & MIKRO) ===
with tab_network:
    st.subheader("🕸️ Peta Jaringan Kepemilikan & Mitra Bisnis")
    
    mode_graf = st.radio(
        "Pilih Mode Visualisasi Jaringan:",
        options=[
            "🌐 Peta Klaster Top 10 Hub & Mitra 1-Hop (Makro)",
            "🎯 Investigasi Entitas Spesifik / Ego-Network (Mikro)"
        ],
        horizontal=True
    )

    if mode_graf == "🌐 Peta Klaster Top 10 Hub & Mitra 1-Hop (Makro)":
        st.caption("Node Merah = Perusahaan Hub (High Risk) | Node Biru = Mitra Terdampak")
        
        G = nx.from_pandas_edgelist(filtered_edges, source='source', target='target', create_using=nx.DiGraph())
        top_hubs = filtered_df.sort_values(by='total_koneksi', ascending=False).head(10)['id'].tolist()
        sub_nodes = set(top_hubs)
        for hub in top_hubs:
            if hub in G:
                sub_nodes.update(list(G.neighbors(hub))[:15])
                
        sub_G = G.subgraph(sub_nodes)
        net = Network(height="500px", width="100%", bgcolor="#0b1120", font_color="#f8fafc", directed=True)
        net.barnes_hut(gravity=-2800, central_gravity=0.3, spring_length=140)
        
        for node in sub_G.nodes():
            is_hub = node in top_hubs
            net.add_node(
                str(node),
                label=str(node),
                color="#ef4444" if is_hub else "#38bdf8",
                size=24 if is_hub else 11
            )
        for u, v in sub_G.edges():
            net.add_edge(str(u), str(v), color="#64748b")
            
        net.save_graph("pyvis_graph.html")
        with open("pyvis_graph.html", 'r', encoding='utf-8') as f:
            components.html(f.read(), height=520)

    else:
        col_sel1, col_sel2 = st.columns([2, 1])
        daftar_entitas = df_entities['id'].dropna().tolist()
        default_idx = daftar_entitas.index("Downs Group") if "Downs Group" in daftar_entitas else 0

        with col_sel1:
            target_entity = st.selectbox("Pilih Entitas Pusat Investigasi:", options=daftar_entitas, index=default_idx)
        with col_sel2:
            max_nodes = st.slider("Batas Maksimal Koneksi:", min_value=15, max_value=150, value=80, step=5)

        ego_edges = filtered_edges[
            (filtered_edges['source'] == target_entity) | (filtered_edges['target'] == target_entity)
        ].head(max_nodes)

        if len(ego_edges) > 0:
            net = Network(height="500px", width="100%", bgcolor="#0b1120", font_color="#f8fafc", directed=True)
            net.barnes_hut(gravity=-3200, central_gravity=0.3, spring_length=155)
            net.add_node(target_entity, label=target_entity, color="#ef4444", size=32, title=f"TARGET UTAMA: {target_entity}")

            for _, row in ego_edges.iterrows():
                src, tgt, rel_type = row['source'], row['target'], row['type']
                short_rel = rel_type.split('.')[-1] if pd.notna(rel_type) else ""
                if src != target_entity:
                    net.add_node(src, label=src, color="#f59e0b", size=16)
                if tgt != target_entity:
                    net.add_node(tgt, label=tgt, color="#38bdf8", size=16)
                edge_color = "#ef4444" if "Beneficial" in short_rel else "#64748b"
                net.add_edge(src, tgt, title=f"{rel_type} ({row['start_date']})", label=short_rel, color=edge_color)

            net.save_graph("pyvis_graph.html")
            with open("pyvis_graph.html", 'r', encoding='utf-8') as f:
                components.html(f.read(), height=520)
            st.caption("🔴 Merah: Entitas Target | 🟠 Oranye: Pemegang Saham/Pemilik | 🔵 Biru: Anak Perusahaan/Afiliasi")
        else:
            st.warning("Tidak ditemukan relasi aktif untuk entitas ini pada filter yang dipilih.")

# === TAB 3: TABEL AUDIT COMPLIANCE ===
with tab_audit:
    st.subheader("📋 Tabel Prioritas Audit Compliance")
    cols_to_show = [c for c in ['id', 'type', 'country', 'total_koneksi', 'risk_score', 'risk_category', 'HeadOfOrg', 'revenue'] if c in filtered_df.columns]
    audit_table = filtered_df[cols_to_show].sort_values(by='risk_score', ascending=False).head(100)
    st.dataframe(audit_table, width="stretch", height=480)
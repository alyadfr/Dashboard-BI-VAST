import streamlit as st
import pandas as pd
import networkx as nx
import plotly.express as px
from pyvis.network import Network
import streamlit.components.v1 as components

# 1. Konfigurasi Halaman
st.set_page_config(page_title="Oceanus Compliance Dashboard", layout="wide")

# 2. Load File CSS Eksternal
def load_css(file_name):
    with open(file_name, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

load_css("style.css")

# Header Banner
st.markdown("""
<div class="dashboard-header">
    <h1>🌊 Oceanus Compliance & Market Risk Dashboard</h1>
    <p>Analisis Dampak Jaringan Bisnis & Rantai Pasok Pasca-Kasus IUU Fishing (VAST Challenge 2024 MC3)</p>
</div>
""", unsafe_allow_html=True)

# 3. Load Data & Hitung Metrik Risiko
@st.cache_data
def load_and_process_data():
    nodes = pd.read_csv('vast_mc3_nodes.csv')
    edges = pd.read_csv('vast_mc3_edges.csv')
    
    G = nx.from_pandas_edgelist(edges, source='source', target='target', create_using=nx.DiGraph())
    
    in_deg = dict(G.in_degree())
    out_deg = dict(G.out_degree())
    
    nodes['in_degree'] = nodes['id'].map(in_deg).fillna(0).astype(int)
    nodes['out_degree'] = nodes['id'].map(out_deg).fillna(0).astype(int)
    nodes['total_connections'] = nodes['in_degree'] + nodes['out_degree']
    
    def get_risk(conn):
        if conn >= 10:
            return 'High Risk'
        elif conn >= 3:
            return 'Medium Risk'
        return 'Low Risk'
        
    nodes['risk_level'] = nodes['total_connections'].apply(get_risk)
    return nodes, edges

df_entities, df_links = load_and_process_data()
G = nx.from_pandas_edgelist(df_links, source='source', target='target', create_using=nx.DiGraph())

# --- SIDEBAR FILTER ---
st.sidebar.header("🔍 Filter Analisis Compliance Officer")
selected_risk = st.sidebar.multiselect(
    "Filter Tingkat Risiko:",
    options=['High Risk', 'Medium Risk', 'Low Risk'],
    default=['High Risk', 'Medium Risk', 'Low Risk']
)

search_query = st.sidebar.text_input("Cari Nama Perusahaan / ID Entitas:")

filtered_df = df_entities[df_entities['risk_level'].isin(selected_risk)]
if search_query:
    filtered_df = filtered_df[filtered_df['id'].astype(str).str.contains(search_query, case=False, na=False)]

# --- BARIS 1: KPI SUMMARY CARDS ---
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Entitas Terpantau", f"{len(filtered_df):,}")
col2.metric("Total Relasi Transaksi", f"{len(df_links):,}")
col3.metric("Entitas Berisiko Tinggi", f"{len(df_entities[df_entities['risk_level'] == 'High Risk']):,}")
col4.metric("Koneksi Mitra Terbanyak", f"{int(df_entities['total_connections'].max())} Mitra")

st.divider()

# --- BARIS 2: VISUALISASI JARINGAN & TOP ENTITAS ---
left_col, right_col = st.columns([1.2, 1])

with left_col:
    st.subheader("🕸️ Peta Jaringan Bisnis (Top Hub & Mitra 1-Hop)")
    st.caption("Node Merah = Perusahaan Hub (High Risk) | Node Biru = Mitra Terdampak")
    
    top_hubs = filtered_df.sort_values(by='total_connections', ascending=False).head(10)['id'].tolist()
    sub_nodes = set(top_hubs)
    for hub in top_hubs:
        if hub in G:
            sub_nodes.update(list(G.neighbors(hub))[:15])
            
    sub_G = G.subgraph(sub_nodes)
    net = Network(height="450px", width="100%", bgcolor="#ffffff", font_color="#0F172A")
    
    for node in sub_G.nodes():
        is_hub = node in top_hubs
        net.add_node(
            str(node),
            label=str(node),
            color="#DC2626" if is_hub else "#1E3A8A",
            size=22 if is_hub else 10
        )
    for u, v in sub_G.edges():
        net.add_edge(str(u), str(v))
        
    net.save_graph("pyvis_graph.html")
    with open("pyvis_graph.html", 'r', encoding='utf-8') as f:
        components.html(f.read(), height=470)

with right_col:
    st.subheader("🏢 Top 10 Perusahaan dengan Paparan Risiko Tertinggi")
    st.caption("Berdasarkan total koneksi transaksi masuk & keluar (Degree Centrality)")
    
    top_10 = filtered_df.sort_values(by='total_connections', ascending=False).head(10)
    fig_bar = px.bar(
        top_10,
        x='total_connections',
        y='id',
        orientation='h',
        color='total_connections',
        color_continuous_scale='Reds',
        labels={'total_connections': 'Jumlah Mitra', 'id': 'Entitas'}
    )
    fig_bar.update_layout(
        yaxis={'categoryorder': 'total ascending'},
        height=470,
        margin=dict(l=0, r=0, t=20, b=0),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)"
    )
    st.plotly_chart(fig_bar, use_container_width=True)

st.divider()

# --- BARIS 3: TABEL AUDIT COMPLIANCE ---
st.subheader("📋 Tabel Prioritas Audit Compliance")
cols_to_show = [c for c in ['id', 'type', 'in_degree', 'out_degree', 'total_connections', 'risk_level'] if c in filtered_df.columns]
audit_table = filtered_df[cols_to_show].sort_values(by='total_connections', ascending=False).head(50)
st.dataframe(audit_table, use_container_width=True)
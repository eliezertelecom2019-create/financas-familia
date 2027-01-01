import streamlit as st
import json
import os
import io
import requests
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime

# --- CONFIGURAÇÕES DO TELEGRAM ---
TELEGRAM_TOKEN = "8840187134:AAECt4T_ZLkIVJTth9RV6FKHJOagpQCXkhk"
TELEGRAM_CHAT_ID = "1245554938"

st.set_page_config(page_title="Finanças da Família", page_icon="💰", layout="centered")
ARQUIVO = "dados_familia.json"

def carregar_dados():
    if os.path.exists(ARQUIVO):
        with open(ARQUIVO, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def salvar_dados(dados):
    with open(ARQUIVO, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)

def enviar_relatorio_telegram(df, receitas, despesas, saldo):
    hoje = datetime.now().strftime("%d/%m/%Y")
    df_hoje = df[df["Data"] == hoje]
    
    texto = f"📊 *RELATÓRIO FINANCEIRO FAMILIAR ({hoje})*\n\n"
    texto += f"🟢 *Entradas totais:* R$ {receitas:,.2f}\n"
    texto += f"🔴 *Saídas totais:* R$ {despesas:,.2f}\n"
    texto += f"💰 *Saldo atual:* R$ {saldo:,.2f}\n"
    texto += "────────────────────\n"
    
    if not df_hoje.empty:
        texto += "*Lançamentos de hoje:*\n"
        for _, row in df_hoje.iterrows():
            sinal = "➕" if row["Tipo"] == "Receita" else "➖"
            texto += f"{sinal} {row['Pessoa']} | {row['Categoria']}: R$ {row['Valor']:,.2f}\n"
    else:
        texto += "_Nenhum lançamento registrado hoje._\n"

      base_url = "https://" + "api.telegram.org/bot" + TELEGRAM_TOKEN
    url_msg = f"{base_url}/sendMessage"

    requests.post(url_msg, data={
        "chat_id": TELEGRAM_CHAT_ID,
        "text": texto,
        "parse_mode": "Markdown"
    })

    df_despesas = df[df["Tipo"] == "Despesa"]
    if not df_despesas.empty:
        resumo_cat = df_despesas.groupby("Categoria")["Valor"].sum().sort_values(ascending=True)
        
        fig, ax = plt.subplots(figsize=(6, 4))
        barras = ax.barh(resumo_cat.index, resumo_cat.values, color="#ff4b4b")
        ax.set_title(f"Gastos por Categoria ({hoje})", fontsize=12, fontweight="bold")
        ax.set_xlabel("Valor (R$)")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        
        for barra in barras:
            largura = barra.get_width()
            ax.text(largura + (largura * 0.02), barra.get_y() + barra.get_height()/2,
                    f"R$ {largura:,.2f}", va="center", fontsize=9)
        
        plt.tight_layout()
        
        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=150)
        buf.seek(0)
        plt.close(fig)

        url_foto = f"{base_url}/sendPhoto"

        requests.post(url_foto, data={"chat_id": TELEGRAM_CHAT_ID}, files={"photo": buf})

dados = carregar_dados()

st.title("📱 Controle Financeiro Familiar")
aba1, aba2 = st.tabs(["➕ Novo Lançamento", "📊 Relatório"])

with aba1:
    with st.form("form_lancamento", clear_on_submit=True):
        tipo = st.selectbox("Tipo", ["Despesa", "Receita"])
        pessoa = st.text_input("Pessoa", placeholder="Ex: Pai, Mãe, Filho")
        categoria = st.text_input("Categoria", placeholder="Ex: Mercado, Luz, Salário")
        valor = st.number_input("Valor (R$)", min_value=0.0, format="%.2f", step=10.0)
        
        if st.form_submit_button("Salvar Lançamento", use_container_width=True):
            if valor > 0:
                dados.append({
                    "Data": datetime.now().strftime("%d/%m/%Y"),
                    "Tipo": tipo,
                    "Pessoa": pessoa.strip() or "Geral",
                    "Categoria": categoria.strip() or "Outros",
                    "Valor": valor
                })
                salvar_dados(dados)
                st.success("✅ Lançamento salvo com sucesso!")
                st.rerun()
            else:
                st.error("⚠️ Digite um valor maior que zero.")

with aba2:
    if not dados:
        st.info("Nenhum lançamento registrado ainda.")
    else:
        df = pd.DataFrame(dados)
        receitas = df[df["Tipo"] == "Receita"]["Valor"].sum()
        despesas = df[df["Tipo"] == "Despesa"]["Valor"].sum()
        saldo = receitas - despesas

        col1, col2, col3 = st.columns(3)
        col1.metric("Entradas", f"R$ {receitas:,.2f}")
        col2.metric("Saídas", f"R$ {despesas:,.2f}")
        col3.metric("Saldo", f"R$ {saldo:,.2f}")

        if st.button("📤 Enviar Resumo e Gráfico para o Telegram", type="primary", use_container_width=True):
            with st.spinner("Gerando gráfico e enviando para o Telegram..."):
                enviar_relatorio_telegram(df, receitas, despesas, saldo)
            st.success("✅ Relatório e gráfico enviados para o Telegram!")

        st.divider()
        st.subheader("Gastos por Categoria")
        df_despesas = df[df["Tipo"] == "Despesa"]
        if not df_despesas.empty:
            resumo_cat = df_despesas.groupby("Categoria")["Valor"].sum().reset_index()
            st.bar_chart(resumo_cat, x="Categoria", y="Valor")

        st.subheader("Histórico de Lançamentos")
        st.dataframe(df.iloc[::-1], use_container_width=True, hide_index=True)

import streamlit as st
import json
import os
import pandas as pd
from datetime import datetime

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

dados = carregar_dados()

st.title("📱 Controle Financeiro Familiar")

aba1, aba2 = st.tabs(["➕ Novo Lançamento", "📊 Relatório"])

with aba1:
    with st.form("form_lancamento", clear_on_submit=True):
        tipo = st.selectbox("Tipo", ["Despesa", "Receita"])
        pessoa = st.text_input("Pessoa", placeholder="Ex: Pai, Mãe, Filho")
        categoria = st.text_input("Categoria", placeholder="Ex: Mercado, Luz, Salário")
        valor = st.number_input("Valor (R$)", min_value=0.0, format="%.2f", step=10.0)
        
        enviado = st.form_submit_button("Salvar Lançamento", use_container_width=True)
        
        if enviado:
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

        st.divider()
        st.subheader("Gastos por Categoria")
        df_despesas = df[df["Tipo"] == "Despesa"]
        if not df_despesas.empty:
            resumo_cat = df_despesas.groupby("Categoria")["Valor"].sum().reset_index()
            st.bar_chart(resumo_cat, x="Categoria", y="Valor")

        st.subheader("Histórico de Lançamentos")
        st.dataframe(df.iloc[::-1], use_container_width=True, hide_index=True)

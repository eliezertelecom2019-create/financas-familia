import streamlit as st
import json
import urllib.parse
import requests
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime, timezone, timedelta

st.set_page_config(page_title="Finanças da Família", page_icon="💰", layout="centered")

TELEGRAM_TOKEN = st.secrets["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = st.secrets["TELEGRAM_CHAT_ID"]

@st.cache_resource
def conectar_planilha():
    scopes = ["https://www.googleapis" + ".com/auth/spreadsheets", "https://www.googleapis" + ".com/auth/drive"]
    creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
    gc = gspread.authorize(creds)
    return gc.open("Financeiro_Familiar").sheet1

aba = conectar_planilha()

def limpar_moeda(serie):
    return pd.to_numeric(
        serie.astype(str).str.replace("R$", "", regex=False).str.replace(",", ".").str.strip(),
        errors="coerce"
    ).fillna(0.0)

def carregar_dados():
    linhas = aba.get_all_values()
    if len(linhas) <= 1:
        return pd.DataFrame()
    colunas = ["DATA", "TIPO", "PESSOA", "CATEGORIA", "DESCRIÇÃO", "PAGAMENTO", "VALOR", "RESERVA EMERGENCIA"]
    dados = []
    for idx, linha in enumerate(linhas[1:], start=2):
        if any(linha):
            linha_ajustada = linha[:8] + [""] * (8 - len(linha))
            dados.append([idx] + linha_ajustada)
    df = pd.DataFrame(dados, columns=["LINHA"] + colunas)
    df["VALOR"] = limpar_moeda(df["VALOR"])
    df["RESERVA EMERGENCIA"] = limpar_moeda(df["RESERVA EMERGENCIA"])
    
    # Extrai Mes/Ano (MM/AAAA) a partir da data DD/MM/AAAA
    datas_dt = pd.to_datetime(df["DATA"], format="%d/%m/%Y", errors="coerce")
    df["MES_ANO"] = datas_dt.dt.strftime("%m/%Y").fillna("Sem Data")
    return df

def enviar_relatorio_telegram(df_filtrado, receitas, despesas, saldo, total_reserva, periodo_titulo):
    fuso_br = timezone(timedelta(hours=-3))
    hoje = datetime.now(fuso_br).strftime("%d/%m/%Y")
    df_hoje = df_filtrado[df_filtrado["DATA"] == hoje]

    texto = f"📊 *RELATÓRIO FINANCEIRO ({periodo_titulo})*\n\n"
    texto += f"🟢 *Entradas:* R$ {receitas:,.2f}\n"
    texto += f"🔴 *Saídas:* R$ {despesas:,.2f}\n"
    texto += f"💰 *Saldo:* R$ {saldo:,.2f}\n"
    texto += f"🛡️ *Reserva de Emergência:* R$ {total_reserva:,.2f}\n"
    texto += "────────────────────\n"

    if not df_hoje.empty:
        texto += f"*Lançamentos de hoje ({hoje}):*\n"
        for _, row in df_hoje.iterrows():
            sinal = "➕" if row["TIPO"] == "Receita" else "➖"
            desc = f" ({row['DESCRIÇÃO']})" if str(row["DESCRIÇÃO"]).strip() else ""
            res_txt = f" | 🛡️ Reserva: R$ {row['RESERVA EMERGENCIA']:,.2f}" if row["RESERVA EMERGENCIA"] > 0 else ""
            texto += f"{sinal} {row['PESSOA']} | {row['CATEGORIA']}{desc} [{row['PAGAMENTO']}]: R$ {row['VALOR']:,.2f}{res_txt}\n"
    else:
        texto += f"_Nenhum lançamento registrado hoje ({hoje})._\n"

    base_url = "https://" + "api.telegram.org/bot" + TELEGRAM_TOKEN
    requests.post(f"{base_url}/sendMessage", data={
        "chat_id": TELEGRAM_CHAT_ID,
        "text": texto,
        "parse_mode": "Markdown"
    })

    df_despesas = df_filtrado[df_filtrado["TIPO"] == "Despesa"]
    if not df_despesas.empty:
        resumo_cat = df_despesas.groupby("CATEGORIA")["VALOR"].sum()
        config_grafico = {
            "type": "bar",
            "data": {
                "labels": list(resumo_cat.index),
                "datasets": [{
                    "label": f"Gastos por Categoria ({periodo_titulo})",
                    "data": [round(float(v), 2) for v in resumo_cat.values],
                    "backgroundColor": "#ff4b4b"
                }]
            }
        }
        grafico_json = urllib.parse.quote(json.dumps(config_grafico))
        url_foto = "https://" + f"quickchart.io/chart?c={grafico_json}&w=600&h=400&bkg=white"
        requests.post(f"{base_url}/sendPhoto", data={
            "chat_id": TELEGRAM_CHAT_ID,
            "photo": url_foto
        })

st.title("📱 Controle Financeiro Familiar")
aba1, aba2 = st.tabs(["➕ Novo Lançamento", "📊 Relatório"])

with aba1:
    with st.form("form_lancamento", clear_on_submit=True):
        tipo = st.selectbox("Tipo", ["Despesa", "Receita"])
        pessoa = st.text_input("Pessoa", placeholder="Ex: Pai, Mãe, Filho")
        categoria = st.text_input("Categoria", placeholder="Ex: Mercado, Luz, Salário")
        descricao = st.text_input("Descrição", placeholder="Ex: Compras da semana, Conta de água")
        pagamento = st.selectbox("Forma de Pagamento", ["Pix", "Cartão de Crédito", "Cartão de Débito", "Dinheiro", "Boleto"])
        valor = st.number_input("Valor (R$)", min_value=0.0, format="%.2f", step=10.0)
        reserva = st.number_input("Reserva de Emergência (R$)", min_value=0.0, format="%.2f", step=10.0, help="Preencha se quiser guardar um valor na reserva neste lançamento")

        if st.form_submit_button("Salvar Lançamento", use_container_width=True):
            if valor > 0 or reserva > 0:
                fuso_br = timezone(timedelta(hours=-3))
                data_hoje = datetime.now(fuso_br).strftime("%d/%m/%Y")
                nova_linha = [
                    data_hoje,
                    tipo,
                    pessoa.strip() or "Geral",
                    categoria.strip() or "Outros",
                    descricao.strip(),
                    pagamento,
                    float(valor),
                    float(reserva)
                ]
                aba.append_row(nova_linha)
                st.success("✅ Salvo direto no Google Sheets!")
                st.rerun()
            else:
                st.error("⚠️ Digite um valor ou uma reserva maior que zero.")

with aba2:
    df = carregar_dados()
    if df.empty:
        st.info("Nenhum lançamento registrado na planilha ainda.")
    else:
        # Filtro por Mês/Ano (já abre selecionado no mês atual)
        fuso_br = timezone(timedelta(hours=-3))
        mes_atual = datetime.now(fuso_br).strftime("%m/%Y")
        meses_disponiveis = sorted(df["MES_ANO"].unique().tolist(), reverse=True)
        opcoes_filtro = ["Todos os meses"] + meses_disponiveis
        indice_padrao = opcoes_filtro.index(mes_atual) if mes_atual in opcoes_filtro else 0

        mes_selecionado = st.selectbox("📅 Filtrar por Mês:", opcoes_filtro, index=indice_padrao)

        if mes_selecionado == "Todos os meses":
            df_filtrado = df.copy()
        else:
            df_filtrado = df[df["MES_ANO"] == mes_selecionado]

        receitas = df_filtrado[df_filtrado["TIPO"] == "Receita"]["VALOR"].sum()
        despesas = df_filtrado[df_filtrado["TIPO"] == "Despesa"]["VALOR"].sum()
        saldo = receitas - despesas
        total_reserva = df_filtrado["RESERVA EMERGENCIA"].sum()

        col1, col2 = st.columns(2)
        col1.metric("🟢 Entradas", f"R$ {receitas:,.2f}")
        col2.metric("🔴 Saídas", f"R$ {despesas:,.2f}")

        col3, col4 = st.columns(2)
        col3.metric("💰 Saldo", f"R$ {saldo:,.2f}")
        col4.metric("🛡️ Reserva de Emergência", f"R$ {total_reserva:,.2f}")

        if st.button("📤 Enviar Resumo e Gráfico Agora", type="primary", use_container_width=True):
            with st.spinner("Gerando gráfico e enviando..."):
                enviar_relatorio_telegram(df_filtrado, receitas, despesas, saldo, total_reserva, mes_selecionado)
            st.success("✅ Enviado para o Telegram!")

        st.divider()
        st.subheader(f"Gastos por Categoria ({mes_selecionado})")
        df_despesas = df_filtrado[df_filtrado["TIPO"] == "Despesa"]
        if not df_despesas.empty:
            resumo_cat = df_despesas.groupby("CATEGORIA")["VALOR"].sum().reset_index()
            st.bar_chart(resumo_cat, x="CATEGORIA", y="VALOR")
        else:
            st.info("Nenhuma despesa registrada neste período.")

        st.subheader("Histórico da Planilha")
        colunas_exibir = ["LINHA", "DATA", "TIPO", "PESSOA", "CATEGORIA", "DESCRIÇÃO", "PAGAMENTO", "VALOR", "RESERVA EMERGENCIA"]
        st.dataframe(df_filtrado[colunas_exibir].iloc[::-1], use_container_width=True, hide_index=True)

        with st.expander("🗑️ Desfazer ou Excluir Lançamento"):
            opcoes = {
                f"Linha {row['LINHA']} | {row['DATA']} - {row['CATEGORIA']} (R$ {row['VALOR']:,.2f})": int(row["LINHA"])
                for _, row in df_filtrado.iloc[::-1].iterrows()
            }
            selecionado = st.selectbox("Escolha o lançamento para apagar:", list(opcoes.keys()))
            if st.button("Apagar Lançamento Selecionado", use_container_width=True):
                aba.delete_rows(opcoes[selecionado])
                st.success("✅ Lançamento apagado!")
                st.rerun()

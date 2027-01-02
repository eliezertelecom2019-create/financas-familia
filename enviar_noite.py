import os
import json
import tomllib
import urllib.parse
import requests
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime, timezone, timedelta

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

raw_creds = os.environ["GOOGLE_CREDENTIALS_JSON"].strip()
if raw_creds.startswith("{"):
    CREDS_DICT = json.loads(raw_creds)
else:
    dados_toml = tomllib.loads(raw_creds)
    CREDS_DICT = dados_toml.get("gcp_service_account", dados_toml)

scopes = ["https://www.googleapis" + ".com/auth/spreadsheets", "https://www.googleapis" + ".com/auth/drive"]
creds = Credentials.from_service_account_info(CREDS_DICT, scopes=scopes)
gc = gspread.authorize(creds)
aba = gc.open("Financeiro_Familiar").sheet1

linhas = aba.get_all_values()
if len(linhas) <= 1:
    exit(0)

colunas = ["DATA", "TIPO", "PESSOA", "CATEGORIA", "DESCRIÇÃO", "PAGAMENTO", "VALOR"]
dados = [linha[:7] + [""] * (7 - len(linha)) for linha in linhas[1:] if any(linha)]
df = pd.DataFrame(dados, columns=colunas)
df["VALOR"] = pd.to_numeric(df["VALOR"].astype(str).str.replace("R$", "", regex=False).str.replace(",", ".").str.strip(), errors="coerce").fillna(0.0)

fuso_br = timezone(timedelta(hours=-3))
hoje = datetime.now(fuso_br).strftime("%d/%m/%Y")
df_hoje = df[df["DATA"] == hoje]

receitas = df[df["TIPO"] == "Receita"]["VALOR"].sum()
despesas = df[df["TIPO"] == "Despesa"]["VALOR"].sum()
saldo = receitas - despesas

texto = f"🌙 *FECHAMENTO FINANCEIRO DO DIA ({hoje})*\n\n"
texto += f"🟢 *Entradas totais:* R$ {receitas:,.2f}\n"
texto += f"🔴 *Saídas totais:* R$ {despesas:,.2f}\n"
texto += f"💰 *Saldo atual:* R$ {saldo:,.2f}\n"
texto += "────────────────────\n"

if not df_hoje.empty:
    texto += "*Lançamentos de hoje:*\n"
    for _, row in df_hoje.iterrows():
        sinal = "➕" if row["TIPO"] == "Receita" else "➖"
        desc = f" ({row['DESCRIÇÃO']})" if str(row["DESCRIÇÃO"]).strip() else ""
        texto += f"{sinal} {row['PESSOA']} | {row['CATEGORIA']}{desc} [{row['PAGAMENTO']}]: R$ {row['VALOR']:,.2f}\n"
else:
    texto += "_Nenhum lançamento registrado hoje._\n"

base_url = "https://" + "api.telegram.org/bot" + TELEGRAM_TOKEN
requests.post(f"{base_url}/sendMessage", data={
    "chat_id": TELEGRAM_CHAT_ID,
    "text": texto,
    "parse_mode": "Markdown"
})

df_despesas = df[df["TIPO"] == "Despesa"]
if not df_despesas.empty:
    resumo_cat = df_despesas.groupby("CATEGORIA")["VALOR"].sum()
    config_grafico = {
        "type": "bar",
        "data": {
            "labels": list(resumo_cat.index),
            "datasets": [{
                "label": f"Gastos por Categoria ({hoje})",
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

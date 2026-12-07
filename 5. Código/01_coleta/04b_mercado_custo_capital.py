"""
04b. Séries de mercado para o custo de capital: taxa livre de risco, custo da dívida e prêmio de risco.

  FRED BAA     rendimento dos títulos corporativos Baa da Moody's (% a.a., mensal), a classe de rating da
               Gerdau (grau de investimento pela maioria das três agências em todas as datas-base)
  FRED GS10    Treasury de 10 anos dos EUA (% a.a., mensal), base do spread BAA menos GS10
  BCRD         EMBI Global Diversified do Brasil (J.P. Morgan, % diário, desde 2007), o spread de default do
               país; o Banco Central da República Dominicana publica a série de todos os países da América Latina
  Ipeadata     EMBI+ Brasil (JPM366_EMBI366, pontos-base, diário), interrompido em 30/07/2024; fica para comparação
  Tesouro      taxas diárias do Tesouro Direto (Tesouro Transparente); usa-se a NTN-F (Tesouro Prefixado com
               Juros Semestrais), o prefixado mais longo do governo, como base da taxa livre de risco
  Shiller      ie_data.xls (shillerdata.com): índices mensais de retorno total real do S&P Composite e dos
               títulos de 10 anos dos EUA desde 1871, para o prêmio de risco histórico calculado no notebook

Saídas: os arquivos baixados em "Downloads originais (raw)/" (fred/, bancentral_do/, ipeadata/, tesouro/, shiller/) e,
em "Tabelas intermediárias (CSV)/", spread_baa_mensal.csv, embi_gd_diario.csv, embi_diario.csv, ntnf_diario.csv e
retornos_eua_dezembro.csv.
Uso: python 04b_mercado_custo_capital.py [--forcar]
"""

import json
import os
import re
import sys

import pandas as pd
import requests
from _comum import FORCAR, HEADERS, baixar, caminho_tratado, pasta_raw, url_fred

SERIES_SPREAD = {
    "BAA": "Moody's Seasoned Baa Corporate Bond Yield (% a.a.)",
    "GS10": "Treasury de 10 anos dos EUA, média mensal (% a.a.)",
}
URL_EMBI = "http://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='JPM366_EMBI366')"
URL_EMBI_GD = (
    "https://cdn.bancentral.gov.do/documents/entorno-internacional/documents/Serie_Historica_Spread_del_EMBI.xlsx"
)
URL_TESOURO = (
    "https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/"
    "resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/precotaxatesourodireto.csv"
)
EXCEL_DIA_ZERO = pd.Timestamp("1899-12-30")
TITULO_NTNF = "Tesouro Prefixado com Juros Semestrais"
URL_SHILLER = "https://shillerdata.com/"

# Aba "Data" do ie_data.xls: linhas de cabeçalho antes dos dados e colunas usadas (posição: nome)
SHILLER_LINHAS_CABECALHO = 8
SHILLER_COLUNAS = {0: "data", 9: "acoes_tr_real", 18: "titulos_tr_real"}


def baixar_ou_parar(url, arquivo, fonte, descricao):
    """Baixa o arquivo; sem ele as tabelas seguintes não se montam, e o script para."""
    if not baixar(url, arquivo, fonte, obs=descricao):
        sys.exit(f"Sem o arquivo {os.path.basename(arquivo)} ({fonte})")


def spread_baa():
    """Spread de crédito mensal: rendimento Baa menos Treasury de 10 anos."""
    series = {}
    for serie, descricao in SERIES_SPREAD.items():
        arquivo = os.path.join(pasta_raw("fred"), f"{serie}.csv")
        baixar_ou_parar(url_fred(serie), arquivo, "FRED", descricao)
        valores = pd.read_csv(arquivo)
        series[serie] = pd.Series(
            pd.to_numeric(valores.iloc[:, 1], errors="coerce").values, index=pd.to_datetime(valores.iloc[:, 0])
        )
    spread = pd.DataFrame({"baa": series["BAA"], "gs10": series["GS10"]}).dropna()
    spread["spread_baa"] = spread["baa"] - spread["gs10"]
    return spread.rename_axis("mes")


def embi_brasil():
    """EMBI+ Brasil diário, em pontos-base."""
    arquivo = os.path.join(pasta_raw("ipeadata"), "embi_brasil.json")
    baixar_ou_parar(URL_EMBI, arquivo, "Ipeadata", "EMBI+ Risco-Brasil (JP Morgan), pontos-base, diário")
    with open(arquivo, encoding="utf-8") as conteudo:
        valores = pd.DataFrame(json.load(conteudo)["value"])
    embi = pd.DataFrame({"data": pd.to_datetime(valores["VALDATA"].str[:10]), "embi_pb": valores["VALVALOR"]})
    return embi.dropna().sort_values("data")


def embi_global_diversificado():
    """EMBI Global Diversified do Brasil (J.P. Morgan), diário, em pontos-base, pela série que o Banco Central da
    República Dominicana publica (o EMBI+ do Ipeadata parou em 30/07/2024)."""
    arquivo = os.path.join(pasta_raw("bancentral_do"), "spread_embi.xlsx")
    baixar_ou_parar(URL_EMBI_GD, arquivo, "Banco Central da República Dominicana", "EMBI Global Diversified, % diário")
    tabela = pd.read_excel(arquivo, header=1)
    # Se a data vier como número de série do Excel (dias desde 30/12/1899), converte-se
    datas = tabela["Fecha"].map(
        lambda valor: EXCEL_DIA_ZERO + pd.Timedelta(days=valor)
        if isinstance(valor, (int, float))
        else pd.to_datetime(valor, errors="coerce")
    )
    embi = pd.DataFrame({"data": datas, "embi_pb": pd.to_numeric(tabela["Brasil"], errors="coerce") * 100})
    return embi.dropna().sort_values("data")


def ntnf_diario():
    """Taxa de compra da manhã da NTN-F (% a.a., a que o Tesouro oferece ao investidor), por dia e vencimento."""
    arquivo = os.path.join(pasta_raw("tesouro"), "precotaxatesourodireto.csv")
    baixar_ou_parar(URL_TESOURO, arquivo, "Tesouro Transparente", "Taxas dos títulos ofertados pelo Tesouro Direto")
    tesouro = pd.read_csv(arquivo, sep=";", decimal=",")
    tesouro = tesouro[tesouro["Tipo Titulo"] == TITULO_NTNF]
    ntnf = pd.DataFrame(
        {
            "data": pd.to_datetime(tesouro["Data Base"], dayfirst=True),
            "vencimento": pd.to_datetime(tesouro["Data Vencimento"], dayfirst=True),
            "taxa_compra": tesouro["Taxa Compra Manha"],
        }
    )
    return ntnf[ntnf["taxa_compra"] > 0].sort_values(["data", "vencimento"])


def baixar_shiller(arquivo):
    """O link do ie_data.xls muda a cada atualização do site; por isso é lido na página antes do download."""
    pagina = requests.get(URL_SHILLER, headers=HEADERS, timeout=60).text
    link = re.search(r'href="(//[^"]*/ie_data\.xls[^"]*)"', pagina)
    if not link:
        sys.exit("Não achei o link do ie_data.xls em shillerdata.com")
    descricao = "ie_data.xls: S&P Composite e títulos de 10 anos, retornos totais reais mensais desde 1871"
    baixar("https:" + link.group(1), arquivo, "Shiller", forcar=True, obs=descricao)


def retornos_eua_dezembro():
    """Índices de retorno total real de ações e títulos dos EUA em dezembro de cada ano."""
    arquivo = os.path.join(pasta_raw("shiller"), "ie_data.xls")
    if FORCAR or not os.path.exists(arquivo):
        baixar_shiller(arquivo)
    shiller = pd.read_excel(arquivo, sheet_name="Data", header=None, skiprows=SHILLER_LINHAS_CABECALHO)
    shiller = shiller[list(SHILLER_COLUNAS)].rename(columns=SHILLER_COLUNAS)
    shiller = shiller[pd.to_numeric(shiller["data"], errors="coerce").notna()].dropna()
    # A data vem como número no formato ano.mês: 1871.01 é janeiro e 1871.1 é outubro.
    shiller["ano"] = shiller["data"].astype(float).astype(int)
    shiller["mes"] = ((shiller["data"].astype(float) - shiller["ano"]) * 100).round().astype(int)
    return shiller[shiller["mes"] == 12][["ano", "acoes_tr_real", "titulos_tr_real"]]


def main():
    spread = spread_baa()
    spread.to_csv(caminho_tratado("spread_baa_mensal.csv"))
    embi = embi_global_diversificado()
    embi.to_csv(caminho_tratado("embi_gd_diario.csv"), index=False)
    embi_brasil().to_csv(caminho_tratado("embi_diario.csv"), index=False)
    ntnf = ntnf_diario()
    ntnf.to_csv(caminho_tratado("ntnf_diario.csv"), index=False)
    dezembros = retornos_eua_dezembro()
    dezembros.to_csv(caminho_tratado("retornos_eua_dezembro.csv"), index=False)
    print(
        f"spread Baa: {spread.index.min():%Y-%m} a {spread.index.max():%Y-%m}; "
        f"EMBI: {embi['data'].min():%Y-%m-%d} a {embi['data'].max():%Y-%m-%d}; "
        f"NTN-F: {ntnf['data'].min():%Y-%m-%d} a {ntnf['data'].max():%Y-%m-%d}; "
        f"Shiller (dezembros): {dezembros['ano'].min()} a {dezembros['ano'].max()}"
    )


if __name__ == "__main__":
    main()

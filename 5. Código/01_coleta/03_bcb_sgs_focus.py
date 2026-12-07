"""
03. Banco Central do Brasil: séries do SGS e expectativas do Focus (API Olinda).

SGS: a API limita as séries diárias a 10 anos por consulta, por isso o download vai em blocos de 5 anos.
  12    CDI (% a.d.)                          diária
  11    Selic efetiva (% a.d.)                diária
  432   Meta Selic (% a.a.)                   diária
  1     PTAX venda (R$/US$)                   diária
  433   IPCA (% a.m.)                         mensal
  24363 IBC-Br (índice, sem ajuste sazonal)   mensal
  7326  PIB real (var. % anual)               anual

Focus (ExpectativasMercadoAnuais): PIB Total, IPCA, Câmbio e Selic, com todos os respondentes (base de cálculo 0),
para o ano da pesquisa e os quatro seguintes. Guardam-se a última pesquisa de cada mês (série macro) e a última de
cada semana, publicada no Relatório Focus da segunda-feira seguinte (a que entra em cada data-base).

Saídas: "Downloads originais (raw)/bcb/" com sgs_<codigo>.csv e focus_anuais_<indicador>.csv (a resposta
completa da API) e "Tabelas intermediárias (CSV)/" com focus_mensal.csv e focus_semanal.csv.
Uso: python 03_bcb_sgs_focus.py [--forcar]
"""

import datetime as dt
import os
import urllib.parse

import pandas as pd
from _comum import (
    ANO_INICIO_MACRO,
    FOCUS_ANOS_A_FRENTE,
    FOCUS_INDICADORES,
    FORCAR,
    URL_FOCUS,
    caminho_tratado,
    get_json,
    pasta_raw,
    registrar,
    url_sgs,
)

PASTA_BCB = pasta_raw("bcb")
HOJE = dt.date.today()
ANOS_POR_CONSULTA = 5

SERIES = {
    12: "CDI (% a.d.)",
    11: "Selic efetiva (% a.d.)",
    432: "Meta Selic (% a.a.)",
    1: "PTAX venda (R$/US$)",
    433: "IPCA (% a.m.)",
    24363: "IBC-Br (índice 2002=100, sem ajuste)",
    7326: "PIB real (var. % anual)",
}


def baixar_sgs(codigo):
    """Baixa a série inteira em blocos e grava sgs_<codigo>.csv; se um bloco falhar, o script para,
    para não deixar lacuna silenciosa."""
    arquivo = os.path.join(PASTA_BCB, f"sgs_{codigo}.csv")
    if os.path.exists(arquivo) and not FORCAR:
        print(f"SGS {codigo}: já existe")
        return
    partes = []
    for inicio in range(ANO_INICIO_MACRO, HOJE.year + 1, ANOS_POR_CONSULTA):
        fim = min(dt.date(inicio + ANOS_POR_CONSULTA - 1, 12, 31), HOJE)
        resposta = get_json(f"{url_sgs(codigo)}&dataInicial=01/01/{inicio}&dataFinal={fim:%d/%m/%Y}")
        if isinstance(resposta, list) and resposta:
            partes.append(pd.DataFrame(resposta))
    serie = pd.concat(partes).drop_duplicates("data")
    serie["data"] = pd.to_datetime(serie["data"], dayfirst=True)
    serie["valor"] = pd.to_numeric(serie["valor"], errors="coerce")
    serie = serie.sort_values("data")
    serie.to_csv(arquivo, index=False)
    periodo = f"{len(serie)} obs {serie['data'].min().date()} a {serie['data'].max().date()}"
    origem = f"{url_sgs(codigo)} (blocos de {ANOS_POR_CONSULTA} anos desde {ANO_INICIO_MACRO})"
    registrar("BCB-SGS", origem, arquivo, f"{SERIES[codigo]}; {periodo}")
    print(f"SGS {codigo}: {periodo}")


def baixar_focus(indicador, apelido):
    """Baixa todas as pesquisas do indicador, se ainda não baixadas, e devolve o caminho do arquivo."""
    arquivo = os.path.join(PASTA_BCB, f"focus_anuais_{apelido}.csv")
    if os.path.exists(arquivo) and not FORCAR:
        return arquivo
    # O parâmetro $select provoca erro 403 no firewall do Olinda; por isso vêm todas as colunas.
    filtro = urllib.parse.quote(f"Indicador eq '{indicador}'")
    url = f"{URL_FOCUS}?$filter={filtro}&$format=json&$top=1000000"
    pesquisas = pd.DataFrame(get_json(url, timeout=600)["value"])
    pesquisas.to_csv(arquivo, index=False)
    registrar("BCB-Focus (Olinda)", url, arquivo, f"{len(pesquisas)} linhas")
    print(f"Focus {indicador}: {len(pesquisas)} linhas")
    return arquivo


def amostra_mensal(arquivo):
    """Última pesquisa de cada mês, com todos os respondentes, para o ano da pesquisa e os seguintes."""
    focus = pd.read_csv(arquivo)
    focus["Data"] = pd.to_datetime(focus["Data"])
    focus = focus[focus["baseCalculo"] == 0]
    # Alguns indicadores têm detalhe (o Câmbio tem "Fim do ano" e "Média do ano"); fica o de fim de ano.
    if "IndicadorDetalhe" in focus.columns:
        detalhe = focus["IndicadorDetalhe"]
        focus = focus[detalhe.isna() | detalhe.astype(str).str.contains("Fim", case=False)]
    mes = focus["Data"].dt.to_period("M")
    focus = focus[focus["Data"] == focus.groupby(mes)["Data"].transform("max")]
    focus["DataReferencia"] = pd.to_numeric(focus["DataReferencia"], errors="coerce")
    ano_pesquisa = focus["Data"].dt.year
    no_horizonte = focus["DataReferencia"].between(ano_pesquisa, ano_pesquisa + FOCUS_ANOS_A_FRENTE)
    return focus[no_horizonte]


def amostra_semanal(arquivo):
    """Última estatística de cada semana, a que o Relatório Focus publica na segunda-feira seguinte."""
    focus = pd.read_csv(arquivo)
    focus["Data"] = pd.to_datetime(focus["Data"])
    focus = focus[focus["baseCalculo"] == 0]
    if "IndicadorDetalhe" in focus.columns:
        detalhe = focus["IndicadorDetalhe"]
        focus = focus[detalhe.isna() | detalhe.astype(str).str.contains("Fim", case=False)]
    semana = focus["Data"].dt.to_period("W-SUN")
    focus = focus[focus["Data"] == focus.groupby(semana)["Data"].transform("max")].copy()
    focus["data_publicacao"] = semana[focus.index].dt.end_time.dt.normalize() + pd.Timedelta(days=1)
    focus["DataReferencia"] = pd.to_numeric(focus["DataReferencia"], errors="coerce")
    ano_pesquisa = focus["Data"].dt.year
    no_horizonte = focus["DataReferencia"].between(ano_pesquisa, ano_pesquisa + FOCUS_ANOS_A_FRENTE)
    return focus[no_horizonte]


def main():
    for codigo in SERIES:
        baixar_sgs(codigo)
    arquivos = [baixar_focus(indicador, apelido) for indicador, apelido in FOCUS_INDICADORES.items()]
    focus = pd.concat([amostra_mensal(arquivo) for arquivo in arquivos]).sort_values(["Indicador", "Data", "DataReferencia"])
    focus.to_csv(caminho_tratado("focus_mensal.csv"), index=False)
    print("Focus mensal:", len(focus), "linhas", focus["Data"].min().date(), "a", focus["Data"].max().date())
    semanal = pd.concat([amostra_semanal(arquivo) for arquivo in arquivos]).sort_values(["Indicador", "Data", "DataReferencia"])
    semanal.to_csv(caminho_tratado("focus_semanal.csv"), index=False)
    print("Focus semanal:", len(semanal), "linhas")


if __name__ == "__main__":
    main()

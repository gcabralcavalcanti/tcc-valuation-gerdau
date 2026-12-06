"""
02. Preços diários, proventos e desdobramentos pelo Yahoo Finance (pacote yfinance).

Baixa, de 2005 até hoje, os preços de GGBR4, GGBR3 e Ibovespa e, para comparação, de CSNA3 e USIM5, com os
proventos e os desdobramentos e bonificações de cada ativo.

Saídas em "Downloads originais (raw)/yfinance/":
  precos_<ativo>.csv      Date, Open, High, Low, Close, Adj Close, Volume
  dividendos_<ativo>.csv  Date, Dividends (R$ por ação, já ajustado por desdobramentos pelo Yahoo)
  splits_<ativo>.csv      Date, Stock Splits (fator)

O Close do Yahoo é ajustado por desdobramentos e bonificações, mas não por proventos; o Adj Close é ajustado
também por proventos (retorno total).
Uso: python 02_precos_yfinance.py [--forcar]
"""

import os

import pandas as pd
import yfinance as yf
from _comum import FORCAR, pasta_raw, registrar

TICKERS = ["GGBR4.SA", "GGBR3.SA", "^BVSP", "CSNA3.SA", "USIM5.SA"]
INICIO = "2005-01-01"
COLUNAS_PRECO = ["Open", "High", "Low", "Close", "Adj Close", "Volume"]
PASTA_YAHOO = pasta_raw("yfinance")

# Eventos gravados em arquivo próprio: coluna do Yahoo e prefixo do arquivo
EVENTOS = {"Dividends": "dividendos", "Stock Splits": "splits"}


def nome_arquivo(ticker):
    """GGBR4.SA vira GGBR4_SA e ^BVSP vira BVSP."""
    return ticker.replace("^", "").replace(".", "_")


def baixar_historico(ticker):
    """Histórico diário com preços e eventos; auto_adjust=False mantém Close e Adj Close separados."""
    historico = yf.Ticker(ticker).history(start=INICIO, auto_adjust=False, actions=True)
    if historico is None or historico.empty:
        raise RuntimeError(f"O Yahoo não devolveu dados de {ticker}")
    historico.index = pd.to_datetime(historico.index).tz_localize(None).normalize()
    historico.index.name = "Date"
    return historico


def gravar(ticker):
    """Baixa o ativo e grava os preços e os eventos (proventos e desdobramentos)."""
    historico = baixar_historico(ticker)
    url = f"https://finance.yahoo.com/quote/{ticker} (yfinance Ticker.history, auto_adjust=False)"
    arquivo = os.path.join(PASTA_YAHOO, f"precos_{nome_arquivo(ticker)}.csv")
    historico[[coluna for coluna in COLUNAS_PRECO if coluna in historico.columns]].to_csv(arquivo)
    inicio, fim = historico.index.min().date(), historico.index.max().date()
    registrar("Yahoo Finance", url, arquivo, f"{len(historico)} pregões {inicio} a {fim}")
    for coluna, prefixo in EVENTOS.items():
        if coluna in historico.columns:
            eventos = historico.loc[historico[coluna] != 0, [coluna]]
            arquivo_eventos = os.path.join(PASTA_YAHOO, f"{prefixo}_{nome_arquivo(ticker)}.csv")
            eventos.to_csv(arquivo_eventos)
            registrar("Yahoo Finance", url, arquivo_eventos, f"{len(eventos)} eventos")
    print(f"  ok: {len(historico)} linhas, {inicio} a {fim}")


def main():
    for ticker in TICKERS:
        arquivo = os.path.join(PASTA_YAHOO, f"precos_{nome_arquivo(ticker)}.csv")
        if os.path.exists(arquivo) and not FORCAR:
            print(f"{ticker}: já existe ({arquivo}); use --forcar para atualizar")
            continue
        print(f"{ticker}: baixando...")
        gravar(ticker)


if __name__ == "__main__":
    main()

"""
04. Séries mensais do setor de aço no FRED (Federal Reserve Bank of St. Louis).

  WPU101            PPI EUA: Iron and Steel (índice 1982=100)
  WPU1017           PPI EUA: Steel Mill Products (índice 1982=100)
  WPU101704         PPI EUA: Hot Rolled Bars, Plates, and Structural Shapes (laminados a quente, longos e planos)
  WPU101703         PPI EUA: Hot Rolled Steel Sheet and Strip, incl. tin mill (aproxima a bobina a quente, HRC;
                    descontinuada no FRED em fev/2022)
  PCU3311103311105  a mesma, pela ótica da indústria (também termina em fev/2022)
  WPU101702         PPI EUA: Semifinished Steel Mill Products (tarugos e placas)
  WPU101705         PPI EUA: Steel Wire (fio-máquina e arame, produtos de aço longo)
  PCU331110331110   PPI EUA: Iron and Steel Mills and Ferroalloy Mfg (indústria)
  WPU1012           PPI EUA: Iron and Steel Scrap (sucata, insumo das aciarias elétricas da Gerdau)
  PIORECRUSDM       preço global do minério de ferro (US$ por tonelada métrica, FMI)

A série que não existir ou não puder ser lida fica registrada como indisponível.
Saídas: "Downloads originais (raw)/fred/<SERIE>.csv" e "Tabelas intermediárias (CSV)/fred_disponibilidade.csv".
Uso: python 04_fred_setor.py [--forcar]
"""

import os

import pandas as pd
from _comum import baixar, caminho_tratado, pasta_raw, url_fred

PASTA_FRED = pasta_raw("fred")
SERIES = {
    "WPU101": "PPI EUA - Iron and steel (1982=100)",
    "WPU1017": "PPI EUA - Steel mill products (1982=100)",
    "WPU101704": "PPI EUA - Hot rolled bars, plates and structural shapes (1982=100)",
    "WPU101703": "PPI EUA - Hot rolled steel sheet and strip, incl. tin mill (proxy HRC; descontinuada fev/2022)",
    "PCU3311103311105": "PPI EUA indústria - Hot rolled steel sheet and strip (proxy HRC; descontinuada fev/2022)",
    "WPU101702": "PPI EUA - Semifinished steel mill products (1982=100)",
    "WPU101705": "PPI EUA - Steel wire (1982=100)",
    "PCU331110331110": "PPI EUA - Iron and steel mills and ferroalloy mfg (indústria)",
    "WPU1012": "PPI EUA - Iron and steel scrap (1982=100)",
    "PIORECRUSDM": "Preço global do minério de ferro (US$/t, FMI)",
}


def disponibilidade(serie, descricao):
    """Baixa a série e devolve se ela está disponível, com o período coberto."""
    url = url_fred(serie)
    arquivo = os.path.join(PASTA_FRED, f"{serie}.csv")
    situacao = {"serie": serie, "descricao": descricao, "url": url, "disponivel": False}
    if not baixar(url, arquivo, "FRED", obs=descricao):
        return situacao
    try:
        valores = pd.read_csv(arquivo)
        valores.columns = ["data", "valor"]
    except ValueError as erro:  # o FRED devolve uma página HTML quando a série não existe
        situacao["erro"] = str(erro)[:100]
        os.remove(arquivo)
        return situacao
    valores["valor"] = pd.to_numeric(valores["valor"], errors="coerce")
    valores = valores.dropna()
    situacao.update(disponivel=True, inicio=valores["data"].min(), fim=valores["data"].max(), n_obs=len(valores))
    return situacao


def main():
    tabela = []
    for serie, descricao in SERIES.items():
        tabela.append(disponibilidade(serie, descricao))
        print(tabela[-1])
    pd.DataFrame(tabela).to_csv(caminho_tratado("fred_disponibilidade.csv"), index=False)


if __name__ == "__main__":
    main()

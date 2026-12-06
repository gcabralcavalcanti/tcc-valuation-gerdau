"""
01b. CVM Dados Abertos: Formulário de Referência (FRE), histórico de ações totais e em tesouraria.

A composição do capital da DFP e do ITR só existe nos dados abertos a partir de 2020. Para os anos anteriores
usa-se o FRE, publicado desde 2010, de onde saem três tabelas:
  capital_social                             ações ON e PN do capital integralizado e data de aprovação
  valor_mobiliario_tesouraria_movimentacao   saldo de ações em tesouraria por exercício social
  distribuicao_capital                       ações em circulação no mercado na data do formulário

Depende do 01: os CNPJs da Gerdau e dos pares vêm de cvm_entidades.csv.
Saídas em "Tabelas intermediárias (CSV)/": cvm_fre_capital_social.csv, cvm_fre_tesouraria_mov.csv e
cvm_fre_distribuicao_capital.csv.
Uso: python 01b_cvm_fre_acoes.py [--forcar]
"""

import datetime as dt
import os
import zipfile

import pandas as pd
from _comum import URL_CVM_FRE, baixar, caminho_tratado, ler_csv_do_zip, ler_tratado, pasta_raw

PASTA_FRE = pasta_raw(os.path.join("cvm", "fre"))
PRIMEIRO_ANO_FRE = 2010

# Tabela do FRE: arquivo de saída
TABELAS = {
    "capital_social": "cvm_fre_capital_social.csv",
    "valor_mobiliario_tesouraria_movimentacao": "cvm_fre_tesouraria_mov.csv",
    "distribuicao_capital": "cvm_fre_distribuicao_capital.csv",
}


def ler_fre(ano, cnpjs):
    """Baixa o FRE do ano e devolve, por tabela, as linhas das empresas; None se o zip não existir."""
    nome_zip = f"fre_cia_aberta_{ano}.zip"
    arquivo = os.path.join(PASTA_FRE, nome_zip)
    url = f"{URL_CVM_FRE}{nome_zip}"
    if not baixar(url, arquivo, "CVM FRE"):
        return None
    lidas = {}
    with zipfile.ZipFile(arquivo) as conteudo:
        for tabela in TABELAS:
            nome = f"fre_cia_aberta_{tabela}_{ano}.csv"
            if nome in conteudo.namelist():
                linhas = ler_csv_do_zip(conteudo, nome)
                linhas = linhas[linhas["CNPJ_Companhia"].isin(cnpjs)].copy()
                lidas[tabela] = linhas.assign(
                    EMPRESA=linhas["CNPJ_Companhia"].map(cnpjs), ARQUIVO_ZIP=nome_zip, URL_ZIP=url
                )
    print(f"{nome_zip}: lido")
    return lidas


def main():
    entidades = ler_tratado("cvm_entidades.csv")
    cnpjs = dict(zip(entidades["CNPJ_CIA"], entidades["EMPRESA"], strict=True))
    acumulado = {tabela: [] for tabela in TABELAS}
    for ano in range(PRIMEIRO_ANO_FRE, dt.date.today().year + 1):
        for tabela, linhas in (ler_fre(ano, cnpjs) or {}).items():
            acumulado[tabela].append(linhas)
    for tabela, partes in acumulado.items():
        if partes:
            juntas = pd.concat(partes, ignore_index=True)
            juntas.to_csv(caminho_tratado(TABELAS[tabela]), index=False)
            print(TABELAS[tabela], len(juntas), "linhas")


if __name__ == "__main__":
    main()

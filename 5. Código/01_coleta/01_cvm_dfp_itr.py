"""
01. CVM Dados Abertos: DFP (anual) e ITR (trimestral) da Gerdau S.A. e dos pares CSN e Usiminas.

1. Baixa o cadastro de companhias abertas, confere a Gerdau pelo código CVM e pelo CNPJ e acha os pares pelo nome.
2. Baixa os zips da DFP (de 2010 ao ano passado) e do ITR (de 2011 ao ano corrente).
3. De cada zip, sem extrair, lê só as linhas das três empresas: as demonstrações consolidadas (BPA, BPP, DRE, DFC),
   a composição do capital (identificada pelo CNPJ) e o índice de entregas, que traz todas as versões com a data
   de entrega (DT_RECEB).
4. Grava em "Tabelas intermediárias (CSV)/": cvm_entidades.csv e, para dfp e itr, cvm_<tipo>_entregas.csv,
   cvm_<tipo>_contas.csv e cvm_<tipo>_composicao_capital.csv. Os valores das contas ficam em R$ mil (VL_CONTA_MIL).

Os arquivos de demonstrações trazem só a versão mais recente de cada documento, e o índice traz todas. Por isso
guarda-se também a data da 1ª entrega (DT_RECEB_PRIMEIRA): é ela que diz quando a informação ficou pública.
Uso: python 01_cvm_dfp_itr.py [--forcar]
"""

import datetime as dt
import os
import zipfile

import pandas as pd
from _comum import (
    GERDAU_CD_CVM,
    GERDAU_CNPJ,
    METALURGICA_GERDAU_CD_CVM,
    PRIMEIRO_ANO_DFP,
    PRIMEIRO_ANO_ITR,
    URL_CVM_CADASTRO,
    URL_CVM_DOC,
    baixar,
    caminho_tratado,
    ler_csv_do_zip,
    pasta_raw,
    registrar,
)

PASTA_CVM = pasta_raw("cvm")
ANO_ATUAL = dt.date.today().year
ANOS = {"dfp": range(PRIMEIRO_ANO_DFP, ANO_ATUAL), "itr": range(PRIMEIRO_ANO_ITR, ANO_ATUAL + 1)}
DEMONSTRACOES = ["BPA_con", "BPP_con", "DRE_con", "DFC_MI_con", "DFC_MD_con"]

# Nome dos pares no cadastro (o da Usiminas é "USINAS SID DE MINAS GERAIS S.A.-USIMINAS")
PARES = {
    "CSN": r"^CIA SIDERURGICA NACIONAL$|^COMPANHIA SIDER[UÚ]RGICA NACIONAL$",
    "USIMINAS": r"USINAS SID.* DE MINAS GERAIS.*USIMINAS",
}

COLUNAS_CONTAS = [
    "EMPRESA",
    "CD_CVM_INT",
    "CNPJ_CIA",
    "DENOM_CIA",
    "DT_REFER",
    "VERSAO",
    "ID_DOC",
    "DT_RECEB",
    "DT_RECEB_PRIMEIRA",
    "N_VERSOES",
    "DEMONSTRACAO",
    "ORDEM_EXERC",
    "DT_INI_EXERC",
    "DT_FIM_EXERC",
    "CD_CONTA",
    "DS_CONTA",
    "VL_CONTA_MIL",
    "ESCALA_MOEDA",
    "MOEDA",
    "ST_CONTA_FIXA",
    "ARQUIVO_ZIP",
    "URL_ZIP",
]


# ---------------------------------------------------------------- 1. cadastro
def ler_cadastro():
    """Baixa e lê o cadastro de companhias abertas da CVM."""
    arquivo = os.path.join(PASTA_CVM, "cad_cia_aberta.csv")
    baixar(URL_CVM_CADASTRO, arquivo, "CVM cadastro")
    cadastro = pd.read_csv(arquivo, sep=";", encoding="latin-1", dtype=str)
    cadastro["CD_CVM_INT"] = pd.to_numeric(cadastro["CD_CVM"], errors="coerce")
    return cadastro


def procurar_no_cadastro(cadastro, padrao):
    """Procura a empresa pela razão social (regex), preferindo o registro ativo; para se a busca for ambígua."""
    achadas = cadastro[cadastro["DENOM_SOCIAL"].str.contains(padrao, case=False, regex=True, na=False)]
    ativas = achadas[achadas["SIT"] == "ATIVO"]
    achadas = (ativas if not ativas.empty else achadas).drop_duplicates("CD_CVM_INT")
    if len(achadas) != 1:
        print(achadas[["DENOM_SOCIAL", "CD_CVM", "CNPJ_CIA", "SIT"]])
        raise SystemExit(f"Busca ambígua ou vazia no cadastro: {padrao}")
    empresa = achadas.iloc[0]
    return int(empresa["CD_CVM_INT"]), empresa["CNPJ_CIA"], empresa["DENOM_SOCIAL"], empresa["SIT"]


def identificar_empresas(cadastro):
    """Tabela com código CVM, CNPJ, razão social e situação da Gerdau e dos pares."""
    gerdau = cadastro[cadastro["CD_CVM_INT"] == GERDAU_CD_CVM].iloc[0]
    if gerdau["CNPJ_CIA"] != GERDAU_CNPJ:
        raise SystemExit("O CNPJ do código CVM da Gerdau não confere.")
    empresas = {"GERDAU": (GERDAU_CD_CVM, GERDAU_CNPJ, gerdau["DENOM_SOCIAL"], gerdau["SIT"])}
    empresas.update({nome: procurar_no_cadastro(cadastro, padrao) for nome, padrao in PARES.items()})
    entidades = pd.DataFrame(
        [
            {"EMPRESA": nome, "CD_CVM": codigo, "CNPJ_CIA": cnpj, "DENOM_SOCIAL": razao, "SIT": situacao}
            for nome, (codigo, cnpj, razao, situacao) in empresas.items()
        ]
    )
    if METALURGICA_GERDAU_CD_CVM in entidades["CD_CVM"].values:
        raise SystemExit("A Metalúrgica Gerdau entrou na seleção.")
    return entidades


# ---------------------------------------------------------------- 2 e 3. zips
def linhas_das_empresas(tabela, codigos):
    """Só as linhas das empresas escolhidas, pelo código CVM (guardado em CD_CVM_INT)."""
    tabela["CD_CVM_INT"] = pd.to_numeric(tabela["CD_CVM"], errors="coerce")
    return tabela[tabela["CD_CVM_INT"].isin(codigos)].copy()


def ler_zip(tipo, ano, codigos, cnpjs):
    """Baixa o zip do ano e devolve (entregas, lista de demonstrações, composição do capital ou None).
    Devolve None se o zip ainda não foi publicado."""
    nome_zip = f"{tipo}_cia_aberta_{ano}.zip"
    url = f"{URL_CVM_DOC}{tipo.upper()}/DADOS/{nome_zip}"
    if not baixar(url, os.path.join(PASTA_CVM, tipo, nome_zip), f"CVM {tipo.upper()}"):
        print(f"{nome_zip}: indisponível")
        return None
    origem = {"ARQUIVO_ZIP": nome_zip, "URL_ZIP": url}
    with zipfile.ZipFile(os.path.join(PASTA_CVM, tipo, nome_zip)) as conteudo:
        nomes = conteudo.namelist()
        indice = ler_csv_do_zip(conteudo, f"{tipo}_cia_aberta_{ano}.csv")
        entregas = linhas_das_empresas(indice, codigos).assign(**origem)

        demonstracoes = []
        for demonstracao in DEMONSTRACOES:
            nome = f"{tipo}_cia_aberta_{demonstracao}_{ano}.csv"
            if nome in nomes:
                tabela = linhas_das_empresas(ler_csv_do_zip(conteudo, nome), codigos)
                demonstracoes.append(tabela.assign(DEMONSTRACAO=demonstracao.replace("_con", ""), **origem))

        # A composição do capital não tem código CVM: o filtro é pelo CNPJ.
        capital = None
        nome = f"{tipo}_cia_aberta_composicao_capital_{ano}.csv"
        if nome in nomes:
            tabela = ler_csv_do_zip(conteudo, nome)
            tabela = tabela[tabela["CNPJ_CIA"].isin(cnpjs)].copy()
            capital = tabela.assign(EMPRESA=tabela["CNPJ_CIA"].map(cnpjs), **origem)
    print(f"{nome_zip}: lido")
    return entregas, demonstracoes, capital


# ---------------------------------------------------------------- 4. consolida
def consolidar_entregas(entregas, codigos):
    """Junta os índices de entrega de todos os anos."""
    tabela = pd.concat(entregas, ignore_index=True)
    tabela["VERSAO"] = tabela["VERSAO"].astype(int)
    tabela["EMPRESA"] = tabela["CD_CVM_INT"].map(codigos)
    return tabela


def resumo_das_versoes(entregas):
    """Por documento: data da 1ª entrega, número de versões e versão mais recente."""
    return (
        entregas.groupby(["CD_CVM_INT", "DT_REFER"])
        .agg(DT_RECEB_PRIMEIRA=("DT_RECEB", "min"), N_VERSOES=("VERSAO", "nunique"), VERSAO_MAX=("VERSAO", "max"))
        .reset_index()
    )


def consolidar_contas(demonstracoes, entregas, codigos):
    """Junta as demonstrações de todos os anos com as datas de entrega e converte os valores para R$ mil."""
    contas = pd.concat(demonstracoes, ignore_index=True)
    contas["VERSAO"] = contas["VERSAO"].astype(int)
    contas["EMPRESA"] = contas["CD_CVM_INT"].map(codigos)
    chave = ["CD_CVM_INT", "DT_REFER"]
    contas = contas.merge(
        entregas[[*chave, "VERSAO", "DT_RECEB", "ID_DOC"]], on=[*chave, "VERSAO"], how="left"
    ).merge(resumo_das_versoes(entregas), on=chave, how="left")
    # Se o arquivo trouxer mais de uma versão do mesmo documento, fica a mais recente.
    contas = contas[contas["VERSAO"] == contas.groupby(chave)["VERSAO"].transform("max")]
    contas["VL_CONTA"] = pd.to_numeric(contas["VL_CONTA"], errors="coerce")
    contas["VL_CONTA_MIL"] = contas["VL_CONTA"].where(contas["ESCALA_MOEDA"] == "MIL", contas["VL_CONTA"] / 1000)
    colunas = [coluna for coluna in COLUNAS_CONTAS if coluna in contas.columns]
    return contas[colunas].rename(columns={"CD_CVM_INT": "CD_CVM"})


def consolidar_capital(capital):
    """Junta a composição do capital de todos os anos, só com a versão mais recente de cada documento."""
    tabela = pd.concat(capital, ignore_index=True)
    tabela["VERSAO"] = tabela["VERSAO"].astype(int)
    return tabela[tabela["VERSAO"] == tabela.groupby(["CNPJ_CIA", "DT_REFER"])["VERSAO"].transform("max")]


def processar(tipo, codigos, cnpjs):
    """Lê todos os zips de um tipo (dfp ou itr) e grava as três tabelas."""
    entregas, demonstracoes, capital = [], [], []
    for ano in ANOS[tipo]:
        lido = ler_zip(tipo, ano, codigos, cnpjs)
        if lido is None:
            continue
        entregas.append(lido[0])
        demonstracoes += lido[1]
        if lido[2] is not None:
            capital.append(lido[2])

    entregas = consolidar_entregas(entregas, codigos)
    entregas.drop(columns="CD_CVM_INT").to_csv(caminho_tratado(f"cvm_{tipo}_entregas.csv"), index=False)
    contas = consolidar_contas(demonstracoes, entregas, codigos)
    contas.to_csv(caminho_tratado(f"cvm_{tipo}_contas.csv"), index=False)
    if capital:
        consolidar_capital(capital).to_csv(caminho_tratado(f"cvm_{tipo}_composicao_capital.csv"), index=False)
    print(
        f"{tipo.upper()}: {len(contas)} linhas de contas; {len(entregas)} entregas; "
        f"{sum(len(tabela) for tabela in capital)} linhas de composição do capital"
    )


def main():
    entidades = identificar_empresas(ler_cadastro())
    entidades.to_csv(caminho_tratado("cvm_entidades.csv"), index=False)
    print(entidades.to_string(index=False))
    codigos = {int(codigo): nome for codigo, nome in zip(entidades["CD_CVM"], entidades["EMPRESA"], strict=True)}
    cnpjs = dict(zip(entidades["CNPJ_CIA"], entidades["EMPRESA"], strict=True))
    for tipo in ANOS:
        processar(tipo, codigos, cnpjs)
    registrar(
        "CVM (derivado)",
        URL_CVM_DOC,
        caminho_tratado("cvm_dfp_contas.csv"),
        "extrato filtrado (Gerdau, CSN, Usiminas) dos zips DFP/ITR em Downloads originais (raw)/cvm",
    )


if __name__ == "__main__":
    main()

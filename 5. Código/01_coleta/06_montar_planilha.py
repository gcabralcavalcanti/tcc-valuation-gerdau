"""
06. Monta a base completa, "Tabelas intermediárias (CSV)/Base completa (arquivo).xlsx", com tudo o que foi coletado.
A planilha do modelo, que vai para o GitHub, sai dela no 07.

Lê os downloads e as tabelas intermediárias dos scripts 01 a 05 e grava uma aba por tema, em formato de painel:
LEIAME (dicionário de cada coluna, com fonte e data de coleta), Datas_base, Fundamentos_anuais,
Fundamentos_trimestrais, DFP_contas, ITR_contas, Mapeamento_contas, Acoes, Precos_diarios, Proventos, Macro_diario,
Macro_mensal, Macro_anual, Setor e Pares.
Uso: python 06_montar_planilha.py
"""

import os

import numpy as np
import pandas as pd
from _comum import (
    ANO_INICIO_MACRO,
    EXERCICIOS_BASE,
    FLUXOS,
    FOCUS_ANOS_A_FRENTE,
    FOCUS_INDICADORES,
    GERDAU_CD_CVM,
    GERDAU_CNPJ,
    LOG_PROVENIENCIA,
    PASTA_RAW,
    PENULTIMO,
    PLANILHA_COMPLETA,
    PRIMEIRO_ANO_DFP,
    PRIMEIRO_ANO_ITR,
    ULTIMO,
    URL_CVM_CADASTRO,
    URL_CVM_DOC,
    URL_FOCUS,
    ler_tratado,
    primeiro_pregao_apos,
    url_sgs,
)

PASTA_YAHOO = os.path.join(PASTA_RAW, "yfinance")
PASTA_BCB = os.path.join(PASTA_RAW, "bcb")
URL_YAHOO = "https://finance.yahoo.com/"
FONTE_YAHOO = "Yahoo Finance (yfinance)"

ORDEM_ABAS = [
    "LEIAME",
    "Datas_base",
    "Fundamentos_anuais",
    "Fundamentos_trimestrais",
    "DFP_contas",
    "ITR_contas",
    "Mapeamento_contas",
    "Acoes",
    "Precos_diarios",
    "Proventos",
    "Macro_diario",
    "Macro_mensal",
    "Macro_anual",
    "Setor",
    "Pares",
]
# Largura das colunas no Excel, em caracteres: a do nome da coluna, entre um mínimo e um máximo
LARGURA_MINIMA, LARGURA_MAXIMA, LARGURA_MAXIMA_LEIAME = 10, 22, 60

COLUNAS_CONTAS = [
    "DT_REFER",
    "VERSAO",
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
    "ST_CONTA_FIXA",
    "URL_ZIP",
]
COLUNAS_PARES = [
    "empresa",
    "exercicio",
    "receita_liquida",
    "ebit",
    "da",
    "ebitda",
    "lucro_liquido",
    "capex",
    "divida_bruta",
    "caixa_aplicacoes",
    "divida_liquida",
    "pl_total",
    "dt_receb_primeira",
]
UNIDADES_FOCUS = {
    "pib": "% a.a. (var. real)",
    "ipca": "% a.a.",
    "cambio": "R$/US$ (fim de ano)",
    "selic": "% a.a. (fim de ano)",
}

# Descrição e unidade das variáveis dos painéis de fundamentos
DESCRICOES = {
    "receita_liquida": ("Receita líquida de vendas (DRE 3.01)", "R$ mil"),
    "cpv": ("Custo dos produtos vendidos (DRE 3.02; negativo)", "R$ mil"),
    "lucro_bruto": ("Resultado bruto (DRE 3.03)", "R$ mil"),
    "despesas_operacionais": ("Despesas/receitas operacionais (DRE 3.04; inclui impairment e equivalência)", "R$ mil"),
    "impairment": (
        "Perdas/reversões por não recuperabilidade de ativos (linhas 3.04.xx com 'recuperabilidade')",
        "R$ mil",
    ),
    "equivalencia_patrimonial": ("Resultado de equivalência patrimonial (3.04.xx)", "R$ mil"),
    "ebit": ("Resultado antes do resultado financeiro e dos tributos (DRE 3.05)", "R$ mil"),
    "ebit_ex_impairment": ("EBIT − impairment (EBIT recorrente; calculado)", "R$ mil"),
    "da": ("Depreciação, amortização e exaustão (DFC, ajuste ao lucro com 'deprecia')", "R$ mil"),
    "ebitda": ("EBIT + D&A (calculado)", "R$ mil"),
    "resultado_financeiro": ("Resultado financeiro (DRE 3.06)", "R$ mil"),
    "receitas_financeiras": ("Receitas financeiras (DRE 3.06.01)", "R$ mil"),
    "despesas_financeiras": ("Despesas financeiras (DRE 3.06.02; inclui variação cambial negativa)", "R$ mil"),
    "despesa_juros_dfc": ("Despesa de juros sobre dívidas (ajuste na DFC; exclui arrendamento)", "R$ mil"),
    "juros_pagos_dfc": ("Juros pagos de empréstimos (DFC; negativo)", "R$ mil"),
    "lair": ("Resultado antes dos tributos (DRE 3.07)", "R$ mil"),
    "ir_cs": ("IR e CSLL (DRE 3.08; negativo = despesa)", "R$ mil"),
    "lucro_liquido": ("Lucro líquido consolidado (DRE 3.11)", "R$ mil"),
    "lucro_controladores": ("Lucro atribuído aos controladores (DRE 3.11.01)", "R$ mil"),
    "lucro_nao_controladores": ("Lucro atribuído aos não controladores (DRE 3.11.02)", "R$ mil"),
    "lpa_basico_on": ("Lucro básico por ação ON (DRE 3.99.01.01)", "R$/ação"),
    "lpa_basico_pn": ("Lucro básico por ação PN (DRE 3.99.01.02)", "R$/ação"),
    "capex_imobilizado": ("Aquisições de imobilizado (DFC investimento; positivo)", "R$ mil"),
    "capex_intangivel": ("Aquisições de intangível (DFC investimento; positivo)", "R$ mil"),
    "capex": ("Capex total = imobilizado + intangível", "R$ mil"),
    "dividendos_jcp_pagos_dfc": ("Dividendos e JCP pagos (DFC financiamento)", "R$ mil"),
    "contas_receber": ("Contas a receber CP (BPA 1.01.03)", "R$ mil"),
    "estoques": ("Estoques (BPA 1.01.04)", "R$ mil"),
    "fornecedores": ("Fornecedores CP (BPP 2.01.02)", "R$ mil"),
    "caixa_equivalentes": ("Caixa e equivalentes (BPA 1.01.01)", "R$ mil"),
    "aplicacoes_financeiras_cp": ("Aplicações financeiras CP (BPA 1.01.02)", "R$ mil"),
    "caixa_aplicacoes": ("Caixa + aplicações financeiras CP", "R$ mil"),
    "emprestimos_financiamentos_cp": ("Empréstimos e financiamentos CP (2.01.04.01)", "R$ mil"),
    "debentures_cp": ("Debêntures CP (2.01.04.02)", "R$ mil"),
    "arrend_financeiro_cp": ("Financiamento por arrendamento CP (2.01.04.03)", "R$ mil"),
    "emprestimos_cp_total": ("Empréstimos e financiamentos CP, total (2.01.04)", "R$ mil"),
    "emprestimos_financiamentos_lp": ("Empréstimos e financiamentos LP (2.02.01.01)", "R$ mil"),
    "debentures_lp": ("Debêntures LP (2.02.01.02)", "R$ mil"),
    "arrend_financeiro_lp": ("Financiamento por arrendamento LP (2.02.01.03)", "R$ mil"),
    "emprestimos_lp_total": ("Empréstimos e financiamentos LP, total (2.02.01)", "R$ mil"),
    "divida_bruta": ("Dívida bruta = 2.01.04 + 2.02.01 (inclui debêntures; exclui arrendamento IFRS 16)", "R$ mil"),
    "arrend_ifrs16_cp": ("Passivo de arrendamento IFRS 16 CP (2.01.05.xx 'arrendamento'; desde 2019)", "R$ mil"),
    "arrend_ifrs16_lp": ("Passivo de arrendamento IFRS 16 LP (2.02.02.xx 'arrendamento'; desde 2019)", "R$ mil"),
    "arrendamentos_total": ("Todos os arrendamentos (financeiro + IFRS 16)", "R$ mil"),
    "divida_bruta_com_arrend_ifrs16": ("Dívida bruta + arrendamentos IFRS 16", "R$ mil"),
    "divida_liquida": ("Dívida bruta − caixa e aplicações CP", "R$ mil"),
    "ativo_total": ("Ativo total (BPA 1)", "R$ mil"),
    "imobilizado": ("Imobilizado (BPA 1.02.03)", "R$ mil"),
    "intangivel": ("Intangível (BPA 1.02.04)", "R$ mil"),
    "pl_total": ("Patrimônio líquido consolidado (BPP 2.03)", "R$ mil"),
    "pl_nao_controladores": ("Participação dos não controladores no PL (2.03.xx)", "R$ mil"),
    "pl_controladores": ("PL atribuído aos controladores", "R$ mil"),
    "acoes_total": ("Ações do capital integralizado (ON+PN)", "ações"),
    "tesouraria_total": ("Ações em tesouraria (ON+PN)", "ações"),
    "acoes_circulacao": ("Ações em circulação = total − tesouraria", "ações"),
    "acoes_implicitas_lpa": ("Conferência: lucro dos controladores / LPA PN (média ponderada)", "ações"),
    "dt_receb": ("Data de entrega à CVM da versão usada", "data"),
    "dt_receb_primeira": ("Data da 1ª entrega do documento (usar para 'informação disponível na data')", "data"),
    "versao": ("Versão do documento na CVM (a mais recente)", "nº"),
}

# Dicionário das demais abas: (coluna, descrição, unidade)
DICIONARIO_CONTAS = [
    ("DT_REFER", "Data de referência do documento (fim do período)", "data"),
    ("VERSAO", "Versão do documento (mantida só a mais recente)", "nº"),
    ("DT_RECEB", "Data de entrega da versão mantida", "data"),
    ("DT_RECEB_PRIMEIRA", "Data da 1ª entrega do documento (qualquer versão)", "data"),
    ("N_VERSOES", "Nº de versões entregues", "nº"),
    ("DEMONSTRACAO", "BPA, BPP, DRE, DFC_MI (DFC_MD se não houver MI)", ""),
    (
        "ORDEM_EXERC",
        "ÚLTIMO = período do documento; PENÚLTIMO = comparativo (só DFP 2010 e ITRs 2011, para 2009/2010)",
        "",
    ),
    (
        "DT_INI_EXERC",
        "Início do período do valor (ITR-DRE: início do trimestre = 3 meses; 1º jan = acumulado)",
        "data",
    ),
    ("DT_FIM_EXERC", "Fim do período do valor", "data"),
    ("CD_CONTA", "Código da conta CVM", ""),
    ("DS_CONTA", "Descrição da conta", ""),
    ("VL_CONTA_MIL", "Valor", "R$ mil"),
    ("ST_CONTA_FIXA", "S = conta padronizada CVM", ""),
    ("URL_ZIP", "Arquivo da CVM de origem", "URL"),
]
DICIONARIO_ACOES = [
    ("data", "Data de referência", ""),
    ("on_total", "Ações ON do capital", "ações"),
    ("pn_total", "Ações PN do capital", "ações"),
    ("acoes_total", "Total de ações", "ações"),
    ("on_tesouraria", "ON em tesouraria", "ações"),
    ("pn_tesouraria", "PN em tesouraria", "ações"),
    ("tesouraria_total", "Total em tesouraria", "ações"),
    ("acoes_circulacao", "Total − tesouraria", "ações"),
    ("fonte", "Documento de origem (2020+: composicao_capital DFP/ITR; 2009–2019: FRE)", ""),
]
DICIONARIO_PRECOS = [
    ("ggbr4_fech", "GGBR4 fechamento (Yahoo: ajustado só por desdobramentos/bonificações)", "R$"),
    ("ggbr4_ajust", "GGBR4 fechamento ajustado por proventos e eventos (retorno total)", "R$"),
    ("ggbr4_volume", "GGBR4 volume", "ações"),
    ("ggbr3_fech", "GGBR3 fechamento", "R$"),
    ("ggbr3_ajust", "GGBR3 ajustado", "R$"),
    ("ibov", "Ibovespa (índice de retorno total por metodologia B3)", "pontos"),
    ("csna3_ajust", "CSNA3 ajustado (par)", "R$"),
    ("usim5_ajust", "USIM5 ajustado (par)", "R$"),
    (
        "ggbr4_fator_eventos_posteriores",
        "Produto dos fatores de desdobramento/bonificação com data-ex POSTERIOR ao dia",
        "x",
    ),
    (
        "ggbr4_fech_nominal",
        "GGBR4 fechamento nominal do dia = ggbr4_fech × fator (preço efetivamente negociado; usar com "
        "a quantidade de ações da CVM na mesma data para o valor de mercado)",
        "R$",
    ),
    (
        "pregao_b3",
        "1 = pregão com negócios na GGBR4; 0 = linha do Yahoo em feriado (preço repetido, volume 0) — "
        "filtrar antes de calcular retornos",
        "0/1",
    ),
]
DICIONARIO_PROVENTOS = [
    ("data_ex", "Data ex", "data"),
    ("ticker", "Ativo", ""),
    ("tipo", "dividendo/JCP (Yahoo não separa) ou desdobramento/bonificação", ""),
    ("valor_por_acao", "Provento por ação, AJUSTADO por desdobramentos/bonificações posteriores (Yahoo)", "R$/ação"),
    ("fator_desdobramento", "Fator (1,2 = bonificação de 20%; 2 = desdobramento 1:2)", "x"),
]
# Macro: (coluna, descrição, unidade, código SGS de origem)
DICIONARIO_MACRO_DIARIO = [
    ("cdi_ad", "CDI diário (SGS 12)", "% ao dia", 12),
    ("selic_ad", "Selic efetiva diária (SGS 11)", "% ao dia", 11),
    ("ptax_venda", "PTAX venda (SGS 1)", "R$/US$", 1),
    ("selic_meta_aa", "Meta Selic (Copom) vigente (SGS 432)", "% a.a.", 432),
]
DICIONARIO_MACRO_MENSAL = [
    ("ipca_mensal", "IPCA variação mensal (SGS 433)", "% a.m.", 433),
    ("ipca_12m", "IPCA acumulado 12 meses (calculado)", "%", 433),
    ("ibcbr", "IBC-Br sem ajuste sazonal (SGS 24363)", "índice", 24363),
    ("cdi_mes", "CDI acumulado no mês (calculado do SGS 12)", "%", 12),
    ("ptax_fim_mes", "PTAX venda no último dia útil do mês", "R$/US$", 1),
    ("selic_meta_fim_mes", "Meta Selic no fim do mês", "% a.a.", 432),
]
DICIONARIO_MACRO_ANUAL = [
    ("pib_real_var", "PIB real, variação anual (SGS 7326)", "%", 7326),
    ("ipca_ano", "IPCA acumulado no ano (calculado)", "%", 433),
    ("cdi_ano", "CDI acumulado no ano", "%", 12),
    ("selic_meta_fim", "Meta Selic no fim do ano", "% a.a.", 432),
    ("ptax_fim", "PTAX venda fim do ano", "R$/US$", 1),
    ("ptax_media", "PTAX venda média do ano", "R$/US$", 1),
]
DICIONARIO_DATAS_BASE = [
    ("trimestre_ref", "Trimestre fiscal cujo documento define a data-base", ""),
    ("data_fim_periodo", "Fim do trimestre fiscal", "data"),
    ("documento", "ITR (T1–T3) ou DFP (T4)", ""),
    ("DT_RECEB", "1ª entrega do documento à CVM", "data"),
    ("data_base", "1º pregão da B3 (dia com volume > 0 na GGBR4) estritamente após DT_RECEB", "data"),
    ("dt_receb", "Entrega da última versão (se reapresentado)", "data"),
    ("ggbr4_fech_data_base", "GGBR4 fechamento na data-base (Yahoo, retroajustado por bonificações)", "R$"),
    ("ggbr4_fech_nominal_data_base", "GGBR4 fechamento nominal (efetivamente negociado) na data-base", "R$"),
    ("ggbr4_ajust_data_base", "GGBR4 ajustado na data-base", "R$"),
    ("ibov_data_base", "Ibovespa na data-base", "pontos"),
]

# Séries do SGS usadas (nome na base: código)
SERIES_SGS = {
    "cdi_ad": 12,
    "selic_ad": 11,
    "selic_meta_aa": 432,
    "ptax_venda": 1,
    "ipca_mensal": 433,
    "ibcbr": 24363,
    "pib_real_var": 7326,
}
# Preços lidos do Yahoo: arquivo do ativo e {coluna do Yahoo: nome na base}
PRECOS = {
    "GGBR4_SA": {"Close": "ggbr4_fech", "Adj Close": "ggbr4_ajust", "Volume": "ggbr4_volume"},
    "GGBR3_SA": {"Close": "ggbr3_fech", "Adj Close": "ggbr3_ajust"},
    "BVSP": {"Close": "ibov"},
    "CSNA3_SA": {"Adj Close": "csna3_ajust"},
    "USIM5_SA": {"Adj Close": "usim5_ajust"},
}
PRECOS_NA_DATA_BASE = ["ggbr4_fech", "ggbr4_fech_nominal", "ggbr4_ajust", "ibov"]
# Trecho do caminho que identifica os downloads de cada fonte no log de proveniência
TRECHOS_PROVENIENCIA = {
    "cvm": "/cvm/",
    "cadastro": "cad_cia",
    "yahoo": "/yfinance/",
    "sgs": "/bcb/sgs",
    "focus": "focus_anuais",
    "fred": "/fred/",
}


# ---------------------------------------------------------------- dicionário do LEIAME
def item(aba, variavel, descricao, unidade, fonte, url, data_coleta):
    """Uma linha do dicionário do LEIAME."""
    return {
        "aba": aba,
        "variavel": variavel,
        "descricao": descricao,
        "unidade": unidade,
        "fonte": fonte,
        "url": url,
        "data_coleta": data_coleta,
    }


def datas_de_coleta():
    """Data de coleta mais recente de cada fonte, pelo log de proveniência."""
    log = pd.read_csv(LOG_PROVENIENCIA)

    def mais_recente(trecho):
        linhas = log[log["arquivo"].str.contains(trecho, regex=False)]
        return linhas["data_coleta"].max()[:10] if not linhas.empty else ""

    return {fonte: mais_recente(trecho) for fonte, trecho in TRECHOS_PROVENIENCIA.items()}


# ---------------------------------------------------------------- fundamentos e contas da CVM
def descrever_fundamento(aba, coluna):
    """Descrição e unidade de uma coluna dos painéis de fundamentos, com o recorte do período."""
    base = coluna.replace("_ltm", "").replace("_ytd", "")
    descricao, unidade = DESCRICOES.get(base, (coluna, ""))
    if coluna.endswith("_ltm"):
        descricao = "Últimos 12 meses (soma de 4 trimestres): " + descricao
    elif coluna.endswith("_ytd"):
        descricao = "Acumulado no ano (como divulgado): " + descricao
    elif aba == "Fundamentos_trimestrais" and coluna in FLUXOS:
        descricao = "Trimestre isolado: " + descricao
    return descricao, unidade


def abas_fundamentos(anual, trimestral, coleta):
    """Painéis anual e trimestral da Gerdau, gravados pelo 05."""
    abas = {"Fundamentos_anuais": anual[anual["empresa"] == "GERDAU"].drop(columns=["empresa"])}
    abas["Fundamentos_trimestrais"] = trimestral
    fonte = f"CVM DFP/ITR consolidado (CD_CVM {GERDAU_CD_CVM})"
    itens = [
        item(aba, coluna, *descrever_fundamento(aba, coluna), fonte, URL_CVM_DOC, coleta)
        for aba, tabela in abas.items()
        for coluna in tabela.columns
    ]
    return abas, itens


def abas_contas(coleta):
    """Contas brutas da Gerdau como divulgadas, mais os comparativos que dão 2009 (DFP) e 2010 (ITR)."""
    dfp = ler_tratado("cvm_dfp_contas.csv", dtype={"CD_CONTA": str})
    comparativo_dfp = (dfp["DT_REFER"] == f"{PRIMEIRO_ANO_DFP}-12-31") & (dfp["ORDEM_EXERC"] == PENULTIMO)
    dfp = dfp[(dfp["EMPRESA"] == "GERDAU") & ((dfp["ORDEM_EXERC"] == ULTIMO) | comparativo_dfp)]
    itr = ler_tratado("cvm_itr_contas.csv", dtype={"CD_CONTA": str})
    comparativo_itr = (
        (itr["DT_REFER"].str[:4] == str(PRIMEIRO_ANO_ITR))
        & (itr["ORDEM_EXERC"] == PENULTIMO)
        & ~itr["DEMONSTRACAO"].isin(["BPA", "BPP"])
    )
    itr = itr[(itr["EMPRESA"] == "GERDAU") & ((itr["ORDEM_EXERC"] == ULTIMO) | comparativo_itr)]
    abas = {
        "DFP_contas": dfp[COLUNAS_CONTAS].sort_values(["DT_REFER", "DEMONSTRACAO", "ORDEM_EXERC", "CD_CONTA"]),
        "ITR_contas": itr[COLUNAS_CONTAS].sort_values(
            ["DT_REFER", "DEMONSTRACAO", "ORDEM_EXERC", "DT_INI_EXERC", "CD_CONTA"]
        ),
    }
    itens = [
        item(aba, coluna, descricao, unidade, "CVM Dados Abertos", f"{URL_CVM_DOC}{documento}/DADOS/", coleta)
        for aba, documento in [("DFP_contas", "DFP"), ("ITR_contas", "ITR")]
        for coluna, descricao, unidade in DICIONARIO_CONTAS
    ]
    return abas, itens


def aba_mapeamento(coleta):
    """Conta CVM que alimentou cada variável do painel anual da Gerdau."""
    mapa = ler_tratado("mapeamento_contas.csv")
    descricao = "Conta(s) CVM (código + descrição) somadas para cada variável do painel anual"
    itens = [item("Mapeamento_contas", "contas_cvm", descricao, "", "derivado (05_fundamentos_cvm.py)", "", coleta)]
    return {"Mapeamento_contas": mapa[mapa["empresa"] == "GERDAU"].drop(columns="empresa")}, itens

def aba_acoes(coleta):
    """Ações totais, em tesouraria e em circulação da Gerdau por data."""
    colunas = [coluna for coluna, _, _ in DICIONARIO_ACOES] + ["url"]
    itens = [
        item("Acoes", coluna, descricao, unidade, "CVM DFP/ITR/FRE", URL_CVM_DOC, coleta)
        for coluna, descricao, unidade in DICIONARIO_ACOES
    ]
    return {"Acoes": ler_tratado("acoes_gerdau.csv")[colunas]}, itens


# ---------------------------------------------------------------- preços e proventos
def ler_precos(ativo, colunas):
    """Colunas escolhidas do arquivo de preços do Yahoo, com o nome usado na base."""
    precos = pd.read_csv(os.path.join(PASTA_YAHOO, f"precos_{ativo}.csv"), parse_dates=["Date"]).set_index("Date")
    return precos[list(colunas)].rename(columns=colunas)


def fator_eventos_posteriores(datas):
    """Produto dos fatores de desdobramento e bonificação da GGBR4 com data-ex posterior a cada dia."""
    eventos = pd.read_csv(os.path.join(PASTA_YAHOO, "splits_GGBR4_SA.csv"), parse_dates=["Date"])
    fator = pd.Series(1.0, index=datas)
    for _, evento in eventos.iterrows():
        fator[datas < evento["Date"]] *= evento["Stock Splits"]
    return fator


def precos_diarios():
    """Preços diários de todos os ativos, com a marca de pregão e o preço nominal da GGBR4."""
    precos = pd.concat([ler_precos(ativo, colunas) for ativo, colunas in PRECOS.items()], axis=1).sort_index()
    precos.index.name = "data"
    # O Yahoo mantém linhas nos feriados da B3, repetindo o último preço com volume zero.
    precos["pregao_b3"] = (precos["ggbr4_volume"] > 0).astype(int)
    # O Close do Yahoo é retroajustado por desdobramentos e bonificações. Multiplicado pelos fatores dos eventos
    # posteriores, volta ao preço negociado no dia, que combina com a quantidade de ações informada à CVM na data.
    fator = fator_eventos_posteriores(precos.index)
    precos["ggbr4_fator_eventos_posteriores"] = fator
    precos["ggbr4_fech_nominal"] = precos["ggbr4_fech"] * fator
    return precos.round(6).reset_index()


def aba_precos(precos, coleta):
    """A aba de preços diários e o dicionário das suas colunas."""
    itens = [
        item("Precos_diarios", coluna, descricao, unidade, FONTE_YAHOO, URL_YAHOO, coleta)
        for coluna, descricao, unidade in DICIONARIO_PRECOS
    ]
    return {"Precos_diarios": precos}, itens


def aba_proventos(coleta):
    """Dividendos e JCP (o Yahoo não separa) e desdobramentos e bonificações de GGBR4 e GGBR3."""
    partes = []
    for ativo in ["GGBR4_SA", "GGBR3_SA"]:
        ticker = ativo.replace("_", ".")
        dividendos = pd.read_csv(os.path.join(PASTA_YAHOO, f"dividendos_{ativo}.csv"))
        partes.append(
            pd.DataFrame(
                {
                    "data_ex": dividendos["Date"],
                    "ticker": ticker,
                    "tipo": "dividendo/JCP",
                    "valor_por_acao": dividendos["Dividends"],
                    "fator_desdobramento": np.nan,
                }
            )
        )
        desdobramentos = pd.read_csv(os.path.join(PASTA_YAHOO, f"splits_{ativo}.csv"))
        partes.append(
            pd.DataFrame(
                {
                    "data_ex": desdobramentos["Date"],
                    "ticker": ticker,
                    "tipo": "desdobramento/bonificação",
                    "valor_por_acao": np.nan,
                    "fator_desdobramento": desdobramentos["Stock Splits"],
                }
            )
        )
    proventos = pd.concat(partes).sort_values(["ticker", "data_ex"]).reset_index(drop=True)
    itens = [
        item("Proventos", coluna, descricao, unidade, FONTE_YAHOO, URL_YAHOO, coleta)
        for coluna, descricao, unidade in DICIONARIO_PROVENTOS
    ]
    return {"Proventos": proventos}, itens

# ---------------------------------------------------------------- macroeconomia
def ler_sgs(codigo, nome):
    """Série do SGS baixada pelo 03, indexada pela data."""
    serie = pd.read_csv(os.path.join(PASTA_BCB, f"sgs_{codigo}.csv"), parse_dates=["data"]).set_index("data")
    return serie["valor"].rename(nome)


def acumular(taxas, grupos):
    """Taxa composta, em %, de taxas em % por período, dentro de cada grupo (mês ou ano)."""
    return ((1 + taxas / 100).groupby(grupos).prod() - 1) * 100


def itens_sgs(aba, dicionario, coleta):
    """Linhas do LEIAME de colunas que vêm do SGS, com o endereço de cada série."""
    return [
        item(aba, coluna, descricao, unidade, "BCB-SGS", url_sgs(codigo), coleta)
        for coluna, descricao, unidade, codigo in dicionario
    ]


def aba_macro_diario(sgs, coleta):
    """CDI, Selic e PTAX diários, com a meta Selic vigente em cada dia."""
    diario = pd.concat([sgs["cdi_ad"], sgs["selic_ad"], sgs["ptax_venda"]], axis=1).sort_index()
    diario = pd.merge_asof(diario.reset_index(), sgs["selic_meta_aa"].reset_index(), on="data")
    return {"Macro_diario": diario}, itens_sgs("Macro_diario", DICIONARIO_MACRO_DIARIO, coleta)


def focus_por_mes():
    """Mediana do Focus por mês, numa coluna por indicador e horizonte (focus_<indicador>_t<anos à frente>),
    e a data da pesquisa usada em cada mês."""
    focus = ler_tratado("focus_mensal.csv", parse_dates=["Data"])
    focus["mes"] = focus["Data"].dt.to_period("M")
    anos_a_frente = focus["DataReferencia"].astype(int) - focus["Data"].dt.year
    focus["coluna"] = "focus_" + focus["Indicador"].map(FOCUS_INDICADORES) + "_t" + anos_a_frente.astype(str)
    largo = focus.pivot_table(index="mes", columns="coluna", values="Mediana", aggfunc="last")
    ordem = [
        f"focus_{apelido}_t{anos}"
        for apelido in FOCUS_INDICADORES.values()
        for anos in range(FOCUS_ANOS_A_FRENTE + 1)
        if f"focus_{apelido}_t{anos}" in largo.columns
    ]
    return largo[ordem], focus.groupby("mes")["Data"].max().dt.strftime("%Y-%m-%d")


def itens_focus(colunas, coleta):
    """Linhas do LEIAME das colunas do Focus e da data da pesquisa usada."""
    itens = []
    for coluna in colunas:
        apelido, anos = coluna.split("_")[1], coluna.split("_t")[-1]
        descricao = (
            f"Focus — mediana da expectativa de {apelido.upper()} para o ano (ano da pesquisa + {anos}); "
            "última pesquisa do mês, base de cálculo 0"
        )
        itens.append(
            item("Macro_mensal", coluna, descricao, UNIDADES_FOCUS[apelido], "BCB-Focus (Olinda)", URL_FOCUS, coleta)
        )
    descricao = "Data da pesquisa Focus usada no mês"
    itens.append(item("Macro_mensal", "focus_data_pesquisa", descricao, "data", "BCB-Focus (Olinda)", "", coleta))
    return itens


def aba_macro_mensal(sgs, coletas):
    """IPCA, IBC-Br, CDI, PTAX e meta Selic por mês, com as medianas do Focus."""
    ipca, cdi = sgs["ipca_mensal"], sgs["cdi_ad"]
    mensal = pd.DataFrame(index=pd.period_range(f"{ANO_INICIO_MACRO}-01", pd.Timestamp.today(), freq="M"))

    def ultimo_do_mes(serie):
        return serie.groupby(serie.index.to_period("M")).last()

    mensal["ipca_mensal"] = ultimo_do_mes(ipca)
    mensal["ipca_12m"] = ((1 + mensal["ipca_mensal"] / 100).rolling(12).apply(np.prod, raw=True) - 1) * 100
    mensal["ibcbr"] = ultimo_do_mes(sgs["ibcbr"])
    mensal["cdi_mes"] = acumular(cdi, cdi.index.to_period("M"))
    mensal["ptax_fim_mes"] = ultimo_do_mes(sgs["ptax_venda"])
    mensal["selic_meta_fim_mes"] = ultimo_do_mes(sgs["selic_meta_aa"])
    focus, datas_pesquisa = focus_por_mes()
    mensal = mensal.join(focus)
    mensal["focus_data_pesquisa"] = datas_pesquisa
    mensal.index = mensal.index.to_timestamp()
    mensal.index.name = "mes"
    mensal = mensal.dropna(how="all", subset=[coluna for coluna in mensal.columns if coluna != "focus_data_pesquisa"])
    itens = itens_sgs("Macro_mensal", DICIONARIO_MACRO_MENSAL, coletas["sgs"]) + itens_focus(
        focus.columns, coletas["focus"]
    )
    return {"Macro_mensal": mensal.round(6).reset_index()}, itens


def aba_macro_anual(sgs, coleta):
    """PIB, IPCA, CDI, meta Selic e PTAX por ano; o ano corrente vem marcado como incompleto."""
    ano_atual = pd.Timestamp.today().year
    pib, ipca, cdi = sgs["pib_real_var"], sgs["ipca_mensal"], sgs["cdi_ad"]
    meta, ptax = sgs["selic_meta_aa"], sgs["ptax_venda"]
    anual = pd.DataFrame(index=range(ANO_INICIO_MACRO, ano_atual + 1))
    anual.index.name = "ano"
    anual["pib_real_var"] = pib.groupby(pib.index.year).last()
    anual["ipca_ano"] = acumular(ipca, ipca.index.year)
    anual["cdi_ano"] = acumular(cdi, cdi.index.year)
    anual["selic_meta_fim"] = meta.groupby(meta.index.year).last()
    anual["ptax_fim"] = ptax.groupby(ptax.index.year).last()
    anual["ptax_media"] = ptax.groupby(ptax.index.year).mean()
    anual["ano_incompleto"] = np.where(anual.index == ano_atual, "sim", "")
    return {"Macro_anual": anual.round(6).reset_index()}, itens_sgs("Macro_anual", DICIONARIO_MACRO_ANUAL, coleta)


# ---------------------------------------------------------------- setor e pares
def aba_setor(coleta):
    """Séries do FRED disponíveis, lado a lado por mês."""
    disponiveis = ler_tratado("fred_disponibilidade.csv")
    disponiveis = disponiveis[disponiveis["disponivel"]]
    series = []
    for serie in disponiveis["serie"]:
        valores = pd.read_csv(os.path.join(PASTA_RAW, "fred", f"{serie}.csv"))
        valores.columns = ["mes", serie]
        valores[serie] = pd.to_numeric(valores[serie], errors="coerce")
        series.append(valores.set_index("mes"))
    setor = pd.concat(series, axis=1).sort_index()
    setor = setor[setor.index >= f"{ANO_INICIO_MACRO}-01-01"]
    setor.index = pd.to_datetime(setor.index)
    itens = [
        item(
            "Setor",
            linha["serie"],
            f"{linha['descricao']} (FRED; disponível {linha['inicio']} a {linha['fim']})",
            "US$/t" if linha["serie"] == "PIORECRUSDM" else "índice",
            "FRED (St. Louis Fed)",
            linha["url"],
            coleta,
        )
        for _, linha in disponiveis.iterrows()
    ]
    return {"Setor": setor.reset_index()}, itens


def aba_pares(anual, coletas):
    """Principais números anuais de Gerdau, CSN e Usiminas, com as margens EBIT e EBITDA."""
    pares = anual[COLUNAS_PARES].copy()
    pares["margem_ebit"] = pares["ebit"] / pares["receita_liquida"]
    pares["margem_ebitda"] = pares["ebitda"] / pares["receita_liquida"]
    codigos = ler_tratado("cvm_entidades.csv").set_index("EMPRESA")["CD_CVM"]
    empresas = (
        f"GERDAU (CVM {GERDAU_CD_CVM}), CSN (CVM {codigos['CSN']}), USIMINAS (CVM {codigos['USIMINAS']}); "
        "códigos obtidos no cadastro CVM pelo nome"
    )
    itens = [item("Pares", "empresa", empresas, "", "CVM cadastro", URL_CVM_CADASTRO, coletas["cadastro"])]
    for coluna in COLUNAS_PARES[2:]:
        descricao, unidade = DESCRICOES.get(coluna, (coluna, ""))
        itens.append(item("Pares", coluna, descricao, unidade, "CVM DFP consolidado", URL_CVM_DOC, coletas["cvm"]))
    for coluna, descricao in [("margem_ebit", "EBIT / receita"), ("margem_ebitda", "EBITDA / receita")]:
        itens.append(item("Pares", coluna, descricao, "fração", "CVM DFP consolidado", URL_CVM_DOC, coletas["cvm"]))
    return {"Pares": pares}, itens

# ---------------------------------------------------------------- datas-base
def aba_datas_base(trimestral, precos, coleta):
    """Uma data-base por trimestre dos exercícios-base: o 1º pregão estritamente depois da 1ª entrega do
    documento à CVM, com os preços desse dia."""
    no_periodo = trimestral["ano"].between(min(EXERCICIOS_BASE), max(EXERCICIOS_BASE))
    colunas = ["ano", "trimestre", "dt_fim_periodo", "documento", "dt_receb_primeira", "dt_receb"]
    datas = trimestral.loc[no_periodo, [*colunas, "versao", "n_versoes"]].copy()
    pregoes = pd.DatetimeIndex(precos.loc[precos["pregao_b3"] == 1, "data"])
    proximos = [primeiro_pregao_apos(pregoes, entrega) for entrega in datas["dt_receb_primeira"]]
    datas["data_base"] = [pregao.strftime("%Y-%m-%d") if pregao is not None else None for pregao in proximos]
    datas["trimestre_ref"] = datas["ano"].astype(str) + "T" + datas["trimestre"].astype(str)
    precos_por_data = precos.set_index("data")
    for coluna in PRECOS_NA_DATA_BASE:
        no_dia = precos_por_data[coluna].reindex(pd.to_datetime(datas["data_base"]))
        datas[f"{coluna}_data_base"] = no_dia.to_numpy()
    reapresentado = "documento reapresentado: valores da planilha são da última versão (entregue em "
    datas["obs"] = np.where(datas["n_versoes"] > 1, reapresentado + datas["dt_receb"].astype(str) + ")", "")
    datas = datas.rename(columns={"dt_fim_periodo": "data_fim_periodo", "dt_receb_primeira": "DT_RECEB"})
    colunas = [
        "trimestre_ref",
        "data_fim_periodo",
        "documento",
        "DT_RECEB",
        "data_base",
        "versao",
        "n_versoes",
        "dt_receb",
        *[f"{coluna}_data_base" for coluna in PRECOS_NA_DATA_BASE],
        "obs",
    ]
    itens = [
        item("Datas_base", coluna, descricao, unidade, "construída (CVM + Yahoo)", "", coleta)
        for coluna, descricao, unidade in DICIONARIO_DATAS_BASE
    ]
    return {"Datas_base": datas[colunas]}, itens


# ---------------------------------------------------------------- LEIAME e gravação
def aba_leiame(dicionario):
    """Três linhas gerais seguidas do dicionário de todas as colunas."""
    geral = (
        "Base de dados do TCC 'Valuation da Gerdau S.A. (GGBR4)' — IE-UFRJ. "
        f"Entidade: Gerdau S.A., CVM {GERDAU_CD_CVM}, CNPJ {GERDAU_CNPJ} (NÃO Metalúrgica Gerdau). "
        "Demonstrações consolidadas."
    )
    regra_de_data = (
        "Usar DT_RECEB / dt_receb_primeira para saber quando a informação "
        "ficou disponível. Valores DFP/ITR = versão mais recente do documento do próprio período "
        "(sem reapresentações em anos seguintes)."
    )
    codigo = (
        "Gerada por 5. Código/01_coleta/06_montar_planilha.py; ver o README.md da mesma pasta. "
        "Proveniência de cada download em Downloads originais (raw)/_proveniencia.csv."
    )
    hoje = pd.Timestamp.today().strftime("%Y-%m-%d")
    cabecalho = [
        item("LEIAME", "(geral)", geral, "", "", "", hoje),
        item("LEIAME", "(regra de data)", regra_de_data, "", "", "", ""),
        item("LEIAME", "(código)", codigo, "", "", "", ""),
    ]
    return pd.DataFrame(cabecalho + dicionario)


def gravar(abas):
    """Grava as abas na ordem, com o cabeçalho congelado e a largura das colunas pelo nome."""
    with pd.ExcelWriter(PLANILHA_COMPLETA, engine="openpyxl") as planilha:
        for nome in ORDEM_ABAS:
            tabela = abas[nome]
            tabela.to_excel(planilha, sheet_name=nome, index=False)
            folha = planilha.sheets[nome]
            folha.freeze_panes = "B2"
            maxima = LARGURA_MAXIMA_LEIAME if nome == "LEIAME" else LARGURA_MAXIMA
            for posicao, coluna in enumerate(tabela.columns, 1):
                largura = min(max(len(str(coluna)), LARGURA_MINIMA), maxima)
                folha.column_dimensions[folha.cell(1, posicao).column_letter].width = largura + 2


def main():
    coletas = datas_de_coleta()
    anual = ler_tratado("fundamentos_anuais.csv")
    trimestral = ler_tratado("fundamentos_trimestrais.csv")
    precos = precos_diarios()
    sgs = {nome: ler_sgs(codigo, nome) for nome, codigo in SERIES_SGS.items()}
    partes = [
        abas_fundamentos(anual, trimestral, coletas["cvm"]),
        abas_contas(coletas["cvm"]),
        aba_mapeamento(coletas["cvm"]),
        aba_acoes(coletas["cvm"]),
        aba_precos(precos, coletas["yahoo"]),
        aba_proventos(coletas["yahoo"]),
        aba_macro_diario(sgs, coletas["sgs"]),
        aba_macro_mensal(sgs, coletas),
        aba_macro_anual(sgs, coletas["sgs"]),
        aba_setor(coletas["fred"]),
        aba_pares(anual, coletas),
        aba_datas_base(trimestral, precos, coletas["cvm"]),
    ]
    abas, dicionario = {}, []
    for abas_da_parte, itens in partes:
        abas.update(abas_da_parte)
        dicionario += itens
    abas["LEIAME"] = aba_leiame(dicionario)
    gravar(abas)
    for nome in ORDEM_ABAS:
        print(f"{nome:25s} {abas[nome].shape}")
    print(f"\nGravado: {PLANILHA_COMPLETA} ({os.path.getsize(PLANILHA_COMPLETA) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()

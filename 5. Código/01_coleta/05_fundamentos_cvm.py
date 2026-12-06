"""
05. Painel de fundamentos, anual e trimestral, a partir dos extratos da CVM gravados pelo 01 e pelo 01b.

Saídas em "Tabelas intermediárias (CSV)/":
  fundamentos_anuais.csv       Gerdau, CSN e Usiminas, de 2009 a 2025. Cada exercício vem da DFP do próprio ano,
                               como divulgado na época, sem reapresentações posteriores; 2009 vem do comparativo
                               da DFP de 2010.
  fundamentos_trimestrais.csv  Gerdau, do 1º trimestre de 2010 ao último ITR, com as mesmas variáveis; os fluxos
                               (DRE e DFC) aparecem no trimestre isolado e somados em 12 meses (LTM).
  acoes_gerdau.csv             ações totais, em tesouraria e em circulação por data
  mapeamento_contas.csv        conta CVM (código e descrição) que alimentou cada variável em cada ano
  validacao_anual.txt          tabela de conferência e alertas

Cada variável sai de uma conta pelo código, conferindo a descrição. Quando o código muda ao longo dos anos
(D&A, capex, arrendamentos), a busca é pela descrição dentro do grupo certo.
Valores em R$ mil (ações em unidades, LPA em R$ por ação). Os sinais seguem a CVM, com custos e despesas
negativos, exceto o capex, guardado positivo.
Uso: python 05_fundamentos_cvm.py
"""

import os
import re

import numpy as np
import pandas as pd
from _comum import (
    FLUXOS,
    PENULTIMO,
    PRIMEIRO_ANO_DFP,
    PRIMEIRO_ANO_ITR,
    ULTIMO,
    URL_CVM_FRE,
    caminho_tratado,
    ler_tratado,
)

# Antes de 2020 a CVM não publica a composição do capital; as ações desses anos vêm do FRE.
ANOS_ACOES_PELO_FRE = range(2009, 2020)
# Os FREs de 2010 e 2011 divergem no número de ações (ver acoes_pelo_fre); antes deste ano o total fica vazio.
PRIMEIRO_ANO_FRE_CONFIAVEL = 2011

# Limites dos alertas da validação
TOLERANCIA_SOMA = 1  # R$ mil: diferença aceita entre a soma das partes e o total informado
LPA_MINIMO = 0.005  # R$ por ação: abaixo disso as ações implícitas no LPA não fazem sentido
VARIACAO_ANUAL_EXTREMA = 0.6
DIFERENCA_ACOES_LPA = 0.1

# Colunas do painel anual: identificação e variáveis, na ordem gravada
COLUNAS_ID = ["empresa", "exercicio", "dt_fim_exercicio", "fonte_dfp", "versao", "dt_receb", "dt_receb_primeira"]
VARIAVEIS = [
    "receita_liquida",
    "cpv",
    "lucro_bruto",
    "despesas_operacionais",
    "impairment",
    "equivalencia_patrimonial",
    "ebit",
    "ebit_ex_impairment",
    "da",
    "ebitda",
    "resultado_financeiro",
    "receitas_financeiras",
    "despesas_financeiras",
    "despesa_juros_dfc",
    "juros_pagos_dfc",
    "lair",
    "ir_cs",
    "lucro_liquido",
    "lucro_controladores",
    "lucro_nao_controladores",
    "lpa_basico_on",
    "lpa_basico_pn",
    "capex_imobilizado",
    "capex_intangivel",
    "capex",
    "dividendos_jcp_pagos_dfc",
    "contas_receber",
    "estoques",
    "fornecedores",
    "caixa_equivalentes",
    "aplicacoes_financeiras_cp",
    "caixa_aplicacoes",
    "emprestimos_financiamentos_cp",
    "debentures_cp",
    "arrend_financeiro_cp",
    "emprestimos_cp_total",
    "emprestimos_financiamentos_lp",
    "debentures_lp",
    "arrend_financeiro_lp",
    "emprestimos_lp_total",
    "divida_bruta",
    "arrend_ifrs16_cp",
    "arrend_ifrs16_lp",
    "arrendamentos_total",
    "divida_bruta_com_arrend_ifrs16",
    "divida_liquida",
    "ativo_total",
    "imobilizado",
    "intangivel",
    "pl_total",
    "pl_nao_controladores",
    "pl_controladores",
    "acoes_total",
    "tesouraria_total",
    "acoes_circulacao",
    "acoes_implicitas_lpa",
    "fonte_acoes",
    "dfc_metodo",
    "url_zip",
]

# Painel trimestral: saldos de balanço (o que não é fluxo, ação ou identificação) e fluxos somados em 12 meses
NAO_SALDOS = [
    "lpa_basico_on",
    "lpa_basico_pn",
    "acoes_total",
    "tesouraria_total",
    "acoes_circulacao",
    "acoes_implicitas_lpa",
    "fonte_acoes",
    "dfc_metodo",
    "url_zip",
]
SALDOS = [variavel for variavel in VARIAVEIS if variavel not in FLUXOS and variavel not in NAO_SALDOS]
FLUXOS_LTM = [
    "receita_liquida",
    "ebit",
    "ebit_ex_impairment",
    "da",
    "ebitda",
    "capex",
    "ir_cs",
    "lair",
    "lucro_liquido",
    "lucro_controladores",
    "despesa_juros_dfc",
]

# Contas de código fixo: variável -> (demonstração, código, regex que a descrição deve conter)
FIXAS = {
    "receita_liquida": ("DRE", "3.01", r"receita"),
    "cpv": ("DRE", "3.02", r"custo"),
    "lucro_bruto": ("DRE", "3.03", r"bruto"),
    "despesas_operacionais": ("DRE", "3.04", r"despesas|receitas"),
    "ebit": ("DRE", "3.05", r"antes do resultado financeiro"),
    "resultado_financeiro": ("DRE", "3.06", r"financeir"),
    "receitas_financeiras": ("DRE", "3.06.01", r"receitas financeiras"),
    "despesas_financeiras": ("DRE", "3.06.02", r"despesas financeiras"),
    "lair": ("DRE", "3.07", r"antes dos tributos"),
    "ir_cs": ("DRE", "3.08", r"imposto"),
    "lucro_liquido": ("DRE", "3.11", r"lucro|preju"),
    "lucro_controladores": ("DRE", "3.11.01", r"controladora"),
    "lucro_nao_controladores": ("DRE", "3.11.02", r"n.o controladores"),
    "lpa_basico_on": ("DRE", "3.99.01.01", r"ON"),
    "lpa_basico_pn": ("DRE", "3.99.01.02", r"PN"),
    "ativo_total": ("BPA", "1", r"ativo total"),
    "caixa_equivalentes": ("BPA", "1.01.01", r"caixa"),
    "aplicacoes_financeiras_cp": ("BPA", "1.01.02", r"aplica"),
    "contas_receber": ("BPA", "1.01.03", r"receber"),
    "estoques": ("BPA", "1.01.04", r"estoque"),
    "imobilizado": ("BPA", "1.02.03", r"imobilizado"),
    "intangivel": ("BPA", "1.02.04", r"intang"),
    "passivo_total": ("BPP", "2", r"passivo total"),
    "fornecedores": ("BPP", "2.01.02", r"fornecedor"),
    "emprestimos_cp_total": ("BPP", "2.01.04", r"empr.stimos"),
    "emprestimos_financiamentos_cp": ("BPP", "2.01.04.01", r"empr.stimos"),
    "debentures_cp": ("BPP", "2.01.04.02", r"deb.ntures"),
    "arrend_financeiro_cp": ("BPP", "2.01.04.03", r"arrendamento"),
    "emprestimos_lp_total": ("BPP", "2.02.01", r"empr.stimos"),
    "emprestimos_financiamentos_lp": ("BPP", "2.02.01.01", r"empr.stimos"),
    "debentures_lp": ("BPP", "2.02.01.02", r"deb.ntures"),
    "arrend_financeiro_lp": ("BPP", "2.02.01.03", r"arrendamento"),
    "pl_total": ("BPP", "2.03", r"patrim"),
}


# ---------------------------------------------------------------- busca das contas
def valor_fixo(contas, variavel, demonstracao, codigo, padrao, avisos):
    """Valor da conta de código fixo; registra aviso se a descrição não for a esperada."""
    conta = contas[(contas["DEMONSTRACAO"] == demonstracao) & (contas["CD_CONTA"] == codigo)]
    if conta.empty:
        return np.nan, ""
    descricao = conta["DS_CONTA"].iloc[0]
    if not re.search(padrao, descricao, flags=re.I):
        avisos.append(f"{variavel}: conta {codigo} com descrição inesperada '{descricao}'")
    return float(conta["VL_CONTA_MIL"].iloc[0]), f"{codigo} {descricao}"


def raizes(selecao):
    """Só as contas sem ancestral na seleção, para não somar a conta-mãe com a subconta.
    Fica a mãe, e não a subconta, porque algumas empresas preenchem a subconta com zero e informam o valor
    só na mãe (Gerdau 2015: 3.04.03 = −4.996 mi e 3.04.03.01 = 0)."""
    codigos = set(selecao["CD_CONTA"])
    sem_ancestral = [
        not any(codigo.startswith(outro + ".") for outro in codigos) for codigo in selecao["CD_CONTA"]
    ]
    return selecao.loc[np.array(sem_ancestral, dtype=bool)]


def somar_por_descricao(contas, demonstracoes, prefixo, incluir, excluir=None, so_saidas=False):
    """Soma as contas cujo código começa com `prefixo` e cuja descrição casa com `incluir` e não com `excluir`.
    Com `so_saidas`, ficam só os valores negativos (saídas de caixa). Devolve (soma, contas usadas)."""
    selecao = contas[contas["DEMONSTRACAO"].isin(demonstracoes) & contas["CD_CONTA"].str.startswith(prefixo)]
    descricao = selecao["DS_CONTA"].fillna("").str.lower()
    casa = descricao.str.contains(incluir, regex=True)
    if excluir:
        casa &= ~descricao.str.contains(excluir, regex=True)
    selecao = raizes(selecao[casa])
    if so_saidas:
        selecao = selecao[selecao["VL_CONTA_MIL"] <= 0]
    if selecao.empty:
        return np.nan, ""
    pares = zip(selecao["CD_CONTA"], selecao["DS_CONTA"], strict=True)
    return float(selecao["VL_CONTA_MIL"].sum()), " + ".join(f"{codigo} {nome}" for codigo, nome in pares)


def valor_ou_zero(valores, variavel):
    """Valor da variável, com conta ausente ou vazia valendo zero (para somas)."""
    return 0.0 if pd.isna(valores.get(variavel)) else valores[variavel]


# ---------------------------------------------------------------- variáveis do painel
def extrair_capex(contas, dfc, valores, origens):
    """Saídas de caixa em imobilizado e intangível, guardadas positivas; vendas e recebimentos ficam de fora.
    Algumas empresas informam numa linha só os dois (CSN desde 2020), que entra no imobilizado."""
    fora = r"venda|recebi|aliena|baixa|juros"
    imobilizado, origens["capex_imobilizado"] = somar_por_descricao(
        contas, dfc, "6.02", r"imobilizado", fora + r"|intang", so_saidas=True
    )
    intangivel, origens["capex_intangivel"] = somar_por_descricao(
        contas, dfc, "6.02", r"intang", fora + r"|imobilizado", so_saidas=True
    )
    conjunta, origem_conjunta = somar_por_descricao(
        contas, dfc, "6.02", r"imobilizado.*intang|intang.*imobilizado", fora, so_saidas=True
    )
    sem_imobilizado = np.isnan(imobilizado) and np.isnan(conjunta)
    valores["capex_imobilizado"] = np.nan if sem_imobilizado else -np.nansum([imobilizado, conjunta])
    valores["capex_intangivel"] = -intangivel if not np.isnan(intangivel) else 0.0
    if origem_conjunta:
        origens["capex_imobilizado"] = (origens["capex_imobilizado"] + " + " + origem_conjunta).strip(" +")
    valores["capex"] = valores["capex_imobilizado"] + valores["capex_intangivel"]


def extrair_dfc(contas, valores, origens):
    """D&A, capex, juros e dividendos da DFC pelo método indireto ou, se a empresa não o usar, pelo direto."""
    dfc = ["DFC_MI"] if (contas["DEMONSTRACAO"] == "DFC_MI").any() else ["DFC_MD"]
    valores["dfc_metodo"] = dfc[0]
    valores["da"], origens["da"] = somar_por_descricao(contas, dfc, "6.01", r"deprecia")
    extrair_capex(contas, dfc, valores, origens)
    # Despesa de juros (ajuste ao caixa operacional) e juros pagos, sem arrendamentos nem receitas
    valores["despesa_juros_dfc"], origens["despesa_juros_dfc"] = somar_por_descricao(
        contas, dfc, "6.01.01", r"juros", r"arrendamento|receita|m.tuo|ligadas|aplica|capital pr.prio|ativo"
    )
    valores["juros_pagos_dfc"], origens["juros_pagos_dfc"] = somar_por_descricao(
        contas, dfc, "6.0", r"(?:pagamento.*juros|juros.*pagos)", r"arrendamento|capital pr.prio"
    )
    valores["dividendos_jcp_pagos_dfc"], origens["dividendos_jcp_pagos_dfc"] = somar_por_descricao(
        contas, dfc, "6.03", r"dividendo|capital pr.prio", r"recebi"
    )


def extrair_contas_variaveis(contas, valores, origens):
    """Contas cujo código muda entre anos e empresas: impairment, equivalência, arrendamentos e não controladores."""
    buscas = {
        "impairment": (["DRE"], "3.04", r"recuperabilidade"),
        "equivalencia_patrimonial": (["DRE"], "3.04", r"equival"),
        # Os arrendamentos IFRS 16 ficam em "outras obrigações", de curto e de longo prazo.
        "arrend_ifrs16_cp": (["BPP"], "2.01.05", r"arrendamento"),
        "arrend_ifrs16_lp": (["BPP"], "2.02.02", r"arrendamento"),
        "pl_nao_controladores": (["BPP"], "2.03", r"n.o controladores"),
    }
    for variavel, (demonstracoes, prefixo, padrao) in buscas.items():
        valores[variavel], origens[variavel] = somar_por_descricao(contas, demonstracoes, prefixo, padrao)


def calcular_agregados(valores):
    """Dívida, caixa, EBITDA, EBIT sem impairment e PL dos controladores; conta vazia entra como zero."""

    def conta(variavel):
        return valor_ou_zero(valores, variavel)

    # A dívida bruta (2.01.04 + 2.02.01) inclui debêntures e arrendamento financeiro, e não o IFRS 16.
    valores["divida_bruta"] = conta("emprestimos_cp_total") + conta("emprestimos_lp_total")
    valores["arrendamentos_total"] = (
        conta("arrend_ifrs16_cp")
        + conta("arrend_ifrs16_lp")
        + conta("arrend_financeiro_cp")
        + conta("arrend_financeiro_lp")
    )
    valores["divida_bruta_com_arrend_ifrs16"] = (
        valores["divida_bruta"] + conta("arrend_ifrs16_cp") + conta("arrend_ifrs16_lp")
    )
    valores["caixa_aplicacoes"] = conta("caixa_equivalentes") + conta("aplicacoes_financeiras_cp")
    valores["divida_liquida"] = valores["divida_bruta"] - valores["caixa_aplicacoes"]
    valores["ebitda"] = valores["ebit"] + valores["da"] if not pd.isna(valores["da"]) else np.nan
    valores["ebit_ex_impairment"] = valores["ebit"] - conta("impairment")
    valores["pl_controladores"] = conta("pl_total") - conta("pl_nao_controladores")


def conferir(valores):
    """Avisos de inconsistência interna do documento."""
    avisos = []
    passivo = valor_ou_zero(valores, "passivo_total")
    if not pd.isna(valores["ativo_total"]) and abs(valores["ativo_total"] - passivo) > TOLERANCIA_SOMA:
        avisos.append("ativo total != passivo total")
    partes_cp = sum(
        valor_ou_zero(valores, variavel)
        for variavel in ("emprestimos_financiamentos_cp", "debentures_cp", "arrend_financeiro_cp")
    )
    total_cp = valor_ou_zero(valores, "emprestimos_cp_total")
    # A CSN informa só o total; a conferência vale quando há partes.
    if partes_cp != 0 and abs(partes_cp - total_cp) > TOLERANCIA_SOMA:
        avisos.append(f"dívida CP: partes ({partes_cp:,.0f}) != total ({total_cp:,.0f})")
    if pd.isna(valores["da"]):
        avisos.append("D&A não encontrada na DFC")
    return avisos


def extrair(contas):
    """Variáveis do painel a partir das contas de uma empresa, um período e uma ordem de exercício.
    Devolve (valores, contas de origem de cada variável, avisos)."""
    valores, origens, avisos = {}, {}, []
    for variavel, (demonstracao, codigo, padrao) in FIXAS.items():
        valores[variavel], origens[variavel] = valor_fixo(contas, variavel, demonstracao, codigo, padrao, avisos)
    extrair_dfc(contas, valores, origens)
    extrair_contas_variaveis(contas, valores, origens)
    calcular_agregados(valores)
    return valores, origens, avisos + conferir(valores)


# ---------------------------------------------------------------- 1. painel anual
def painel_anual(contas_dfp):
    """Uma linha por empresa e exercício, com a DFP do próprio ano; a 1ª DFP dá também o exercício anterior.
    Devolve (painel, mapeamento das contas, alertas)."""
    linhas, mapa, alertas = [], [], []
    primeira_dfp = contas_dfp["ano_dfp"].min()
    for (empresa, ano_dfp), contas_do_ano in contas_dfp.groupby(["EMPRESA", "ano_dfp"]):
        ordens = [(ULTIMO, ano_dfp)]
        if ano_dfp == primeira_dfp:
            ordens.append((PENULTIMO, ano_dfp - 1))
        for ordem, exercicio in ordens:
            contas = contas_do_ano[contas_do_ano["ORDEM_EXERC"] == ordem]
            valores, origens, avisos = extrair(contas)
            documento = contas.iloc[0]
            valores.update(
                empresa=empresa,
                exercicio=exercicio,
                dt_fim_exercicio=f"{exercicio}-12-31",
                fonte_dfp=f"DFP {ano_dfp} ({ordem})",
                versao=int(documento["VERSAO"]),
                dt_receb=documento["DT_RECEB"],
                dt_receb_primeira=documento["DT_RECEB_PRIMEIRA"],
                url_zip=documento["URL_ZIP"],
            )
            linhas.append(valores)
            mapa += [
                {"empresa": empresa, "exercicio": exercicio, "variavel": variavel, "contas_cvm": origem}
                for variavel, origem in origens.items()
            ]
            alertas += [f"{empresa} {exercicio}: {aviso}" for aviso in avisos]
    return pd.DataFrame(linhas), pd.DataFrame(mapa), alertas

# ---------------------------------------------------------------- 2. ações da Gerdau
def acoes_composicao_capital():
    """Ações da composição do capital da DFP e do ITR (publicada a partir de 2020)."""
    registros = []
    for tipo in ["dfp", "itr"]:
        caminho = caminho_tratado(f"cvm_{tipo}_composicao_capital.csv")
        if not os.path.exists(caminho):
            continue
        capital = pd.read_csv(caminho)
        for _, linha in capital[capital["EMPRESA"] == "GERDAU"].iterrows():
            registros.append(
                {
                    "data": linha["DT_REFER"],
                    "fonte": f"CVM {tipo.upper()} composicao_capital (v{linha['VERSAO']})",
                    "on_total": linha["QT_ACAO_ORDIN_CAP_INTEGR"],
                    "pn_total": linha["QT_ACAO_PREF_CAP_INTEGR"],
                    "acoes_total": linha["QT_ACAO_TOTAL_CAP_INTEGR"],
                    "on_tesouraria": linha["QT_ACAO_ORDIN_TESOURO"],
                    "pn_tesouraria": linha["QT_ACAO_PREF_TESOURO"],
                    "tesouraria_total": linha["QT_ACAO_TOTAL_TESOURO"],
                    "url": linha["URL_ZIP"],
                }
            )
    return registros


def capital_social_fre():
    """Histórico de aprovações do capital integralizado da Gerdau no FRE, uma linha por aprovação."""
    capital = ler_tratado("cvm_fre_capital_social.csv")
    capital = capital[(capital["EMPRESA"] == "GERDAU") & (capital["Tipo_Capital"] == "Capital Integralizado")]
    capital = capital.sort_values(["Data_Referencia", "Versao"])
    capital = capital.drop_duplicates("Data_Autorizacao_Aprovacao", keep="last")
    return capital.sort_values("Data_Autorizacao_Aprovacao")


def movimentos_tesouraria_fre():
    """Movimentação anual das ações em tesouraria da Gerdau, da última versão de cada FRE."""
    movimentos = ler_tratado("cvm_fre_tesouraria_mov.csv")
    movimentos = movimentos[movimentos["EMPRESA"] == "GERDAU"].copy()
    movimentos["ano_fre"] = movimentos["Data_Referencia"].str[:4].astype(int)
    movimentos["ano_exercicio"] = movimentos["Data_Fim_Exercicio_Social"].str[:4].astype(int)
    ultima_versao = movimentos.groupby("ano_fre")["Versao"].transform("max")
    movimentos = movimentos[movimentos["Versao"] == ultima_versao]
    movimentos["especie"] = np.where(movimentos["Especie_Acao"].str.startswith("Ord"), "on", "pn")
    return movimentos


def tesouraria_fre(movimentos, ano, especie):
    """Saldo de tesouraria no fim do exercício `ano`, pelo FRE do ano seguinte, que traz esse exercício como o
    mais recente. Sem ele, usa o saldo inicial de ano+1 no FRE de ano+2. O último FRE não serve: os mais novos
    às vezes repetem exercícios antigos com datas deslocadas."""

    def saldo(ano_fre, ano_exercicio):
        return movimentos[
            (movimentos["ano_fre"] == ano_fre)
            & (movimentos["ano_exercicio"] == ano_exercicio)
            & (movimentos["especie"] == especie)
        ]

    final = saldo(ano + 1, ano)
    if not final.empty:
        return float(final["Quantidade_Final"].iloc[0]), f"FRE {ano + 1} (saldo final {ano})"
    inicial = saldo(ano + 2, ano + 1)
    if not inicial.empty:
        return float(inicial["Quantidade_Inicial"].iloc[0]), f"FRE {ano + 2} (saldo inicial {ano + 1})"
    return (0.0, "sem registro no FRE (assumido 0)") if especie == "on" else (np.nan, "sem registro")


def acoes_pelo_fre(anos_cobertos):
    """Ações no fim dos anos sem composição do capital: o total pela última aprovação de capital até a data
    e a tesouraria pela movimentação anual.

    Os FREs de 2010 e 2011 não fecham entre si: o de 2010 informa 412,7 mi de ações; o de 2011, na última versão,
    1.719,7 mi aprovadas em 31/12/2010, mas o FRE de 2012 data esse capital de 12/04/2011 e o LPA de 2010 implica
    cerca de 1.425 mi. Como os dados abertos guardam só a última versão de cada FRE, o total desses anos fica vazio."""
    capital = capital_social_fre()
    movimentos = movimentos_tesouraria_fre()
    registros = []
    for ano in ANOS_ACOES_PELO_FRE:
        if ano in anos_cobertos:
            continue
        fim_do_ano = f"{ano}-12-31"
        aprovacoes = capital[capital["Data_Autorizacao_Aprovacao"] <= fim_do_ano]
        confiavel = not aprovacoes.empty and ano >= PRIMEIRO_ANO_FRE_CONFIAVEL
        aprovacao = aprovacoes.iloc[-1] if confiavel else None
        on_tesouraria, origem_on = tesouraria_fre(movimentos, ano, "on")
        pn_tesouraria, origem_pn = tesouraria_fre(movimentos, ano, "pn")
        data_aprovacao = aprovacao["Data_Autorizacao_Aprovacao"] if confiavel else "n/d (FRE inconsistente)"
        registros.append(
            {
                "data": fim_do_ano,
                "fonte": f"CVM FRE: capital social aprovado em {data_aprovacao}; "
                f"tesouraria ON {origem_on}, PN {origem_pn}",
                "on_total": aprovacao["Quantidade_Acoes_Ordinarias"] if confiavel else np.nan,
                "pn_total": aprovacao["Quantidade_Acoes_Preferenciais"] if confiavel else np.nan,
                "acoes_total": aprovacao["Quantidade_Total_Acoes"] if confiavel else np.nan,
                "on_tesouraria": on_tesouraria,
                "pn_tesouraria": pn_tesouraria,
                "tesouraria_total": on_tesouraria + pn_tesouraria,
                "url": URL_CVM_FRE,
            }
        )
    return registros


def montar_acoes():
    """Ações totais, em tesouraria e em circulação por data, da composição do capital e, antes dela, do FRE."""
    registros = acoes_composicao_capital()
    anos_cobertos = {int(registro["data"][:4]) for registro in registros if registro["data"].endswith("12-31")}
    acoes = pd.DataFrame(registros + acoes_pelo_fre(anos_cobertos))
    acoes["acoes_circulacao"] = acoes["acoes_total"] - acoes["tesouraria_total"]
    return acoes.sort_values("data").drop_duplicates("data", keep="first").reset_index(drop=True)


def juntar_acoes(painel, acoes):
    """Põe as ações de 31/12 no painel anual da Gerdau e calcula, para conferência, as ações implícitas no LPA."""
    anuais = acoes[acoes["data"].str.endswith("12-31")].copy()
    anuais["exercicio"] = anuais["data"].str[:4].astype(int)
    anuais = (
        anuais[["exercicio", "acoes_total", "tesouraria_total", "acoes_circulacao", "fonte"]]
        .rename(columns={"fonte": "fonte_acoes"})
        .assign(empresa="GERDAU")
    )
    painel = painel.merge(anuais, on=["empresa", "exercicio"], how="left")
    # O lucro está em R$ mil e o LPA em R$ por ação, daí o fator 1000.
    implicitas = painel["lucro_controladores"] * 1000 / painel["lpa_basico_pn"]
    painel["acoes_implicitas_lpa"] = implicitas.where(painel["lpa_basico_pn"].abs() > LPA_MINIMO)
    return painel

# ---------------------------------------------------------------- 3. validação
def tabela_validacao(painel):
    """Números principais da Gerdau por exercício, em R$ milhões e milhões de ações."""
    gerdau = painel[painel["empresa"] == "GERDAU"].set_index("exercicio")
    return pd.DataFrame(
        {
            "receita": gerdau["receita_liquida"] / 1e3,
            "ebit": gerdau["ebit"] / 1e3,
            "mg_ebit_%": 100 * gerdau["ebit"] / gerdau["receita_liquida"],
            "d&a": gerdau["da"] / 1e3,
            "capex": gerdau["capex"] / 1e3,
            "div_bruta": gerdau["divida_bruta"] / 1e3,
            "caixa+aplic": gerdau["caixa_aplicacoes"] / 1e3,
            "div_liq": gerdau["divida_liquida"] / 1e3,
            "lucro_contr": gerdau["lucro_controladores"] / 1e3,
            "acoes_circ_mi": gerdau["acoes_circulacao"] / 1e6,
            "acoes_lpa_mi": gerdau["acoes_implicitas_lpa"] / 1e6,
            "dt_receb": gerdau["dt_receb"],
        }
    )


def alertas_validacao(tabela):
    """Variações anuais extremas e ações em circulação que destoam das implícitas no LPA."""
    alertas = []
    for coluna in ["receita", "ebit", "d&a", "capex", "div_bruta"]:
        for ano, variacao in tabela[coluna].pct_change(fill_method=None).items():
            if pd.notna(variacao) and abs(variacao) > VARIACAO_ANUAL_EXTREMA:
                alertas.append(f"GERDAU {ano}: {coluna} variou {100 * variacao:+.0f}% vs ano anterior (conferir)")
    for ano, linha in tabela.iterrows():
        circulacao, pelo_lpa = linha["acoes_circ_mi"], linha["acoes_lpa_mi"]
        if pd.notna(circulacao) and pd.notna(pelo_lpa) and abs(circulacao / pelo_lpa - 1) > DIFERENCA_ACOES_LPA:
            alertas.append(
                f"GERDAU {ano}: ações em circulação ({circulacao:.0f} mi) difere >10% das implícitas no LPA "
                f"({pelo_lpa:.0f} mi)"
            )
        if pd.isna(circulacao):
            alertas.append(
                f"GERDAU {ano}: ações em circulação indisponível (usar acoes_implicitas_lpa como aproximação)"
            )
    return alertas


def gravar_validacao(painel, alertas):
    """Grava validacao_anual.txt com a tabela de conferência e todos os alertas."""
    tabela = tabela_validacao(painel)
    texto = (
        "TABELA DE VALIDAÇÃO — GERDAU S.A. consolidado (R$ milhões; ações em milhões)\n"
        + tabela.round(1).to_string()
        + "\n\nALERTAS\n"
        + "\n".join(alertas + alertas_validacao(tabela))
    )
    with open(caminho_tratado("validacao_anual.txt"), "w", encoding="utf-8") as arquivo:
        arquivo.write(texto)
    print(texto)


# ---------------------------------------------------------------- 4. painel trimestral
# Os fluxos (DRE e DFC) de cada trimestre saem acumulados no ano: do ITR, a DRE que começa em 1º de janeiro
# (a CVM traz também a de 3 meses) e a DFC, que é sempre acumulada; no 4º trimestre, da DFP. O trimestre isolado
# é o acumulado menos o do trimestre anterior, de modo que o 4º = DFP − 9 meses do ITR do 3º. Os saldos (BPA e
# BPP) são a posição no fim do trimestre.
# A série de ITR começa em 2011: os fluxos dos três primeiros trimestres de 2010 vêm do comparativo dos ITRs de
# 2011 (entregues em 2011, portanto não disponíveis em 2010), e os saldos desses trimestres ficam vazios.
def registro_trimestral(fluxos_acumulados, saldos, fim_periodo, documento, fonte, obs=""):
    """Uma linha do painel trimestral: fluxos acumulados no ano e, se houver, os saldos do balanço."""
    fluxos, _, _ = extrair(fluxos_acumulados)
    registro = {
        "dt_fim_periodo": fim_periodo,
        "ano": int(fim_periodo[:4]),
        "trimestre": int(fim_periodo[5:7]) // 3,
        "documento": fonte.split()[0],
        "fonte": fonte,
        "versao": int(documento["VERSAO"]),
        "dt_receb_primeira": documento["DT_RECEB_PRIMEIRA"],
        "dt_receb": documento["DT_RECEB"],
        "n_versoes": int(documento["N_VERSOES"]) if pd.notna(documento["N_VERSOES"]) else np.nan,
        "obs": obs,
    }
    for variavel in FLUXOS:
        registro[variavel + "_ytd"] = fluxos.get(variavel, np.nan)
    if saldos is not None:
        valores_saldo, _, _ = extrair(saldos)
        for variavel in SALDOS:
            registro[variavel] = valores_saldo.get(variavel, np.nan)
    return registro


def trimestres_itr(contas_itr):
    """Registros dos ITRs da Gerdau e, dos ITRs de 2011, os comparativos de 2010."""
    registros = []
    ano_comparativo = PRIMEIRO_ANO_ITR - 1
    for fim_periodo, contas in contas_itr[contas_itr["EMPRESA"] == "GERDAU"].groupby("DT_REFER"):
        ano = int(fim_periodo[:4])
        atual = contas[contas["ORDEM_EXERC"] == ULTIMO]
        acumulado = atual[(atual["DEMONSTRACAO"] != "DRE") | (atual["DT_INI_EXERC"] == f"{ano}-01-01")]
        balanco = atual[atual["DEMONSTRACAO"].isin(["BPA", "BPP"])]
        registros.append(registro_trimestral(acumulado, balanco, fim_periodo, atual.iloc[0], f"ITR {fim_periodo}"))
        if ano == PRIMEIRO_ANO_ITR:
            anterior = contas[(contas["ORDEM_EXERC"] == PENULTIMO) & ~contas["DEMONSTRACAO"].isin(["BPA", "BPP"])]
            anterior = anterior[
                (anterior["DEMONSTRACAO"] != "DRE") | (anterior["DT_INI_EXERC"] == f"{ano_comparativo}-01-01")
            ]
            registros.append(
                registro_trimestral(
                    anterior,
                    None,
                    str(ano_comparativo) + fim_periodo[4:],
                    atual.iloc[0],
                    f"ITR {fim_periodo} (comparativo)",
                    f"fluxos de {ano_comparativo} tirados do comparativo do ITR {ano}; saldos indisponíveis",
                )
            )
    return registros


def trimestres_dfp(contas_dfp):
    """Registros do 4º trimestre, tirados da DFP da Gerdau."""
    registros = []
    for ano_dfp, contas in contas_dfp[contas_dfp["EMPRESA"] == "GERDAU"].groupby("ano_dfp"):
        atual = contas[contas["ORDEM_EXERC"] == ULTIMO]
        registros.append(registro_trimestral(atual, atual, f"{ano_dfp}-12-31", atual.iloc[0], f"DFP {ano_dfp}"))
    return registros


def isolar_trimestres(painel):
    """Fluxo do trimestre isolado = acumulado no ano menos o acumulado do trimestre anterior.
    Se faltar o trimestre anterior do mesmo ano, o isolado fica vazio."""
    falta_anterior = (painel["trimestre"] > 1) & (
        painel.groupby("ano")["trimestre"].shift(1) != painel["trimestre"] - 1
    )
    for variavel in FLUXOS:
        acumulado = painel[variavel + "_ytd"]
        anterior = painel.groupby("ano")[variavel + "_ytd"].shift(1)
        painel[variavel] = np.where(painel["trimestre"] == 1, acumulado, acumulado - anterior)
        painel.loc[falta_anterior, variavel] = np.nan
    return painel


def somar_ltm(painel):
    """Soma dos últimos 4 trimestres, só quando são consecutivos."""
    sequencia = painel["ano"] * 4 + painel["trimestre"]
    consecutivos = (sequencia - sequencia.shift(3)) == 3
    for variavel in FLUXOS_LTM:
        painel[variavel + "_ltm"] = painel[variavel].rolling(4, min_periods=4).sum().where(consecutivos)
    # No 4º trimestre o LTM tem de bater com o anual.
    quarto = painel[painel["trimestre"] == 4][["receita_liquida_ltm", "receita_liquida_ytd"]].dropna()
    diferenca = (quarto["receita_liquida_ltm"] - quarto["receita_liquida_ytd"]).abs().max()
    print(f"Conferência LTM(4T) vs anual (receita): diferença máx. = {diferenca:,.1f} (R$ mil)")
    return painel


def juntar_acoes_trimestrais(painel, acoes):
    """Ações da data mais recente até o fim do trimestre: a composição do capital do próprio trimestre (desde
    2020) e, antes, o último dado anual."""
    acoes = acoes[["data", "acoes_total", "tesouraria_total", "acoes_circulacao"]].rename(
        columns={"data": "data_ref_acoes"}
    )
    acoes["dt"] = pd.to_datetime(acoes["data_ref_acoes"])
    painel["dt"] = pd.to_datetime(painel["dt_fim_periodo"])
    return pd.merge_asof(painel.sort_values("dt"), acoes.sort_values("dt"), on="dt", direction="backward")


def painel_trimestral(contas_dfp, contas_itr, acoes):
    """Uma linha por trimestre da Gerdau, com fluxos isolados, LTM, saldos e ações."""
    registros = trimestres_itr(contas_itr) + trimestres_dfp(contas_dfp)
    painel = pd.DataFrame(registros).sort_values(["ano", "trimestre"]).drop_duplicates(["ano", "trimestre"])
    painel = painel[painel["ano"] >= PRIMEIRO_ANO_DFP].reset_index(drop=True)
    painel = juntar_acoes_trimestrais(somar_ltm(isolar_trimestres(painel)), acoes)
    colunas = (
        ["dt_fim_periodo", "ano", "trimestre", "documento", "fonte", "versao", "n_versoes"]
        + ["dt_receb_primeira", "dt_receb"]
        + FLUXOS
        + [variavel + "_ltm" for variavel in FLUXOS_LTM]
        + SALDOS
        + ["acoes_total", "tesouraria_total", "acoes_circulacao", "data_ref_acoes"]
        + [variavel + "_ytd" for variavel in FLUXOS]
        + ["obs"]
    )
    return painel[colunas]


def main():
    contas_dfp = ler_tratado("cvm_dfp_contas.csv", dtype={"CD_CONTA": str})
    contas_dfp["ano_dfp"] = contas_dfp["DT_REFER"].str[:4].astype(int)
    anual, mapa, alertas = painel_anual(contas_dfp)
    acoes = montar_acoes()
    acoes.to_csv(caminho_tratado("acoes_gerdau.csv"), index=False)
    anual = juntar_acoes(anual, acoes)[COLUNAS_ID + VARIAVEIS].sort_values(["empresa", "exercicio"])
    anual.to_csv(caminho_tratado("fundamentos_anuais.csv"), index=False)
    mapa.to_csv(caminho_tratado("mapeamento_contas.csv"), index=False)
    gravar_validacao(anual, alertas)

    contas_itr = ler_tratado("cvm_itr_contas.csv", dtype={"CD_CONTA": str})
    trimestral = painel_trimestral(contas_dfp, contas_itr, acoes)
    trimestral.to_csv(caminho_tratado("fundamentos_trimestrais.csv"), index=False)
    periodo = trimestral["dt_fim_periodo"]
    print("Trimestral:", len(trimestral), "linhas", periodo.min(), "a", periodo.max())
    resumo = trimestral.set_index("dt_fim_periodo")[
        ["receita_liquida", "ebit", "da", "capex", "ir_cs", "receita_liquida_ltm", "divida_bruta"]
        + ["caixa_aplicacoes", "acoes_circulacao"]
    ]
    print((resumo / 1e3).round(0).to_string())


if __name__ == "__main__":
    main()

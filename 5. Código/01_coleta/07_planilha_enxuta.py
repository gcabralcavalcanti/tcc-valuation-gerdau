"""
07. Monta a planilha do modelo, "4. Dados Gerdau/Database Valuation Gerdau.xlsx", que vai para o GitHub e que o
notebook lê. Ela tem o necessário para o FCD em 5 datas-base, uma logo após a DFP de cada exercício de 2020 a 2024:

  Datas-base             as datas, o preço da GGBR4 e o valor de mercado em cada uma
  Fundamentos            DRE, fluxo de caixa e balanço anuais da Gerdau consolidada desde 2009, com a parcela da
                         receita obtida no Brasil
  Itens extraordinários  ganhos e perdas que não se repetem, a tirar do EBIT
  Preços diários         todo dia útil desde 2009: GGBR4 e Ibovespa (vazios nos dias sem preço) e CDI
  Macro anual            PIB, IPCA, CDI, Selic e câmbio
  Expectativas Focus     mediana do Focus disponível em cada data-base (PIB, IPCA, Selic)
  Mercado nas datas      NTN-F mais longa, spread de crédito Baa e EMBI Brasil (taxa livre, custo da dívida e
                         risco-país)
  Retornos EUA (anual)   retornos totais reais de ações e títulos de 10 anos dos EUA (prêmio histórico, Shiller)
  Tarifas e alíquotas    alíquota nominal de IR e CSLL e tarifa da B3 por operação, com a fonte de cada uma

Lê a base completa do 06, as tabelas do 04b e as entradas manuais (releases de resultados e notas da DFP); não baixa nada.
Os cabeçalhos trazem nome legível e unidade. Valores monetários em R$ milhões; ações em milhões.
Uso: python 07_planilha_enxuta.py
"""

import os

import pandas as pd
from _comum import (
    EXERCICIOS_BASE,
    FOCUS_INDICADORES,
    ITENS_EXTRAORDINARIOS,
    PLANILHA,
    PLANILHA_COMPLETA,
    RECEITA_BRASIL,
    TARIFAS_E_ALIQUOTAS,
    ler_tratado,
    primeiro_pregao_apos,
)
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

INICIO_HISTORICO = 2009  # as janelas longas de estimação começam aqui
ULTIMO_EXERCICIO = max(EXERCICIOS_BASE)  # nada posterior a ele entra na planilha
MIL_POR_MILHAO = 1e3  # a base completa está em R$ mil
ACOES_POR_MILHAO = 1e6
FOCUS_NO_MODELO = ("focus_pib_t", "focus_ipca_t", "focus_selic_t")

# Contas dos fundamentos levadas à planilha, em R$ milhões
CONTAS = [
    "receita_liquida",
    "cpv",
    "lucro_bruto",
    "ebit",
    "impairment",
    "ebit_ex_impairment",
    "da",
    "ebitda",
    "despesas_financeiras",
    "lair",
    "ir_cs",
    "lucro_liquido",
    "lucro_controladores",
    "capex",
    "contas_receber",
    "estoques",
    "fornecedores",
    "caixa_aplicacoes",
    "divida_bruta",
    "arrendamentos_total",
    "divida_liquida",
    "pl_total",
    "pl_nao_controladores",
]

# ---------------------------------------------------------------- cabeçalhos legíveis (nome e unidade)
NOMES_DATAS = {
    "data_base": "Data-base",
    "exercicio_disponivel": "Último exercício publicado",
    "data_divulgacao_dfp": "Divulgação da DFP",
    "ggbr4_preco": "GGBR4 na data (R$)",
    "acoes_circulacao": "Ações em circulação (mi)",
    "valor_mercado": "Valor de mercado (R$ mi)",
    "divida_liquida": "Dívida líquida (R$ mi)",
}
NOMES_FUNDAMENTOS = {
    "exercicio": "Ano",
    "data_divulgacao": "Divulgação da DFP",
    "receita_liquida": "Receita líquida",
    "cpv": "CPV",
    "lucro_bruto": "Lucro bruto",
    "ebit": "EBIT (com impairment)",
    "impairment": "Impairment",
    "ebit_ex_impairment": "EBIT sem impairment",
    "da": "Depreciação e amortização",
    "ebitda": "EBITDA",
    "despesas_financeiras": "Despesas financeiras",
    "lair": "Lucro antes do IR",
    "ir_cs": "IR e CSLL",
    "lucro_liquido": "Lucro líquido",
    "lucro_controladores": "Lucro dos controladores",
    "capex": "Capex",
    "contas_receber": "Contas a receber",
    "estoques": "Estoques",
    "fornecedores": "Fornecedores",
    "caixa_aplicacoes": "Caixa e aplicações",
    "divida_bruta": "Dívida bruta (sem arrendamentos)",
    "arrendamentos_total": "Arrendamentos (IFRS 16)",
    "divida_liquida": "Dívida líquida (sem arrendamentos)",
    "pl_total": "Patrimônio líquido",
    "pl_nao_controladores": "PL de não controladores",
    "acoes_circulacao": "Ações em circulação (mi)",
    "receita_brasil": "Receita no Brasil (%)",
}
NOMES_ITENS = {"ano": "Ano", "item": "Item", "valor_r_mi": "Valor (R$ mi)", "fonte": "Fonte"}
NOMES_PRECOS = {
    "data": "Data",
    "ggbr4_nominal": "GGBR4 nominal (R$)",
    "ggbr4_ajustado": "GGBR4 ajustada (R$)",
    "ibov": "Ibovespa (pontos)",
    "cdi_diario": "CDI (% ao dia)",
}
NOMES_MACRO = {
    "ano": "Ano",
    "pib_real_var": "PIB real (% a.a.)",
    "ipca_ano": "IPCA (% a.a.)",
    "cdi_ano": "CDI (% a.a.)",
    "selic_meta_fim": "Selic meta em dez (% a.a.)",
    "ptax_fim": "Dólar PTAX em dez (R$/US$)",
}
NOMES_EXPECTATIVAS = {
    "data_base": "Data-base",
    "data_pesquisa": "Pesquisa Focus usada",
    "data_publicacao": "Relatório Focus publicado em",
    "ano_t0": "Ano t (ano da pesquisa)",
}
NOMES_INDICADORES_FOCUS = {"pib": "PIB", "ipca": "IPCA", "selic": "Selic"}
NOMES_MERCADO = {
    "data_base": "Data-base",
    "ntnf": "NTN-F mais longa, véspera (% a.a.)",
    "vencimento_ntnf": "Vencimento da NTN-F usada",
    "spread_baa": "Spread Baa − Treasury 10 anos, mês anterior (%)",
    "embi": "EMBI Global Diversified Brasil, véspera (%)",
    "data_embi": "Data do EMBI usado",
    "embi_mais": "EMBI+ Brasil (Ipeadata), véspera (%)",
    "data_embi_mais": "Data do EMBI+ usado",
}
NOMES_EUA = {
    "ano": "Ano",
    "acoes_tr_real": "Ações EUA: índice de retorno total real em dez",
    "titulos_tr_real": "Títulos 10 anos EUA: índice de retorno total real em dez",
}


# ---------------------------------------------------------------- abas
def fundamentos(base):
    """Fundamentos anuais da Gerdau em R$ milhões, com a receita no Brasil (%) de cada exercício."""
    anual = base["Fundamentos_anuais"]
    anual = anual[anual["exercicio"].between(INICIO_HISTORICO, ULTIMO_EXERCICIO)]
    tabela = anual[["exercicio", "dt_receb_primeira"]].rename(columns={"dt_receb_primeira": "data_divulgacao"})
    for conta in CONTAS:
        tabela[conta] = anual[conta] / MIL_POR_MILHAO
    tabela["acoes_circulacao"] = anual["acoes_circulacao"] / ACOES_POR_MILHAO
    tabela["data_divulgacao"] = pd.to_datetime(tabela["data_divulgacao"]).dt.date
    receita_brasil = pd.read_csv(RECEITA_BRASIL).set_index("ano")["receita_brasil_pct"]
    tabela["receita_brasil"] = tabela["exercicio"].map(receita_brasil)
    return tabela


def itens_extraordinarios():
    """Ganhos (+) e perdas (−) que não se repetem, por exercício, digitados do release de resultados do 4º trimestre
    (publicado no dia da DFP) com a fonte de cada um."""
    itens = pd.read_csv(ITENS_EXTRAORDINARIOS)
    return itens[itens["ano"].between(INICIO_HISTORICO, ULTIMO_EXERCICIO)]


def precos_diarios(base):
    """Todo dia útil da série do CDI desde o início do histórico, com GGBR4 e Ibovespa nos pregões com preço.
    Nos dias úteis sem preço no Yahoo as células de preço ficam vazias; nada é preenchido."""
    precos = base["Precos_diarios"]
    precos = precos.loc[precos["pregao_b3"] == 1, ["data", "ggbr4_fech_nominal", "ggbr4_ajust", "ibov"]]
    cdi = base["Macro_diario"][["data", "cdi_ad"]].dropna()
    diario = precos.merge(cdi, on="data", how="outer").sort_values("data")
    diario = diario[diario["data"] >= f"{INICIO_HISTORICO}-01-01"].reset_index(drop=True)
    return diario.rename(
        columns={"ggbr4_fech_nominal": "ggbr4_nominal", "ggbr4_ajust": "ggbr4_ajustado", "cdi_ad": "cdi_diario"}
    )


def datas_base(fund, precos):
    """Data-base = 1º pregão (com GGBR4 e Ibovespa) estritamente depois da 1ª entrega da DFP na CVM."""
    com_preco = precos.dropna(subset=["ggbr4_nominal", "ibov"]).set_index("data")
    pregoes = com_preco.index
    linhas = []
    for exercicio in EXERCICIOS_BASE:
        ano = fund[fund["exercicio"] == exercicio].iloc[0]
        data_base = primeiro_pregao_apos(pregoes, ano["data_divulgacao"])
        preco = com_preco.loc[data_base, "ggbr4_nominal"]
        linhas.append(
            {
                "data_base": data_base.date(),
                "exercicio_disponivel": exercicio,
                "data_divulgacao_dfp": ano["data_divulgacao"],
                "ggbr4_preco": preco,
                "acoes_circulacao": ano["acoes_circulacao"],
                "valor_mercado": preco * ano["acoes_circulacao"],
                "divida_liquida": ano["divida_liquida"],
            }
        )
    return pd.DataFrame(linhas)


def macro_anual(base):
    """PIB, IPCA, CDI, Selic e câmbio por ano, no período do histórico."""
    anual = base["Macro_anual"]
    anual = anual[anual["ano"].between(INICIO_HISTORICO, ULTIMO_EXERCICIO)]
    return anual[list(NOMES_MACRO)]


def nome_coluna_focus(coluna):
    """pib_t1 vira "PIB ano t+1 (%)"; as demais colunas ficam como estão."""
    if "_t" not in coluna:
        return coluna
    indicador, anos = coluna.split("_t")
    return f"{NOMES_INDICADORES_FOCUS[indicador]} ano t+{anos} (%)"


def expectativas_focus(datas):
    """Pesquisa do último Relatório Focus publicado antes de cada data-base; t0 é o ano da pesquisa."""
    semanal = ler_tratado("focus_semanal.csv", parse_dates=["Data", "data_publicacao"])
    semanal["coluna"] = (
        "focus_"
        + semanal["Indicador"].map(FOCUS_INDICADORES)
        + "_t"
        + (semanal["DataReferencia"].astype(int) - semanal["Data"].dt.year).astype(str)
    )
    semanal = semanal[semanal["coluna"].str.startswith(FOCUS_NO_MODELO)]
    linhas = []
    for data_base in datas["data_base"]:
        publicadas = semanal[semanal["data_publicacao"] < pd.Timestamp(data_base)]
        # última estatística de cada indicador: numa semana, um indicador pode fechar num dia e outro no seguinte
        ultima = publicadas[publicadas["Data"] == publicadas.groupby("Indicador")["Data"].transform("max")]
        pesquisa = ultima["Data"].max()
        linha = {
            "data_base": data_base,
            "data_pesquisa": pesquisa.date(),
            "data_publicacao": ultima["data_publicacao"].max().date(),
            "ano_t0": pesquisa.year,
        }
        linha.update({coluna.replace("focus_", ""): valor for coluna, valor in ultima.set_index("coluna")["Mediana"].items()})
        linhas.append(linha)
    # O Focus não traz o PIB de t+4 nessas datas; a coluna vazia sai.
    tabela = pd.DataFrame(linhas)
    fixas = ["data_base", "data_pesquisa", "data_publicacao", "ano_t0"]
    horizontes = sorted(
        (coluna for coluna in tabela.columns if coluna not in fixas),
        key=lambda coluna: (FOCUS_NO_MODELO.index(f"focus_{coluna.rsplit('_t', 1)[0]}_t"), int(coluna.rsplit("_t", 1)[1])),
    )
    return tabela[[*fixas, *horizontes]].dropna(axis=1, how="all")


def mercado_nas_datas(datas):
    """Só o que era público antes de cada data-base:
    spread Baa menos Treasury de 10 anos, média do mês anterior (FRED);
    EMBI Global Diversified do Brasil do último dia útil antes da data (J.P. Morgan, pelo Banco Central da
    República Dominicana), e o EMBI+ do Ipeadata, que parou em 30/07/2024, só para comparação;
    NTN-F de vencimento mais longo ofertada no último dia útil antes da data, pela taxa de compra (Tesouro Direto)."""
    spread = ler_tratado("spread_baa_mensal.csv", parse_dates=["mes"]).set_index("mes")["spread_baa"]
    embi = ler_tratado("embi_gd_diario.csv", parse_dates=["data"]).set_index("data")["embi_pb"]
    embi_mais = ler_tratado("embi_diario.csv", parse_dates=["data"]).set_index("data")["embi_pb"]
    ntnf = ler_tratado("ntnf_diario.csv", parse_dates=["data", "vencimento"])
    linhas = []
    for data_base in datas["data_base"]:
        dia = pd.Timestamp(data_base)
        mes_anterior = (dia - pd.DateOffset(months=1)).to_period("M").to_timestamp()
        embi_antes = embi[embi.index < dia]
        embi_mais_antes = embi_mais[embi_mais.index < dia]
        vespera_ntnf = ntnf.loc[ntnf["data"] < dia, "data"].max()
        mais_longa = ntnf[ntnf["data"] == vespera_ntnf].iloc[-1]  # a tabela vem ordenada por vencimento
        linhas.append(
            {
                "data_base": data_base,
                "ntnf": mais_longa["taxa_compra"],
                "vencimento_ntnf": mais_longa["vencimento"].date(),
                "spread_baa": spread[spread.index <= mes_anterior].iloc[-1],
                "embi": embi_antes.iloc[-1] / 100,  # pontos-base para %
                "data_embi": embi_antes.index[-1].date(),
                "embi_mais": embi_mais_antes.iloc[-1] / 100,
                "data_embi_mais": embi_mais_antes.index[-1].date(),
            }
        )
    return pd.DataFrame(linhas)


def retornos_eua():
    """Retornos totais reais dos EUA em dezembro (Shiller), até o último exercício; o notebook corta cada data
    no ano anterior a ela."""
    dezembros = ler_tratado("retornos_eua_dezembro.csv")
    return dezembros[dezembros["ano"] <= ULTIMO_EXERCICIO]


def tarifas_e_aliquotas():
    """Alíquota de IR e CSLL e tarifa da B3, digitadas da lei e da tabela da B3 com a fonte de cada uma."""
    return pd.read_csv(TARIFAS_E_ALIQUOTAS).rename(
        columns={"parametro": "Parâmetro", "valor_pct": "Valor (%)", "fonte": "Fonte"}
    )

# ---------------------------------------------------------------- gravação
CABECALHO_FUNDO = PatternFill("solid", fgColor="DCE6F1")
CABECALHO_FONTE = Font(bold=True, color="1F3864")
CABECALHO_ALINHAMENTO = Alignment(wrap_text=True, horizontal="center", vertical="center")
CABECALHO_BORDA = Border(bottom=Side(style="thin", color="8EA9DB"))
CENTRO = Alignment(horizontal="center")
ALTURA_CABECALHO, LARGURA_COLUNA = 36, 15


def formato(coluna, serie):
    """Formato de exibição pela natureza da coluna."""
    if len(serie) and hasattr(serie.iloc[0], "year"):
        return "dd/mm/yyyy"
    if coluna.startswith("Ano") or coluna == "Último exercício publicado":
        return "0"
    if "(R$)" in coluna or "(R$/US$)" in coluna:
        return "#,##0.00"
    if "ao dia" in coluna:
        return "0.0000"
    if coluna == "Valor (%)":  # a tarifa da B3 tem três casas
        return "0.000"
    if "(%" in coluna:
        return "0.00"
    return "#,##0"  # R$ milhões, pontos do Ibovespa, milhões de ações


def gravar(abas):
    """Grava as abas com cabeçalho destacado e formato de número por coluna."""
    with pd.ExcelWriter(PLANILHA, engine="openpyxl") as planilha:
        for nome, tabela in abas.items():
            tabela.to_excel(planilha, sheet_name=nome, index=False)
            folha = planilha.sheets[nome]
            folha.row_dimensions[1].height = ALTURA_CABECALHO
            for posicao, coluna in enumerate(tabela.columns, 1):
                cabecalho = folha.cell(1, posicao)
                cabecalho.fill, cabecalho.font = CABECALHO_FUNDO, CABECALHO_FONTE
                cabecalho.alignment, cabecalho.border = CABECALHO_ALINHAMENTO, CABECALHO_BORDA
                folha.column_dimensions[cabecalho.column_letter].width = LARGURA_COLUNA
                numero = formato(coluna, tabela[coluna])
                for (celula,) in folha.iter_rows(min_row=2, min_col=posicao, max_col=posicao):
                    celula.number_format = numero
                    celula.alignment = CENTRO


def main():
    base = pd.read_excel(PLANILHA_COMPLETA, sheet_name=None)
    fund = fundamentos(base)
    precos = precos_diarios(base)
    datas = datas_base(fund, precos)
    precos["data"] = precos["data"].dt.date
    expectativas = expectativas_focus(datas).rename(columns=NOMES_EXPECTATIVAS).rename(columns=nome_coluna_focus)
    abas = {
        "Datas-base": datas.rename(columns=NOMES_DATAS),
        "Fundamentos": fund.rename(columns=NOMES_FUNDAMENTOS),
        "Itens extraordinários": itens_extraordinarios().rename(columns=NOMES_ITENS),
        "Preços diários": precos.rename(columns=NOMES_PRECOS),
        "Macro anual": macro_anual(base).rename(columns=NOMES_MACRO),
        "Expectativas Focus": expectativas,
        "Mercado nas datas": mercado_nas_datas(datas).rename(columns=NOMES_MERCADO),
        "Retornos EUA (anual)": retornos_eua().rename(columns=NOMES_EUA),
        "Tarifas e alíquotas": tarifas_e_aliquotas(),
    }
    gravar(abas)
    for nome, tabela in abas.items():
        print(f"{nome:22s} {tabela.shape}")
    print(f"\nGravado: {PLANILHA} ({os.path.getsize(PLANILHA) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()

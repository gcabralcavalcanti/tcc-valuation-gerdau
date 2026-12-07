"""
Caminhos, identificadores, endereços das fontes e funções usados por todos os scripts de coleta.

Os downloads são idempotentes: arquivo já baixado não é baixado de novo, salvo com a opção --forcar.
Cada download fica registrado (fonte, URL, data e hora) em "Downloads originais (raw)/_proveniencia.csv".
"""

import csv
import datetime as dt
import io
import os
import sys
import time

import pandas as pd
import requests

# ---------------------------------------------------------------- pastas e arquivos
# A raiz do projeto fica duas pastas acima desta (5. Código/01_coleta/).
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PASTA_DADOS = os.path.join(RAIZ, "4. Dados Gerdau")
PASTA_RAW = os.path.join(PASTA_DADOS, "Downloads originais (raw)")
PASTA_TRATADOS = os.path.join(PASTA_DADOS, "Tabelas intermediárias (CSV)")
PASTA_ENTRADAS_MANUAIS = os.path.join(PASTA_DADOS, "Entradas manuais")
ITENS_EXTRAORDINARIOS = os.path.join(PASTA_ENTRADAS_MANUAIS, "itens_extraordinarios.csv")
RECEITA_BRASIL = os.path.join(PASTA_ENTRADAS_MANUAIS, "receita_brasil.csv")
TARIFAS_E_ALIQUOTAS = os.path.join(PASTA_ENTRADAS_MANUAIS, "tarifas_e_aliquotas.csv")
PLANILHA = os.path.join(PASTA_DADOS, "Database Valuation Gerdau.xlsx")  # a que vai para o GitHub
PLANILHA_COMPLETA = os.path.join(PASTA_TRATADOS, "Base completa (arquivo).xlsx")  # tudo o que foi coletado
LOG_PROVENIENCIA = os.path.join(PASTA_RAW, "_proveniencia.csv")

FORCAR = "--forcar" in sys.argv  # baixa de novo os arquivos que já existem

# ---------------------------------------------------------------- empresa e períodos
# Avalia-se a Gerdau S.A.; a holding Metalúrgica Gerdau fica de fora.
GERDAU_CD_CVM = 3980
GERDAU_CNPJ = "33.611.500/0001-19"
METALURGICA_GERDAU_CD_CVM = 2879

PRIMEIRO_ANO_DFP = 2010  # a DFP de 2010 traz 2009 como comparativo
PRIMEIRO_ANO_ITR = 2011  # os ITRs de 2011 trazem os trimestres de 2010 como comparativo
ANO_INICIO_MACRO = 2000
EXERCICIOS_BASE = [2020, 2021, 2022, 2023, 2024]  # uma data-base logo após a DFP de cada exercício

# Coluna ORDEM_EXERC da CVM: o período do próprio documento e o comparativo do período anterior
ULTIMO, PENULTIMO = "ÚLTIMO", "PENÚLTIMO"

# Variáveis de fluxo (DRE e DFC) do painel de fundamentos; as demais são saldos de balanço ou ações.
FLUXOS = [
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
    "capex_imobilizado",
    "capex_intangivel",
    "capex",
    "dividendos_jcp_pagos_dfc",
]

# ---------------------------------------------------------------- endereços das fontes
URL_CVM = "https://dados.cvm.gov.br/dados/CIA_ABERTA"
URL_CVM_DOC = f"{URL_CVM}/DOC/"
URL_CVM_FRE = f"{URL_CVM_DOC}FRE/DADOS/"
URL_CVM_CADASTRO = f"{URL_CVM}/CAD/DADOS/cad_cia_aberta.csv"
URL_FOCUS = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoAnuais"

# Indicadores do Focus (nome na API: apelido nas colunas) e quantos anos à frente da pesquisa se guardam
FOCUS_INDICADORES = {"PIB Total": "pib", "IPCA": "ipca", "Câmbio": "cambio", "Selic": "selic"}
FOCUS_ANOS_A_FRENTE = 4

HEADERS = {"User-Agent": "Mozilla/5.0 (TCC IE-UFRJ - coleta de dados academica)"}


def url_sgs(codigo):
    """Endereço de uma série do SGS do Banco Central (sem o intervalo de datas)."""
    return f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json"


def url_fred(serie):
    """Endereço do CSV de uma série do FRED (não pede chave de API)."""
    return f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={serie}"


# ---------------------------------------------------------------- pastas e leitura
def pasta_raw(fonte):
    """Cria, se preciso, e devolve a pasta de downloads da fonte."""
    pasta = os.path.join(PASTA_RAW, fonte)
    os.makedirs(pasta, exist_ok=True)
    return pasta


def caminho_tratado(nome):
    """Caminho de uma tabela intermediária (a pasta é criada se preciso)."""
    os.makedirs(PASTA_TRATADOS, exist_ok=True)
    return os.path.join(PASTA_TRATADOS, nome)


def ler_tratado(nome, **opcoes):
    """Lê uma tabela intermediária gravada por outro script."""
    return pd.read_csv(caminho_tratado(nome), **opcoes)


def ler_csv_do_zip(arquivo_zip, nome):
    """Lê um CSV da CVM (latin-1, separado por ponto e vírgula) de dentro do zip, sem extrair."""
    with arquivo_zip.open(nome) as conteudo:
        return pd.read_csv(io.TextIOWrapper(conteudo, encoding="latin-1"), sep=";", dtype=str)


def primeiro_pregao_apos(pregoes, data):
    """Primeiro pregão estritamente depois de `data` (DatetimeIndex ordenado); None se não houver.
    A informação entregue num dia só chega ao preço no pregão seguinte."""
    posicao = pregoes.searchsorted(pd.Timestamp(data), side="right")
    return pregoes[posicao] if posicao < len(pregoes) else None


# ---------------------------------------------------------------- downloads e proveniência
def registrar(fonte, url, arquivo, obs=""):
    """Registra o arquivo no log de proveniência, trocando o registro anterior do mesmo arquivo."""
    os.makedirs(PASTA_RAW, exist_ok=True)
    linhas = []
    if os.path.exists(LOG_PROVENIENCIA):
        with open(LOG_PROVENIENCIA, encoding="utf-8", newline="") as log:
            linhas = list(csv.DictReader(log))
    relativo = os.path.relpath(arquivo, PASTA_DADOS).replace("\\", "/")
    linhas = [linha for linha in linhas if linha["arquivo"] != relativo]
    coleta = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linhas.append({"fonte": fonte, "url": url, "arquivo": relativo, "data_coleta": coleta, "obs": obs})
    with open(LOG_PROVENIENCIA, "w", encoding="utf-8", newline="") as log:
        escritor = csv.DictWriter(log, fieldnames=["fonte", "url", "arquivo", "data_coleta", "obs"])
        escritor.writeheader()
        escritor.writerows(linhas)


def baixar(url, destino, fonte, forcar=FORCAR, tentativas=4, timeout=180, obs=""):
    """Baixa `url` em `destino`, se ainda não existir. Devolve True se o arquivo existe ao final;
    False em caso de 404 (por exemplo, ano ainda não publicado) ou de falha em todas as tentativas."""
    if os.path.exists(destino) and os.path.getsize(destino) > 0 and not forcar:
        return True
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    for tentativa in range(1, tentativas + 1):
        try:
            resposta = requests.get(url, headers=HEADERS, timeout=timeout, stream=True)
            if resposta.status_code == 404:
                print(f"  404 (não existe): {url}")
                return False
            resposta.raise_for_status()
            parcial = destino + ".part"
            with open(parcial, "wb") as saida:
                for bloco in resposta.iter_content(1 << 20):
                    saida.write(bloco)
            os.replace(parcial, destino)
            registrar(fonte, url, destino, obs)
            print(f"  ok: {os.path.basename(destino)} ({os.path.getsize(destino) / 1e6:.1f} MB)")
            return True
        except (requests.RequestException, OSError) as erro:
            print(f"  falha ({tentativa}/{tentativas}) {url}: {erro}")
            time.sleep(3 * tentativa)
    return False


def get_json(url, tentativas=4, timeout=120):
    """GET que devolve o JSON da resposta, com novas tentativas; erro se todas falharem."""
    for tentativa in range(1, tentativas + 1):
        try:
            resposta = requests.get(url, headers=HEADERS, timeout=timeout)
            resposta.raise_for_status()
            return resposta.json()
        except (requests.RequestException, ValueError) as erro:
            print(f"  falha ({tentativa}/{tentativas}) {url}: {erro}")
            time.sleep(3 * tentativa)
    raise RuntimeError(f"Não foi possível obter {url}")

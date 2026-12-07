# Coleta de dados — TCC Valuation Gerdau S.A. (GGBR4)

Scripts Python que baixam os dados brutos e montam `4. Dados Gerdau/Database Valuation Gerdau.xlsx`.
Podem ser rodados de novo sem efeito colateral: arquivo já baixado não é baixado outra vez (use `--forcar` para atualizar).

## Requisitos

Python 3.11+ e os pacotes de `requirements.txt`, nas versões com que a planilha foi gerada (dados baixados até 08/10/2026; rodar de novo hoje traz dados mais novos) (pandas, numpy,
openpyxl, requests, yfinance e xlrd, que lê o `.xls` do Shiller no 04b):

```bash
pip install -r requirements.txt
```

## Como rodar

Na pasta `5. Código/01_coleta/`:

```bash
python 00_rodar_tudo.py            # tudo, na ordem (≈1 min se os zips da CVM já estiverem baixados)
python 00_rodar_tudo.py --forcar   # baixa tudo de novo (os zips da CVM somam ~700 MB)
```

Ou etapa por etapa, nesta ordem (o 01b lê os CNPJs que o 01 grava):

| Ordem | Script | O que faz | Saída |
|---|---|---|---|
| 01 | `01_cvm_dfp_itr.py` | Cadastro CVM (acha CSN e Usiminas pelo nome), zips da DFP (2010 ao ano passado) e do ITR (2011 ao ano corrente). Extrai BPA/BPP/DRE/DFC consolidados, composição do capital e as datas de entrega (`DT_RECEB`) de Gerdau, CSN e Usiminas | `Downloads originais (raw)/cvm/`, `Tabelas intermediárias (CSV)/cvm_*` |
| 01b | `01b_cvm_fre_acoes.py` | Formulário de Referência de 2010 ao ano corrente: capital social e ações em tesouraria (a composição do capital da DFP/ITR só existe a partir de 2020). Depende do 01 | `Downloads originais (raw)/cvm/fre/`, `Tabelas intermediárias (CSV)/cvm_fre_*` |
| 02 | `02_precos_yfinance.py` | Preços diários 2005–hoje (GGBR4, GGBR3, ^BVSP, CSNA3, USIM5), proventos e desdobramentos | `Downloads originais (raw)/yfinance/` |
| 03 | `03_bcb_sgs_focus.py` | BCB-SGS (CDI 12, Selic 11, meta Selic 432, PTAX 1, IPCA 433, IBC-Br 24363, PIB 7326) em blocos de 5 anos; Focus anual (PIB, IPCA, Câmbio, Selic) | `Downloads originais (raw)/bcb/`, `Tabelas intermediárias (CSV)/focus_mensal.csv` e `focus_semanal.csv` |
| 04 | `04_fred_setor.py` | FRED: PPIs do aço (WPU101, WPU1017, WPU101704, WPU101703, …), sucata, minério de ferro | `Downloads originais (raw)/fred/` |
| 04b | `04b_mercado_custo_capital.py` | FRED (Baa e Treasury de 10 anos), Banco Central da República Dominicana (EMBI Global Diversified do Brasil, J.P. Morgan), Ipeadata (EMBI+ Brasil, até 30/07/2024, para comparação), Tesouro Direto (NTN-F) e Shiller (retornos totais reais dos EUA desde 1871): taxa livre, custo da dívida e prêmio de risco | `Downloads originais (raw)/fred/`, `bancentral_do/`, `ipeadata/`, `tesouro/`, `shiller/`; `Tabelas intermediárias (CSV)/spread_baa_mensal.csv`, `embi_gd_diario.csv`, `embi_diario.csv`, `ntnf_diario.csv`, `retornos_eua_dezembro.csv` |
| 05 | `05_fundamentos_cvm.py` | Mapeia as contas CVM em variáveis do modelo; painel anual (2009–2025) e trimestral (2010T1–último ITR, com LTM); ações em circulação; validação | `Tabelas intermediárias (CSV)/fundamentos_*.csv`, `Tabelas intermediárias (CSV)/validacao_anual.txt` |
| 06 | `06_montar_planilha.py` | Monta a base completa (trimestral, pares, setor) | `Tabelas intermediárias (CSV)/Base completa (arquivo).xlsx` |
| 07 | `07_planilha_enxuta.py` | Monta a planilha do modelo (5 datas-base, 9 abas), com os dados digitados de `Entradas manuais/` | `Database Valuation Gerdau.xlsx` |

`_comum.py` tem os caminhos, os identificadores da Gerdau, os endereços das fontes, a função de download e o registro
de proveniência.

## Organização

- Os arquivos baixados ficam em `4. Dados Gerdau/Downloads originais (raw)/<fonte>/`, separados dos scripts.
- Cada download é registrado em `Downloads originais (raw)/_proveniencia.csv` (fonte, URL, arquivo, data/hora da coleta).
- `Tabelas intermediárias (CSV)/` guarda os extratos filtrados e painéis intermediários (CSV) que alimentam a planilha.
- `Entradas manuais/` guarda os números que não têm fonte em dados abertos e foram digitados à mão, cada linha
  com a sua fonte: `itens_extraordinarios.csv` (ganhos e perdas não recorrentes do resultado operacional, do release de
  resultados do 4º trimestre, publicado no dia da DFP), `receita_brasil.csv` (parcela da receita obtida no Brasil, pela
  nota de informações por área geográfica da DFP) e `tarifas_e_aliquotas.csv` (alíquota nominal de IR e CSLL, pela lei,
  e tarifa da B3 por operação, pela tabela da B3).

## Entidade

Gerdau S.A., **CVM 3980**, CNPJ 33.611.500/0001-19 (o script confere o CNPJ). Nunca a Metalúrgica Gerdau (CVM 2879).
Pares, localizados no cadastro: CSN = CVM 4030 (33.042.730/0001-04); Usiminas = CVM 14320 (60.894.730/0001-05).

## GitHub

O repositório tem só `5. Código/` e a planilha. Os downloads originais ficam fora (os zips da CVM têm ~700 MB) e podem
ser baixados de novo com `00_rodar_tudo.py`.

## Uso no Colab

```python
import pandas as pd

URL = (
    "https://raw.githubusercontent.com/gcabralcavalcanti/tcc-valuation-gerdau/main/"
    "4.%20Dados%20Gerdau/Database%20Valuation%20Gerdau.xlsx"
)
datas = pd.read_excel(URL, sheet_name="Datas-base")
fund = pd.read_excel(URL, sheet_name="Fundamentos")
```

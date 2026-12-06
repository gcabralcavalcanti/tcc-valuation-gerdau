"""
00. Roda a coleta e a montagem da planilha, na ordem certa.

Uso: python 00_rodar_tudo.py [--forcar]   (--forcar baixa de novo os arquivos que já existem)
"""

import os
import subprocess
import sys

PASTA = os.path.dirname(os.path.abspath(__file__))
ETAPAS = [
    "01_cvm_dfp_itr.py",
    "01b_cvm_fre_acoes.py",
    "02_precos_yfinance.py",
    "03_bcb_sgs_focus.py",
    "04_fred_setor.py",
    "04b_mercado_custo_capital.py",
    "05_fundamentos_cvm.py",
    "06_montar_planilha.py",
    "07_planilha_enxuta.py",
]


def main():
    opcoes = [argumento for argumento in sys.argv[1:] if argumento == "--forcar"]
    for etapa in ETAPAS:
        print(f"\n===== {etapa} =====", flush=True)
        resultado = subprocess.run([sys.executable, os.path.join(PASTA, etapa), *opcoes], cwd=PASTA)
        if resultado.returncode != 0:
            sys.exit(f"Falhou: {etapa}")
    print("\nConcluído.")


if __name__ == "__main__":
    main()

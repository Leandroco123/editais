"""Baixa a CAPAG mais recente do Tesouro Nacional e grava capag.csv.

O Tesouro publica novas posições algumas vezes por ano. Para atualizar:
    pip install openpyxl
    python3 atualizar_capag.py     # depois rode editais_pncp.py e publique
Fonte: tesourotransparente.gov.br (capag-municipios e capag-estados).
"""
import csv
import io
import json
import re
import urllib.request
from datetime import date
from pathlib import Path

import openpyxl

API = "https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show?id="
SAIDA = Path(__file__).resolve().parent / "capag.csv"  # ente;nota;posicao (ente = código IBGE ou UF)
NOTAS = {"A+", "A", "B+", "B", "C", "D", "n.d.", "n.e."}


def baixar(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=180) as r:
        return r.read()


def recursos(pacote: str, formato: str) -> list:
    res = json.loads(baixar(API + pacote))["result"]["resources"]
    return [r for r in res if r["format"].upper() == formato]


def municipios() -> list:
    def posicao(r):
        m = re.search(r"(\d{2})/(\d{2})/(\d{4})", r["name"])
        return date(int(m[3]), int(m[2]), int(m[1])) if m else date.min
    rec = max(recursos("capag-municipios", "XLSX"), key=posicao)
    aba = openpyxl.load_workbook(io.BytesIO(baixar(rec["url"])), read_only=True, data_only=True).worksheets[0]
    linhas, col = [], None
    for r in aba.iter_rows(values_only=True):
        if col is None:
            if "CAPAG" in r and "Código Município Completo" in r:
                col = r.index("Código Município Completo"), r.index("CAPAG")
        elif str(r[col[0]] or "").isdigit() and r[col[1]] in NOTAS:
            linhas.append([r[col[0]], r[col[1]], posicao(rec).strftime("%d/%m/%Y")])
    return linhas


def estados() -> list:
    def ano(r):
        m = re.search(r"20\d{2}", r["name"])
        return int(m[0]) if m else 0
    rec = max(recursos("capag-estados", "CSV"), key=lambda r: (ano(r), r["created"]))
    dados = csv.DictReader(io.StringIO(baixar(rec["url"]).decode("utf-8-sig")), delimiter=";")
    return [[r["UF"], r["Classificação da CAPAG"], ano(rec)] for r in dados if r["Classificação da CAPAG"] in NOTAS]


if __name__ == "__main__":
    mun, est = municipios(), estados()
    if len(mun) < 5400 or len(est) != 27:
        raise SystemExit(f"Base incompleta ({len(mun)} municípios, {len(est)} estados). capag.csv não foi alterado.")
    with open(SAIDA, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["ente", "nota", "posicao"])
        w.writerows(sorted(est) + sorted(mun))
    print(f"{len(mun)} municípios (posição {mun[0][2]}) e {len(est)} estados ({est[0][2]}) em {SAIDA.name}")

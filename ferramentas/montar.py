#!/usr/bin/env python3
"""Monta o Pokémon HeartGold em português a partir da SUA cópia do jogo.

    python3 ferramentas/montar.py "Pokemon - HeartGold Version (USA).nds"

1. confere se o arquivo é a versão americana original;
2. baixa os textos em português do projeto HGSS Remix, na versão testada;
3. confere cada frase com a original e grava a tradução no banco de textos;
4. salva o resultado em build/.
"""
import hashlib
import re
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from textos import (BQ, CH, PARTES, abre, arq, banco, banco_monta, catalogo,
                    narc, narc_monta, numero, render)

RAIZ = Path(__file__).resolve().parent.parent
BASE_URL = 'https://github.com/carlosmozart/hgss-remix-3ds.git'
BASE_COMMIT = '74f39b28ddc2225a705f8afdf9dee86975b579bd'
PASTA_TEXTOS = 'tools/locales/pt_br/msg'
SHA1_ORIGINAL = '4fcded0e2713dc03929845de631d0932ea2b5a37'
MD5_FINAL = 'd21284d9dab7cd2f90b5173beaa30106'
NARC_TEXTOS = 'a/0/2/7'
BANCO_USOU, BANCO_GOLPES = 3, 750


def baixa():
    base = RAIZ / 'build' / 'base'
    if not (base / PASTA_TEXTOS).exists():
        def git(*a):
            subprocess.run(['git', '-C', str(base), *a], check=True)
        base.mkdir(parents=True, exist_ok=True)
        git('init', '-q')
        git('fetch', '-q', '--depth', '1', BASE_URL, BASE_COMMIT)
        # só os textos são extraídos; nenhum programa do projeto é executado
        git('checkout', '-q', 'FETCH_HEAD', '--', PASTA_TEXTOS)
    return base / PASTA_TEXTOS


def codifica(pt, ingles, comandos, onde):
    nomes = re.findall(r'\{[^{}]*\}', ingles)
    tabela = {}
    for nome, comando in zip(nomes, comandos):
        tabela.setdefault(nome, comando)
    if sorted(re.findall(r'\{[^{}]*\}', pt)) != sorted(nomes):
        sys.exit(f'Comandos diferentes no texto {onde}: {pt!r}')
    saida = []
    for s in PARTES.findall(pt):
        if s[0] == '{':
            saida += tabela[s]
        else:
            saida.append(BQ[s] if s in BQ else CH[s])
    return saida + [0xFFFF]


def crc16(dados):
    c = 0xFFFF
    for x in dados:
        c ^= x
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return c


def traducoes(pasta, k):
    """Textos em português do banco k: {posição: [conferência, comentário, texto]}"""
    if k == BANCO_USOU:  # "Fulano usou Golpe!" é montado a partir dos nomes dos golpes
        golpes = catalogo(pasta / f'{BANCO_GOLPES:04d}.txt')[1]
        proprios = catalogo(pasta / f'{BANCO_USOU:04d}.txt')[1]
        frases = [f'{{STRVAR_1 1, 0, 0}}{quem} usou\\n%s!' for quem in ('', ' selvagem', ' inimigo')]
        return {3 * i + j: [None, '', f % (proprios[i][2] if i in proprios else g[2])]
                for i, g in golpes.items() for j, f in enumerate(frases)}
    arquivo = pasta / f'{k:04d}.txt'
    return catalogo(arquivo)[1] if arquivo.exists() else {}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    rom = bytearray(Path(sys.argv[1]).read_bytes())
    if hashlib.sha1(rom).hexdigest() != SHA1_ORIGINAL:
        sys.exit('Esta não é a versão americana original (IPKE) de 134.217.728 bytes.')
    pasta = baixa()
    original = arq(rom, NARC_TEXTOS)
    bancos = narc(original)
    gravados = recusados = 0
    for k, dados in enumerate(bancos):
        novos = traducoes(pasta, k)
        if not novos:
            continue
        chave, textos = banco(dados)
        for i, (conferencia, _, pt) in novos.items():
            ingles, comandos = render(abre(textos[i]))
            if conferencia and hashlib.sha1(ingles.encode()).hexdigest()[:10] != conferencia:
                recusados += 1
                continue
            textos[i] = codifica(pt, ingles, comandos, (k, i))
            gravados += 1
        bancos[k] = banco_monta(chave, textos)
    print(f'{gravados} textos gravados, {recusados} recusados na conferência')

    # o banco maior vai para o espaço vazio no fim do cartucho
    novo = narc_monta(original, bancos)
    inicio = (struct.unpack_from('<I', rom, 0x80)[0] + 0x3FF) & ~0x1FF
    fim = inicio + len(novo)
    if fim > len(rom) or set(rom[inicio:]) > {0xFF}:
        sys.exit('Não há espaço livre no fim do arquivo.')
    rom[inicio:fim] = novo
    entrada = struct.unpack_from('<I', rom, 0x48)[0] + 8 * numero(rom, NARC_TEXTOS)
    struct.pack_into('<II', rom, entrada, inicio, fim)
    struct.pack_into('<I', rom, 0x80, fim)
    struct.pack_into('<H', rom, 0x15E, crc16(rom[:0x15E]))

    destino = RAIZ / 'build' / 'Pokemon - HeartGold Version (PT-BR).nds'
    destino.write_bytes(rom)
    md5 = hashlib.md5(rom).hexdigest()
    print(destino, md5, 'confere' if md5 == MD5_FINAL else 'DIFERENTE do esperado', sep='\n')


if __name__ == '__main__':
    main()

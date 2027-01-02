# Pokémon HeartGold em português

Coloca em português do Brasil os textos de *Pokémon HeartGold* (Nintendo DS, versão
americana): história, menus, golpes, itens e Pokédex.

![Telas do jogo em português](docs/img/telas-do-jogo.png)

## Em que este projeto se baseia

A tradução dos textos **não é nossa**. Ela é o trabalho do projeto **HGSS Remix**, de
**Carlos Mozart**, feito para o Nintendo 3DS:

> **[carlosmozart/hgss-remix-3ds](https://github.com/carlosmozart/hgss-remix-3ds)** (GPL-3.0)

| O quê | Autoria |
|---|---|
| Tradução dos textos | HGSS Remix, de Carlos Mozart |
| Ferramenta que leva os textos para o jogo de Nintendo DS | este projeto |

Os textos **não foram copiados para cá**: o script os baixa do repositório original, na
versão testada. Nenhum programa daquele projeto é executado.

## Antes e depois

![Antes e depois](docs/img/antes-depois.png)

## Como montar

É preciso ter a sua própria cópia do jogo. **Este repositório não contém o jogo** e não
ajuda a obtê-lo.

| Arquivo compatível | |
|---|---|
| Versão | americana (IPKE), formato `.nds`, 134.217.728 bytes |
| MD5 | `258cea3a62ac0d6eb04b5a0fd764d788` |

Requisitos: Python 3.11 ou mais recente e Git.

```sh
python3 ferramentas/montar.py "Pokemon - HeartGold Version (USA).nds"
```

O resultado fica em `build/`, com MD5 `d21284d9dab7cd2f90b5173beaa30106`.

## Como funciona

- São gravados 30.190 textos. Os que têm código de conferência só entram se a frase original
  for exatamente a mesma na sua cópia do jogo.
- Os comandos dentro das frases (nomes, números, cores, pausas) são preservados.
- O novo banco de textos vai para o espaço vazio no fim do cartucho; o resto não muda de lugar.

## Mod opcional

`mod/mod.py` altera as regras do jogo já traduzido:

- 30% mais experiência, inteira para cada Pokémon da equipe;
- evoluções por troca também acontecem por nível;
- captura e pesca mais fáceis;
- TMs não se gastam, e HMs podem ser esquecidos e usados no mapa sem que o Pokémon os aprenda;
- Pokémon selvagens, treinadores e líderes acompanham o nível da equipe;
- R abre o mapa, e L usa o segundo item registrado;
- no Pokéathlon, quatro vezes mais pontos para quem fica em primeiro e nenhum para os outros; todos os prêmios, e mais as vitaminas, à venda todos os dias, sem limite e com escolha da quantidade;
- treino sem teto: batalhas e vitaminas levam cada atributo até o máximo que a espécie e a natureza permitem, e cada vitamina vale por cinco.

Requisitos: Python 3, `gcc` e os pacotes `ndspy` e `keystone-engine`.

```sh
python3 mod/mod.py "build/Pokemon - HeartGold Version (PT-BR).nds" "Pokemon - HeartGold Mod (PT-BR).nds"
```

O piloto automático do Pokéathlon e o mapa sempre visível fazem parte do
[Fliperama](https://github.com/orpinelli/fliperama), não do jogo.

## Situação

Testado no DeSmuME do título até a casa do jogador, com menu e bolsa, sem travamentos.
**Ainda não foi testado até o fim**, nem em batalhas.

Continuam em inglês: o logotipo, nomes próprios e as palavras desenhadas em imagens, como o
teclado de escolher o nome e "HP".

## Contribuições

O repositório é público para leitura. Sugestões podem ser enviadas por *pull request*, a
partir de um *fork*; só entram no projeto depois de aprovadas pelo dono do repositório.

## Avisos

Projeto de fã, gratuito e sem fins lucrativos, sem ligação com Nintendo, Game Freak, Creatures
ou The Pokémon Company, donas da marca *Pokémon*. As capturas servem apenas para mostrar o que
foi alterado.

Código feito com a ajuda do Claude, da Anthropic.

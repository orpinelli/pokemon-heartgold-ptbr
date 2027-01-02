#!/usr/bin/env python3
"""Aplica o mod ao Pokémon HeartGold (USA) já traduzido.  uso: mod.py entrada.nds saida.nds"""
import struct, sys
import ndspy.rom, ndspy.narc, ndspy.code
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
EXP, CAPTURA, PESCA = (15, 70), (6, 50), 171   # x1,3 (sobre a divisão por 7), x1,2 (sobre 10), x2/3 no sorteio
MAIS = 102  # captura: +40 pontos percentuais (102 de 255) na chance final
ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
def asm(t, a):
    o = bytes(ks.asm(t, a)[0])  # o processador do DS só conhece as instruções curtas
    assert all(h < 0xE800 and h & 0xFF00 != 0xBF00 for h, in struct.iter_unpack('<H', o)), (t, o.hex()); return o

def bl(de, para):
    o = para - (de + 4); assert -0x400000 <= o < 0x400000 and not o & 1
    return struct.pack('<HH', 0xF000 | (o >> 12 & 0x7FF), 0xF800 | (o >> 1 & 0x7FF))
def blx(de, para):  # destino em ARM
    o = para - ((de + 4) & ~3); assert -0x400000 <= o < 0x400000 and not o & 3
    return struct.pack('<HH', 0xF000 | (o >> 12 & 0x7FF), 0xE800 | (o >> 1 & 0x7FE))

r = ndspy.rom.NintendoDSRom.fromFile(sys.argv[1])
assert r.idCode == b'IPKE'
a9, ov = r.loadArm9(), r.loadArm9Overlays([1, 2, 3, 8, 12, 31, 96])
princ, itcm = a9.sections[0], a9.sections[1]
assert itcm.ramAddress == 0x1FF8000 and len(itcm.data) == 0x620
SDIV, UDIV = 0x20F2998, 0x20F2BA4
NIVEL_MON = 161  # MON_DATA_LEVEL
GSYS_NOVAS = 0x21D110C + 0x3C
# as rotinas novas ficam no fim da memória rápida (ITCM), que o jogo não usa
buf = bytearray(itcm.data); fim = {}
CONDS = {'beq': 0xD000, 'bne': 0xD100, 'bhs': 0xD200, 'blo': 0xD300, 'bhi': 0xD800, 'bls': 0xD900, 'bge': 0xDA00, 'blt': 0xDB00}
def monta(ini, partes):
    """partes: texto asm ou ('bl',destino) ('blx',endereço) (':',rótulo) ('lit',(reg,rótulo)) ('w',(rótulo,valor)) (desvio,rótulo)"""
    rot = {}
    for passo in (0, 1):
        o = bytearray()
        for p in partes:
            a = ini + len(o)
            if not isinstance(p, tuple): o += asm(p, a); continue
            k, v = p
            if k == ':': rot[v] = a
            elif k == 'bl': o += bl(a, v if isinstance(v, int) else fim[v] if v in fim else rot.get(v, a))
            elif k == 'blx': o += blx(a, v)
            elif k == 'lit':
                rn, l = v; d = rot.get(l, (a + 4) & ~3) - ((a + 4) & ~3); assert 0 <= d < 1024 and d % 4 == 0
                o += struct.pack('<H', 0x4800 | rn << 8 | d >> 2)
            elif k == 'w':
                if a % 4: o += b'\xc0\x46'; a += 2
                rot[v[0]] = a; o += struct.pack('<I', v[1])
            else:
                d = rot.get(v, a + 4) - (a + 4)
                o += struct.pack('<H', (0xE000 | d >> 1 & 0x7FF) if k == 'b' else CONDS[k] | d >> 1 & 0xFF)
    return o
def poe(nome, partes):
    while len(buf) % 4: buf.append(0)
    fim[nome] = 0x1FF8000 + len(buf); buf.extend(monta(fim[nome], partes))
poe('exp', [f'movs r1,#{EXP[0]}; muls r0,r1; movs r1,#{EXP[1]}', ('lit', (3, 'd')), 'bx r3', ('w', ('d', SDIV))])
poe('captura', [f'movs r1,#{CAPTURA[0]}; muls r0,r1; movs r1,#{CAPTURA[1]}', ('lit', (3, 'd')), 'bx r3', ('w', ('d', UDIV))])
poe('pesca', ['push {r3,lr}', ('blx', SDIV), f'lsls r1,r1,#1; movs r2,#{PESCA}; muls r1,r2; lsrs r1,r1,#9; pop {{r3,pc}}'])
# r0 = golpe, r1 = argumentos do menu; "sim" faz o jogo não gastar o item
poe('tm', ['ldrh r2,[r1,#0x28]; movs r3,#0xA4; lsls r3,r3,#1; subs r2,r2,r3; cmp r2,#91', ('bhi', 'nao'), 'movs r0,#1; bx lr',
           (':', 'nao'), ('lit', (3, 'd')), 'bx r3', ('w', ('d', 0x2078024 | 1))])
poe('abremapa', ['movs r1,#1', ('lit', (3, 'd')), 'bx r3', ('w', ('d', 0x203EAB0 | 1))])
poe('campo', ['push {r4,r5,r6,lr}; movs r4,r0; movs r5,r1', ('bl', 0x21E6AF4), 'cmp r0,#0', ('bne', 'sai'),
    # parado ou no fim do passo, e R recém-apertado
    'ldrh r1,[r4]; movs r2,#1; lsls r2,r2,#8; tst r1,r2', ('beq', 'zero'),
    ('lit', (1, 'g')), 'ldr r1,[r1]; tst r1,r2', ('beq', 'zero'),
    'movs r0,r5; movs r1,#3', ('bl', 0x203C3CC), 'cmp r0,#0', ('beq', 'zero'),       # tem o Pokégear
    'movs r0,r5', ('bl', 0x2067584), 'cmp r0,#0', ('bne', 'zero'),                    # Battle Tower
    'ldr r0,[r5,#0xc]', ('bl', 0x20503D0), 'movs r6,r0', ('bl', 0x20668A0), 'cmp r0,#0', ('bne', 'zero'),  # Pal Park
    'movs r0,r6', ('bl', 0x2066870), 'cmp r0,#0', ('bne', 'zero'),                    # concurso de insetos
    'movs r0,r5', ('bl', 0x21F6B10), 'cmp r0,#1', ('bne', 'zero'),
    'movs r0,#0xb; movs r1,#0x28', ('bl', 0x201AA8C), 'movs r4,r0; movs r1,#0; movs r2,#0x28', ('blx', 0x20E5B44),
    'str r5,[r4]; movs r0,r4', ('lit', (1, 'm')), 'movs r2,#0', ('bl', 0x20658B8), 'movs r0,#2', ('b', 'sai'),
    (':', 'zero'), 'movs r0,#0', (':', 'sai'), 'pop {r4,r5,r6,pc}',
    ('w', ('g', GSYS_NOVAS)), ('w', ('m', fim['abremapa'] | 1))])
# A primeira versão desta rotina; fica aqui só para as outras não mudarem de lugar (os saves
# instantâneos guardam a memória do jogo).
poe('nivel', ['push {r0,r1,r2,r3,r4,r5,r6,lr}', ('bl', 0x20272B0), ('bl', 0x2074904), 'movs r4,r0; movs r5,#0; movs r6,#0',
    (':', 'l'), 'movs r0,r4', ('bl', 0x2074640), 'cmp r5,r0', ('bge', 'f'), 'movs r0,r4; movs r1,r5', ('bl', 0x2074644),
    f'movs r1,#{NIVEL_MON}; movs r2,#0', ('bl', 0x206E540), 'cmp r0,r6', ('bls', 'p'), 'movs r6,r0', (':', 'p'), 'adds r5,r5,#1', ('b', 'l'),
    (':', 'f'), ('bl', 0x201FD44), 'lsrs r1,r6,#3; adds r1,r1,#1', ('blx', UDIV), 'lsrs r6,r6,#1; adds r6,r6,r1; ldr r0,[sp,#4]; cmp r6,r0', ('bls', 'k'), 'str r6,[sp,#4]',
    (':', 'k'), 'ldr r0,[sp,#0x1c]; mov lr,r0', ('lit', (0, 'c')), 'mov r12,r0; pop {r0,r1,r2,r3,r4,r5,r6}; add sp,#4; bx r12', ('w', ('c', 0x2247A18 | 1))])
# L usa o segundo item registrado, como o Y usa o primeiro. Vale o mesmo que tocar no ícone dele:
# põe 10 no "último toque do menu". Na pilha de quem chama: botões novos e se a mochila está liberada.
poe('segundo', ['push {r3,lr}; ldr r1,[sp,#8]; movs r0,#2; lsls r0,r0,#8; tst r1,r0', ('beq', 'f'), 'ldr r0,[sp,#0xc]; cmp r0,#0', ('beq', 'f'),
    'movs r0,r4', ('bl', 0x21F6B10), 'cmp r0,#1', ('bne', 'f'), 'movs r1,#10; movs r0,r4; adds r0,#0xd0; strh r1,[r0]',
    (':', 'f'), 'movs r0,r4; adds r0,#0xd0; pop {r3,pc}'])
# Quem o jogador enfrenta acompanha a equipe dele. Tudo parte do nível do mais forte dela.
poe('maior', ['push {r4,r5,r6,lr}', ('bl', 0x20272B0), ('bl', 0x2074904), 'movs r4,r0; movs r5,#0; movs r6,#0',
    (':', 'l'), 'movs r0,r4', ('bl', 0x2074640), 'cmp r5,r0', ('bge', 'f'), 'movs r0,r4; movs r1,r5', ('bl', 0x2074644),
    f'movs r1,#{NIVEL_MON}; movs r2,#0', ('bl', 0x206E540), 'cmp r0,r6', ('bls', 'p'), 'movs r6,r0', (':', 'p'), 'adds r5,r5,#1', ('b', 'l'),
    (':', 'f'), 'movs r0,r6; pop {r4,r5,r6,pc}'])
# Selvagens: de 70% a pouco mais de 80% dele, e nunca abaixo do nível original. Para 50: de 35 a 41.
# Entra no lugar da criação do selvagem.
poe('selvagem', ['push {r0,r1,r2,r3,r4,r5,r6,lr}', ('bl', 'maior'), 'movs r6,r0', ('bl', 0x201FD44), 'lsrs r1,r6,#3; adds r1,r1,#1', ('blx', UDIV),
    'movs r0,#45; muls r6,r0; lsrs r6,r6,#6; adds r6,r6,r1; ldr r0,[sp,#4]; cmp r6,r0', ('bls', 'k'), 'str r6,[sp,#4]',
    (':', 'k'), 'ldr r0,[sp,#0x1c]; mov lr,r0', ('lit', (0, 'c')), 'mov r12,r0; pop {r0,r1,r2,r3,r4,r5,r6}; add sp,#4; bx r12', ('w', ('c', 0x2247A18 | 1))])
# Treinadores: o mais forte de cada um sobe para 60% do nível dele, ou 80% no caso dos chefes, e os
# outros sobem junto, com a mesma diferença de antes. Quem já era mais forte fica como é.
# Entra no lugar da leitura da equipe do treinador: r4 = batalha, r7 = 4 x quem luta, r1 = onde ler.
COMUM, CHEFE = 60, 80
CHEFES = [0, 1, 23, 66, 67, 70, 72, 73, 74, 75, 76, 86, 87, 88, 89, 98, 103, 104, 105, 106, 107, 108, 109, 110, 112, 114, 116, 117, 118, 123, 124]
mapa = [sum(1 << c % 32 for c in CHEFES if c // 32 == k) for k in range(8)]
poe('treinador', ['push {r1,r4,r5,r6,r7,lr}', ('bl', 0x20735E8),
    'lsrs r0,r7,#2; movs r1,#0x34; muls r0,r1; adds r0,#0x28; adds r7,r4,r0', ('bl', 'maior'), 'movs r6,r0',
    'ldrb r1,[r7,#1]; lsrs r2,r1,#5; lsls r2,r2,#2', ('lit', (3, 'm')), 'ldr r2,[r3,r2]; movs r3,#31; ands r1,r3; lsrs r2,r1',
    f'movs r0,r6; movs r3,#{COMUM}; movs r1,#1; tst r2,r1', ('beq', 'c'), f'movs r3,#{CHEFE}', (':', 'c'), 'muls r0,r3; movs r1,#100', ('blx', UDIV), 'movs r6,r0',
    # tamanho de cada um na lista: 8, mais 8 com golpes próprios, mais 2 com item
    'ldrb r0,[r7]; movs r1,#1; ands r1,r0; lsls r1,r1,#3; movs r2,#2; ands r2,r0; adds r5,r1,r2; adds r5,#8',
    'ldr r1,[sp]; ldrb r2,[r7,#3]; movs r3,#0',
    (':', 't'), 'cmp r2,#0', ('beq', 'u'), 'ldrh r0,[r1,#2]; cmp r0,r3', ('bls', 's'), 'movs r3,r0', (':', 's'), 'adds r1,r1,r5; subs r2,r2,#1', ('b', 't'),
    (':', 'u'), 'subs r6,r6,r3', ('bls', 'f'), 'ldr r1,[sp]; ldrb r2,[r7,#3]',
    (':', 'l'), 'cmp r2,#0', ('beq', 'f'), 'ldrh r0,[r1,#2]; adds r0,r0,r6; strh r0,[r1,#2]; adds r1,r1,r5; subs r2,r2,#1', ('b', 'l'),
    (':', 'f'), 'pop {r1,r4,r5,r6,r7,pc}', ('w', ('m', 0))] + [('w', ('m%d' % k, v)) for k, v in enumerate(mapa)])
k = fim['treinador'] - 0x1FF8000; k = buf.index(struct.pack('<I', mapa[0]), k)
struct.pack_into('<I', buf, k - 4, 0x1FF8000 + k)
# Loja do Atleta, no Domo Pokéathlon: quantas unidades dá para levar. r0 = loja. Devolve 0 para abrir a
# escolha da quantidade, ou o próximo passo da loja. O limite é o saldo e o espaço: 99 bolotas, 999 do resto.
ITEM = 0x284  # antes dele, o tipo da loja (0 = comum, 3 = prêmios, 4 = cartões de dados); depois, a quantidade e o máximo
poe('quantos', ['push {r4,r5,r6,lr}; movs r4,r0', ('lit', (5, 't')), 'adds r5,r4,r5; subs r0,r5,#1; ldrb r0,[r0]; cmp r0,#3', ('beq', 'premio'), 'cmp r0,#1', ('beq', 'velha'), 'cmp r0,#4', ('beq', 'velha'),
    (':', 'zero'), 'movs r0,#0; pop {r4,r5,r6,pc}', (':', 'velha'), 'movs r0,r4', ('bl', 0x2257CA0), 'pop {r4,r5,r6,pc}',
    (':', 'premio'), 'ldrh r1,[r5]', ('lit', (0, 'b')), 'subs r1,r1,r0; cmp r1,#6', ('bhi', 'item'),
    'movs r0,#0x96; lsls r0,r0,#2; ldr r0,[r4,r0]; movs r6,#99', ('bl', 0x2031BA4), ('b', 'resta'),
    (':', 'item'), 'movs r0,#0x93; lsls r0,r0,#2; ldr r6,[r4,r0]; movs r0,r6; ldrh r1,[r5]; movs r2,#1; movs r3,#11', ('bl', 0x2078384), 'cmp r0,#0', ('beq', 'cheio'),
    'movs r0,r6; ldrh r1,[r5]; movs r2,#11', ('bl', 0x2078550), ('lit', (6, 'n')),
    (':', 'resta'), 'subs r6,r6,r0', ('beq', 'cheio'), 'ldrh r0,[r5,#4]; cmp r0,r6', ('bls', 'zero'), 'strh r6,[r5,#4]', ('b', 'zero'),
    (':', 'cheio'), 'movs r0,#0xa6; lsls r0,r0,#2; movs r1,#12; str r1,[r4,r0]; movs r0,#14; pop {r4,r5,r6,pc}', ('w', ('t', ITEM)), ('w', ('b', 485)), ('w', ('n', 999))])
# Nessa loja o preço é em pontos: "P" no lugar do "$". r0 = textos, r1 = número do texto, r5 ou r4 = tela da loja
LETEXTO = 0x200BBA0
poe('total', ['ldr r2,[r5,#0x14]; movs r3,#32', ('b', 'c'), (':', 'confirma'), 'ldr r2,[r4,#0x14]; movs r3,#13',
    (':', 'c'), 'adds r2,#255; adds r2,#255; adds r2,#133; ldrb r2,[r2]; cmp r2,#3', ('bne', 'f'), 'movs r1,r3', (':', 'f'), ('lit', (3, 'l')), 'bx r3', ('w', ('l', LETEXTO | 1))])
fim['confirma'] = fim['total'] + 6
# Treino sem teto: cada atributo vai até 255 pontos de esforço, sem limite na soma, e o talento de nascença
# (0 a 31) sobe junto, até 1/8 do esforço. Com 255, o atributo é o maior que a espécie e a natureza permitem.
# Entra no lugar de SetMonData(mon, 13 + atributo, &esforço), na batalha e nos itens.
SMD = 0x206EC40
poe('esforco', ['push {r4,r5,r6,lr}; sub sp,#8; movs r4,r0; movs r5,r1; movs r6,r2', ('bl', SMD), 'ldrb r6,[r6]; lsrs r6,r6,#3; adds r5,#57; movs r0,r4; movs r1,r5; movs r2,#0', ('bl', 0x206E540),
    'cmp r0,r6', ('bhs', 'f'), 'str r6,[sp]; movs r0,r4; movs r1,r5; mov r2,sp', ('bl', SMD), (':', 'f'), 'add sp,#8; pop {r4,r5,r6,pc}'])
itcm.data = bytes(buf)

def troca(sec, base, end, antes, rotina):
    d = bytearray(sec.data); i = end - base
    assert d[i:i + 4].hex() == antes, (hex(end), d[i:i + 4].hex())
    d[i:i + 4] = bl(end, fim[rotina]); sec.data = bytes(d)
troca(princ, 0x2000000, 0x203E270, 'a8f140fc', 'campo')
troca(princ, 0x2000000, 0x20825A0, 'f5f740fd', 'tm')
troca(ov[1], ov[1].ramAddress, 0x21E6992, '201cd030', 'segundo')
troca(ov[2], ov[2].ramAddress, 0x2246FC8, 'abf6e6ec', 'pesca')
troca(ov[2], ov[2].ramAddress, 0x2247D96, 'fff73ffe', 'selvagem')
troca(princ, 0x2000000, 0x207363A, 'fff7d5ff', 'treinador')
troca(ov[12], ov[12].ramAddress, 0x223E792, 'b4f602e9', 'exp')
troca(ov[12], ov[12].ramAddress, 0x2247564, 'abf61eeb', 'captura')
# Golpes de HM podem ser esquecidos como qualquer outro: na mochila, ao subir de nível e na batalha.
# O golpe de campo continua valendo sem estar aprendido, e o HM não se gasta.
def poebytes(sec, base, end, antes, depois):
    d = bytearray(sec.data); i = end - base; antes, depois = bytes.fromhex(antes), bytes.fromhex(depois)
    assert d[i:i + len(antes)] == antes and len(antes) == len(depois), hex(end); d[i:i + len(depois)] = depois; sec.data = bytes(d)
poebytes(princ, 0x2000000, 0x20890A8, 'eef7bcff', '0020c046')  # movs r0,#0; nop
poebytes(princ, 0x2000000, 0x208917A, 'eef753ff', '0020c046')
poebytes(ov[8], ov[8].ramAddress, 0x221DB72, '014b1847', '00207047')  # movs r0,#0; bx lr
# Loja do Atleta: todos os prêmios, todos os dias, sem limite de compra por dia e com escolha da quantidade.
# Uma lista só ocupa o lugar das antigas de depois da National Dex, e os catorze dias apontam para ela.
VITAMINAS = (45, 46, 47, 49, 52, 48)  # estas não eram prêmios; 1000 pontos cada
PREMIOS = [(50, 2000), (51, 1000), (23, 500), (33, 100), (93, 1000), (92, 500),           # Doce Raro, PP Up, Restauração, Leite Moomoo, Escama Coração, Pepita
           *((k, 1000) for k in VITAMINAS),                                               # PS Up, Proteína, Ferro, Cálcio, Zinco, Carbono
           (85, 2500), (82, 2500), (84, 2500), (83, 2500), (81, 3000), (80, 3000),        # pedras: Folha, Fogo, Água, Trovão, Lua, Solar
           (107, 3000), (108, 3000), (109, 3000), (221, 3000), (233, 2500), (235, 2500),  # Brilho, Crepúsculo, Alvorada, Pedra do Rei, Revestimento Metálico, Escama de Dragão
           *((k, 200) for k in range(485, 492))]                                          # bolotas
LISTA, DIAS = 0x20FBDB6, 0x210FA04
d = bytearray(princ.data); antes = {}
for k in range(14):
    n, = struct.unpack_from('<I', d, DIAS - 0x2000000 + 4 * k); n -= 0x2000000
    while d[n:n + 2] != b'\xff\xff': a, b = struct.unpack_from('<HH', d, n); assert antes.setdefault(a, b) == b; n += 4
assert antes == {k: v for k, v in PREMIOS if k not in VITAMINAS} and len(antes) + 6 == len(PREMIOS)
o = b''.join(struct.pack('<HH', *x) for x in PREMIOS) + struct.pack('<HH', 0xFFFF, 0); assert len(o) <= 7 * 52
d[LISTA - 0x2000000:LISTA - 0x2000000 + len(o)] = o; d[DIAS - 0x2000000:DIAS - 0x2000000 + 56] = struct.pack('<I', LISTA) * 14; princ.data = bytes(d)
poebytes(princ, 0x2000000, 0x2031AB8, '034a805a', '00207047')      # "já levou hoje?": sempre não
def loja(sec):
    d = bytearray(sec.data); b = sec.ramAddress
    def poe3(ini, antes, partes, ate=None):
        o = monta(ini, partes); ate = ate or ini + len(o); assert d[ini - b:ini - b + len(antes) // 2].hex() == antes and ini + len(o) <= ate, (hex(ini), len(o)); d[ini - b:ate - b] = o + b'\xc0\x46' * ((ate - ini - len(o)) // 2)
    poe3(0x225790E, '0c48285c', ['movs r0,r5', ('bl', 'quantos'), 'cmp r0,#0', ('beq', 'e'), 'pop {r3,r4,r5,pc}', (':', 'e'), ('b', 'x'), (':', 'x')], 0x2257928)
    poe3(0x2257CCA, 'fd300006', ['cmp r0,#3; beq 0x2257d60; cmp r0,#4; bne 0x2257d3a; mov r8,r8'])
    poe3(0x2257E0C, '0904', ['mov r8,r8']); poe3(0x2257E10, '090c', ['mov r8,r8'])   # o total pode passar de 65535 pontos
    poe3(0x2257E34, '08b50c4a', ['push {r3,lr}; movs r3,r0', ('lit', (2, 'b')), 'subs r1,r1,r2; movs r0,#0xa1; lsls r0,r0,#2; adds r0,r3,r0; ldrh r2,[r0,#2]; cmp r1,#6', ('bhi', 'i'),
        'movs r0,#0x96; lsls r0,r0,#2; ldr r0,[r3,r0]', ('bl', 0x2031B68), 'pop {r3,pc}', (':', 'i'), 'ldrh r1,[r0]; movs r0,#0x93; lsls r0,r0,#2; ldr r0,[r3,r0]; movs r3,#11', ('bl', 0x2078398), 'pop {r3,pc}', ('w', ('b', 485))], 0x2257E6C)
    poe3(0x2257EC0, 'd9f504fe', ['mov r8,r8; mov r8,r8']); sec.data = bytes(d)
def tela(sec):
    troca(sec, sec.ramAddress, 0x225E3F6, 'adf5d3fb', 'total'); troca(sec, sec.ramAddress, 0x225E680, 'adf58efa', 'confirma')
    poebytes(sec, sec.ramAddress, 0x225E61C, '01290ed8', '01290ed1')
loja(ov[3]); tela(ov[31])
d = bytearray(princ.data)
for e, r_ in ((0x2090034, 5), (0x20900A0, 0), (0x209010C, 0), (0x209017A, 0), (0x20901E8, 0), (0x2090254, 7), (0x2090A96, 0), (0x2090ABC, 0)):  # cmp rN,#100 -> #255
    i = e - 0x2000000; assert d[i] == 100 and d[i + 1] == 0x28 | r_; d[i] = 255
assert d[0x90AC0:0x90AC2].hex() == '6420'; d[0x90AC0] = 255
for e in (0x20902B4, 0x2090AD8): i = e - 0x2000000; assert struct.unpack_from('<I', d, i)[0] == 510, hex(e); struct.pack_into('<I', d, i, 6 * 255 + 1)
princ.data = bytes(d)
for e, a in ((0x20905D0, 'def736fb'), (0x2090630, 'def706fb'), (0x2090690, 'def7d6fa'), (0x20906F0, 'def7a6fa'), (0x2090750, 'def776fa'), (0x20907B0, 'def746fa')): troca(princ, 0x2000000, e, a, 'esforco')
troca(ov[12], ov[12].ramAddress, 0x2246584, '28f65cfb', 'esforco'); poebytes(ov[12], ov[12].ramAddress, 0x22465A4, 'fe010000', 'fb050000')
# Pontos de Atleta do campeonato: quem fica em primeiro ganha quatro vezes a pontuação; nas outras
# colocações, nada. r4 = resultado (+0x1D0, bit 0 = primeiro lugar; +0x1D2 = pontuação); r7 = pontos ganhos.
def pontos(sec):
    d = bytearray(sec.data); i = 0x21E7774 - sec.ramAddress; assert d[i:i + 16].hex() == '275a26302858007b0a2801d17804070c', d[i:i + 16].hex()
    o = asm('ldrh r7,[r4,r0]; subs r0,#2; ldrh r0,[r4,r0]; lsls r0,r0,#31; asrs r0,r0,#31; ands r7,r0; lsls r7,r7,#2; mov r8,r8', 0x21E7774)
    assert len(o) == 16; d[i:i + 16] = o; sec.data = bytes(d)
pontos(ov[96])
# O código é comprimido com a melhor divisão possível e ajustado ao tamanho de sempre.
# Assim nenhum arquivo muda de lugar na ROM, e os saves instantâneos antigos continuam valendo.
import ctypes, os, subprocess, tempfile, ndspy.codeCompression as cc
def comprime(dados, alvo, livre=0x4000):
    """livre: começo que nunca é comprimido. O resultado tem exatamente `alvo` bytes."""
    aqui = os.path.dirname(os.path.abspath(__file__)); so = os.path.join(tempfile.gettempdir(), 'blz_mod.so')
    subprocess.run(['gcc', '-O3', '-shared', '-fPIC', '-o', so, os.path.join(aqui, 'blz.c')], check=True)
    seguro, dados = dados[:livre], dados[livre:]; inv = bytes(reversed(dados)); n = len(inv)
    tam, dist = ctypes.create_string_buffer(n), (ctypes.c_uint16 * n)(); ctypes.CDLL(so).blz(inv, n, tam, dist); tam = tam.raw
    sai, i, menor, melhor = bytearray(), 0, 1 << 30, None
    while i < n:
        m = len(sai); sai.append(0)
        for k in range(8):
            if i >= n: break
            if tam[i] > 1:
                l, d = tam[i], dist[i] - 3; sai[m] |= 0x80 >> k; sai += bytes(((l - 3) << 4 | d >> 8, d & 255)); i += l
            else: sai.append(inv[i]); i += 1
        # cortar aqui: o resto fica sem compressão. A descompressão é no mesmo lugar da memória, e
        # só é segura se a folga nunca tiver sido menor antes deste ponto.
        folga = len(sai) - i; total = (livre + n - i + len(sai) + 3 & ~3) + 8
        if folga <= menor:
            menor = folga
            if total <= alvo and melhor is None: melhor = (i, len(sai))
    assert melhor, 'não coube'
    i, c = melhor; o = bytearray(seguro + dados[:n - i]) + bytes(reversed(sai[:c])); cab = 8
    while len(o) + 8 < alvo: o.append(0xFF); cab += 1
    assert cab < 255 and len(o) + 8 == alvo and alvo % 4 == 0
    o += struct.pack('<II', c + cab | cab << 24, livre + n - len(o) - 8)
    return bytes(o)

# Golpes de campo sem aprender: vale ter o TM/HM na mochila e, na equipe, alguém capaz de aprendê-lo.
# As rotinas novas ocupam o lugar das originais, que eram bem mais longas; nada muda de lugar.
GMD, TEM, COMPAT, QTD, MON = 0x206E540, 0x2071754, 0x207224C, 0x2074640, 0x2074644
LER, PONT, VAR, EQUIPE = 0x203FE2C, 0x2040374, 0x20403AC, 0x2074904
def regiao(ini, ate, partes_por_nome):
    d = bytearray(princ.data); a = ini
    for nome, partes in partes_por_nome:
        a = (a + 3) & ~3; fim[nome] = a; o = monta(a, partes); d[a - 0x2000000:a - 0x2000000 + len(o)] = o; a += len(o)
    assert a <= ate, (hex(a), hex(ate)); d[a - 0x2000000:ate - 0x2000000] = bytes(ate - a); princ.data = bytes(d)
fim['procura'] = 0x20542E8
regiao(0x204D328, 0x204D3CC, [
 # ScrCmd_MonHasMove(ctx): igual à original, usando a rotina que já existe
 ('scr_tem', ['push {r3,r4,r5,r6,r7,lr}; movs r4,r0; adds r4,#0x80; ldr r4,[r4]; movs r7,r0', ('bl', LER), 'movs r1,r0; movs r0,r4', ('bl', PONT), 'movs r5,r0; movs r0,r7', ('bl', LER),
   'movs r1,r0; movs r0,r4', ('bl', VAR), 'movs r6,r0; movs r0,r7', ('bl', LER), 'movs r1,r0; movs r0,r4', ('bl', VAR), 'movs r7,r0; ldr r0,[r4,#0xc]', ('bl', EQUIPE), 'movs r1,r7', ('bl', MON),
   'movs r7,r0; movs r0,#0; strh r0,[r5]; movs r0,r7; movs r1,#0x4c; movs r2,#0', ('bl', GMD), 'cmp r0,#0', ('bne', 'f'), 'movs r0,r7; movs r1,r6', ('bl', TEM), 'strh r0,[r5]', (':', 'f'), 'movs r0,#0; pop {r3,r4,r5,r6,r7,pc}']),
 # r0 = golpe -> número do TM/HM dele, se estiver na mochila; senão 0xff
 ('tmdo', ['push {r4,lr}; movs r4,#0', ('lit', (1, 't')), (':', 'l'), 'ldrh r2,[r1]; cmp r2,r0', ('beq', 'a'), 'adds r1,r1,#2; adds r4,r4,#1; cmp r4,#100', ('blo', 'l'), (':', 'n'), 'movs r0,#0xff; pop {r4,pc}',
   (':', 'a'), ('bl', 0x20272B0), ('bl', 0x207879C), 'movs r1,#0xa4; lsls r1,r1,#1; adds r1,r1,r4; movs r2,#0xb', ('bl', 0x2078550), 'cmp r0,#0', ('beq', 'n'), 'movs r0,r4; pop {r4,pc}', ('w', ('t', 0x21000CC))]),
])
regiao(0x204D3CC, 0x204D48C, [
 # ScrCmd_GetPartySlotWithMove(ctx)
 ('scr_quem', ['push {r3,r4,r5,r6,r7,lr}; movs r4,r0; adds r4,#0x80; ldr r4,[r4]; movs r7,r0', ('bl', LER), 'movs r1,r0; movs r0,r4', ('bl', PONT), 'movs r5,r0; movs r0,r7', ('bl', LER),
   'movs r1,r0; movs r0,r4', ('bl', VAR), 'movs r6,r0; ldr r0,[r4,#0xc]', ('bl', EQUIPE), 'movs r1,r6', ('bl', 'procura'), 'cmp r0,#0xff', ('bne', 'g'), 'movs r0,#6', (':', 'g'), 'strh r0,[r5]; movs r0,#0; pop {r3,r4,r5,r6,r7,pc}']),
 # menu da equipe: GetMonData(mon, 0x36+i). De 4 em diante, Voar, Clarão e Cavar por TM/HM. r4 = quantos já entraram
 ('menu', ['push {r3,r5,r6,r7,lr}; movs r5,r0; movs r6,r1; subs r6,#0x3a', ('bge', 'x'), ('bl', GMD), 'cmp r0,#0', ('bne', 's'), (':', 'nada'), 'movs r0,#1', (':', 's'), 'pop {r3,r5,r6,r7,pc}',
   (':', 'x'), 'cmp r4,#4', ('bhs', 'nada'), ('lit', (0, 'g')), 'lsls r6,r6,#3; lsrs r0,r6; lsls r0,r0,#24; lsrs r6,r0,#24; movs r0,r5; movs r1,r6', ('bl', TEM), 'cmp r0,#0', ('bne', 'nada'),
   'movs r0,r6', ('bl', 'tmdo'), 'cmp r0,#0xff', ('beq', 'nada'), 'movs r1,r0; movs r0,r5', ('bl', COMPAT), 'cmp r0,#0', ('beq', 'nada'), 'movs r0,r6; pop {r3,r5,r6,r7,pc}', ('w', ('g', 19 | 148 << 8 | 91 << 16))]),
])
# GetIdxOfFirstPartyMonWithMove(equipe, golpe): primeiro quem sabe o golpe; depois quem poderia aprender
regiao(0x20542E8, 0x2054356 + 2, [('procura', ['push {r3,r4,r5,r6,r7,lr}; movs r4,r0; movs r5,r1; movs r7,#0xff', (':', 'volta'), 'movs r6,#0',
   (':', 'l'), 'movs r0,r4', ('bl', QTD), 'cmp r6,r0', ('bge', 'acabou'), 'movs r0,r4; movs r1,r6', ('bl', MON), 'str r0,[sp]; movs r1,r5; cmp r7,#0xff', ('bne', 'c'), ('bl', TEM), ('b', 'r'),
   (':', 'c'), 'movs r1,r7', ('bl', COMPAT), (':', 'r'), 'cmp r0,#0', ('beq', 'p'), 'ldr r0,[sp]; movs r1,#0x4c; movs r2,#0', ('bl', GMD), 'cmp r0,#0', ('bne', 'p'), 'movs r0,r6; pop {r3,r4,r5,r6,r7,pc}',
   (':', 'p'), 'adds r6,r6,#1', ('b', 'l'), (':', 'acabou'), 'movs r0,#0xff; cmp r7,r0', ('bne', 'fora'), 'movs r0,r5', ('bl', 'tmdo'), 'movs r7,r0; cmp r7,#0xff', ('bne', 'volta'), (':', 'fora'), 'pop {r3,r4,r5,r6,r7,pc}'])])
troca(princ, 0x2000000, 0x207B14A, 'f3f7f9f9', 'menu')
d = bytearray(princ.data); assert d[0x7B17E:0x7B180].hex() == '042e'; d[0x7B17E] = 7; princ.data = bytes(d)

# Sorteio da captura, no lugar do original. A chance é a mesma conta do jogo (r1 de 255), mais MAIS.
# O sorteio leva em conta o relógio do console: voltar um save no meio da batalha não repete o
# resultado. Quando falha, a bola balança de 0 a 3 vezes.
def captura(sec):
    ini, fim_, d = 0x22475A0, 0x224760C, bytearray(sec.data); b = sec.ramAddress
    T, K = 0x2247658, 0x224765C                         # constantes que só esse trecho usava
    assert d[ini - b:ini - b + 4].hex() == 'ff2901d3' and d[T - b:T - b + 8].hex() == 'b0020004b8020004'
    o = bytearray()
    def p(x): o.extend(asm(x, ini + len(o)) if isinstance(x, str) else x)
    def lit(rn, onde): a = ini + len(o); p(struct.pack('<H', 0x4800 | rn << 8 | (onde - ((a + 4) & ~3)) >> 2))
    def desvio(cond, para): a = ini + len(o); v = (para - a - 4) >> 1; p(struct.pack('<H', {'b': 0xE000, 'bhs': 0xD200}[cond] | v & (0x7FF if cond == 'b' else 0xFF)))
    GANHOU = ini + 40; FALHOU = ini + 44
    p(f'adds r1,#{MAIS}; cmp r1,#0xff'); desvio('bhs', GANHOU)
    p('movs r6,r1; movs r0,r7'); p(bl(ini + len(o), 0x223BD98)); lit(1, T); p('ldrh r1,[r1]'); lit(2, K)
    p('muls r1,r2; lsrs r1,r1,#8; eors r0,r1; muls r0,r2; lsrs r1,r0,#15; eors r0,r1; muls r0,r2; lsrs r1,r0,#24; cmp r1,r6'); desvio('bhs', FALHOU)
    assert ini + len(o) == GANHOU, len(o)
    p('movs r5,#4'); desvio('b', 0x2247618)
    p('lsls r5,r0,#8; lsrs r5,r5,#30'); desvio('b', fim_)
    o.extend(bytes(fim_ - ini - len(o)))
    d[ini - b:fim_ - b] = o; d[T - b:T - b + 8] = struct.pack('<II', 0x4000100, 0x9E3779B1); sec.data = bytes(d)
captura(ov[12])

# Experiência para a equipe inteira: cada um recebe o valor cheio, sem dividir, menos ovos e
# desmaiados. Só quem está lutando mostra a mensagem; os outros avisam quando sobem de nível.
def experiencia(sec):
    d = bytearray(sec.data); b = sec.ramAddress
    def poe12(ini, ate, partes):
        o = monta(ini, partes); assert ini + len(o) <= ate, (hex(ini), len(o)); d[ini - b:ate - b] = o + bytes(ate - ini - len(o))
    assert d[0x223E6DC - b:0x223E6E0 - b].hex() == '00200190' and d[0x223E79C - b:0x223E7A0 - b].hex() == '002920d0' and d[0x2245B3E - b:0x2245B42 - b].hex() == '0e980028'
    poe12(0x223E6DC, 0x223E76A, ['movs r4,#0; movs r6,#0', (':', 'l'), 'movs r0,r7; movs r1,#0', ('bl', 0x223A7F4), ('bl', 0x2074640), 'cmp r4,r0', ('bge', 'f'),
        'movs r0,r7; movs r1,#0; movs r2,r4', ('bl', 0x223A880), 'movs r1,#0x4c; movs r2,#0', ('bl', GMD), 'cmp r0,#0', ('bne', 'p'), 'movs r0,#1; lsls r0,r4; orrs r6,r0', (':', 'p'), 'adds r4,r4,#1', ('b', 'l'),
        (':', 'f'), 'ldr r1,[r5,#0x74]; asrs r1,r1,#1; lsls r1,r1,#31; lsrs r1,r1,#29; adds r1,r5,r1; adds r1,#0xa4; ldr r0,[r1]; orrs r0,r6; str r0,[r1]', ('bl', 0x223E76A)])
    fim['calada'] = 0x223E7B4
    poe12(0x223E79C, 0x223E7B4, ['cmp r0,#0', ('bne', 'x'), 'movs r0,#1', (':', 'x'), 'adds r5,#0x9c; str r0,[r5]; movs r0,#0; str r0,[r5,#4]; add sp,#8; pop {r3,r4,r5,r6,r7,pc}'])
    poe12(0x223E7B4, 0x223E808, ['ldr r0,[sp,#0x38]; cmp r0,#0', ('beq', 'v'), 'ldr r1,[r4,#4]; adds r1,r1,r7', ('lit', (2, 's')), 'ldrb r1,[r1,r2]; cmp r1,r5', ('bne', 'q'), 'movs r1,#1', (':', 'v'), 'bx lr',
        (':', 'q'), ('lit', (1, 'n')), 'bx r1', ('w', ('s', 0x219C)), ('w', ('n', 0x2245BCD))])
    d[0x2245B3E - b:0x2245B42 - b] = bl(0x2245B3E, fim['calada']); sec.data = bytes(d)
experiencia(ov[12])
ALVO = 0xBA3EC - (len(a9.save(compress=True)) - len(cc.compress(bytes(a9.save(compress=False)), True)))
velha = cc.compress
cc.compress = lambda d, isArm9=False: comprime(bytes(d), ALVO) if isArm9 else velha(d, isArm9)
r.arm9 = a9.save(compress=True)
cc.compress = velha
assert len(r.arm9) <= 0xBA3EC and ndspy.code.MainCodeFile(r.arm9, 0x2000000, r.arm9CodeSettingsPointerAddress).sections[0].data[0x4000:] == princ.data[0x4000:]
cc.compress = lambda d, isArm9=False: comprime(bytes(d), 29352, 0)
r.files[ov[8].fileID] = ov[8].save(compress=True); cc.compress = lambda d, isArm9=False: comprime(bytes(d), 110500, 0)
r.files[ov[1].fileID] = ov[1].save(compress=True); cc.compress = lambda d, isArm9=False: comprime(bytes(d), 42964, 0)
r.files[ov[2].fileID] = ov[2].save(compress=True); cc.compress = lambda d, isArm9=False: comprime(bytes(d), 162464, 0)
r.files[ov[12].fileID] = ov[12].save(compress=True)
for k in (3, 31):
    cc.compress = lambda d, isArm9=False, T=len(r.files[ov[k].fileID]): comprime(bytes(d), T, 0)
    r.files[ov[k].fileID] = ov[k].save(compress=True)
T96 = len(r.files[ov[96].fileID])
cc.compress = lambda d, isArm9=False: comprime(bytes(d), T96, 0)
r.files[ov[96].fileID] = ov[96].save(compress=ov[96].compressed)
cc.compress = velha
todos = r.loadArm9Overlays()
todos.update(ov)
r.arm9OverlayTable = ndspy.code.saveOverlayTable(todos)

# evolução por troca -> por nível (a troca continua valendo)
NIVEL, ITEM_DIA, ITEM_NOITE, MACHO, FEMEA, TROCA, TROCA_ITEM = 4, 18, 19, 22, 23, 5, 6
E = {61: [(NIVEL, 36, 186)], 64: [(NIVEL, 36, 65)], 67: [(NIVEL, 36, 68)], 75: [(NIVEL, 36, 76)], 93: [(NIVEL, 36, 94)],
     95: [(NIVEL, 36, 208)], 112: [(NIVEL, 50, 464)], 117: [(NIVEL, 45, 230)], 123: [(NIVEL, 40, 212)], 125: [(NIVEL, 42, 466)],
     126: [(NIVEL, 42, 467)], 137: [(NIVEL, 30, 233)], 233: [(NIVEL, 45, 474)], 356: [(NIVEL, 48, 477)],
     366: [(MACHO, 30, 367), (FEMEA, 30, 368)],
     79: 'slowpoke'}
i = r.filenames.idOf('a/0/3/4'); n = ndspy.narc.NARC(r.files[i]); vistos = set()
for sp, dados in enumerate(n.files):
    e = [struct.unpack_from('<HHH', dados, 6 * k) for k in range(7)]
    if any(m in (TROCA, TROCA_ITEM) for m, _, _ in e): vistos.add(sp)
    if sp not in E: continue
    atuais = [x for x in e if x[0]]
    if sp == 79:  # Slowbro já é no 37; com a King's Rock (221) segurada, vira Slowking a partir do próximo nível
        novas = [(ITEM_DIA, 221, 199), (ITEM_NOITE, 221, 199)] + atuais
    else:
        for _, _, alvo in E[sp]: assert alvo in [x[2] for x in atuais], (sp, atuais)
        novas = atuais + E[sp]
    assert len(novas) <= 7
    novas += [(0, 0, 0)] * (7 - len(novas))
    n.files[sp] = b''.join(struct.pack('<HHH', *x) for x in novas) + dados[42:]
assert vistos == set(E), vistos ^ set(E)
r.files[i] = n.save()
# ... e o bônus da vitória, também quatro vezes: SetVar 0x4009, 100 ou 300 -> 400 ou 1200
i = r.filenames.idOf('a/0/1/2'); n = ndspy.narc.NARC(r.files[i]); b = bytearray(n.files[167])
for v in (100, 300):
    a = struct.pack('<HHH', 0x28, 0x4009, v)
    if b.count(a) != 1: a = struct.pack('<HHH', 0x29, 0x4009, v)
    assert b.count(a) == 1, (v, b.count(a)); k = b.index(a); struct.pack_into('<H', b, k + 4, 4 * v)
velho = r.files[i]; assert velho.count(n.files[167]) == 1; r.files[i] = velho.replace(n.files[167], bytes(b))
# As vitaminas dão 50 pontos de esforço em vez de 10: seis completam um atributo.
i = r.filenames.idOf('a/0/1/7'); b = bytearray(r.files[i]); dados = b.index(b'GMIF') + 8
for item, campo in zip(VITAMINAS, (0, 1, 2, 4, 5, 3)):
    k = dados + struct.unpack_from('<I', b, 28 + 8 * item)[0]; assert b[k:k + 2] == b'\x48\x26' and b[k + 21:k + 27] == bytes(10 * (c == campo) for c in range(6)), item
    b[k + 21 + campo] = 50
r.files[i] = bytes(b)
# A pergunta da loja com o preço em pontos: o texto 14, com "P" no lugar do "$", entra no 13, que é só de espaços.
i = r.filenames.idOf('a/0/2/7'); velho = r.files[i]; f = ndspy.narc.NARC(velho).files[435]; b = bytearray(f); chave = struct.unpack_from('<H', b, 2)[0]
def texto(t, novo=None):
    q = (chave * 0x2FD * (t + 1)) & 0xFFFF; q |= q << 16; p, l = (v ^ q for v in struct.unpack_from('<II', b, 4 + t * 8)); x = (0x91BD3 * (t + 1)) & 0xFFFF; o = []
    if novo is not None: assert len(novo) <= l; novo = novo + [0xFFFF] * (l - len(novo))
    for k in range(l):
        if novo is not None: struct.pack_into('<H', b, p + 2 * k, novo[k] ^ x)
        o.append(struct.unpack_from('<H', b, p + 2 * k)[0] ^ x); x = (x + 0x493D) & 0xFFFF
    return o
q, p = texto(14), texto(19)[-2]; assert set(texto(13)[:-1]) == {0x1DE} and texto(18)[0] in q
q.remove(texto(18)[0]); k = len(q) - q[::-1].index(0xFFFE) + 5 - 1; q.insert(k, p); texto(13, q)
assert velho.count(f) == 1; r.files[i] = velho.replace(f, bytes(b))
s = r.save(); s += b'\xff' * (0x8000000 - len(s)); open(sys.argv[2], 'wb').write(s)
print({k: hex(v) for k, v in fim.items()}, 'ITCM', hex(len(buf)))

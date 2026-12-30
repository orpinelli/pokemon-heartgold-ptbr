"""Leitura e gravação dos textos do HeartGold (NARC a/0/2/7). Código próprio."""
import struct,re,hashlib,glob,os
CH={}
def seq(i,s):
    for k,c in enumerate(s): CH.setdefault(c,i+k)
seq(0x121,'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz')
seq(0x15F,''.join(chr(c) for c in range(0xC0,0x100)))
seq(0x19F,'ŒœŞşªº'); seq(0x1A8,'$¡¿!?,.…·/‘’“”„«»()♂♀+-*#=&~:;♠♣♥♦★◎○□△◇@♪%☀☁☂☃')
CH[' ']=0x1DE
INV={v:k for k,v in CH.items()}
QB={0xE000:'\\n',0x25BC:'\\r',0x25BD:'\\f'}; BQ={v:k for k,v in QB.items()}
PARTES=re.compile(r'\{[^{}]*\}|\\[nrf]|.',re.S)
def fat(rom,i):
    o=struct.unpack_from('<I',rom,0x48)[0]; return struct.unpack_from('<II',rom,o+8*i)
def numero(rom,cam):
    f=struct.unpack_from('<I',rom,0x40)[0]; d=0xF000; ps=cam.split('/')
    for k,parte in enumerate(ps):
        sub,pri=struct.unpack_from('<IH',rom,f+8*(d&0xFFF)); p=f+sub
        while rom[p]:
            n=rom[p]; nome=rom[p+1:p+1+(n&127)].decode(); p+=1+(n&127)
            if n&128:
                if nome==parte: d=struct.unpack_from('<H',rom,p)[0]; break
                p+=2
            else:
                if nome==parte: return pri
                pri+=1
        else: raise KeyError(cam)
def arq(rom,cam): a,b=fat(rom,numero(rom,cam)); return rom[a:b]
def narc(n):
    b=struct.unpack_from('<H',n,12)[0]; t,q=struct.unpack_from('<II',n,b+4); x=b+t; d=x+struct.unpack_from('<I',n,x+4)[0]+8
    return [n[d+u:d+v] for u,v in (struct.unpack_from('<II',n,b+12+8*i) for i in range(q))]
def narc_monta(o,ms):
    b=struct.unpack_from('<H',o,12)[0]; x=b+struct.unpack_from('<I',o,b+4)[0]; nt=o[x:x+struct.unpack_from('<I',o,x+4)[0]]
    t=b'';d=bytearray()
    for m in ms:
        t+=struct.pack('<II',len(d),len(d)+len(m)); d+=m+b'\xff'*(-len(m)%4)
    c=o[b:b+12]+t+nt+b'GMIF'+struct.pack('<I',len(d)+8)+d
    return o[:8]+struct.pack('<I',b+len(c))+o[12:b]+c
def mexe(cs,i):
    k=0x91BD3*(i+1)&0xFFFF; r=[]
    for c in cs: r.append(c^k); k=k+0x493D&0xFFFF
    return r
def banco(b):
    n,s=struct.unpack_from('<HH',b); r=[]
    for i in range(n):
        k=(s*0x2FD*(i+1)&0xFFFF)*0x10001
        o,l=(v^k for v in struct.unpack_from('<II',b,4+8*i)); r.append(mexe(struct.unpack_from(f'<{l}H',b,o),i))
    return s,r
def banco_monta(s,ts):
    t=b'';c=b'';o=4+8*len(ts)
    for i,x in enumerate(ts):
        k=(s*0x2FD*(i+1)&0xFFFF)*0x10001
        t+=struct.pack('<II',(o+len(c))^k,len(x)^k); c+=struct.pack(f'<{len(x)}H',*mexe(x,i))
    return struct.pack('<HH',len(ts),s)+t+c
def abre(cs):
    if cs[:1]==[0xF100]:
        ac=bits=0;r=[]
        for c in cs[1:]:
            ac|=(c&0x7FFF)<<bits; bits+=15
            while bits>=9: r.append(ac&0x1FF); ac>>=9; bits-=9
        cs=[0xFFFF if c==0x1FF else c for c in r]
    return cs[:cs.index(0xFFFF)] if 0xFFFF in cs else cs
def separa(cs):
    """texto legível com {k} no lugar do k-ésimo comando, e os comandos"""
    s='';cm=[];p=0
    while p<len(cs):
        if cs[p]==0xFFFE:
            f=p+3+cs[p+2]; s+='{%d}'%len(cm); cm.append(cs[p:f]); p=f
        else: s+=QB.get(cs[p]) or INV.get(cs[p]) or '<%04X>'%cs[p]; p+=1
    return s,cm
def catalogo(p):
    op='';e={};a=None
    for l in open(p,encoding='utf-8').read().split('\n'):
        m=re.fullmatch(r'\[(\d+)\] ([0-9a-f]{10})(.*)',l)
        if l.startswith('#!'): op+=l[2:]
        elif m: a=int(m[1]); e[a]=[m[2],m[3],'']
        elif not l: a=None
        elif a is not None: e[a][2]+=l
    return op,e
for _k,_c in ((0x105,'♫'),(0xEE,'㊚'),(0xEF,'㊛'),(0x1E2,'\u2009'),(0x1E0,'₧'),(0x1E1,'₦')): CH[_c]=_k; INV[_k]=_c
FIXO={0x0200:'YESNO',0x0201:'PAUSE',0x0202:'WAIT',0x0203:'CURSOR_X',0x0204:'CURSOR_Y',0x0205:'ALN_CENTER',0x0206:'ALN_RIGHT',0xFF00:'COLOR',0xFF01:'SIZE'}
def nome_cmd(c):
    cod,n,*a=c[1:]
    h,l=cod>>8,cod&255
    if cod in FIXO: return '{'+FIXO[cod]+(' '+', '.join(map(str,a)) if a else '')+'}'
    pre={1:'STRVAR_1',3:'STRVAR_3',4:'STRVAR_4',0x34:'STRVAR_34'}.get(h,'STRVAR_%X'%h)
    return '{%s %s}'%(pre,', '.join(map(str,[l]+a)))
def render(cs):
    x,cm=separa(cs); return re.sub(r'\{(\d+)\}',lambda m:nome_cmd(cm[int(m[1])]),x),cm
for _k,_c in enumerate('♈♉♊♋♌♍♎♏'): CH[_c]=0x113+_k; INV[0x113+_k]=_c
for _k,_c in ((0x1E8,'°'),(0xFE,'☆'),(0xFD,'♢')): CH[_c]=_k; INV[_k]=_c

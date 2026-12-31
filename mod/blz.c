// melhor divisão possível em blocos para a compressão de código do DS (dados já invertidos)
#include <stdint.h>
#include <stdlib.h>
int blz(const uint8_t*d,int n,uint8_t*tam,uint16_t*dist){
  uint32_t*c=malloc((n+1)*4);c[n]=0;
  for(int i=n-1;i>=0;i--){int mx=n-i<18?n-i:18,best=0,bd=0;
    if(mx>=3)for(int k=3;k<=0x1002&&k<=i;k++){const uint8_t*p=d+i-k;if(p[0]!=d[i]||(best&&p[best]!=d[i+best]))continue;int l=0;while(l<mx&&p[l]==d[i+l])l++;if(l>best){best=l;bd=k;if(l==mx)break;}}
    c[i]=c[i+1]+9;tam[i]=1;
    for(int l=3;l<=best;l++)if(c[i+l]+17<c[i]){c[i]=c[i+l]+17;tam[i]=l;dist[i]=bd;}}
  int r=c[0];free(c);return r;}

#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static unsigned char tab[128][7][6];
static __thread unsigned char P[48];
static unsigned char target[192];
static __thread int quiet=0;
static int tagv[256];
static __thread unsigned long long leafcalls=0;
static __thread unsigned long long badA=0, maxI=0;
static void leaf(int a1,int a2,int a3,unsigned char *rec){
    leafcalls++;
    int f0=rec[0],f1=rec[1],f2=rec[2],f3=rec[3],f4=rec[4],f5=rec[5];
    int A=(a1*f2)%48; int B=(a1*f3+a2)%48;
    int v15=P[B], v18=P[(B+A)%48], v20=P[(B+2*A)%48];
    int i=(f4+3*v18+v15+v20)%41+5; if(i>maxI)maxI=i; if(A==0 || A%2==0 || A%3==0) badA++;
    int r=(f5+7*v18+v20*v15)%i;
    int m=((v15<v18)+tagv[f0]+f1+2*(v18<v20))%5;
    unsigned char x[48],y[48];
    for(int j=0;j<i;j++) x[j]=P[(B+A*(3+j))%48];
    int h=(i+1)/2;
    if(a3){
        if(m==0) for(int j=0;j<i;j++) y[j]=x[i-1-j];
        else if(m==1) for(int j=0;j<i;j++) y[(j+r)%i]=x[j];
        else if(m==2) for(int j=0;j<i;j++) y[j]=(j<h)?x[2*j]:x[2*(j-h)+1];
        else if(m==3) {for(int j=0;j<i;j++) y[j]=x[j]; for(int j=0;j<r/2;j++){unsigned char t=y[j];y[j]=y[r-1-j];y[r-1-j]=t;}}
        else {for(int j=0;j<i;j++) y[j]=x[j]; for(int j=0;j+1<i;j+=2){unsigned char t=y[j];y[j]=y[j+1];y[j+1]=t;}}
    } else {
        if(m==1) for(int j=0;j<i;j++) y[j]=x[(j+r)%i];
        else if(m==2) for(int j=0;j<i;j++) y[j]=x[j/2+(j%2?h:0)];
        else if(m==3){for(int j=0;j<i;j++) y[j]=x[j]; for(int j=0;j<r/2;j++){unsigned char t=y[j];y[j]=y[r-1-j];y[r-1-j]=t;}}
        else if(m==4){for(int j=0;j<i;j++) y[j]=x[j]; for(int j=0;j+1<i;j+=2){unsigned char t=y[j];y[j]=y[j+1];y[j+1]=t;}}
        else for(int j=0;j<i;j++) y[j]=x[i-1-j];
    }
    for(int j=0;j<i;j++) P[(B+A*(3+j))%48]=y[j];
}
static void node(int a0,int a1,int a2,int a3){
    for(int it=36;it>=0;it-=6){
        int off=a3?it:36-it;
        unsigned char *rec=tab[a0][off/6];
        int f0=rec[0],f1=rec[1],f2=rec[2],f3=rec[3],f4=rec[4];
        int A=(a1*f2)%48; int B=(a1*f3+a2)%48;
        if(a0<=15) leaf(a1,a2,a3,rec);
        else node((a0&~15)-16+f1,A,(A*f4+B)%48,(f0==192)^a3);
    }
}
static void invleaf(int a1,int a2,int a3,unsigned char *rec){
    int f0=rec[0],f1=rec[1],f2=rec[2],f3=rec[3],f4=rec[4],f5=rec[5];
    int A=(a1*f2)%48; int B=(a1*f3+a2)%48;
    int v15=P[B], v18=P[(B+A)%48], v20=P[(B+2*A)%48];
    int i=(f4+3*v18+v15+v20)%41+5;
    int r=(f5+7*v18+v20*v15)%i;
    int m=((v15<v18)+tagv[f0]+f1+2*(v18<v20))%5;
    int h=(i+1)/2;
    unsigned char y[48],x[48]; int perm[48];
    for(int k=0;k<i;k++) y[k]=P[(B+A*(3+k))%48];
    for(int k=0;k<i;k++) perm[k]=k;
    if(a3){
        if(m==0){for(int k=0;k<i;k++) perm[k]=i-1-k;}
        else if(m==1){for(int j=0;j<i;j++) perm[(j+r)%i]=j;}
        else if(m==2){for(int k=0;k<i;k++) perm[k]=(k<h)?2*k:2*(k-h)+1;}
        else if(m==3){for(int k=0;k<r;k++) perm[k]=r-1-k;}
        else {for(int k=0;k+1<i;k+=2){int t=perm[k];perm[k]=perm[k+1];perm[k+1]=t;}}
    } else {
        if(m==1){for(int k=0;k<i;k++) perm[k]=(k+r)%i;}
        else if(m==2){for(int k=0;k<i;k++) perm[k]=k/2+(k%2?h:0);}
        else if(m==3){for(int k=0;k<r;k++) perm[k]=r-1-k;}
        else if(m==4){for(int k=0;k+1<i;k+=2){int t=perm[k];perm[k]=perm[k+1];perm[k+1]=t;}}
        else {for(int k=0;k<i;k++) perm[k]=i-1-k;}
    }
    for(int k=0;k<i;k++) x[perm[k]]=y[k];
    for(int k=0;k<i;k++) P[(B+A*(3+k))%48]=x[k];
}
static void invnode(int a0,int a1,int a2,int a3){
    for(int it=0;it<=36;it+=6){
        int off=a3?it:36-it;
        unsigned char *rec=tab[a0][off/6];
        int f0=rec[0],f1=rec[1],f2=rec[2],f3=rec[3],f4=rec[4];
        int A=(a1*f2)%48; int B=(a1*f3+a2)%48;
        if(a0<=15) invleaf(a1,a2,a3,rec);
        else invnode((a0&~15)-16+f1,A,(A*f4+B)%48,(f0==192)^a3);
    }
}
static void invroundrun(int scale,int k){
    int rc=scale==5?8:31;
    for(int ri=6;ri>=0;ri--){
        unsigned char *rec=tab[k][ri];
        int f0=rec[0],f1=rec[1],f2=rec[2],f3=rec[3],f4=rec[4];
        int A=(scale*f2)%48; int B=(scale*f3+rc)%48;
        invnode(f1+96,A,(A*f4+B)%48,f0==192);
    }
}
static void makeadj(unsigned char *p,unsigned char *out){
    for(int i=0;i<48;i++){
        int v=p[i], a=p[(i+47)%48], b=p[(i+1)%48];
        out[2*v]=a<b?a:b; out[2*v+1]=a<b?b:a;
    }
}
static const unsigned char CYC2[48]={0,18,25,31,1,15,47,3,19,10,45,42,8,44,33,43,7,6,40,30,9,38,17,28,29,41,5,24,20,23,16,12,22,4,14,35,13,21,34,32,26,46,36,2,27,39,11,37};
static void dump(void);
static void roundrun(int scale,int k){
    int rc=scale==5?8:31;
    for(int ri=0;ri<7;ri++){
        unsigned char *rec=tab[k][ri];
        int f0=rec[0],f1=rec[1],f2=rec[2],f3=rec[3],f4=rec[4];
        int A=(scale*f2)%48; int B=(scale*f3+rc)%48;
        node(f1+96,A,(A*f4+B)%48,f0==192);
        if(!quiet){fprintf(stderr,"scale %d rec %d leaves %llu\n",scale,ri,leafcalls); dump();}
    }
}
static void dump(void){for(int i=0;i<48;i++)printf("%d%s",P[i],i==47?"\n":",");}
int main(int argc,char**argv){
    FILE*f=fopen(argc>1?argv[1]:"loom","rb"); if(!f){perror("open");return 1;}
    fseek(f,0x2120,SEEK_SET); fread(tab,1,sizeof(tab),f);
    fseek(f,0x2060,SEEK_SET); fread(target,1,192,f); fclose(f);
    tagv[157]=0;tagv[125]=1;tagv[168]=2;tagv[105]=3;tagv[165]=4;tagv[199]=5;tagv[192]=6;
    clock_t tt0=clock();
    for(int i=0;i<48;i++)P[i]=i;
    roundrun(5,126); dump(); fprintf(stderr,"after round0 calls %llu time %.2f\n",leafcalls,(double)(clock()-tt0)/CLOCKS_PER_SEC);
    for(int i=0;i<48;i++)P[i]=i;
    tt0=clock();
    roundrun(13,119); dump(); fprintf(stderr,"after round1 calls %llu badA %llu maxI %llu time %.2f\n",leafcalls,badA,maxI,(double)(clock()-tt0)/CLOCKS_PER_SEC);
    tt0=clock();
    invroundrun(13,119);
    fprintf(stderr,"inv time %.2f\n",(double)(clock()-tt0)/CLOCKS_PER_SEC);
    int invok=1; for(int i=0;i<48;i++) if(P[i]!=i) invok=0;
    fprintf(stderr,"INVTEST %d\n",invok);
    int nans=0; unsigned char anses[96][48];
    #pragma omp parallel for schedule(dynamic)
    for(int ci=0;ci<96;ci++){
        int dir=ci<48?1:-1, st=ci%48;
        for(int k=0;k<48;k++) P[k]=CYC2[(st+dir*k+4800)%48];
        invroundrun(13,119);
        unsigned char in[48]; memcpy(in,P,48);
        quiet=1; roundrun(5,126); quiet=0;
        unsigned char ad[96]; makeadj(P,ad);
        if(memcmp(ad,target,96)==0){
            #pragma omp critical
            { memcpy(anses[nans],in,48); fprintf(stderr,"CAND %d ci %d\n",nans,ci); nans++; }
        }
    }
    fprintf(stderr,"NANS %d\n",nans);
    for(int a=0;a<nans;a++){
        printf("SOLUTION %d ",a);
        for(int k=0;k<48;k++) printf("%d%s",anses[a][k],k==47?"\n":",");
    }
    static const char ALPH[]="abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXY";
    for(int a=0;a<nans;a++){
        printf("FLAG 0xV01D{");
        for(int k=0;k<48;k++) putchar(ALPH[anses[a][k]]);
        printf("}\n");
    }
    return 0;
}
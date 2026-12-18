/* Standalone grid-based two-layer router. Project dimensions are read from check/router.in. */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#define N 180000
#define K 100
#define INF 2000000000
#define GRID 0.3175
#define VR 0.35
#define GAP 0.205
typedef struct {int n,p; double r;} Disc;
typedef struct {int a,b,n;} Seg;
typedef struct {int p,cost,dist;} Node;
Disc pads[400],tracks[N];
Seg segs[N];
int ns,nt,nm,nc,W,H,L,x[N],y[N],dxy[8],prev[N],cost[N],dir[N],heaplen,term[K][100],cnt[K],tree[N],tc;
double radius[K]; char names[K][25];
unsigned char block[N],via[N],near[N],intree[N];
Node heap[4*N];
void push(int p,int d,int score) {
    int i=++heaplen;
    while(i>1 && heap[i/2].cost>score){heap[i]=heap[i/2];i/=2;}
    heap[i]=(Node){p,score,d};
}
Node pop(void){
    Node v=heap[1],a=heap[heaplen--]; int i=1;
    while(i*2<=heaplen){
        int k=i*2; if(k<heaplen && heap[k+1].cost<heap[k].cost)k++;
        if(heap[k].cost>=a.cost)break;
        heap[i]=heap[k];i=k;
    }
    heap[i]=a; return v;
}
void markDisc(int n,Disc s,int through){
    int px=x[s.p],py=y[s.p],l=s.p>=L?L:0;
    double r1=s.r+radius[n]+GAP,rv=s.r+VR+GAP,rd=r1+.30;
    int k=(int)(fmax(rv,rd)/GRID)+1;
    for(int i=-k;i<=k;i++)for(int j=-k;j<=k;j++){
        if(px+i<0||px+i>=W||py+j<0||py+j>=H)continue;
        int t=(px+i)+W*(py+j);
        double dsq=(i*i+j*j)*GRID*GRID;
        if(dsq<rv*rv && (through||n!=s.n)) via[t]=1;
        if(n!=s.n){
            if(dsq<r1*r1) {block[t+l]=1;if(through)block[t+L]=block[t]=1;}
            if(dsq<rd*rd){near[t+l]=1;if(through)near[t+L]=near[t]=1;}
        }
    }
}
int distance(int p,int q){
    int dx=abs(x[p]-x[q]),dy=abs(y[p]-y[q]);
    return 10*(dx>dy?dx:dy)+4*(dx<dy?dx:dy);
}
void add(int p){if(!intree[p]){tree[tc++]=p;intree[p]=1;}}
void padadd(int p){add(p);add(p+L);}
int connectPad(int dst,int n){
    heaplen=0;
    for(int p=0;p<2*L;p++)cost[p]=INF;
    for(int i=0;i<tc;i++){
        int p=tree[i];cost[p]=0;dir[p]=-1;prev[p]=-1;
        push(p,0,distance(p,dst));
    }
    int end=-1;
    while(heaplen){
        Node a=pop();int p=a.p;
        if(cost[p]!=a.dist)continue;
        if(p==dst||p==dst+L){end=p;break;}
        for(int k=0;k<=8;k++){
            int q,dist;
            if(k==8){
                if(via[p%L])continue;
                q=(p<L)?p+L:p-L;
                dist=a.dist+245;
            }else{
                q=p+dxy[k];if(block[q])continue;
                dist=a.dist+((k&1)?14:10)+(dir[p]>=0&&dir[p]<8&&dir[p]!=k?18:0)+near[q];
            }
            if(cost[q]<=dist)continue;
            cost[q]=dist;prev[q]=p;dir[q]=k;
            push(q,dist,dist+distance(q,dst));
        }
    }
    if(end<0)return 0;
    int start=end;
    for(int p=end;prev[p]>=0;p=prev[p]){
        add(p);
        if(dir[p]==8){
            Disc s={n,p,VR};
            tracks[nt++]=s;markDisc(n,s,1);
        }else tracks[nt++]=(Disc){n,p,radius[n]};
        if(dir[p]!=dir[prev[p]]){
            segs[ns++]=(Seg){start,prev[p],n};start=prev[p];
        }
    }
    padadd(dst);return 1;
}
int routeNet(int n){
    memset(block,0,sizeof block);memset(near,0,sizeof near);memset(via,0,sizeof via);
    memset(intree,0,sizeof intree);tc=0;
    for(int p=0;p<L;p++)if(x[p]<4||x[p]>=W-4||y[p]<4||y[p]>=H-4)block[p]=block[p+L]=via[p]=1;
    for(int i=0;i<nc;i++)markDisc(n,pads[i],1);
    for(int i=0;i<nt;i++)if(tracks[i].n!=n)markDisc(n,tracks[i],tracks[i].r==VR);
    padadd(term[n][0]);
    for(;;){
        int best=INF,which=-1;
        for(int i=0;i<cnt[n];i++){
            int p=term[n][i];if(intree[p])continue;
            for(int j=0;j<tc;j++){
                int d=distance(p,tree[j]);if(d<best){best=d;which=p;}
            }
        }
        if(which<0)return 1;
        if(!connectPad(which,n))return 0;
    }
}
static Seg saved[N];static Disc old[N];
int metric(int n) {
    int c=0;
    for(int i=0;i<ns;i++) if(segs[i].n==n){
        Seg s=segs[i]; c+=(s.a/L!=s.b/L?235:distance(s.a,s.b))+10;
    }
    return c;
}
void refine(void){
    int moves=0;
    for(int repeat=0; repeat<5; repeat++){
        for(int n=nm;n>0;n--){
            int ot=nt,os=ns,before=metric(n);
            memcpy(saved,segs,ns*sizeof(Seg));memcpy(old,tracks,nt*sizeof(Disc));
            nt=ns=0;
            for(int i=0;i<ot;i++)if(old[i].n!=n)tracks[nt++]=old[i];
            for(int i=0;i<os;i++)if(saved[i].n!=n)segs[ns++]=saved[i];
            int keep=term[n][0];term[n][0]=term[n][(repeat+1)%cnt[n]];term[n][(repeat+1)%cnt[n]]=keep;
            if(!routeNet(n)||metric(n)>=before){
                nt=ot;ns=os;memcpy(segs,saved,ns*sizeof(Seg));memcpy(tracks,old,nt*sizeof(Disc));
            }else moves++;
        }
    }
    fprintf(stderr,"refined %d routes\n",moves);
}
int main(int argc,char**argv){
    if(scanf("%d %d %d %d",&W,&H,&nm,&nc)!=4)return 2;
    L=W*H;if(L*2>=N||nm>=K)return 3;
    int steps[]={1,W+1,W,W-1,-1,-1-W,-W,1-W};
    memcpy(dxy,steps,sizeof steps);
    for(int p=0;p<2*L;p++){x[p]=p%W;y[p]=p%L/W;}
    int order[K],n;
    for(int i=0;i<nm;i++){scanf("%d",&n);scanf("%s %lf",names[n],&radius[n]);radius[n]/=2;order[i]=n;}
    for(int i=0;i<nc;i++){
        int px,py;double r;
        scanf("%d%d%d%lf",&n,&px,&py,&r);
        pads[i]=(Disc){n,py*W+px,r};
        if(n)term[n][cnt[n]++]=py*W+px;
    }
    const char *early[]={"VCC","GND","USB5","CLK","SER","LAT","CHAIN","nROM","M2","nRD"};
    for(int i=0;i<10;i++)for(int j=i;j<nm;j++)if(!strcmp(names[order[j]],early[i])){
        int t=order[i];order[i]=order[j];order[j]=t;
    }
    int best=INF;
    for(int it=0;it<150;it++){
        int fail=-1;ns=nt=0;
        for(int j=0;j<nm;j++)if(!routeNet(order[j])){fail=j;break;}
        if(fail<0){
            refine();
            int vias=0,dist=0;
            for(int j=0;j<ns;j++){Seg s=segs[j];if(s.a/L!=s.b/L)vias++;else dist+=distance(s.a,s.b);}
            int score=dist+200*vias+10*ns;
            if(score<best){
                best=score;fprintf(stderr,"pass %d: %d segments, %d vias, %.2f mm\n",it,ns-vias,vias,dist*.03175);
                FILE *out=fopen("check/routes.txt","w");
                for(int j=0;j<ns;j++){
                    Seg s=segs[j];
                    fprintf(out,"%s %d %d %d %d %d %d\n",names[s.n],x[s.a],y[s.a],s.a/L,x[s.b],y[s.b],s.b/L);
                }
                fclose(out);
            }
            if(it>35)break;
            int a=10+rand()%(nm-10),b=10+rand()%(nm-10);
            int t=order[a];order[a]=order[b];order[b]=t;
        }else{
            int target=fail>=10?3+rand()%(fail-3):rand()%(fail?fail:1);
            n=order[fail];
            for(int i=fail;i>target;i--)order[i]=order[i-1];
            order[target]=n;
            if(it%10==0)fprintf(stderr,"pass %d: retrying %s, index %d\n",it,names[n],fail);
        }
    }
    return best==INF;
}

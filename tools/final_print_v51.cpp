// Full-resolution 2D finishing kernel. This library never encodes or reads a file.
// The Python host passes one RGB48 negative and premultiplied RGBA patches.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <dispatch/dispatch.h>
using namespace std;
constexpr int W=1920,H=1080,N=W*H,Q=W/4,T=H/4;
struct Pixel { float r,g,b,y; };
static Pixel base[N], film[N];
static float light[Q*T], tmp[Q*T], bloom[Q*T], linearize[65536], encode[131073];
static float field[N], radial[N], grain[N], noise[N];
static inline float clamp1(float a){return min(1.f,max(0.f,a));}
static inline float smooth(float a){a=clamp1(a);return a*a*(3.f-2.f*a);}
static inline float y709(float r,float g,float b){return .2126f*r+.7152f*g+.0722f*b;}
static inline float blend(float a,float b,float t){return a+(b-a)*t;}
static inline float bil(float a,float b,float c,float d,float x,float y){
    return blend(blend(a,b,x),blend(c,d,x),y);
}
template<class F> static inline void rows(int height,F body){
    dispatch_apply(4,dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^(size_t j){
        for(int y=(height*j)/4; y<int(height*(j+1)/4);++y) body(y);
    });
}
static inline float shoulder(float a){
    float v=max(0.f,a-.92f);
    return max(0.f,a-v+v/(1.f+12.6f*v));
}
static inline uint32_t mix32(uint32_t v){
    v^=v>>16;v*=0x7feb352du;v^=v>>15;v*=0x846ca68bu;return v^(v>>16);
}
extern "C" void init_print(){
    for(int i=0;i<65536;i++)linearize[i]=powf(i/65535.f,2.2f);
    for(int i=0;i<=131072;i++)encode[i]=powf(i/131072.f,1/2.2f);
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){
        float dx=(x+.5f-960)/960,dy=(y+.5f-540)/540;
        float r=.57f*dx*dx+.43f*dy*dy;
        radial[y*W+x]=1.f-.054f*r*r;
    }
}
static inline float oetf(float v){
    float u=v*131072.f;
    int j=min(131071,max(0,int(u)));
    return blend(encode[j],encode[j+1],u-j);
}
static void diffuse(float sigma,float weight){
    int n=ceil(3*sigma);
    float kernel[41];float sum=0;
    for(int k=-n;k<=n;k++){kernel[k+n]=expf(-.5f*k*k/(sigma*sigma));sum+=kernel[k+n];}
    for(int k=0;k<=2*n;k++)kernel[k]/=sum;
    rows(T,[&](int y){
        for(int x=0;x<Q;x++){
            float a=0;
            for(int k=-n;k<=n;k++)a+=kernel[k+n]*light[y*Q+clamp(x+k,0,Q-1)];
            tmp[y*Q+x]=a;
        }
    });
    rows(T,[&](int y){
        for(int k=-n;k<=n;k++){
            float w=kernel[k+n]*weight;
            const float *in=tmp+Q*clamp(y+k,0,T-1);
            for(int x=0;x<Q;x++)bloom[Q*y+x]+=w*in[x];
        }
    });
}
static inline float glow(int x,int y){
    float u=clamp((x-1.5f)*.25f,0.f,Q-1.001f),v=clamp((y-1.5f)*.25f,0.f,T-1.001f);
    const float *p=bloom+int(v)*Q+int(u);
    return bil(p[0],p[1],p[Q],p[Q+1],u-int(u),v-int(v));
}
extern "C" void grade(const uint16_t *src,const double *m,const float *g,int shot,int frame){
    const bool warp=m[0]!=1.;
    const bool obsidian=shot==8||shot==9;
    const bool dusk=shot>=14;
    int ix[W];float fx[W];
    for(int x=0;x<W;x++){
        double u=(x+.5-m[2])/m[0]-.5;
        ix[x]=clamp(int(u),0,W-2);
        fx[x]=clamp1(u-ix[x]);
    }
    rows(H,[&](int y){
        double v=(y+.5-m[5])/m[4]-.5;
        int iy=clamp(int(v),0,H-2);
        float fy=clamp1(v-iy);
        for(int x=0;x<W;x++){
            int i=y*W+x;
            float rgb[3];
            if(warp){
                const uint16_t *p=src+3*(W*iy+ix[x]);
                for(int k=0;k<3;k++)
                    rgb[k]=oetf(bil(linearize[p[k]],linearize[p[k+3]],linearize[p[k+W*3]],linearize[p[k+W*3+3]],fx[x],fy));
            }else for(int k=0;k<3;k++) rgb[k]=src[3*i+k]*(1.f/65535.f);
            base[i]={rgb[0],rgb[1],rgb[2],y709(rgb[0],rgb[1],rgb[2])};
            uint32_t s=uint32_t(frame)*0xa341316cu+uint32_t(i);
            uint32_t a=mix32(s),b=mix32(s^0xa5b35705u);
            field[i]=((a&65535)+(a>>16))*(1.f/65535)-1.f;
            noise[i]=(int(b&65535)-int(b>>16))*(1.f/65535);
        }
    });
    if(g[5]>0){
        rows(T,[&](int y){
            for(int x=0;x<Q;x++){
                float sum=0;
                for(int r=0;r<4;r++)for(int c=0;c<4;c++){
                    Pixel p=base[(y*4+r)*W+4*x+c];
                    float h=.70f*p.y+.30f*p.r;
                    sum+=h*h*smooth((h-g[6])/.21f);
                }
                light[Q*y+x]=sum*.0625f;
            }
        });
        fill_n(bloom,Q*T,0.f);diffuse(1.5f,.62f);diffuse(5.5f,.38f);
    }
    rows(H,[&](int y){
        for(int x=0;x<W;x++){
            int i=y*W+x;
            Pixel p=base[i];float l=p.y;
            grain[i]=field[i]*1.43f+.30f*(field[i?i-1:i]+field[i>=W?i-W:i]);
            if(obsidian && l<.02f){base[i].r=base[i].g=base[i].b=0;continue;}
            float mid=4*l*(1-l);
            float target=l+mid*((g[0]-1.f)*(l-.425f)+g[7]);
            if(g[4]>0 && x>0 && x<W-1 && y>0 && y<H-1){
                float a=base[i-1].y,b=base[i+1].y,c=base[i-W].y,d=base[i+W].y;
                float blur=(l*4+(a+b+c+d)*2+base[i-W-1].y+base[i-W+1].y+base[i+W-1].y+base[i+W+1].y)/16;
                float lo=min(l,min(min(a,b),min(c,d))),hi=max(l,max(max(a,b),max(c,d)));
                float delta=(l-blur)*g[4]*mid*(1-smooth((hi-lo-.10f)/.27f));
                target+=clamp(delta,lo-l,hi-l);
            }
            float warm=smooth((p.r-p.b-.022f)/.18f);
            float neutral=1.f-warm;
            float heat=mid*warm*g[3];
            float cool=g[2]*neutral*(dusk?smooth(l/.115f)*(1-smooth(l/.46f)):mid);
            float scatter=g[5]>0 ? g[5]*glow(x,y) : 0;
            float r=target+(p.r-l)*g[1]+.81f*heat-.58f*cool+scatter;
            float b=target+(p.b-l)*g[1]-.48f*heat+cool+.095f*scatter;
            float green=target+(p.g-l)*g[1]+.045f*heat+(dusk?-.12f:.078f)*cool+.355f*scatter;
            float toe=obsidian?smooth((l-.02f)/.031f):1;
            // Keep luma in the fourth component immutable for neighbouring detail taps.
            base[i].r=shoulder(r)*toe;
            base[i].g=shoulder(green)*toe;
            base[i].b=shoulder(b)*toe;
        }
    });
}
extern "C" void begin_edition(){copy_n(base,N,film);}
extern "C" void over(int x,int y,int w,int h,const unsigned char *ink){
    for(int j=max(0,-y);j<min(h,H-y);j++)for(int k=max(0,-x);k<min(w,W-x);k++){
        const unsigned char *p=ink+(j*w+k)*4;
        if(!p[3])continue;
        Pixel &a=film[(y+j)*W+x+k];
        float t=1-p[3]/255.f;
        a.r=t*a.r+p[0]/255.f;a.g=t*a.g+p[1]/255.f;a.b=t*a.b+p[2]/255.f;
    }
}
static inline uint8_t quant(float x,int lo,int hi){return uint8_t(clamp(int(x+.5f),lo,hi));}
extern "C" void finish(uint8_t *out,float opacity){
    rows(H/2,[&](int row){
        for(int col=0;col<W/2;col++){
            float cb=0,cr=0;
            int k=row*W/2+col;
            for(int j=0;j<4;j++){
                int i=(row*2+j/2)*W+col*2+j%2;
                Pixel a=film[i];float y=y709(a.r,a.g,a.b);
                float gain=radial[i]*opacity;
                cb+=(a.b-y)*gain;cr+=(a.r-y)*gain;
                float toe=smooth(y/.063f);
                float grit=grain[i]*(.69f+1.02f*4*y*(1-y));
                float l=16+219*y*gain+toe*(grit*opacity+noise[i]*min(1.f,opacity*12.f));
                out[i]=quant(l,16,235);
            }
            float amp=clamp1(14*(abs(cb)+abs(cr)));
            out[N+k]=quant(128.f+cb*(56.f/1.8556f)+noise[k]*amp,16,240);
            out[N+N/4+k]=quant(128.f+cr*(56.f/1.5748f)+noise[N-1-k]*amp,16,240);
        }
    });
}

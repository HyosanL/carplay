/* Runtime-only F20 paint synthesis. Not an OEM configurable paint renderer.
 * Original JPEG pixels outside reviewed body polygons are left unchanged.
 * Two fixed lossless PNGs in /tmp; no palette-sized image bank or persistent image cache.
 */
#define NJ_USE_LIBC 0
#define NJ_CHROMA_FILTER 0
__attribute__((visibility("hidden"))) void *njAllocMem(int size){return size>0&&size<=4194304?p_malloc((size_t)size):0;}
__attribute__((visibility("hidden"))) void njFreeMem(void *p){p_free(p);}
__attribute__((visibility("hidden"))) void njFillMem(void *p,unsigned char b,int size){memset(p,b,(size_t)size);}
__attribute__((visibility("hidden"))) void njCopyMem(void *p,const void *s,int size){memcpy(p,s,(size_t)size);}
#include "vendor/nanojpeg.c"
typedef struct {int x,y;} paint_point;
static const unsigned char paints[10][3]={
    {125,125,125},{235,235,230},{225,221,210},{48,51,56},{32,33,35},
    {157,165,171},{85,88,92},{34,93,151},{145,30,35},{36,67,110}};
static const paint_point hood[]={{49,134},{75,121},{126,111},{267,103},{267,117},{246,131},{224,143},{207,145},{176,155},{71,149}};
static const paint_point roof[]={{132,65},{158,55},{226,54},{278,61},{295,65},{280,67},{225,62},{163,63},{138,70}};
static const paint_point bumper[]={{43,158},{90,167},{181,163},{230,148},{230,179},{217,186},{189,198},{112,200},{58,190},{43,176}};
static const paint_point side[]={{277,61},{300,66},{319,75},{330,88},{334,98},{344,110},{352,127},{350,154},{344,141},{335,137},{325,144},{322,164},{315,176},{272,199},{272,170},{263,152},{250,151},{243,162},{236,183},{229,195},{231,163},{237,144},{258,135},{269,112},{272,83}};
static const paint_point pillar[]={{263,67},{279,65},{278,114},{270,134},{254,139},{262,113}};
static const paint_point mirror[]={{96,91},{108,90},{119,97},{107,102},{98,99}};
static const paint_point windshield[]={{149,68},{245,65},{267,76},{265,104},{142,112},{126,105}};
static const paint_point sideglass[]={{278,76},{291,71},{312,84},{320,106},{294,113},{278,108}};
static const paint_point rearglass[]={{314,82},{329,90},{333,104},{322,108}};
static const paint_point lamp1[]={{49,138},{66,142},{70,156},{47,151}};
static const paint_point lamp2[]={{183,148},{210,142},{235,141},{232,153},{212,163},{183,162}};
static const paint_point grille[]={{80,153},{171,151},{171,172},{80,172}};
static const paint_point lower[]={{93,194},{163,193},{165,203},{97,204}};
static const paint_point fog1[]={{45,181},{70,181},{75,194},{44,191}};
static const paint_point fog2[]={{177,181},{223,171},{226,185},{178,194}};
static int inside(const paint_point *p,unsigned n,int x,int y){
    int in=0;for(unsigned i=0,j=n-1;i<n;j=i++){
        if((p[i].y>y)!=(p[j].y>y)){
            int crossing=p[i].x+(p[j].x-p[i].x)*(y-p[i].y)/(p[j].y-p[i].y);
            if(x<crossing)in=!in;
        }
    }return in;
}
#define IN(poly) inside(poly,sizeof(poly)/sizeof(poly[0]),x,y)
static int paint_mask(int x,int y){
    if(!(IN(hood)||IN(roof)||IN(bumper)||IN(side)||IN(pillar)||IN(mirror)))return 0;
    if(IN(windshield)||IN(sideglass)||IN(rearglass)||IN(lamp1)||IN(lamp2)||IN(grille)||IN(lower)||IN(fog1)||IN(fog2))return 0;
    if((x-248)*(x-248)*1600+(y-190)*(y-190)*400<640000)return 0;
    if((x-339)*(x-339)*961+(y-163)*(y-163)*144<138384)return 0;
    if((x-124)*(x-124)+(y-145)*(y-145)<25)return 0;
    return 1;
}
static void paint_pixel(unsigned char *rgb,unsigned color){
    int light=(77*rgb[0]+150*rgb[1]+29*rgb[2])>>8;
    int highlight=light>140?(light-140)/2:0;
    for(int c=0;c<3;c++){
        int v=light*paints[color][c]/128+highlight;
        if(v>220)v=220+(v-220)/3;
        if(v>255)v=255;rgb[c]=(unsigned char)v;
    }
}
static void le32(unsigned char *p,unsigned v){for(unsigned i=0;i<4;i++)p[i]=(unsigned char)(v>>(8*i));}
static void be32(unsigned char *p,unsigned v){for(unsigned i=0;i<4;i++)p[i]=(unsigned char)(v>>(24-8*i));}
static unsigned color_crc(const unsigned char *p,unsigned n){
    unsigned c=0xffffffff;while(n--){c^=*p++;for(int i=0;i<8;i++)c=(c>>1)^(0xedb88320u&(0u-(c&1)));}return ~c;
}
static int color_render(const char *source,const char *output,unsigned color){
    if(color>9||!p_malloc||!p_free)return 0;
    FILE *f=f_open(source,"rb");if(!f)return 0;
    if(f_seek(f,0,SEEK_END)){f_close(f);return 0;}long size=f_tell(f);
    if(size<16||size>131072||f_seek(f,0,SEEK_SET)){f_close(f);return 0;}
    unsigned char *encoded=p_malloc((size_t)size);if(!encoded){f_close(f);return 0;}
    int read_ok=f_read(encoded,1,(size_t)size,f)==(size_t)size;f_close(f);
    njInit();int decoded=read_ok&&njDecode(encoded,(int)size)==NJ_OK;
    p_free(encoded);
    if(!decoded||njGetWidth()!=495||njGetHeight()!=570||!njIsColor()){njDone();return 0;}
    unsigned char *rgb=njGetImage();
    for(int y=0;y<243;y++)for(int x=0;x<378;x++)if(color&&paint_mask(x,y))
        paint_pixel(rgb+3*((y+245)*495+x+58),color);
    /* PNG with stored DEFLATE blocks: no libpng/zlib dependency and no recompression loss. */
    const unsigned raw_size=1486*570,blocks=(raw_size+65534)/65535,idat_size=raw_size+blocks*5+6,total=idat_size+57;
    unsigned char *raw=p_malloc(raw_size),*png=p_malloc(total);
    if(!raw||!png){p_free(raw);p_free(png);njDone();return 0;}
    for(unsigned y=0;y<570;y++){raw[y*1486]=0;memcpy(raw+y*1486+1,rgb+y*1485,1485);}
    const unsigned char signature[8]={137,80,78,71,13,10,26,10};memcpy(png,signature,8);
    be32(png+8,13);memcpy(png+12,"IHDR",4);be32(png+16,495);be32(png+20,570);
    png[24]=8;png[25]=2;png[26]=png[27]=png[28]=0;be32(png+29,color_crc(png+12,17));
    be32(png+33,idat_size);memcpy(png+37,"IDAT",4);unsigned at=41;
    png[at++]=0x78;png[at++]=0x01;
    unsigned used=0,a=1,b=0;
    while(used<raw_size){unsigned n=raw_size-used;if(n>65535)n=65535;
        png[at++]=(unsigned char)(used+n==raw_size);png[at++]=(unsigned char)n;png[at++]=(unsigned char)(n>>8);
        png[at++]=(unsigned char)~n;png[at++]=(unsigned char)(~n>>8);memcpy(png+at,raw+used,n);at+=n;used+=n;
    }
    for(unsigned i=0;i<raw_size;i++){a=(a+raw[i])%65521;b=(b+a)%65521;}
    be32(png+at,(b<<16)|a);at+=4;be32(png+at,color_crc(png+37,idat_size+4));at+=4;
    be32(png+at,0);memcpy(png+at+4,"IEND",4);be32(png+at+8,color_crc(png+at+4,4));at+=12;
    int ok=at==total&&write_file(output,png,total);p_free(raw);p_free(png);njDone();return ok;
}
#undef IN
